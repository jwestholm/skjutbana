"""Run with ~/.venvs/voice/bin/python -m voice.worker. Explicit Pulse device; never changes the default."""
from __future__ import annotations
import argparse
import json
import os
import queue
import signal
import socket
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from voice.protocol import WakeWindow, match, normalize
from voice.asr import Recognizer, DEFAULT_MODEL, DEFAULT_WAKE

KINECT='alsa_input.usb-Microsoft_Kinect_USB_Audio_A44881C32904035A-01.input-4-channels'
CAMERA='alsa_input.usb-USB_Camera_USB_Camera_SN0001-02.analog-stereo'

class Segmenter:
    """Energy only finds utterance boundaries; it never authorizes a command. Long speech is discarded whole."""
    def __init__(self):
        self.noise_samples=[];self.floor=.0002; self.pre=deque(maxlen=6); self.frames=[]; self.quiet=0; self.started=0.; self.too_long=False
    def feed(self, pcm, now):
        import numpy as np
        a=np.frombuffer(pcm,dtype='<i2').astype('float32')/32768.
        rms=float(np.sqrt((a*a).mean()))
        if len(self.noise_samples)<32:
            self.noise_samples.append(rms)
            if len(self.noise_samples)==32:self.floor=max(.00005,float(np.median(self.noise_samples)))
            return None  # one second startup noise estimate, never authorize a partial utterance
        speech=rms>max(.0004,self.floor*2.2)
        if not self.frames:
            self.pre.append(pcm)
            if not speech:
                self.floor=.99*self.floor+.01*min(rms,.01)
                return None
            self.frames=list(self.pre);self.started=now-.032*len(self.frames);self.quiet=0
        else:
            if not self.too_long:self.frames.append(pcm)
        self.quiet=0 if speech else self.quiet+1
        if len(self.frames)>190:self.too_long=True
        if self.quiet>=16:
            result=None if self.too_long else (b''.join(self.frames),self.started,now)
            self.frames=[];self.pre.clear();self.too_long=False
            return result
        return None

def offline(args):
    import numpy as np
    tl=json.loads((Path(args.offline)/'timeline.json').read_text())
    phrases={'starta dartspelet','upp','ner','vänster','höger','starta','tillbaka','regler','avsluta','nästa sida',
             'kommandon','ja','nej'}
    r=Recognizer(args.model,args.wake_model,args.threads);rows=[]
    for mic in ('kinect','kamera'):
        audio=(Path(args.offline)/(mic+'.raw')).read_bytes();wake=WakeWindow()
        for p in tl:
            if p['kind']=='info':continue
            pcm=audio[int(p['start']*16000)*2:int(p['end']*16000)*2]
            if not pcm:continue
            t=time.monotonic();wtext=r.wake_text(pcm)
            strict_woke,strict_cmd=wake.candidate(wtext,p['end'],phrases)
            # Separate active-window diagnostic: these recordings predate the approved wake word.
            rec=r.transcribe(pcm);cmd=match(rec['text'],phrases) if rec['conf']>=args.confidence else None
            row=dict(mic=mic,kind=p['kind'],truth=p['text'],wake_text=wtext,strict_command=strict_cmd,
                     active_command=cmd,**rec,total_ms=(time.monotonic()-t)*1000)
            rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    Path(args.out).write_text(json.dumps(rows,ensure_ascii=False,indent=2))

def live(args):
    os.nice(10)
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.bind(('127.0.0.1',0));sock.setblocking(False)
    dest=('127.0.0.1',args.port);revision=0;phrases=set();ctx={'revision':0};wake=WakeWindow();running=threading.Event();running.set()
    def send(kind,**fields):
        sock.sendto(json.dumps(dict(type=kind,token=args.token,**fields),ensure_ascii=False).encode(),dest)
    def stop(*unused):running.clear()
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    sources=subprocess.check_output(['pactl','list','short','sources'],text=True)
    device=args.source
    if not any(device==line.split('\t')[1] for line in sources.splitlines() if '\t' in line):
        if args.fallback and CAMERA in sources:device=CAMERA
        else:send('error',error='Vald röstmikrofon saknas; ingen automatisk källa vald.');return
    capture=subprocess.Popen(['parec','--raw','--format=s16le','--rate=16000','--channels=1',
                    '--latency-msec=40',f'--device={device}'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    pending=queue.Queue(maxsize=1)
    wake_hit={};fast_hit={};fast_done=[];slow_done=[]
    def reader():
        segmenter=Segmenter();rev=None
        # 2026-11-27 live test: Vosk on short cut-out segments heard "eller"/"vill" where the same audio as a
        # continuous stream gave "spelet" (Kinect recording 20261127T194515).  The wake word is therefore spotted
        # by a streaming Vosk recognizer over the whole microphone stream; a whole Vosk utterance that is only
        # "spelet" (or "spel") opens the window.  Commands still go through the segmenter + Whisper.
        import vosk
        stream=vosk.KaldiRecognizer(vosk.Model(args.wake_model),16000)
        while running.is_set():
            pcm=capture.stdout.read(1024)
            if len(pcm)!=1024:break
            try:
                if stream.AcceptWaveform(pcm):
                    t=normalize(json.loads(stream.Result()).get('text',''))
                    if t in ('spelet','spel') or t.startswith('spelet '):wake_hit['t']=(time.monotonic(),t)
                    elif t:fast_hit['t']=(time.monotonic(),t,ctx['revision'])
            except Exception:pass
            if not segmenter.frames:rev=ctx['revision']
            result=segmenter.feed(pcm,time.monotonic())
            if result:
                try:pending.put_nowait((*result,rev))
                except queue.Full:pass  # discard a WHOLE utterance, never replay a partial command
    thread=threading.Thread(target=reader,daemon=True);thread.start()
    try:
        asr=Recognizer(args.model,args.wake_model,args.threads)
        send('hello',source=device,pid=os.getpid());last=0
        while running.is_set():
            while True:
                try:data,peer=sock.recvfrom(32768)
                except BlockingIOError:break
                if peer!=dest:continue
                try:msg=json.loads(data)
                except (ValueError,UnicodeDecodeError):continue
                if msg.get('token')!=args.token:continue
                if msg.get('type')=='context':
                    revision=int(msg['revision']);phrases=set(msg['phrases']);ctx['revision']=revision
                elif msg.get('type')=='accepted':wake.accepted(time.monotonic())
            now=time.monotonic()
            if now-last>=1:
                send('state',listening=wake.active(now),until=wake.until,t=now);last=now
                send('hello',source=device,pid=os.getpid())
            if not phrases:
                # deaf context (a game is being played): drop everything, no wake, no Whisper - CPU stays with the game
                wake_hit.pop('t',None);fast_hit.pop('t',None);wake.until=0.0
                try:pending.get_nowait()
                except queue.Empty:pass
                time.sleep(.05);continue
            hit=wake_hit.pop('t',None)
            if hit and not wake.active(now) and now-hit[0]<3:
                woke,_=wake.candidate('spelet',now,phrases)
                if woke:send('wake',text='spelet',heard=hit[1],until=wake.until,t=time.monotonic())
            # Fast path (2026-11-27 live test: Whisper took ~2.6 s and missed "upp"/"välj"; streaming Vosk heard
            # them ~0.5 s after the word).  While active, a whole Vosk utterance that exactly matches a current
            # phrase is accepted at once; Whisper only handles utterances Vosk did not match (never both).
            fh=fast_hit.pop('t',None)
            if fh and wake.active(now) and now-fh[0]<3:
                ph=match(fh[1],phrases)
                # never twice: Whisper may already have taken this utterance (live 2026-11-27: "vänster" applied twice)
                if ph and not any(a-1.0<=fh[0]<=b+2.0 for a,b in slow_done):
                    fast_done.append(fh[0]);del fast_done[:-20]
                    send('phrase',phrase=ph,text=fh[1],conf=1.0,t=fh[0]-1.0,revision=fh[2],ended=fh[0],inference_ms=0)
            try:pcm,started,ended,rev=pending.get(timeout=.05)
            except queue.Empty:
                if capture.poll() is not None:raise RuntimeError('Röstmikrofonens ljudläsare stannade')
                continue
            if now-started>6:continue
            wtext=''
            if not wake.active(now):
                wtext=asr.wake_text(pcm)
                if not normalize(wtext).startswith('spelet'):continue
                woke,_=wake.candidate(wtext,now,phrases)
                if not woke:continue
                send('wake',text=wtext,until=wake.until,t=time.monotonic())
                if normalize(wtext)=='spelet':continue
            time.sleep(0.6)                                  # let the stream recognizer finish this utterance first
            fh=fast_hit.pop('t',None)
            if fh and wake.active(time.monotonic()) and match(fh[1],phrases):
                fast_done.append(fh[0]);del fast_done[:-20]
                send('phrase',phrase=match(fh[1],phrases),text=fh[1],conf=1.0,t=fh[0]-1.0,revision=fh[2],ended=fh[0],
                     inference_ms=0)
            if any(started-1.0<=t<=ended+2.0 for t in fast_done):continue   # Vosk already took this utterance
            rec=asr.transcribe(pcm)
            woke,phrase=wake.candidate(rec['text'],time.monotonic(),phrases)
            if woke:send('wake',text=rec['text'],until=wake.until,t=time.monotonic())
            if phrase and rec['conf']>=args.confidence:
                slow_done.append((started,ended));del slow_done[:-20]
                send('phrase',phrase=phrase,text=rec['text'],conf=rec['conf'],t=started,revision=rev,
                     ended=ended,inference_ms=rec['ms'])
            else:send('heard',text=rec['text'],t=started)
    except Exception as e:send('error',error=f'{type(e).__name__}: {e}')
    finally:
        running.clear();capture.terminate()
        try:capture.wait(timeout=2)
        except subprocess.TimeoutExpired:capture.kill();capture.wait()
        sock.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int);p.add_argument('--token')
    p.add_argument('--source',default=KINECT);p.add_argument('--fallback',action='store_true')
    p.add_argument('--model',default=DEFAULT_MODEL);p.add_argument('--wake-model',default=DEFAULT_WAKE)
    p.add_argument('--threads',type=int,default=2);p.add_argument('--confidence',type=float,default=.35)
    p.add_argument('--offline');p.add_argument('--out');a=p.parse_args()
    offline(a) if a.offline else live(a)
if __name__=='__main__':main()
