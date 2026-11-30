"""Sample the actual game renderer for Blender's action demonstration."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gltf_actor import GLBCharacter, TacticalEnemyRenderer
from enemy_system import EnemyAgent, EnemySpec

def sample(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'))
    renderer=TacticalEnemyRenderer.__new__(TacticalEnemyRenderer)
    renderer.asset=GLBCharacter(ROOT/'assets/characters/tactical/soldier.glb')
    renderer._prepare_contacts()
    frames=[];markers=[]
    def append(p):frames.append(np.asarray(p,dtype='f4'))
    def segment(label,count,pose,transition=0):
        markers.append((len(frames)+1,label));source=frames[-1].copy() if frames else None
        for f in range(count):
            actor.total_time=len(frames)/24;actor.state_time=f/24
            p=pose(f,count)
            if source is not None and f<transition:
                a=(f+1)/transition;a=a*a*(3-2*a)
                p=renderer.blend_palette(source,p,a)
            append(p)
    segment('STÅ',48,lambda f,n:renderer.living_palette(actor,'stand'))
    segment('GÅ',48,lambda f,n:renderer.living_palette(actor,'walk'),12)
    segment('SPRING',48,lambda f,n:renderer.living_palette(actor,'run'),12)
    def raise_weapon(f,n):
        a=min(1.,f/36);actor.pose_aim=a*a*(3-2*a)
        return renderer.living_palette(actor)
    actor.pose_aim=0.
    segment('HÖJ VAPNET OCH SIKTA',72,raise_weapon,12)
    segment('SKJUT / REKYL',72,lambda f,n:renderer.living_palette(actor,'fire'))
    actor.pose_aim=1.
    segment('LÄGG DIG NED',48,lambda f,n:renderer.living_palette(actor,'prone'),36)
    segment('LIGGANDE SIKTE',72,lambda f,n:renderer.living_palette(actor,'prone'))
    segment('RES DIG',48,lambda f,n:renderer.living_palette(actor,'aim'),36)
    # Feed an alive frame followed by the real fall/released-rifle path.
    actor.pose_preview='aim'
    renderer.collect_instances([actor],lambda spec:(0.,0.,0.),lambda route:0.)
    actor.pose_preview=None;actor.dead=True;actor.state='dead'
    def death(f,n):
        actor.state_time=f/24
        return renderer.collect_instances([actor],lambda spec:(0.,0.,0.),lambda route:0.)[0][1]
    segment('TRÄFF OCH FALL',72,death)
    segment('DÖD / VAPNET SLÄPPT',48,lambda f,n:death(f+72,n))
    np.savez_compressed(output/'actions.npz',palettes=np.asarray(frames))
    (output/'actions.json').write_text(json.dumps(dict(fps=24,markers=markers),ensure_ascii=False))
    print(len(frames),'frames',markers)

if __name__=='__main__':
    sample(sys.argv[1] if len(sys.argv)>1 else '/tmp/trench_soldier_redesign')
