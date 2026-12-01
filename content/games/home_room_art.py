"""PANG room adapter for the shared multi-view household prop catalog."""
from pathlib import Path
import hashlib
import json
import time
import numpy as np
import pygame
from content.games.home_room_projection import calibration,project,reproject_plate

from src.engine.game_objects import ObjectGeometry,WorldPlacement
from src.engine.game_objects.props import (prop_definition,spawn_prop,PropEffects,
    prepare_prop_images,draw_prop_parts,draw_prop_debris,refresh_prop_visible_shapes,_image,_part_depth)
from src.engine.game_objects.props import reload_prop_assets
from src.engine.game_objects.physics import DebrisPhysics

ROOT=Path(__file__).resolve().parents[2]/'assets/props/home_rooms'

class HomeRoomArt:
    shared_props=True
    def __init__(self,size,*,natural=False):
        reload_prop_assets()
        self.size=size;self.root=ROOT;self.natural=bool(natural)
        raw=(ROOT/'catalog.json').read_bytes();room_bytes=(ROOT/'rooms.json').read_bytes()
        self.manifest_sha256=hashlib.sha256(raw+room_bytes).hexdigest()
        catalog=json.loads(raw)['props'];self.rooms=json.loads(room_bytes)['rooms']
        self.objects={k:prop_definition(k) for k in catalog}
        self.manifest=dict(schema='shared-home-rooms-1',asset_provider='shared_home',anchors=[])
        self.room_id=None;self.room_spec={};self._plates={};self.effects=None;self.manager=None
        self.projection=calibration()
        self.distance_m=50.
        self._animation_time=0.
        self._plate_depths={};self._placement_depths={}
        self.background=pygame.transform.smoothscale(pygame.image.load(str(ROOT/self.rooms[0]['image'])),size)
        self._plate=self.background;self._effect_time=None

    def select_room(self,room):
        room=json.loads(json.dumps(room))
        room['distance_m']=self.distance_m
        self.room_id=room['id'];self.room_template=room['template'];self.room_spec=room
        plate_key=(room['id'],self.distance_m)
        if plate_key not in self._plates:
            import cv2
            from PIL import Image
            image=Image.open(ROOT/room['image']).convert('RGB')
            with np.load(ROOT/room['depth_map']) as data:depth=data['depth']
            reference=room['reference']
            if all(abs(reference['geometry'][k]-v)<1e-8 for k,v in self.projection.__dict__.items()) and room['distance_m']==reference['distance_m']:
                self._plates[plate_key]=pygame.transform.smoothscale(pygame.image.load(str(ROOT/room['image'])),self.size)
                self._plate_depths[plate_key]=cv2.resize(depth,self.size,interpolation=cv2.INTER_NEAREST)
            else:
                self._plates[plate_key],self._plate_depths[plate_key]=reproject_plate(
                    image,depth,reference,room['distance_m'],self.size,self.projection,return_depth=True)
        self.background=self._plates[plate_key];self._plate=self.background
        self._background_depth=self._plate_depths[plate_key]
        for anchor in room['anchors']:
            x,y,px,py,depth=project(anchor['world'],room['distance_m'],self.size,self.projection)
            ground=project([anchor['world'][0],anchor['world'][1],0],room['distance_m'],self.size,self.projection)
            anchor.update(anchor=[x/self.size[0],y/self.size[1]],unit_height=py/self.size[1],floor_y=ground[1]/self.size[1],distance_m=depth)
        self.manifest['anchors']=room['anchors']
        self.objects={k:prop_definition(k,room['view_id']) for k in self.objects}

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
        surfaces=tuple((tuple(s['bounds']),float(s['height'])) for s in self.room_spec.get('surfaces',[]))
        def support_height(x,z):
            # Engine Y-up Z maps to negative Blender Y.
            return max([0.]+[h for (left,right,front,back),h in surfaces if left<=x<=right and front<=-z<=back])
        self.effects=PropEffects(manager,DebrisPhysics(ground_height=support_height,gravity=6.5,time_scale=.85))
        self._effect_time=None
        for item in items:
            kind=item['kind'];g=item['geometry'];anchor=item['anchor'];spec=self.objects[kind]
            ppm=spec['render_size'][0]/spec['projection']['span_m']
            pixel_per_m_y=g.height/spec['crop'][3]*ppm*spec['projection']['up'][1]
            shelf_y=anchor['world'][2]
            parts=spawn_prop(manager,kind,item['entity_id'],g,owner=owner,view=self.room_spec['view_id'],
                             touch_radius=2.25*self.size[0]/(self.projection.viewport_physical_width_cm*10),
                             world=WorldPlacement(distance_m=anchor['distance_m'],world_x_m=anchor['world'][0],world_y_m=shelf_y,world_z_m=-anchor['world'][1]))
            for obj in parts:
                part=spec['parts'][obj.part_id];item['parts'][obj.part_id]=obj.object_id
                obj.metadata.update(sprite_kind=kind,points=150 if part['material'] in ('glass','ceramic') else 100,support=anchor['support'],asset_schema=self.manifest['schema'],asset_manifest_sha256=self.manifest_sha256,
                                    room_distance_m=self.distance_m,prop_distance_m=anchor['distance_m'],range_projection=dict(self.projection.__dict__))
                obj.metadata['prop_screen_projection']=dict(
                    eye=[0.,(self.projection.viewport_bottom_world_cm+self.projection.viewport_physical_height_cm/2)/100,self.distance_m],
                    right=[1.,0.,0.],up=[0.,1.,0.],forward=[0.,0.,-1.],center=[self.size[0]/2,self.size[1]/2],
                    focal=[self.size[0]*self.projection.wall_distance_m/(self.projection.viewport_physical_width_cm/100),self.size[1]*self.projection.wall_distance_m/(self.projection.viewport_physical_height_cm/100)])
        refresh_prop_visible_shapes(manager.objects)

    def prepare_round(self,items):
        for item in items:
            spec=self.objects[item['kind']];prepare_prop_images(item['kind'],view=self.room_spec['view_id'])
            masks=[]
            size=(round(item['geometry'].width),round(item['geometry'].height))
            for part in spec['parts'].values():
                im=pygame.transform.smoothscale(_image(part['sprite']),size)
                masks.append(pygame.surfarray.array_alpha(im)>=128)
            item['display_mask']=np.maximum.reduce(masks).astype('uint8')

    def has_ambient(self):
        return self.manager is not None and any(o.active and o.metadata.get('prop_kind')=='home_aquarium' for o in self.manager.objects)

    def render(self,surface,items,broken_ids=(),effect_ids=(),frame=None,effect_sides=None):
        surface.blit(self.background,(0,0))
        if self.effects is None:return
        if frame is not None:
            now=time.monotonic();dt=0. if self._effect_time is None else max(0.,now-self._effect_time)
            self._effect_time=now;dt=min(.1,dt);self._animation_time+=dt
            self.effects.flush();self.effects.physics.update(dt)
            for obj in self.manager.objects:
                if obj.metadata.get('prop_kind')=='home_aquarium':obj.metadata['prop_animation_frame']=int(self._animation_time*30)%120
            refresh_prop_visible_shapes(self.manager.objects)
        else:self._effect_time=None
        # Live target pixels stay in front of frozen decorative debris. Moving
        # debris may cross them only in the closed post-decision presentation.
        if frame is None:draw_prop_debris(surface,self.effects.physics,occlusion_depth=self._background_depth)
        draw_prop_parts(surface,self.manager.objects)
        if frame is not None:draw_prop_debris(surface,self.effects.physics,occlusion_depth=self._background_depth)

    def close(self):
        if self.effects:self.effects.close();self.effects=None

def room_art(size,*,natural=False):
    ready=ROOT/'ready.json'
    if ready.is_file() and (ROOT/'rooms.json').is_file() and (ROOT/'catalog.json').is_file():
        marker=json.loads(ready.read_text())
        digest=hashlib.sha256((ROOT/'catalog.json').read_bytes()+(ROOT/'rooms.json').read_bytes()).hexdigest()
        if marker.get('manifest_sha256')==digest:return HomeRoomArt(size,natural=natural)
    from content.games.light_room_art import LightRoomArt
    return LightRoomArt(size,natural=natural)
