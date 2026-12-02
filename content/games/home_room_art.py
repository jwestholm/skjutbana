"""PANG room adapter for the shared multi-view household prop catalog."""
from pathlib import Path
import hashlib
import json
import time
import math
import numpy as np
import pygame
from content.games.home_room_projection import calibration,project,reproject_plate,camera_project,camera_matrix,camera_plate

from src.engine.game_objects import ObjectGeometry,WorldPlacement
from src.engine.game_objects.props import (prop_definition,spawn_prop,PropEffects,
    prepare_prop_images,draw_prop_parts,draw_prop_debris,refresh_prop_visible_shapes,_image,_part_depth)
from src.engine.game_objects.props import reload_prop_assets
from src.engine.game_objects.physics import DebrisPhysics

ROOT=Path(__file__).resolve().parents[2]/'assets/props/home_rooms'

def asset_digest(root=ROOT):
    root=Path(root);raw=(root/'catalog.json').read_bytes()+(root/'rooms.json').read_bytes()
    if any(r.get('furniture') for r in json.loads((root/'rooms.json').read_text())['rooms']):
        raw+=(root.parent/'home_furniture/catalog.json').read_bytes()
    return hashlib.sha256(raw).hexdigest()

class HomeRoomArt:
    shared_props=True
    def __init__(self,size,*,natural=False):
        reload_prop_assets()
        self.size=size;self.root=ROOT;self.natural=bool(natural)
        raw=(ROOT/'catalog.json').read_bytes();room_bytes=(ROOT/'rooms.json').read_bytes()
        self.manifest_sha256=asset_digest(ROOT)
        catalog=json.loads(raw)['props'];self.rooms=json.loads(room_bytes)['rooms']
        # Optional private wall art (gitignored pack, e.g. Karolinermålaren originals): hung first so it is always placed.
        private=ROOT.parent/'karoliner_private'/'room_items.json'
        if private.is_file():
            extra=json.loads(private.read_text())
            for room in self.rooms:room['items']=list(extra.get(room['template'],[]))+list(room['items'])
        furniture={e['kind'] for r in self.rooms for e in r.get('furniture',[])}|{e['kind'] for r in self.rooms for e in r['items']}
        self.objects={k:prop_definition(k) for k in set(catalog)|furniture}
        self.manifest=dict(schema='shared-home-rooms-1',asset_provider='shared_home',anchors=[])
        self.room_id=None;self.room_spec={};self._plates={};self.effects=None;self.manager=None
        self.projection=calibration()
        self.distance_m=50.
        self._meshes=None;self._mesh_key=None
        self._animation_time=0.
        self._plate_depths={};self._placement_depths={}
        self.background=pygame.transform.smoothscale(pygame.image.load(str(ROOT/self.rooms[0]['image'])),size)
        self._plate=self.background;self._effect_time=None

    def select_room(self,room):
        room=json.loads(json.dumps(room))
        room['distance_m']=self.distance_m
        self.room_id=room['id'];self.room_template=room['template'];self.room_spec=room
        self.surface_scars=[];self._surface_map=None
        plate_key=(room['id'],self.distance_m)
        if plate_key not in self._plates:
            import cv2
            from PIL import Image
            image=Image.open(ROOT/room['image']).convert('RGB')
            with np.load(ROOT/room['depth_map']) as data:depth=data['depth']
            reference=room['reference']
            if room.get('camera'):
                self._plates[plate_key],self._plate_depths[plate_key]=camera_plate(image,depth,reference,room['distance_m'],self.size,self.projection)
            elif all(abs(reference['geometry'][k]-v)<1e-8 for k,v in self.projection.__dict__.items()) and room['distance_m']==reference['distance_m']:
                self._plates[plate_key]=pygame.transform.smoothscale(pygame.image.load(str(ROOT/room['image'])),self.size)
                self._plate_depths[plate_key]=cv2.resize(depth,self.size,interpolation=cv2.INTER_NEAREST)
            else:
                self._plates[plate_key],self._plate_depths[plate_key]=reproject_plate(
                    image,depth,reference,room['distance_m'],self.size,self.projection,return_depth=True)
        self.background=self._plates[plate_key];self._plate=self.background
        self._background_depth=self._plate_depths[plate_key]
        for anchor in room['anchors']:
            x,y,px,py,depth=self.project(anchor['world'])
            ground=self.project([anchor['world'][0],anchor['world'][1],0])
            anchor.update(anchor=[x/self.size[0],y/self.size[1]],unit_height=py/self.size[1],floor_y=ground[1]/self.size[1],distance_m=depth)
        self.manifest['anchors']=room['anchors']
        if room.get('camera') and self._meshes is None:
            from content.games.home_room_meshes import RoomMeshes
            self._meshes=RoomMeshes(self.size)
        self.objects={k:prop_definition(k,room['view_id']) for k in self.objects}

    def project(self,point):
        if self.room_spec.get('camera'):return camera_project(point,self.distance_m,self.size,self.projection,self.room_spec['camera'])
        return project(point,self.distance_m,self.size,self.projection)

    def authored_layout(self,rng=None):
        if self._meshes is None:
            from content.games.home_room_meshes import RoomMeshes
            self._meshes=RoomMeshes(self.size)
        items=[];occupied=[];used=set();kind_uses={}
        for entry in self.room_spec['items']:
            anchor=dict(entry['anchor']);anchor['world']=list(anchor['world'])
            if anchor['id'] in used:continue
            kind=(rng.choice(entry['alternatives']) if rng is not None and entry.get('alternatives') else entry['kind'])
            maximum=3 if kind in ('home_plate','home_drinking_glass','home_book_stack','home_candle','home_picture_frame') else 1
            if kind_uses.get(kind,0)>=maximum:continue
            if anchor.get('surface_z') is not None:anchor['world'][2]=anchor['surface_z']-self.objects[kind]['bounds_m'][0][2]*anchor.get('scale',1.)
            if kind in ('home_monitor','home_keyboard','home_computer_mouse','home_laptop') and anchor['support']!='table':continue
            vertices=self._meshes.vertices(kind)
            from src.engine.game_objects.physics import rotation_matrix
            h=anchor.get('heading',0.);rotation=rotation_matrix((np.cos(h/2),0,np.sin(h/2),0))
            world=vertices@rotation.T*anchor.get('scale',1.)
            origin=np.asarray(anchor['world'])[[0,2,1]]*np.array([1,1,-1]);world+=origin
            lo,hi=world.min(0),world.max(0)
            if any(np.all(hi>left+.005) and np.all(lo<right-.005) for left,right in occupied):continue
            support=anchor.get('support_bounds')
            if support and (lo[0]<support[0]-.003 or hi[0]>support[1]+.003 or -hi[2]<support[2]-.003 or -lo[2]>support[3]+.003):continue
            vp,eye,forward=camera_matrix(self.distance_m,self.size,self.projection,self.room_spec['camera'])
            clip=np.column_stack((world,np.ones(len(world))))@vp.T
            xy=(clip[:,:2]/clip[:,3,None]*[1,-1]+1)*np.asarray(self.size)/2
            pixels=np.rint(xy).astype(int);valid=(pixels[:,0]>=0)&(pixels[:,0]<self.size[0])&(pixels[:,1]>=72)&(pixels[:,1]<self.size[1])&(clip[:,3]>.03)
            if not valid.any():continue
            pixels=pixels[valid];z=(world[valid]-eye)@forward
            if np.count_nonzero(z<=self._background_depth[pixels[:,1],pixels[:,0]]+.02)<3:continue
            x,y,_,py,d=self.project(anchor['world']);anchor.update(anchor=[x/self.size[0],y/self.size[1]],unit_height=py/self.size[1],distance_m=d)
            g=self.geometry(kind,anchor)
            if g.width<2 or g.height<2:continue
            items.append(dict(kind=kind,anchor=anchor,geometry=g,parts={}));occupied.append((lo,hi));used.add(anchor['id']);kind_uses[kind]=kind_uses.get(kind,0)+1
            if len(items)>=24:break
        if len(items)<5:return []
        for entry in self.room_spec.get('furniture',[]):
            anchor=dict(entry['anchor']);_,_,_,_,d=self.project(anchor['world']);anchor['distance_m']=d
            items.append(dict(kind=entry['kind'],anchor=anchor,geometry=self.geometry(entry['kind'],anchor),parts={}))
        return items

    def placement_anchor(self,kind,anchor):
        """Keep the actual mesh on its support and outside the rear wall."""
        allowed=self.room_spec.get('kind_anchor_ids',{}).get(kind)
        if allowed is not None and anchor['id'] not in allowed:return None
        anchor=json.loads(json.dumps(anchor));spec=self.objects[kind]
        bounds=spec.get('bounds_m')
        if bounds is None:
            width,depth=spec['footprint_m'];bounds=[[-width/2,-depth/2,0],[width/2,depth/2,spec['height_m']]]
        lo,hi=np.asarray(bounds);world=anchor['world']
        # Full footprint clearance is checked against the very same surfaces
        # emitted by the furniture recipe. A floor object cannot grow through
        # a table/bed just because its pivot lies outside a leg.
        if anchor['support']=='floor':
            for surface in self.room_spec.get('floor_obstacles',[]):
                left,right,front,back=surface
                if world[0]+hi[0]>left and world[0]+lo[0]<right and world[1]+hi[1]>front and world[1]+lo[1]<back:return None
        if anchor['id'] in self.room_spec.get('blocked_anchors',[]):return None
        if anchor['support']=='wall':world[1]=1.845-float(hi[1])
        if anchor['support']=='ceiling':world[2]-=float(hi[2])
        elif anchor['support']!='window':world[2]-=float(lo[2])
        support=anchor.get('support_bounds')
        if support:
            left,right,front,back=support
            if world[0]+lo[0]<left-.002 or world[0]+hi[0]>right+.002 or world[1]+lo[1]<front-.002 or world[1]+hi[1]>back+.002:return None
        x,y,_,py,distance=project(world,self.distance_m,self.size,self.projection)
        ground=project([world[0],world[1],0],self.distance_m,self.size,self.projection)
        anchor.update(anchor=[x/self.size[0],y/self.size[1]],unit_height=py/self.size[1],floor_y=ground[1]/self.size[1],distance_m=distance)
        return anchor

    def placement_is_visible(self,kind,anchor,geometry):
        """Reject a spawn behind fixed furniture, rather than paint through it.

        This is fictional scene placement only. Frozen hits still use the same
        unchanged visible prop shapes; measured shot XY is never changed.
        """
        import cv2
        size=(round(geometry.width),round(geometry.height));key=(kind,self.room_spec['view_id'],size)
        if key not in self._placement_depths:
            spec=self.objects[kind]
            local=np.minimum.reduce([_part_depth(p['depth_map']) for p in spec['parts'].values()])
            # Native maps contain the actual GLB front surface, including holes.
            self._placement_depths[key]=cv2.resize(local,size,interpolation=cv2.INTER_NEAREST)
        local=self._placement_depths[key]
        x,y=round(geometry.x),round(geometry.y);w,h=size
        if x<0 or y<0 or x+w>self.size[0] or y+h>self.size[1]:return False
        # Orthographic sprite edges and rounded room projections can differ
        # by a pixel. Test the interior, not that antialiased boundary.
        mask=cv2.erode(np.isfinite(local).astype('uint8'),np.ones((3,3),'uint8')).astype(bool)
        # Contact pixels at the base are allowed to meet their support. A small
        # 2 cm tolerance covers depth rasterisation/rounded sprite positions.
        mask=mask.copy();mask[max(0,h-2):]=False
        occluded=mask&(self._background_depth[y:y+h,x:x+w]+.02<anchor['distance_m']+local)
        return np.count_nonzero(occluded)<=max(2,int(np.count_nonzero(mask)*.01))

    def geometry(self,kind,anchor,height=None):
        if self.room_spec.get('camera'):
            vertices=self._meshes.vertices(kind)
            from src.engine.game_objects.physics import rotation_matrix
            heading=anchor.get('heading',0.);rotation=rotation_matrix((np.cos(heading/2),0,np.sin(heading/2),0))
            world=vertices@rotation.T*anchor.get('scale',1.)
            origin=np.array(anchor['world'])[[0,2,1]]*np.array([1,1,-1]);world+=origin
            vp,_,_=camera_matrix(self.distance_m,self.size,self.projection,self.room_spec['camera'])
            clip=np.column_stack((world,np.ones(len(world))))@vp.T
            xy=clip[:,:2]/clip[:,3,None];xy=(xy*np.array([1,-1])+1)*np.array(self.size)/2
            lo=np.maximum(0,np.floor(xy.min(0))-3);hi=np.minimum(self.size,np.ceil(xy.max(0))+3)
            return ObjectGeometry(float(lo[0]),float(lo[1]),max(0.,float(hi[0]-lo[0])),max(0.,float(hi[1]-lo[1])))
        spec=self.objects[kind];crop=spec['crop'];size=spec['render_size'];p=spec['projection']
        delta=-np.array(p['center']);ppm=size[0]/p['span_m']
        px=size[0]/2+delta@np.array(p['right'])*ppm
        py=size[1]/2-delta@np.array(p['up'])*ppm
        pivot=((px-crop[0])/crop[2],(py-crop[1])/crop[3])
        # Use the room camera's metres-to-pixels scale, never inflate a mug to
        # the same display height as a fridge merely to make an easy target.
        _,_,room_ppm_x,room_ppm_y,_=project(anchor['world'],self.room_spec['distance_m'],self.size,self.projection)
        width=crop[2]/ppm*room_ppm_x;height=crop[3]/ppm*room_ppm_y
        ax,ay=anchor['anchor']
        return ObjectGeometry(round(ax*self.size[0]-pivot[0]*width),round(ay*self.size[1]-pivot[1]*height),max(1,round(width)),max(1,round(height)))

    def bind(self,manager,items,owner):
        if self.effects:self.effects.close()
        self.manager=manager
        self._support_sources=[];self._support_grid={};self._support_pose_key=None;self.surface_scars=[]
        legacy=tuple(self.room_spec.get('surfaces',[])) if not self.room_spec.get('furniture') else ()
        def support_height(x,z,ceiling=float('inf')):
            height=0.
            for surface in legacy:
                lo,hi,front,back=surface['bounds'];y=-z
                if surface['height']<=ceiling and lo<=x<=hi and front<=y<=back and (surface.get('shape')!='circle' or (x-surface['center'][0])**2+(y-surface['center'][1])**2<=surface['radius']**2):height=max(height,surface['height'])
            for source,bounds,plane,edges in self._support_grid.get((math.floor(x*4),math.floor(z*4)),()):
                if source.damage_model.depleted or source.metadata.get('prop_released'):continue
                lo,hi,front,back=bounds
                if not(lo<=x<=hi and front<=z<=back):continue
                level=plane[0]*x+plane[1]*z+plane[2]
                if level<=ceiling and level>=height and all(a*x+b*z+c>=-.0001 for a,b,c in edges):height=level
            return height
        def support_heights(xs,zs,ceiling=float('inf')):
            # Same values as support_height per point: the sequential rule
            # 'take level if valid and >= running height' is max(0, valid levels).
            xs=np.asarray(xs,dtype=float);zs=np.asarray(zs,dtype=float);ceilings=np.broadcast_to(np.asarray(ceiling,dtype=float),xs.shape)
            if legacy:return np.array([support_height(float(x),float(z),float(c)) for x,z,c in zip(xs,zs,ceilings)])
            heights=np.zeros(len(xs))
            if not len(xs):return heights
            cells=np.floor(xs*4).astype(np.int64)*1000003+np.floor(zs*4).astype(np.int64)
            order=np.argsort(cells,kind='stable');keys,first=np.unique(cells[order],return_index=True)
            for key,index in zip(keys.tolist(),np.split(order,first[1:])):
                cell=self._support_cells_np.get(key)
                if cell is None:continue
                sources,bounds,planes,edges=cell
                live=np.array([not(o.damage_model.depleted or o.metadata.get('prop_released')) for o in sources])
                if not live.any():continue
                x=xs[index][:,None];z=zs[index][:,None]
                level=planes[:,0]*x+planes[:,1]*z+planes[:,2]
                ok=live&(bounds[:,0]<=x)&(x<=bounds[:,1])&(bounds[:,2]<=z)&(z<=bounds[:,3])&(level<=ceilings[index][:,None])
                ok&=((edges[:,:,0]*x[:,:,None]+edges[:,:,1]*z[:,:,None]+edges[:,:,2])>=-.0001).all(2)
                heights[index]=np.maximum(0.,np.where(ok,level,-np.inf).max(1))
            return heights
        self._support_height=support_height;self._support_heights=support_heights;self._support_cells_np={}
        camera=self.room_spec.get('camera')
        self.effects=PropEffects(manager,DebrisPhysics(ground_height=support_height,gravity=6.5,time_scale=.85,surface_height=support_height if camera else None,surface_heights=support_heights if camera else None))
        self.effects.supports_enabled=bool(self.room_spec.get('furniture'))
        self._effect_time=None
        for item in items:
            kind=item['kind'];g=item['geometry'];anchor=item['anchor'];spec=self.objects[kind]
            ppm=spec['render_size'][0]/spec['projection']['span_m']
            pixel_per_m_y=g.height/spec['crop'][3]*ppm*spec['projection']['up'][1]
            shelf_y=anchor['world'][2]
            parts=spawn_prop(manager,kind,item['entity_id'],g,owner=owner,view=self.room_spec['view_id'],scale=anchor.get('scale',1.),heading=anchor.get('heading',0.),
                             touch_radius=2.25*self.size[0]/(self.projection.viewport_physical_width_cm*10),
                             world=WorldPlacement(distance_m=anchor['distance_m'],world_x_m=anchor['world'][0],world_y_m=shelf_y,world_z_m=-anchor['world'][1]))
            for obj in parts:
                part=spec['parts'][obj.part_id];item['parts'][obj.part_id]=obj.object_id
                obj.metadata['room_part_tints']=anchor.get('part_tints',{})
                obj.metadata.update(sprite_kind=kind,points=150 if part['material'] in ('glass','ceramic') else 100,support=anchor['support'],asset_schema=self.manifest['schema'],asset_manifest_sha256=self.manifest_sha256,
                                    room_distance_m=self.distance_m,prop_distance_m=anchor['distance_m'],range_projection=dict(self.projection.__dict__))
                obj.metadata['prop_screen_projection']=dict(
                    eye=[0.,(self.projection.viewport_bottom_world_cm+self.projection.viewport_physical_height_cm/2)/100,self.distance_m],
                    right=[1.,0.,0.],up=[0.,1.,0.],forward=[0.,0.,-1.],center=[self.size[0]/2,self.size[1]/2],
                    focal=[self.size[0]*self.projection.wall_distance_m/(self.projection.viewport_physical_width_cm/100),self.size[1]*self.projection.wall_distance_m/(self.projection.viewport_physical_height_cm/100)])
        if self.room_spec.get('camera'):
            self._bind_supports(items)
            self._refresh_meshes()
        else:refresh_prop_visible_shapes(manager.objects)

    def visible_object_at(self,x,y):
        """object_id whose rendered surface owns this exact pixel (camera rooms), else None."""
        m=self._meshes
        if m is None or getattr(m,'id_buffer',None) is None:return None
        xi,yi=int(x),int(y);h,w=m.id_buffer.shape
        if not(0<=xi<w and 0<=yi<h):return None
        code=int(m.id_buffer[yi,xi]);return next((oid for oid,c in m.object_codes.items() if c==code),None) if code else None

    def surface_at(self,x,y):
        """'wall' | 'floor' | 'ceiling' for an uncovered room-plate pixel, else None (game rule input)."""
        if not self.room_spec.get('camera') or self._meshes is None or getattr(self._meshes,'id_buffer',None) is None:return None
        xi,yi=int(x),int(y);h,w=self._background_depth.shape
        if not(0<=xi<w and 72<=yi<h) or self._meshes.id_buffer[yi,xi]!=0:return None
        if self._surface_map is None:self._surface_map=self._classify_surfaces()
        return {1:'floor',2:'ceiling',3:'wall'}.get(int(self._surface_map[yi,xi]))

    def _classify_surfaces(self):
        """Per-pixel floor/ceiling/wall from the plate's own depth (normal direction in world space)."""
        import cv2
        from content.games.home_room_projection import camera_matrix
        vp,eye,forward=camera_matrix(self.distance_m,self.size,self.projection,self.room_spec['camera'])
        d=self._background_depth;h,w=d.shape;ys,xs=np.mgrid[0:h,0:w].astype('f4')
        inverse=np.linalg.inv(np.asarray(vp,float));ndc=np.stack((xs/w*2-1,1-ys/h*2),-1).reshape(-1,2)
        a=np.column_stack((ndc,-np.ones(len(ndc)),np.ones(len(ndc))))@inverse.T;b=np.column_stack((ndc,np.ones(len(ndc)),np.ones(len(ndc))))@inverse.T
        ray=(b[:,:3]/b[:,3:]-a[:,:3]/a[:,3:]);depth=np.where(np.isfinite(d),d,0).reshape(-1)
        p=(np.asarray(eye)+ray*(depth/(ray@np.asarray(forward)))[:,None]).reshape(h,w,3)
        # Height in the room decides (normals are too noisy at grazing angles): floor ~0 m, ceiling ~top.
        height=p[:,:,1];known=np.isfinite(d)&(depth.reshape(h,w)>0)
        floor=float(np.percentile(height[known],1));ceiling=float(np.percentile(height[known],99.5))
        pn=p
        if (~known).any() and known.any():
            # normals from a gap-filled surface: depth-less rows (striped near the camera) made them garbage
            _,lab=cv2.distanceTransformWithLabels((~known).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
            ky,kx=np.nonzero(known);lut=np.zeros((lab.max()+1,3),'f4');lut[lab[ky,kx]]=p[ky,kx];pn=lut[lab]
        q=cv2.GaussianBlur(pn.astype('f4'),(0,0),2.);n=np.cross(np.gradient(q,axis=1),np.gradient(q,axis=0))
        ny=np.abs(n[:,:,1])/np.maximum(np.linalg.norm(n,axis=2),1e-9);upper=height>(floor+ceiling)/2
        top=(height>ceiling-.03)|(upper&(ny>.85))  # flat overhead surface (normals are clean up there)
        # Floor: at floor height, or a flat surface low in the room (near the camera the plate depth is coarse and
        # the 3 cm rule left the bedroom's nearest floor as "wall": a floor hit was charged as wallpaper).
        low=(height<floor+.03)|((~upper)&(ny>.8)&(height<floor+.25))
        out=np.where(low,1,np.where(top,2,3)).astype('u1')
        if (~known).any() and known.any():
            # Plate pixels without depth (edges): the nearest classified surface.
            _,labels=cv2.distanceTransformWithLabels((~known).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
            ky,kx=np.nonzero(known);lut=np.zeros(labels.max()+1,'u1');lut[labels[ky,kx]]=out[ky,kx];out=lut[labels]
        # Seen from inside a room nothing but floor lies below the floor in the same image column. The plate depth
        # is striped and wrong right in front of the camera (bedroom/hall: "4-18 cm high"), so a floor hit there was
        # charged as wallpaper (live 2026-12-02). Everything below the first floor row in the lower half is floor.
        rows=np.arange(h)[:,None];fl=(out==1)&(rows>h//2)
        first=np.where(fl.any(0),np.argmax(fl,axis=0),h)
        out[rows>=first[None,:]]=1
        return cv2.medianBlur(out,5)

    def _object_matrix(self,obj):
        if obj.metadata.get('prop_transform') is not None:return np.asarray(obj.metadata['prop_transform'])
        from src.engine.game_objects.physics import rotation_matrix
        angle=obj.metadata.get('prop_heading',0.)/2;matrix=np.eye(4)
        matrix[:3,:3]=rotation_matrix((math.cos(angle),0,math.sin(angle),0))*obj.metadata['prop_scale']
        w=obj.world;matrix[:3,3]=[w.world_x_m,w.world_y_m,w.world_z_m];return matrix

    def _bind_supports(self,items):
        if not self.room_spec.get('furniture'):return
        for item in items:
            spec=self.objects[item['kind']]
            for surface in spec.get('support_planes',[]):
                source=self.manager.get(item['parts'][surface['part']]);self._support_sources.append((source,np.asarray(surface['corners_m'])))
        self._rebuild_supports()
        for item in items:
            obj=self.manager.get(next(iter(item['parts'].values())))
            geometry=self._meshes.intact_geometry(item['kind'])
            self.effects.register_intact_geometry(item['kind'],geometry)
            if item['anchor']['support'] in ('wall','ceiling','window'):continue
            xyz=self._meshes.vertices(item['kind']);matrix=self._object_matrix(obj);xyz=xyz@matrix[:3,:3].T+matrix[:3,3]
            x,z=np.mean(xyz[:,(0,2)],axis=0);foot=float(xyz[:,1].min());candidates=[]
            # Soft fabric (seat cushions) rests a few cm into its seat deck.
            sink=.05 if all(p.get('material')=='fabric' for p in self.objects[item['kind']]['parts'].values()) else .015
            for source,bounds,plane,edges in self._support_grid.get((math.floor(x*4),math.floor(z*4)),()):
                if source.entity_id==obj.entity_id:continue
                height=plane[0]*x+plane[1]*z+plane[2]
                if height>.035 and -sink<=foot-height<=.28 and all(a*x+b*z+c>=-.0001 for a,b,c in edges):candidates.append((height,source.object_id))
            if candidates:
                height,source=max(candidates);self.effects.link_support(obj.entity_id,[source])
                if not self.objects[item['kind']].get('furniture') and foot-height>.02:
                    delta=foot-height;item['anchor']['world'][2]-=delta;item['geometry']=self.geometry(item['kind'],item['anchor'])
                    for oid in item['parts'].values():
                        child=self.manager.get(oid);child.world=__import__('dataclasses').replace(child.world,world_y_m=child.world.world_y_m-delta);child.geometry=item['geometry']
        self._bind_hanging(items)
        # Chain reactions: falling whole things damage the household props they pass through
        # (shelf -> TV, lamp -> aquarium), and a pendant lamp falls when its ceiling mount is shot through.
        self.effects.enable_strikes([i['entity_id'] for i in items if not self.objects[i['kind']].get('furniture')])
        for item in items:
            parts=item['parts']
            if item['anchor']['support']=='ceiling' and 'mount' in parts and len(parts)>1 and item['entity_id'] not in self.effects.support_links:
                # It falls whole and breaks where it lands, instead of the parts shattering in mid-air.
                mount=self.manager.get(parts['mount'])
                mount.reactions[:]=[r for r in mount.reactions if not any(a.kind=='break_parts' for a in r.actions)]
                self.effects.link_support(item['entity_id'],[parts['mount']])

    def _bind_hanging(self,items):
        """Fabric that does not reach the floor hangs from the prop just above it.

        A curtain under a destructible rail falls when the rail breaks. Curtains
        whose rod is part of the photographic architecture have no prop above
        them and stay. Geometry only; never shot XY.
        """
        boxes=[]
        for item in items:
            obj=self.manager.get(next(iter(item['parts'].values())));matrix=self._object_matrix(obj)
            xyz=self._meshes.vertices(item['kind'])@matrix[:3,:3].T+matrix[:3,3];boxes.append((xyz.min(0),xyz.max(0),item,obj))
        for lo,hi,item,obj in boxes:
            spec=self.objects[item['kind']]
            if obj.entity_id in self.effects.support_links or lo[1]<.1:continue
            if not all(part.get('material')=='fabric' for part in spec['parts'].values()):continue
            cx=(lo[0]+hi[0])/2;cz=(lo[2]+hi[2])/2;best=None
            for lo2,hi2,other,_ in boxes:
                if other is item or not(-.01<=lo2[1]-hi[1]<=.06 and lo2[0]<=cx<=hi2[0] and lo2[2]-.05<=cz<=hi2[2]+.05):continue
                if not self.objects[other['kind']].get('collapse_on'):continue
                if best is None or lo2[1]<best[0]:best=(lo2[1],other)
            if best:
                other=best[1];collapse=self.objects[other['kind']]['collapse_on']
                self.effects.link_support(obj.entity_id,[oid for part,oid in other['parts'].items() if part in collapse])

    def _rebuild_supports(self):
        key=tuple((source.object_id,tuple(np.asarray(source.metadata.get('prop_transform',())).ravel())) for source,_ in self._support_sources)
        if key==self._support_pose_key:return
        self._support_pose_key=key;grid={}
        for source,corners in self._support_sources:
            matrix=self._object_matrix(source);points=corners@matrix[:3,:3].T+matrix[:3,3]
            normal=np.cross(points[1]-points[0],points[2]-points[0]);normal/=max(np.linalg.norm(normal),1e-12)
            if abs(normal[1])<.2:continue
            plane=(-normal[0]/normal[1],-normal[2]/normal[1],float(normal@points[0])/normal[1])
            xz=points[:,(0,2)];lo=xz.min(0);hi=xz.max(0);bounds=(lo[0],hi[0],lo[1],hi[1])
            area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(xz,np.roll(xz,-1,axis=0)));sign=1 if area>0 else -1
            edges=[(float(-(b[1]-a[1])*sign),float((b[0]-a[0])*sign),float(((b[1]-a[1])*a[0]-(b[0]-a[0])*a[1])*sign)) for a,b in zip(xz,np.roll(xz,-1,axis=0))]
            record=(source,bounds,plane,edges)
            for x in range(math.floor(lo[0]*4),math.floor(hi[0]*4)+1):
                for z in range(math.floor(lo[1]*4),math.floor(hi[1]*4)+1):grid.setdefault((x,z),[]).append(record)
        self._support_grid=grid
        cells={}
        for (cx,cz),records in grid.items():
            count=max(len(r[3]) for r in records);edges=np.tile(np.array((0.,0.,1.)),(len(records),count,1))
            for i,r in enumerate(records):
                if r[3]:edges[i,:len(r[3])]=r[3]
            cells[cx*1000003+cz]=([r[0] for r in records],np.array([r[1] for r in records],dtype=float),np.array([r[2] for r in records],dtype=float),edges)
        self._support_cells_np=cells

    def _refresh_settled_geometry(self):
        poses={}
        for obj in self.manager.objects:
            if obj.metadata.get('prop_transform') is None:continue
            if obj.entity_id not in poses:
                vertices=self._meshes.vertices(obj.metadata['prop_kind']);matrix=self._object_matrix(obj)
                world=vertices@matrix[:3,:3].T+matrix[:3,3]
                vp,_,_=camera_matrix(self.distance_m,self.size,self.projection,self.room_spec['camera'])
                clip=np.column_stack((world,np.ones(len(world))))@vp.T;valid=clip[:,3]>.03
                if valid.any():
                    xy=(clip[valid,:2]/clip[valid,3,None]*[1,-1]+1)*np.asarray(self.size)/2
                    lo=np.clip(np.floor(xy.min(0))-2,0,np.asarray(self.size)-1);hi=np.clip(np.ceil(xy.max(0))+2,lo+1,self.size)
                    poses[obj.entity_id]=ObjectGeometry(float(lo[0]),float(lo[1]),float(hi[0]-lo[0]),float(hi[1]-lo[1]))
                else:poses[obj.entity_id]=ObjectGeometry(0,0,1,1)
            obj.geometry=poses[obj.entity_id]

    def _mesh_state(self):
        return (tuple((o.object_id,o.damage_model.depleted,o.metadata.get('prop_released'),o.visible,tuple(np.asarray(o.metadata.get('prop_transform',())).ravel()),o.metadata.get('prop_animation_frame'),tuple(tuple(p) for p in o.metadata.get('prop_impacts',()))) for o in self.manager.objects),tuple((b.body_id,b.position.tobytes(),b.orientation.tobytes()) for b in self.effects.physics.bodies.values()))

    def _refresh_meshes(self,*,hit_shapes=True):
        self._refresh_settled_geometry()
        vp,eye,forward=camera_matrix(self.distance_m,self.size,self.projection,self.room_spec['camera'])
        self._mesh_image=self._meshes.render(self.manager.objects,self.effects.physics,vp,eye,forward,self._background_depth,update_hit_shapes=hit_shapes)
        self._mesh_key=self._mesh_state()
        self._mesh_shapes_current=hit_shapes

    def reaction_complete(self):
        """Never freeze an obviously falling piece into the next aiming frame."""
        if self.effects is None:return True
        physics=self.effects.physics
        for body in physics.bodies.values():
            if body.sleeping:continue
            points=body.corners();ceiling=float(points[:,1].max())+.004
            gap=float((points[:,1]-physics.heights(body,points,ceiling)).min())
            # Fish can pause between ground flops; do not hold the next shot
            # for their full eight-second decorative motion schedule.
            grounded=-.003<=gap<=.008
            if grounded and body.metadata.get('motion')=='fish_flop' and abs(body.velocity[1])<.1:continue
            if grounded and np.linalg.norm(body.velocity)<.05 and np.linalg.norm(body.angular_velocity)<.35:continue
            return False
        return True

    def prepare_round(self,items):
        if self.room_spec.get('camera'):
            # Load damaged geometry before READY, never on the first impact.
            for kind in {item['kind'] for item in items}:
                if self._meshes.definition(kind).get('damaged_model_3d'):self._meshes.model(kind,True)
            return
        for item in items:
            spec=self.objects[item['kind']];prepare_prop_images(item['kind'],view=self.room_spec['view_id'])
            masks=[]
            size=(round(item['geometry'].width),round(item['geometry'].height))
            for part in spec['parts'].values():
                im=pygame.transform.smoothscale(_image(part['sprite']),size)
                masks.append(pygame.surfarray.array_alpha(im)>=128)
            item['display_mask']=np.maximum.reduce(masks).astype('uint8')

    def has_ambient(self):
        return self.manager is not None and any(o.active and o.visible and not o.metadata.get('prop_released') and o.metadata.get('prop_kind')=='home_aquarium' and o.part_id=='fish' for o in self.manager.objects)

    def render(self,surface,items,broken_ids=(),effect_ids=(),frame=None,effect_sides=None):
        surface.blit(self.background,(0,0))
        for x,y in getattr(self,'surface_scars',()):
            # Bullet hole in wall/floor/ceiling: drawn on the plate, props in front still cover it.
            pygame.draw.circle(surface,(150,146,136),(round(x),round(y)),3);pygame.draw.circle(surface,(28,28,30),(round(x),round(y)),2)
        if self.effects is None:return
        if frame is not None:
            now=time.monotonic();dt=0. if self._effect_time is None else max(0.,now-self._effect_time)
            self._effect_time=now;dt=min(.25,dt);self._animation_time+=dt
            self.effects.update(dt)
            if self.room_spec.get('furniture'):self._rebuild_supports()
            for obj in self.manager.objects:
                if obj.metadata.get('prop_kind')=='home_aquarium' and obj.part_id=='fish' and obj.active and not obj.metadata.get('prop_released'):
                    obj.metadata['prop_animation_frame']=int(self._animation_time*30)%120
            if not self.room_spec.get('camera'):refresh_prop_visible_shapes(self.manager.objects)
        else:self._effect_time=None
        if self.room_spec.get('camera'):
            # Moving post-decision effects expose no shot regions. Refresh
            # ownership once when their final image becomes a stable target.
            shapes=frame is None or any(o.visible and not o.metadata.get('prop_released') and o.metadata.get('prop_impacts') for o in self.manager.objects)
            if self._mesh_key!=self._mesh_state() or (shapes and not self._mesh_shapes_current):self._refresh_meshes(hit_shapes=shapes)
            surface.blit(self._mesh_image,(0,0),special_flags=pygame.BLEND_PREMULTIPLIED);return
        # Live target pixels stay in front of frozen decorative debris. Moving
        # debris may cross them only in the closed post-decision presentation.
        if frame is None:draw_prop_debris(surface,self.effects.physics,occlusion_depth=self._background_depth)
        draw_prop_parts(surface,self.manager.objects)
        if frame is not None:draw_prop_debris(surface,self.effects.physics,occlusion_depth=self._background_depth)

    def close(self):
        if self._meshes:self._meshes.close();self._meshes=None
        if self.effects:self.effects.close();self.effects=None

def room_art(size,*,natural=False):
    ready=ROOT/'ready.json'
    if ready.is_file() and (ROOT/'rooms.json').is_file() and (ROOT/'catalog.json').is_file():
        marker=json.loads(ready.read_text())
        digest=asset_digest(ROOT)
        if marker.get('manifest_sha256')==digest:return HomeRoomArt(size,natural=natural)
    from content.games.light_room_art import LightRoomArt
    return LightRoomArt(size,natural=natural)
