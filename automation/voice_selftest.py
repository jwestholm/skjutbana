"""Headless voice policy/dispatch regression tests; never captures audio or opens hardware."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace

os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pygame
from voice.protocol import WakeWindow, normalize, match
from voice.policy import context, Action
from src.engine.voice_control import VoiceController
from src.engine.content_loader import load_menu
from src.engine.scenes.menu import MenuScene

class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.tmp=tempfile.TemporaryDirectory(prefix='voice-selftest-')
        os.environ['SKJUTBANA_VOICE_STATE_DIR']=cls.tmp.name
        os.environ['SKJUTBANA_STATE_DIR']=cls.tmp.name
        os.environ['SKJUTBANA_VOICE_TEST']='1'
        spec=importlib.util.spec_from_file_location('voice_dart_test',ROOT/'content/games/dart/game.py')
        cls.module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=cls.module;spec.loader.exec_module(cls.module)
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup();pygame.quit()
    def dart(self):return self.module.DartGame('',pygame.Rect(0,0,800,600))
    def controller(self,scene):
        app=SimpleNamespace(scene=scene,quit_count=0)
        app.quit=lambda:setattr(app,'quit_count',app.quit_count+1)
        app._resolve_pygame_key=lambda s:pygame.key.key_code(s)
        app._switch_to=lambda s:setattr(app,'scene',s)
        c=VoiceController(app);c.config['enabled']=True;c.busy=lambda:False;c.refresh()
        self.addCleanup(c.close)
        return c
    def scene(self,g):
        return SimpleNamespace(game=g,render=lambda screen:None,handle_event=g.handle_event)
    def test_normalization_whole_utterance(self):
        self.assertEqual(normalize('  HÖGER?! '),'höger')
        self.assertEqual(match(' START! ',{'starta'}),'starta')
        self.assertEqual(match('bakåt',{'tillbaka'}),'tillbaka')
        traps=['Ska vi starta dartspelet sen?','Kan du flytta den upp lite?',
          'Jag går tillbaka och hämtar pilarna','Vänster hand är bättre',
          'Vi kanske ska avsluta snart','Ångra inte det där','inte avsluta','avsluta inte']
        for s in traps:self.assertIsNone(match(s,{'starta dartspelet','upp','tillbaka','vänster','avsluta','ångra'}),s)
    def test_wake_timeout(self):
        w=WakeWindow();self.assertEqual(w.candidate('upp',100,{'upp'}),(False,None))
        self.assertEqual(w.candidate('Spelet, upp!',100,{'upp'}),(True,'upp'))
        self.assertTrue(w.active(129.999));self.assertFalse(w.active(130))
        w.wake(200);w.accepted(229);self.assertTrue(w.active(258));self.assertFalse(w.active(259))
        w.accepted(300);self.assertFalse(w.active(300))
        self.assertEqual(w.candidate('spelets upp',400,{'upp'}),(False,None))
        self.assertEqual(w.candidate('spelet avsluta inte',401,{'avsluta'}),(True,None))
    def test_dart_setup_measurement_rows(self):
        g=self.dart();s=self.scene(g)
        for page in range(3):
            g.setup_page=page
            for row,(_,_,key) in enumerate(g.setup_rows()):
                g.setup_row=row;_,cmd=context(s)
                self.assertIn('upp',cmd)
                for forbidden in ('ångra','miss','rätta','ändra senaste pil','bekräfta pil','skjut om'):
                    self.assertNotIn(forbidden,cmd)
                if key in ('scan','calib','ask'):
                    for k in ('vänster','höger','välj','starta'):self.assertNotIn(k,cmd,(key,k))
        g.setup_page=1;g.voice_previous_page();self.assertEqual(g.setup_page,0)
        _,cmd=context(s);self.assertNotIn('tillbaka',cmd)
    def test_dart_score_paths_impossible(self):
        g=self.dart();s=self.scene(g);c=self.controller(s)
        for phase in ('play','between','prepare','over'):
            for confirm in (None,{},dict(idx=0,cands=[])):
                g.phase=phase;g.confirm=confirm;c.refresh()
                before=(g.phase,g.confirm,g.game)
                for phrase in ('starta','välj','ångra','rätta','miss','höger','bekräfta pil','skjut om','tillbaka'):
                    c.test_text('Spelet, '+phrase)
                self.assertEqual((g.phase,g.confirm,g.game),before)
                if confirm is not None:self.assertEqual(set(c.commands),set())   # deaf during a dart decision (Jimmy 2026-11-27)
    def test_real_dart_score_unchanged(self):
        import copy
        g=self.dart();g.game=self.module.R.Game(['A','B'],g.options());g.phase='play'
        g.game.throw(self.module.R.Dart(20,3));snapshot=copy.deepcopy(g.game.__dict__)
        c=self.controller(self.scene(g))
        for confirm in (None,dict(idx=0,cands=[self.module.R.Dart(20,3)])):
            g.confirm=confirm
            for phrase in ('starta','välj','ångra','rätta','miss','höger','bekräfta pil','skjut om'):
                c.test_text('Spelet, '+phrase)
            self.assertEqual(g.game.__dict__,snapshot)
            self.assertIs(g.confirm,confirm)

    def test_stale_context_and_age(self):
        g=self.dart();c=self.controller(self.scene(g));c.window.wake(time.monotonic());rev=c.revision
        g.setup_row=1
        c.receive(dict(type='phrase',text='höger',phrase='höger',conf=1,t=time.monotonic(),revision=rev))
        self.assertEqual(g.setup['players'],2)
        c.refresh()
        for age in (7,-2):
            c.receive(dict(type='phrase',text='höger',phrase='höger',conf=1,t=time.monotonic()-age,revision=c.revision))
        self.assertEqual(g.setup['players'],2)
        c.test_text('höger');self.assertEqual(g.setup['players'],3)
    def test_exit_and_root_back(self):
        m=MenuScene();m.menu_data=load_menu(ROOT/'content/menu.json');m._restore_menu_state()
        c=self.controller(m);self.assertNotIn('tillbaka',c.commands)
        c.test_text('Spelet, tillbaka');self.assertEqual(c.app.quit_count,0)
        c.test_text('avsluta');self.assertTrue(c.confirm);self.assertEqual(c.app.quit_count,0)
        self.assertEqual(set(c.commands),{'ja','nej'})
        c.test_text('nej');self.assertIsNone(c.confirm);self.assertEqual(c.app.quit_count,0)
        c.test_text('avsluta');c.test_text('ja');self.assertEqual(c.app.quit_count,1)
    def test_modal_invalidated_and_busy(self):
        g=self.dart();c=self.controller(self.scene(g));c.test_text('Spelet, avsluta')
        g.setup_page=1;c.test_text('ja');self.assertIsNone(c.confirm);self.assertEqual(c.app.quit_count,0)
        c.busy=lambda:True;c.test_text('Spelet, avsluta');self.assertIsNone(c.confirm)
    def test_operator_entry_and_privilege(self):
        from src.engine.scenes.voice_settings import VoiceSettingsScene
        s=VoiceSettingsScene();s.row=1
        self.assertNotIn('välj',context(s)[1])
        m=MenuScene();m.menu_data=load_menu(ROOT/'content/menu.json');m._restore_menu_state()
        item=SimpleNamespace(type='audio_peak_settings',id='test')
        m._selected_entry=lambda:item
        self.assertNotIn('välj',context(m,False)[1]);self.assertIn('välj',context(m,True)[1])
    def test_range_no_movement_and_ak_review(self):
        from content.games.range_target_game import RangeTargetGame
        from content.games.kompetensprov_ak.game import KompetensprovAKGame
        r=RangeTargetGame.__new__(RangeTargetGame)
        self.assertFalse(set(r.voice_commands)&{'upp','ner','vänster','höger','närmare','längre bort'})
        ak=KompetensprovAKGame.__new__(KompetensprovAKGame);ak.state='review'
        self.assertEqual(ak.voice_commands,{})
    def test_broken_optional_provider_fails_closed(self):
        class Broken:
            @property
            def voice_commands(self):raise ValueError('bad plugin')
        scene=SimpleNamespace(game=Broken())
        self.assertEqual(set(context(scene)[1]),set())   # a broken provider is deaf, never a crash

    def test_invalid_settings_fail_closed(self):
        from voice import settings
        settings.path().write_text('[]')
        self.assertFalse(settings.load()['enabled'])
        settings.path().write_text('{"enabled":"yes","operator":1,"threads":999}')
        result=settings.load();self.assertFalse(result['enabled']);self.assertFalse(result['operator'])
        self.assertEqual(result['threads'],2)
        settings.save(settings.DEFAULTS)

    def test_segmenter_bounds_and_whole_discard(self):
        from voice.worker import Segmenter
        import struct
        s=Segmenter();loud=struct.pack('<512h',*([8000]*512));quiet=b'\0'*1024
        for i in range(32):s.feed(quiet,-2+i*.032)
        for i in range(10000):self.assertIsNone(s.feed(loud,i*.032))
        self.assertLessEqual(len(s.frames),191)
        for i in range(16):self.assertIsNone(s.feed(quiet,321+i*.032))
        self.assertFalse(s.frames)

    def test_segmenter_noisy_fallback(self):
        from voice.worker import Segmenter
        import struct
        s=Segmenter();noise=struct.pack('<512h',*([240]*512));speech=struct.pack('<512h',*([1800]*512))
        for i in range(64):self.assertIsNone(s.feed(noise,i*.032))
        for i in range(20):self.assertIsNone(s.feed(speech,3+i*.032))
        found=[]
        for i in range(20):
            result=s.feed(noise,4+i*.032)
            if result:found.append(result)
        self.assertEqual(len(found),1)

if __name__=='__main__':unittest.main(verbosity=2)
