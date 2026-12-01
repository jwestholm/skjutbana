"""Bake per-part orthographic depth from the SAME GLB triangles as the views.

No extra Blender render, invented hit volume or detector prior. Depth is only
fictional 2D presentation occlusion, never a measured physical coordinate.
"""
from pathlib import Path
import sys
import json
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'assets/games/infinite_trench/3d'))
from gltf_actor import GLBDocument,_compose,_mat_from_gltf
from src.engine.game_objects.physics import support_points,rotation_matrix

def triangles(path,*,by_node=False):
    doc=GLBDocument(path);nodes=doc.json['nodes'];parents={}
    for i,node in enumerate(nodes):
        for child in node.get('children',[]):parents[child]=i
    matrices={}
    def matrix(i):
        if i not in matrices:
            n=nodes[i];local=_mat_from_gltf(n['matrix']) if 'matrix' in n else _compose(n.get('translation',(0,0,0)),n.get('rotation',(0,0,0,1)),n.get('scale',(1,1,1)))
            matrices[i]=matrix(parents[i])@local if i in parents else local
        return matrices[i]
    parts={}
    for i,node in enumerate(nodes):
        if 'mesh' not in node:continue
        part=node.get('name') if by_node else node.get('extras',{}).get('prop_part')
        if not part:continue
        for p in doc.json['meshes'][node['mesh']]['primitives']:
            xyz=doc.accessor(p['attributes']['POSITION']);indices=doc.accessor(p['indices']) if 'indices' in p else np.arange(len(xyz))
            xyz=xyz@matrix(i)[:3,:3].T+matrix(i)[:3,3]
            parts.setdefault(part,[]).append(xyz[indices].reshape(-1,3,3))
    return {k:np.concatenate(v) for k,v in parts.items()}

def raster(tris,spec):
    width,height=spec['render_size'];p=spec['projection'];ppm=width/p['span_m']
    right=np.array(p['right']);up=np.array(p['up']);back=np.cross(right,up)
    delta=tris-np.array(p['center'])
    xy=np.stack((width/2+delta@right*ppm,height/2-delta@up*ppm),axis=-1)
    z=-(tris@back);depth=np.full((height,width),np.inf,dtype='f4')
    for points,zz in zip(xy,z):
        (x0,y0),(x1,y1),(x2,y2)=points
        determinant=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(determinant)<1e-9:continue
        left=max(0,int(np.floor(points[:,0].min())));right_px=min(width,int(np.ceil(points[:,0].max()))+1)
        top=max(0,int(np.floor(points[:,1].min())));bottom=min(height,int(np.ceil(points[:,1].max()))+1)
        if left>=right_px or top>=bottom:continue
        yy,xx=np.mgrid[top:bottom,left:right_px];xx=xx+.5-x0;yy=yy+.5-y0
        u=(xx*(y2-y0)-(x2-x0)*yy)/determinant
        v=((x1-x0)*yy-xx*(y1-y0))/determinant
        inside=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)
        value=zz[0]+u*(zz[1]-zz[0])+v*(zz[2]-zz[0])
        block=depth[top:bottom,left:right_px];np.minimum(block,np.where(inside,value,np.inf),out=block)
    x,y,w,h=spec['crop'];return depth[y:y+h,x:x+w]

def bake(root,*,kinds=None):
    root=Path(root);path=root/'catalog.json';catalog=json.loads(path.read_text())
    for kind,base in catalog['props'].items():
        if kinds is not None and kind not in kinds:continue
        regular=triangles(root/base['model_3d'])
        damaged=triangles(root/base['damaged_model_3d']) if base.get('damaged_model_3d') else {}
        nodes=triangles(root/base['model_3d'],by_node=True)
        if base.get('damaged_model_3d'):nodes.update(triangles(root/base['damaged_model_3d'],by_node=True))
        for spec in [base,*base.get('views',{}).values()]:
            for part,p in spec['parts'].items():
                for f in p['fragments']:
                    local=(nodes[f['node']].reshape(-1,3)-np.array(f['position']))@rotation_matrix(f['orientation'])
                    f['support_points']=support_points(local).tolist()
                filename=Path(p['sprite']).with_suffix('.depth.npz')
                np.savez_compressed(root/filename,depth=raster(regular[part],spec));p['depth_map']=filename.as_posix()
                if p.get('damaged_sprite'):
                    filename=Path(p['damaged_sprite']).with_suffix('.depth.npz')
                    np.savez_compressed(root/filename,depth=raster(damaged[part],spec));p['damaged_depth_map']=filename.as_posix()
    path.write_text(json.dumps(catalog,separators=(',',':'),ensure_ascii=False))
    print('Baked exact GLB view depths:',len(catalog['props']))

if __name__=='__main__':bake(sys.argv[1])
