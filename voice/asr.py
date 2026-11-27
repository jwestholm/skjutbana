"""Worker-only model imports. Cut speech before Whisper; no command-biased prompt or fuzzy match."""
from __future__ import annotations
import json
import time
from pathlib import Path

DEFAULT_MODEL = '/data/skjutbana/voice_models/kb-whisper-small'
DEFAULT_WAKE = '/data/skjutbana/voice_models/vosk-model-small-sv-rhasspy-0.15'

class Recognizer:
    def __init__(self, model=DEFAULT_MODEL, wake_model=DEFAULT_WAKE, threads=2):
        import vosk
        vosk.SetLogLevel(-1)
        self.wake_model = vosk.Model(wake_model)
        self.model_path, self.threads, self.whisper = model, threads, None
    def wake_text(self, pcm):
        import vosk
        r = vosk.KaldiRecognizer(self.wake_model,16000)
        parts=[]
        for i in range(0,len(pcm),4000):
            if r.AcceptWaveform(pcm[i:i+4000]): parts.append(json.loads(r.Result()).get('text',''))
        parts.append(json.loads(r.FinalResult()).get('text',''))
        return ' '.join(parts).strip()
    def transcribe(self, pcm):
        import numpy as np
        from faster_whisper import WhisperModel
        from faster_whisper.vad import get_speech_timestamps, VadOptions
        a=np.frombuffer(pcm,dtype='<i2').astype(np.float32)/32768.
        start=time.monotonic()
        spans=get_speech_timestamps(a,VadOptions(min_speech_duration_ms=120,min_silence_duration_ms=350,speech_pad_ms=100))
        if not spans:return dict(text='',conf=0.,ms=(time.monotonic()-start)*1000,speech_s=0.)
        # One bounding speech interval retains pauses/negation between words. Never cherry-pick a command fragment.
        a=a[spans[0]['start']:spans[-1]['end']]
        if self.whisper is None:
            self.whisper=WhisperModel(self.model_path,device='cpu',compute_type='int8',cpu_threads=self.threads,
                                      num_workers=1,local_files_only=True)
        segs=list(self.whisper.transcribe(a,language='sv',beam_size=1,vad_filter=False,temperature=0,
                    condition_on_previous_text=False)[0])
        import math
        text=' '.join(s.text.strip() for s in segs)
        conf=min((math.exp(s.avg_logprob)*(1-s.no_speech_prob) for s in segs),default=0.)
        return dict(text=text,conf=conf,ms=(time.monotonic()-start)*1000,speech_s=len(a)/16000.)
