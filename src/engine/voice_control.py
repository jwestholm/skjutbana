"""Main-thread voice receiver. Recognition/capture never runs in the application process."""
from __future__ import annotations
import atexit
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time
from voice import settings
from voice.policy import context, unwrap, Action
from voice.protocol import WakeWindow, match, normalize

class VoiceController:
    def __init__(self,app):
        self.app=app;self.config=settings.load();self.process=None;self.sock=None;self.peer=None
        self.token='';self.revision=0;self.basis=None;self.commands={};self.window=WakeWindow()
        self.confirm=None;self.choice=False;self.heard='';self.heard_until=0.;self.help_until=0.
        self.help_page=0;self.error='';self.source='';self.last_overlay=None;self.overlay_rect=None;self.last_context_send=0.
        self.last_message=0.;self.fonts={};self.overlay_key=None;self.bind(app.scene);atexit.register(self.close)
        if self.config['enabled']:self.start()
    def start(self):
        if self.process and self.process.poll() is None:return
        self.error='';self.peer=None;self.token=secrets.token_hex(24)
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);self.sock.bind(('127.0.0.1',0));self.sock.setblocking(False)
        args=[self.config['python'],'-m','voice.worker','--port',str(self.sock.getsockname()[1]),'--token',self.token,
              '--source',self.config['source'],'--model',self.config['model'],'--threads',str(self.config['threads'])]
        if self.config['fallback']:args.append('--fallback')
        try:
            self.process=subprocess.Popen(args,cwd=str(Path(__file__).resolve().parents[2]),stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,
                    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS=str(self.config['threads']),
                             HF_HUB_OFFLINE='1',TOKENIZERS_PARALLELISM='false'))
            print('[VOICE] worker_start '+json.dumps(dict(pid=self.process.pid,source=self.config['source'])),flush=True)
        except OSError as e:self.error=str(e);self.process=None
    def close(self):
        if self.process and self.process.poll() is None:self.process.terminate()
        self.process=None
        if self.sock:self.sock.close()
        self.sock=None;self.peer=None;self.window.until=0;self.confirm=None;self.last_overlay=None
    def configure(self,values):
        allowed={'enabled','operator','fallback'}
        if set(values)-allowed or any(type(v) is not bool for v in values.values()):raise ValueError('Boolean voice settings only')
        self.close();self.config.update(values);settings.save(self.config)
        if self.config['enabled']:self.start()
        self.basis=None
    def send(self,kind,**fields):
        if self.sock and self.peer:
            try:self.sock.sendto(json.dumps(dict(type=kind,token=self.token,**fields),ensure_ascii=False).encode(),self.peer)
            except OSError:pass
    def refresh(self):
        basis,commands=context(self.app.scene,self.config['operator'])
        if self.confirm:
            if self.confirm[0]!=basis:
                self.confirm=None
            else:commands={'ja':Action('yes'),'nej':Action('no')}
        signature=(basis,bool(self.confirm))
        if self.basis!=signature:
            self.basis=signature;self.commands=commands;self.revision+=1
            self.help_until=0.;self.help_page=0
            self.send('context',revision=self.revision,phrases=list(self.commands))
    def tick(self):
        if not self.config['enabled']:return
        self.refresh()
        if not self.sock:return
        for _ in range(8):
            try:raw,peer=self.sock.recvfrom(32768)
            except BlockingIOError:break
            try:msg=json.loads(raw)
            except (ValueError,UnicodeDecodeError):continue
            if not isinstance(msg,dict) or msg.get('token')!=self.token or peer[0]!='127.0.0.1':continue
            if msg.get('type')=='hello':
                self.peer=peer;self.source=str(msg.get('source',''));self.last_message=time.monotonic()
                self.send('context',revision=self.revision,phrases=list(self.commands))
            elif peer==self.peer:self.receive(msg)
        if self.process and self.process.poll() is not None and not self.error:
            self.error='Röstprocessen stannade';self.window.until=0
    def busy(self):
        game=getattr(unwrap(self.app.scene),'game',None)
        if getattr(game,'pending',None):return True
        try:
            from src.engine.camera.hit_scanner import hit_scanner
            from src.engine.shot_critical_v2223 import shot_critical_controller_v2223
            return shot_critical_controller_v2223.scanner_has_open_shot(hit_scanner)
        except (ImportError,AttributeError):return False
    def receive(self,msg):
        now=time.monotonic();kind=msg.get('type');self.last_message=now
        if kind=='wake':
            if normalize(msg.get('text','')).split()[:1]==['spelet']:
                self.window.wake(now)
            return
        if kind=='error':self.error=str(msg.get('error','Röstfel'))[:180];self.window.until=0;return
        if kind=='heard':return
        if kind!='phrase' or not self.config['enabled'] or not self.window.active(now):return
        try:
            age=now-float(msg['t']);conf=float(msg['conf']);rev=int(msg['revision'])
        except (KeyError,TypeError,ValueError):return
        self.refresh()
        if rev!=self.revision or not 0<=age<=6 or not .35<=conf<=1 or self.busy():return
        text=msg.get('text','');normal=normalize(text)
        if normal.startswith('spelet '):text=normal[len('spelet '):]
        phrase=match(text,self.commands)
        if phrase is None or phrase!=msg.get('phrase'):return
        action=self.commands[phrase];self.heard=phrase;self.heard_until=now+1.5
        self.window.accepted(now);self.send('accepted');self.execute(action)
        print('[VOICE] accepted '+json.dumps(dict(phrase=phrase,revision=rev,age_ms=round(age*1000))),flush=True)
        self.refresh()
    def execute(self,action):
        import pygame
        if action.kind in ('help','help_next'):
            self.help_page = self.help_page + 1 if action.kind=='help_next' else 0
            self.help_until=time.monotonic()+20;return
        if action.kind in ('exit','restart'):
            self.confirm=(context(self.app.scene,self.config['operator'])[0],action);self.choice=False;return
        if action.kind=='no':self.confirm=None;return
        if action.kind=='yes':
            if not self.confirm:return
            basis,original=self.confirm;self.confirm=None
            if context(self.app.scene,self.config['operator'])[0]!=basis or self.busy():return
            if original.kind=='exit':
                if type(unwrap(self.app.scene)).__name__=='MenuScene':
                    # Only the root menu closes the app; submenu exit returns to root.
                    menu=unwrap(self.app.scene)
                    if menu._is_root():self.app.quit()
                    else:
                        from src.engine.scenes.menu import MenuScene
                        self.app._switch_to(MenuScene())
                else:
                    from src.engine.scenes.menu import MenuScene
                    switch=getattr(self.app.scene,'_return_to_previous_menu',lambda:None)()
                    self.app._switch_to(switch.new_scene if switch else MenuScene())
                return
            action=Action('key',original.value)
        if action.kind=='open':
            from src.engine.scene_factory import game_scene_from_menu_id
            self.app._switch_to(game_scene_from_menu_id(action.value));return
        if action.kind=='local':
            game=getattr(unwrap(self.app.scene),'game',None)
            if game and action.value=='previous_page':game.voice_previous_page()
            return
        if action.kind=='key':
            # Dispatch through the existing scene keyboard path immediately, after revalidation.
            # Do not enqueue a bare key that could outlive the context which authorized it.
            code=self.app._resolve_pygame_key(action.value)
            scene=self.app.scene
            for typ in (pygame.KEYDOWN,pygame.KEYUP):
                if self.app.scene is not scene:break
                result=scene.handle_event(pygame.event.Event(typ,key=code,mod=pygame.KMOD_NONE,unicode='',voice=True))
                if result:self.app._switch_to(result.new_scene)
    def bind(self,scene):
        if getattr(scene,'_voice_bound',False):return
        scene._voice_bound=True;render=scene.render;handle=scene.handle_event
        inner=unwrap(scene)
        if type(inner).__name__=='VoiceSettingsScene':inner.voice_controller=self
        def draw(screen):render(screen);self.draw(screen)
        def event(ev):
            import pygame
            if self.confirm and ev.type==pygame.KEYDOWN:
                if ev.key in (pygame.K_LEFT,pygame.K_RIGHT,pygame.K_UP,pygame.K_DOWN):self.choice=not self.choice
                elif ev.key in (pygame.K_j,pygame.K_y):self.execute(Action('yes'))
                elif ev.key in (pygame.K_n,pygame.K_ESCAPE):self.execute(Action('no'))
                elif ev.key in (pygame.K_RETURN,pygame.K_KP_ENTER):self.execute(Action('yes' if self.choice else 'no'))
                return None
            if type(unwrap(scene)).__name__=='VoiceSettingsScene' and unwrap(scene).practice:
                return unwrap(scene).handle_event(ev)
            return handle(ev)
        scene.render=draw;scene.handle_event=event;self.last_overlay=None;self.basis=None
    def status(self):
        self.refresh()
        return dict(enabled=self.config['enabled'],operator=self.config['operator'],source=self.source,
                    fallback=self.config['fallback'],listening=self.window.active(time.monotonic()),
                    seconds_left=max(0,round(self.window.until-time.monotonic())),phrases=list(self.commands),
                    revision=self.revision,confirm=bool(self.confirm),error=self.error,
                    worker_pid=self.process.pid if self.process and self.process.poll() is None else None)
    def test_text(self,text):
        # Only the explicitly enabled local diagnostic harness can bypass acoustic recognition.
        if os.environ.get('SKJUTBANA_VOICE_TEST')!='1':raise ValueError('Voice transcript test is disabled')
        self.refresh();now=time.monotonic();normal=normalize(text)
        if normal.split()[:1]==['spelet']:self.receive(dict(type='wake',text=text));normal=' '.join(normal.split()[1:])
        phrase=match(normal,self.commands)
        self.receive(dict(type='phrase',phrase=phrase,text=text,conf=1.,t=now,revision=self.revision))
    def draw(self,screen):
        import pygame
        now=time.monotonic();inner=unwrap(self.app.scene);game=getattr(inner,'game',None)
        if not self.config['enabled'] and not self.confirm:return
        if self.busy():
            if self.last_overlay is not None:screen.blit(self.last_overlay,self.overlay_rect)
            return
        lines=[]
        if self.confirm:lines=['Vill du avsluta?' if self.confirm[1].kind=='exit' else 'Vill du börja om?',
                               'Ja / Nej','Säg ja eller nej','Tangenter: J / N']
        elif self.window.active(now):
            lines=[f'Röst: lyssnar {max(0,int(self.window.until-now))} s']
            if now<self.heard_until:lines.append('Hörde: '+self.heard)
            if now<self.help_until:
                phrases=list(self.commands);pages=max(1,(len(phrases)+4)//5);page=self.help_page%pages
                lines += [f'Kommandon {page+1}/{pages}:']+phrases[page*5:page*5+5]
                if pages>1:lines+=['Säg: fler kommandon']
            else:lines.append('Säg: kommandon')
        elif self.error:lines=['Röst: '+self.error]
        else:
            # Jimmy 2026-11-27: no "säg Spelet" reminder in games or on the loading page - we know it.  Only menus.
            if game is not None or type(inner).__name__=='LoadingScene':
                self.last_overlay=None;return
            lines=['Röst i vila – säg Spelet']
        # Dart explicitly reserves the cabinet; never draw over its physical board.
        if game and type(game).__name__=='DartGame':
            vp=game.viewport;w=game.CABINET_W-16;x=vp.x+8 if game.cab_side=='left' else vp.right-game.CABINET_W+8
            rect=pygame.Rect(x,vp.y+8,w,vp.h-16);size=30
            if getattr(game,'show_rules',False) and not self.confirm and now>=self.help_until:
                # The rules use the entire board area: keep feedback beside the title, above the first rule.
                if not self.window.active(now):
                    self.last_overlay=None;return
                lines=[f'Röst: {max(0,int(self.window.until-now))} s']
                if now<self.heard_until:lines.append('Hörde: '+self.heard)
                rect.x=vp.right-w-8;rect.h=64;size=24
        elif game and getattr(game,'phase','') not in ('intro','finished','game_over','setup') and not self.confirm:
            # Games without a reserved feedback region keep the physical picture unchanged in play.
            self.last_overlay=None;return
        else:rect=pygame.Rect(24,24,screen.get_width()-48,screen.get_height()-48);size=32
        key=(tuple(lines),tuple(rect),size)
        if key==self.overlay_key and self.last_overlay is not None:
            screen.blit(self.last_overlay,self.overlay_rect);return
        self.overlay_key=key
        if size not in self.fonts:self.fonts[size]=pygame.font.Font(None,size)
        font=self.fonts[size];wrapped=[]
        for line in lines:
            current=''
            for word in line.split():
                trial=(current+' '+word).strip()
                if current and font.size(trial)[0]>rect.w-20:wrapped.append(current);current=word
                else:current=trial
            wrapped.append(current)
        max_lines=(rect.h-16)//font.get_linesize()
        if len(wrapped)>max_lines:wrapped=wrapped[:max_lines-1]+['Fler: röstinställningar']
        h=len(wrapped)*font.get_linesize()+16;panel=pygame.Surface((rect.w,h));panel.fill((16,25,32))
        for i,line in enumerate(wrapped):panel.blit(font.render(line,True,(245,240,210)),(10,8+i*font.get_linesize()))
        rect.h=h
        if not game and not self.confirm:rect.y=screen.get_height()-h-20
        screen.blit(panel,rect);self.last_overlay=panel;self.overlay_rect=rect.copy()
