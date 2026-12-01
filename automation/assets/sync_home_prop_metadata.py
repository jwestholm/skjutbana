"""Sync measured authoring dimensions without changing rendered camera poses."""
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from automation.assets.bake_prop_depths import triangles

def sync(root,*,kinds=None):
    root=Path(root);specs=json.loads((root/'authoring_specs.json').read_text())
    for kind,spec in specs.items():
        if kinds is not None and kind not in kinds:continue
        xyz=np.concatenate(list(triangles(root/spec['model_3d']).values())).reshape(-1,3)
        # Transform actual GLB vertices back to authoring XYZ, not rotated
        # object bounding-box corners (which can include empty space).
        authored=xyz[:,[0,2,1]]*np.array((1.,-1.,1.))
        lo=authored.min(0);hi=authored.max(0)
        spec['bounds_m']=[lo.round(6).tolist(),hi.round(6).tolist()]
        spec['height_m']=round(float(hi[2]-lo[2]),6)
        spec['footprint_m']=[round(float(hi[i]-lo[i]),6) for i in (0,1)]
    (root/'authoring_specs.json').write_text(json.dumps(specs,indent=2))
    count=0
    for path in root.glob('*/views/*/definition.json'):
        kind=path.relative_to(root).parts[0]
        if kinds is not None and kind not in kinds:continue
        old=json.loads(path.read_text())
        projection=old['projection'];view=old['view_id']
        old.update(specs[kind]);old.update(projection=projection,view_id=view)
        path.write_text(json.dumps(old,indent=2));count+=1
    print('Synced measured household metadata:',count,'views')

if __name__=='__main__':
    import sys
    sync(sys.argv[1])
