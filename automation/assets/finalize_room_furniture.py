"""Bake three reusable 2D views/fragments from the SAME native furniture GLBs.

Uses the existing runtime GLB loader and depth baker. No Blender sprite queue,
hand-drawn collision rectangle, or new object/damage authority is introduced.
"""
import copy,json,os
from pathlib import Path
from types import SimpleNamespace as S
from unittest.mock import patch
import numpy as np
import pygame
from PIL import Image
from automation.assets.bake_prop_depths import triangles,bake
from src.engine.game_objects.geometry import mask_polygons
from src.engine.game_objects.physics import support_points
from content.games.home_room_meshes import RoomMeshes

ROOT=Path(__file__).resolve().parents[2]/'assets/props/home_furniture'

def image(surface):
    a=pygame.surfarray.array3d(surface).transpose(1,0,2).copy();alpha=pygame.surfarray.array_alpha(surface).T.copy()
    rgb=np.clip(a.astype('f4')/np.maximum(alpha[:,:,None]/255.,1e-8),0,255).astype('uint8')
    return np.dstack((rgb,alpha))

def main():
    os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    pygame.init();pygame.display.set_mode((320,320));renderer=RoomMeshes((320,320))
    specs=json.loads((ROOT/'authoring_specs.json').read_text());catalog=dict(schema='shared-props-1',units='metres, Y up',props={})
    local=copy.deepcopy(specs)
    for spec in local.values():spec['model_3d']=str(ROOT/spec['model_3d'])
    renderer.definitions=local
    try:
        with patch('content.games.home_room_meshes.active_prop_lights',return_value=[]):
            for kind,base in specs.items():
                model=renderer.model(kind);node_tris=triangles(ROOT/base['model_3d'],by_node=True)
                original=list(model.draws);parts={p:[n for n in model.node_part if model.node_part[n]==p] for p in base['parts']}
                root_center=np.array(base['bounds_m']).mean(0)[[0,2,1]]*[1,1,-1]
                records={}
                for name,xyz in node_tris.items():
                    xyz=xyz.reshape(-1,3);lo=xyz.min(0);hi=xyz.max(0);center=(lo+hi)/2
                    records[name]=dict(node=name,part=model.node_part[name],position=center.tolist(),center_local=center.tolist(),
                        half_extents=np.maximum((hi-lo)/2,.001).tolist(),orientation=[1.,0.,0.,0.],
                        rest_matrix=model.rest[name].tolist(),support_points=support_points(xyz-center).tolist())
                base['support_planes']=[]
                import cv2
                for name,f in records.items():
                    xyz=node_tris[name].reshape(-1,3);lo,hi=xyz.min(0),xyz.max(0)
                    if hi[0]-lo[0]>.12 and hi[2]-lo[2]>.12:
                        top=xyz[xyz[:,1]>=hi[1]-.003][:,(0,2)].astype('f4')
                        if len(top)<3:continue
                        hull=cv2.convexHull(top).reshape(-1,2)
                        hull=cv2.approxPolyDP(hull,.004,True).reshape(-1,2)
                        if len(hull)<3 or cv2.contourArea(hull)<.003:continue
                        base['support_planes'].append(dict(part=f['part'],corners_m=[[float(x),float(hi[1]),float(z)] for x,z in hull]))
                variants={}
                for view,direction in {'iso_left':(1.3,1.15,2.),'iso_right':(-1.3,1.15,2.),'front':(0.,.4,2.4)}.items():
                    forward=-np.array(direction);forward/=np.linalg.norm(forward)
                    right=np.cross(forward,[0.,1.,0.]);right/=np.linalg.norm(right);up=np.cross(right,forward)
                    eye=root_center-forward*5.;span=base['span_m'];vp=np.eye(4)
                    vp[0,:3]=right*2/span;vp[0,3]=-vp[0,:3]@root_center
                    vp[1,:3]=up*2/span;vp[1,3]=-vp[1,:3]@root_center
                    vp[2,:3]=forward*2/19.99;vp[2,3]=-vp[2,:3]@eye-20.01/19.99
                    spec=copy.deepcopy(base);spec.update(view_id=view,render_size=[320,320],projection=dict(right=right.tolist(),up=up.tolist(),center=root_center.tolist(),span_m=span))
                    target=ROOT/kind/'views'/view;target.mkdir(parents=True,exist_ok=True)
                    objects=[S(object_id=kind+':'+p,entity_id=kind,part_id=p,visible=True,damage_model=S(depleted=False),
                        geometry=S(x=0,y=0,width=320,height=320),world=S(world_x_m=0.,world_y_m=0.,world_z_m=0.),
                        metadata=dict(prop_kind=kind,prop_scale=1.,prop_heading=0.)) for p in parts]
                    def render(draws):
                        model.draws=draws
                        return image(renderer.render(objects,S(bodies={}),vp,eye,forward,np.full((320,320),np.inf,dtype='f4'),update_hit_shapes=False))
                    Image.fromarray(render(original)).save(target/'preview.png')
                    raw={p:render([r for r in original if r[1]==p]) for p in parts}
                    union=np.maximum.reduce([im[:,:,3] for im in raw.values()]);yy,xx=np.where(union>8)
                    x0=max(0,int(xx.min())-2);y0=max(0,int(yy.min())-2);x1=min(320,int(xx.max())+3);y1=min(320,int(yy.max())+3)
                    spec['crop']=[x0,y0,x1-x0,y1-y0]
                    for p,names in parts.items():
                        value=spec['parts'][p];im=raw[p][y0:y1,x0:x1];Image.fromarray(im).save(target/(p+'.png'))
                        polys=mask_polygons((im[:,:,3]>=128).astype('uint8'));assert polys,(kind,view,p,'empty shape')
                        value.update(sprite=str((target/(p+'.png')).relative_to(ROOT)),layer=list(parts).index(p),
                            polygons=[[[float(x/im.shape[1]),float(y/im.shape[0])] for x,y in poly] for poly in polys],fragments=[])
                        for i,name in enumerate(names):
                            frag=copy.deepcopy(records[name]);pos=np.array(frag['position'])-root_center
                            px=160+pos@right*320/span;py=160-pos@up*320/span
                            node_image=render([r for r in original if r[0]==name]);fy,fx=np.where(node_image[:,:,3]>8)
                            if not len(fx):continue
                            cx,cy=round(px),round(py);radius=max(abs(int(fx.min())-cx),abs(int(fx.max())-cx),abs(int(fy.min())-cy),abs(int(fy.max())-cy))+2
                            tile=np.zeros((radius*2+1,radius*2+1,4),'uint8');a,b=max(0,cx-radius),max(0,cy-radius);c,d=min(320,cx+radius+1),min(320,cy+radius+1)
                            tile[b-cy+radius:d-cy+radius,a-cx+radius:c-cx+radius]=node_image[b:d,a:c]
                            path=target/(p+'_piece_'+str(i).zfill(3)+'.png');Image.fromarray(tile).save(path)
                            frag.update(sprite=str(path.relative_to(ROOT)),pixel_center=[px/320,py/320]);value['fragments'].append(frag)
                        value['shard_cluster_size']=len(value['fragments']) if value['material']=='fabric' else 1
                        value['mass_kg']=.25 if value['material']=='fabric' else 1.
                        if 'rug' in kind:value['settle_on_damage']=True
                        value['intact_fragments']=copy.deepcopy(value['fragments'])
                    (target/'definition.json').write_text(json.dumps(spec,indent=2));variants[view]=spec
                model.draws=original;spec=copy.deepcopy(variants['iso_left']);spec['views']=variants;catalog['props'][kind]=spec
                print('Baked furnishing',kind,len(parts),'parts',flush=True)
        (ROOT/'catalog.json').write_text(json.dumps(catalog,separators=(',',':'),ensure_ascii=False))
        bake(ROOT)
    finally:renderer.close();pygame.quit()

if __name__=='__main__':main()
