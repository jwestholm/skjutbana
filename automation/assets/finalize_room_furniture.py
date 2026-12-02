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

def main(root=None,kinds=None):
    global ROOT
    if root is not None:ROOT=Path(root).resolve()
    os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    pygame.init();pygame.display.set_mode((320,320));renderer=RoomMeshes((320,320));renderer.shadow_strength=0.
    specs=json.loads((ROOT/'authoring_specs.json').read_text())
    catalog=(json.loads((ROOT/'catalog.json').read_text()) if kinds is not None else dict(schema='shared-props-1',units='metres, Y up',props={}))
    if kinds is not None:specs={k:v for k,v in specs.items() if k in kinds}
    local=copy.deepcopy(specs)
    for spec in local.values():
        for key in ('model_3d','damaged_model_3d'):
            if key in spec:spec[key]=str(ROOT/spec[key])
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
                    damaged_raw={}
                    if base.get('damaged_model_3d'):
                        damaged=renderer.model(kind,True)
                        renderer.models[(kind,False)]=damaged
                        try:
                            for obj in objects:obj.damage_model.depleted=True
                            for part in base.get('damaged_parts',parts):
                                saved=damaged.draws
                                try:
                                    damaged.draws=[r for r in saved if r[1]==part]
                                    damaged_raw[part]=render(original)
                                finally:damaged.draws=saved
                        finally:
                            renderer.models[(kind,False)]=model
                            for obj in objects:obj.damage_model.depleted=False
                    union=np.maximum.reduce([im[:,:,3] for im in raw.values()]);yy,xx=np.where(union>8)
                    x0=max(0,int(xx.min())-2);y0=max(0,int(yy.min())-2);x1=min(320,int(xx.max())+3);y1=min(320,int(yy.max())+3)
                    spec['crop']=[x0,y0,x1-x0,y1-y0]
                    for p,names in parts.items():
                        value=spec['parts'][p];im=raw[p][y0:y1,x0:x1];Image.fromarray(im).save(target/(p+'.png'))
                        if p in damaged_raw:
                            Image.fromarray(damaged_raw[p][y0:y1,x0:x1]).save(target/(p+'_damaged.png'))
                            value['damaged_sprite']=str((target/(p+'_damaged.png')).relative_to(ROOT))
                        alpha_limit=8 if value['material']=='glass' else 128
                        polys=mask_polygons((im[:,:,3]>=alpha_limit).astype('uint8'));assert polys,(kind,view,p,'empty shape')
                        value.update(sprite=str((target/(p+'.png')).relative_to(ROOT)),layer=list(parts).index(p),
                            polygons=[[[float(x/im.shape[1]),float(y/im.shape[0])] for x,y in poly] for poly in polys],fragments=[],intact_fragments=[])
                        for i,name in enumerate(names):
                            frag=copy.deepcopy(records[name]);pos=np.array(frag['position'])-root_center
                            px=160+pos@right*320/span;py=160-pos@up*320/span
                            node_image=render([r for r in original if r[0]==name]);fy,fx=np.where(node_image[:,:,3]>8)
                            if not len(fx):continue
                            cx,cy=round(px),round(py);radius=max(abs(int(fx.min())-cx),abs(int(fx.max())-cx),abs(int(fy.min())-cy),abs(int(fy.max())-cy))+2
                            tile=np.zeros((radius*2+1,radius*2+1,4),'uint8');a,b=max(0,cx-radius),max(0,cy-radius);c,d=min(320,cx+radius+1),min(320,cy+radius+1)
                            tile[b-cy+radius:d-cy+radius,a-cx+radius:c-cx+radius]=node_image[b:d,a:c]
                            path=target/(p+'_piece_'+str(i).zfill(3)+'.png');Image.fromarray(tile).save(path)
                            frag.update(sprite=str(path.relative_to(ROOT)),pixel_center=[px/320,py/320])
                            intact=copy.deepcopy(frag)
                            if base.get('broken_use_damaged_materials'):
                                intact_path=target/(p+'_intact_piece_'+str(i).zfill(3)+'.png')
                                Image.fromarray(tile).save(intact_path);intact['sprite']=str(intact_path.relative_to(ROOT))
                                dm=renderer.model(kind,True);saved=dm.draws
                                renderer.models[(kind,False)]=dm
                                try:
                                    dm.draws=[r for r in saved if r[0]==name]
                                    for obj in objects:obj.damage_model.depleted=True
                                    broken=render(original)
                                finally:
                                    dm.draws=saved;renderer.models[(kind,False)]=model
                                    for obj in objects:obj.damage_model.depleted=False
                                tile[:]=0
                                tile[b-cy+radius:d-cy+radius,a-cx+radius:c-cx+radius]=broken[b:d,a:c]
                                Image.fromarray(tile).save(path)
                            value['fragments'].append(frag);value['intact_fragments'].append(intact)
                        value['shard_cluster_size']=len(value['fragments']) if value['material']=='fabric' else 1
                        value['mass_kg']=.25 if value['material']=='fabric' else 1.
                        if 'rug' in kind:value['settle_on_damage']=True

                    (target/'definition.json').write_text(json.dumps(spec,indent=2));variants[view]=spec
                model.draws=original;spec=copy.deepcopy(variants['iso_left']);spec['views']=variants;catalog['props'][kind]=spec
                print('Baked furnishing',kind,len(parts),'parts',flush=True)
        (ROOT/'catalog.json').write_text(json.dumps(catalog,separators=(',',':'),ensure_ascii=False))
        bake(ROOT,kinds=kinds)
    finally:renderer.close();pygame.quit()

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path);parser.add_argument('--kinds',nargs='+')
    args=parser.parse_args();main(args.root,args.kinds)
