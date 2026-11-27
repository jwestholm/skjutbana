from pathlib import Path
import json
import os
from voice.worker import KINECT

DEFAULTS=dict(enabled=False,operator=False,fallback=False,source=KINECT,
              python=str(Path.home()/'.venvs/voice/bin/python'),
              model='/data/skjutbana/voice_models/kb-whisper-small',threads=2)
def path():return Path(os.environ.get('SKJUTBANA_VOICE_STATE_DIR',Path.home()/'.local/state/skjutbana'))/'voice.json'
def load():
    out=dict(DEFAULTS)
    try:
        data=json.loads(path().read_text())
        if not isinstance(data,dict):return out
        for k,value in data.items():
            if k not in out:continue
            if k in ('enabled','operator','fallback'):
                if type(value) is bool:out[k]=value
            elif k=='threads':
                if type(value) is int:out[k]=max(1,min(2,value))
            elif isinstance(value,str) and value:out[k]=value
    except (OSError,ValueError,TypeError):pass
    return out
def save(data):
    p=path();p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False));tmp.replace(p)
