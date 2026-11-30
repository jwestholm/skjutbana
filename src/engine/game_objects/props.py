"""Shared multipart props on the existing GameObject/damage/event contract.

Definitions/meshes/sprites are shared; mutable state belongs to each instance.
3D games supply their own frozen projected shapes and mesh/ray occlusion. The
default silhouettes here belong only to the provided 2D presentation.
"""
from functools import lru_cache
from pathlib import Path
from dataclasses import replace
import json
import math
import hashlib
import numpy as np

from .geometry import ObjectGeometry,HitShapeSpec,WorldPlacement
from .presets import make_breakable_object
from .events import EffectAction,ReactionRule
from .physics import DebrisPhysics,DebrisBody,rotation_matrix

ASSET_ROOT=Path(__file__).resolve().parents[3]/'assets/props/trench_field'

@lru_cache(maxsize=1)
def _catalog():return json.loads((ASSET_ROOT/'catalog.json').read_text())['props']

def prop_definition(kind):
    """Return a caller-owned definition; never expose shared mutable state."""
    return json.loads(json.dumps(_catalog()[kind]))

def spawn_prop(manager,kind,instance_id,geometry,*,owner='',world=None,scale=1.,shapes=None,touch_radius=0.,heading=0.):
    spec=_catalog()[kind]
    if not instance_id or scale<=0:raise ValueError('unique instance id and positive scale required')
    if any(o.entity_id==instance_id and o.owner==owner for o in manager.objects):raise ValueError('duplicate prop instance')
    result=[]
    for name,p in spec['parts'].items():
        if shapes is not None:shape=shapes[name]
        else:
            pieces=[HitShapeSpec.polygon(poly) for poly in p['polygons']]
            shape=pieces[0] if len(pieces)==1 else HitShapeSpec.union(*pieces)
        shape=replace(shape,touch_radius=float(touch_radius))
        oid=instance_id if len(spec['parts'])==1 else instance_id+':'+name
        obj=make_breakable_object(oid,replace(geometry),integrity=p['integrity'],owner=owner,
            entity_id=instance_id,part_id=name,shape=shape,material_id=p['material'],
            break_effect=p['effect'],hide_on_break=False,z_index=int(p['layer']))
        if p.get('detach'):obj.reactions.append(ReactionRule.on('object.broken',EffectAction.break_parts(*p['detach']),once=True))
        if p.get('terminal_state'):obj.reactions.append(ReactionRule.on('object.broken',EffectAction.set_state(p['terminal_state']),once=True))
        obj.world=world
        obj.metadata.update(prop_kind=kind,prop_instance_id=instance_id,prop_scale=float(scale),
                            prop_sprite=p['sprite'],prop_3d=spec['model_3d'],prop_heading=float(heading))
        manager.add(obj);result.append(obj)
    return tuple(result)

def active_prop_lights(objects):
    groups={}
    for o in objects:
        if 'prop_kind' in o.metadata:groups.setdefault((o.owner,o.entity_id),{})[o.part_id]=o
    result=[]
    for (_,instance),parts in groups.items():
        sample=next(iter(parts.values()));spec=_catalog()[sample.metadata['prop_kind']];light=spec.get('light')
        if not light or not all(p in parts and parts[p].hittable for p in light['requires']):continue
        origin=_origin(sample);angle=sample.metadata.get('prop_heading',0.)*.5
        rotation=rotation_matrix((math.cos(angle),0.,math.sin(angle),0.))
        position=origin+rotation@np.array(light['offset_m'])*sample.metadata['prop_scale']
        result.append(dict(light,instance_id=instance,position_m=position.tolist()))
    return tuple(result)

def _origin(obj):
    w=obj.world
    return np.array((w.world_x_m or 0.,w.world_y_m or 0.,w.world_z_m or 0.)) if w else np.zeros(3)


class PropEffects:
    """Scene-owned bridge: queue damage events, then explicitly release debris.

    Call flush() only when the game's physical query/protected window is closed.
    close() removes the listener; reset a scene by constructing a new bridge.
    """
    def __init__(self,manager,physics=None):
        self.manager=manager;self.physics=physics or DebrisPhysics();self.pending=[]
        manager.events.subscribe(self._event)

    def close(self):self.manager.events.unsubscribe(self._event)

    def _event(self,event):
        if event.event_type!='object.broken':return
        obj=self.manager.get(event.object_id)
        if obj and 'prop_kind' in obj.metadata and not obj.metadata.get('prop_queued'):
            obj.metadata['prop_queued']=True;self.pending.append(obj.object_id)

    def flush(self):
        pending,self.pending=self.pending,[]
        for oid in pending:
            obj=self.manager.get(oid)
            if obj is None or obj.metadata.get('prop_released'):continue
            spec=_catalog()[obj.metadata['prop_kind']]
            if spec['parts'][obj.part_id].get('fixed'):continue
            if spec.get('fall_together'):
                intact=[o for o in self.manager.objects if o.owner==obj.owner and o.entity_id==obj.entity_id and o.hittable]
                if spec['parts'][obj.part_id].get('whole_on_break'):intact.append(obj)
                if intact:self._compound(intact,spec)
                if obj.metadata.get('prop_released'):continue
            self._release(obj,spec)

    def _base_metadata(self,obj):
        return dict(instance_id=obj.entity_id,owner=obj.owner,prop_kind=obj.metadata['prop_kind'],
                    object_id=obj.object_id,origin=_origin(obj).tolist(),scale=obj.metadata['prop_scale'],
                    geometry=list(obj.geometry.aabb),tint=obj.metadata.get('prop_tint'),heading=obj.metadata.get('prop_heading',0.))

    def _orient_body(self,body,meta,origin):
        """Rotate an instance's debris about its world origin, in metre space."""
        a=meta['heading']*.5;c=math.cos(a);s=math.sin(a)
        q=body.orientation;w,x,y,z=q
        body.orientation=np.array((c*w-s*y,c*x+s*z,c*y+s*w,c*z-s*x))
        rot=rotation_matrix((c,0.,s,0.))
        body.position=origin+rot@(body.position-origin)
        body.velocity=rot@body.velocity;body.angular_velocity=rot@body.angular_velocity

    def _release(self,obj,spec):
        meta=self._base_metadata(obj);scale=meta['scale'];origin=np.array(meta['origin'])
        seed=int.from_bytes(hashlib.sha256(obj.object_id.encode()).digest()[:8],'little');rng=np.random.default_rng(seed)
        part=spec['parts'][obj.part_id]
        fragments=part['fragments']
        cluster_size=3 if part['material']=='glass' else 1
        for index,start in enumerate(range(0,len(fragments),cluster_size)):
            group=fragments[start:start+cluster_size]
            velocity=rng.uniform(-.18,.18,3);velocity[1]=.12
            if spec['parts'][obj.part_id]['material']=='metal':velocity*=4.;velocity[1]=.8
            angular=rng.uniform(-2.5,2.5,3)
            if spec['parts'][obj.part_id]['material']=='metal':angular*=2.
            if part.get('settle_on_damage'):
                velocity=np.zeros(3);angular=np.zeros(3)
            if len(group)==1:
                f=group[0];center=np.array(f['position']);half=np.array(f['half_extents'])
                orientation=np.array(f['orientation']);components=[dict(f,offset=[0,0,0],rest_orientation=f['orientation'])]
            else:
                corners=[]
                for f in group:
                    v=np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)])*np.array(f['half_extents'])
                    corners.extend(v@rotation_matrix(f['orientation']).T+np.array(f['position']))
                corners=np.array(corners);center=(corners.min(0)+corners.max(0))*.5;half=(corners.max(0)-corners.min(0))*.5
                orientation=np.array((1.,0.,0.,0.))
                components=[dict(f,offset=(np.array(f['position'])-center).tolist(),rest_orientation=f['orientation']) for f in group]
            body=DebrisBody(f'{obj.object_id}@{obj.generation}:{index}',origin+center*scale,
                half*scale,velocity,angular,orientation,
                mass=float(part.get('mass_kg',.05 if part['material']=='metal' else .02*len(group))),
                metadata={**meta,'components':components,'compound':len(group)>1})
            self._orient_body(body,meta,origin);self.physics.add(body)
        obj.metadata['prop_released']=True

    def _compound(self,objects,spec):
        sample=objects[0];meta=self._base_metadata(sample);scale=meta['scale'];fragments=[]
        for obj in objects:fragments.extend(spec['parts'][obj.part_id]['fragments'])
        corners=[]
        for f in fragments:
            half=np.array(f['half_extents']);rot=rotation_matrix(f['orientation']);center=np.array(f['position'])
            corners.extend(np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)])*half@rot.T+center)
        corners=np.array(corners);center=(corners.min(0)+corners.max(0))*.5;half=(corners.max(0)-corners.min(0))*.5
        components=[dict(f,offset=(np.array(f['position'])-center).tolist(),rest_orientation=f['orientation']) for f in fragments]
        body=DebrisBody(sample.entity_id+':attached',np.array(meta['origin'])+center*scale,half*scale,
            velocity=np.array((.18,.25,.3)),angular_velocity=np.array((-4.,.8,3.5)),mass=.2,restitution=.02,
            metadata={**meta,'components':components,'compound':True})
        self._orient_body(body,meta,np.array(meta['origin']));self.physics.add(body)
        for obj in objects:obj.active=False;obj.metadata['prop_released']=True


@lru_cache(maxsize=1024)
def _image(path,tint=None):
    import pygame
    image=pygame.image.load(str(ASSET_ROOT/path)).convert_alpha()
    if tint:
        a=pygame.surfarray.pixels3d(image);saturated=(a.max(2).astype(int)-a.min(2).astype(int))>35
        brightness=a.max(2).astype(float)/255
        color=np.asarray(tint);a[saturated]=np.clip(brightness[saturated,None]*color,0,255).astype('uint8')
        del a
    return image

def prepare_prop_images(kind,tint=None):
    tint=tuple(tint) if tint else None
    for p in _catalog()[kind]['parts'].values():
        _image(p['sprite'],tint)
        for f in p['fragments']:_image(f['sprite'],tint)

def draw_prop_parts(surface,objects):
    import pygame
    objects=tuple(objects)
    # A 2D presentation of the same per-instance light state used by 3D games.
    # The game's frozen-frame/query gate remains responsible for display timing.
    for light in active_prop_lights(objects):
        obj=next(o for o in objects if o.entity_id==light['instance_id'] and o.part_id==light['part'])
        spec=_catalog()[obj.metadata['prop_kind']];projection=spec['projection'];g=obj.geometry
        offset=np.array(light['offset_m'])-np.array(projection['center']);size=spec['render_size'];crop=spec['crop']
        ppm=size[0]/projection['span_m']
        px=size[0]/2+offset@np.array(projection['right'])*ppm
        py=size[1]/2-offset@np.array(projection['up'])*ppm
        x=g.x+(px-crop[0])/crop[2]*g.width;y=g.y+(py-crop[1])/crop[3]*g.height
        glow=_glow(min(256,max(8,round(g.height*1.7))),tuple(round(c*255) for c in light['color']))
        surface.blit(glow,glow.get_rect(center=(round(x),round(y))))
    for obj in sorted(objects,key=lambda o:(o.z_index,o.object_id)):
        if not obj.visible or obj.metadata.get('prop_released'):continue
        g=obj.geometry;tint=obj.metadata.get('prop_tint')
        part=_catalog()[obj.metadata['prop_kind']]['parts'][obj.part_id]
        sprite=part.get('damaged_sprite',obj.metadata['prop_sprite']) if obj.damage_model.depleted else obj.metadata['prop_sprite']
        image=_image(sprite,tuple(tint) if tint else None)
        image=pygame.transform.smoothscale(image,(max(1,round(g.width)),max(1,round(g.height))))
        surface.blit(image,(round(g.x),round(g.y)))

@lru_cache(maxsize=16)
def _glow(radius,color):
    import pygame
    image=pygame.Surface((radius*2+2,radius*2+2),pygame.SRCALPHA)
    for r in range(radius,0,-max(1,radius//32)):
        alpha=round(36*(1-r/radius)**2)
        pygame.draw.circle(image,(*color,alpha),(radius+1,radius+1),r)
    return image

def draw_prop_preview(surface,kind,rect,tint=None):
    import pygame
    tint=tuple(tint) if tint else None
    for part in sorted(_catalog()[kind]['parts'].values(),key=lambda p:p['layer']):
        image=_image(part['sprite'],tint)
        surface.blit(pygame.transform.smoothscale(image,(max(1,rect.width),max(1,rect.height))),rect.topleft)

def fragment_transforms(body):
    """Mesh-node transforms for any 3D renderer, from the SAME physics bodies."""
    rot=rotation_matrix(body.orientation);scale=body.metadata['scale']
    for f in body.metadata['components']:
        local_rot=rotation_matrix(f['rest_orientation']) if body.metadata.get('compound') else np.eye(3)
        rotation=rot@local_rot
        center=body.position+rot@(np.array(f['offset'])*scale)
        matrix=np.eye(4);matrix[:3,:3]=rotation*scale
        matrix[:3,3]=center-rotation@(np.array(f['center_local'])*scale)
        yield f['node'],matrix

def draw_prop_debris(surface,physics):
    import pygame
    for body in physics.bodies.values():
        meta=body.metadata
        if 'prop_kind' not in meta:continue
        spec=_catalog()[meta['prop_kind']];projection=spec['projection'];right=np.array(projection['right']);up=np.array(projection['up'])
        origin=np.array(meta['origin']);scale=meta['scale'];g=meta['geometry'];crop=spec['crop'];size=spec['render_size']
        ppm=size[0]/projection['span_m'];root=np.array(projection['center']);rot=rotation_matrix(body.orientation)
        tint=tuple(meta['tint']) if meta.get('tint') else None
        for f in meta['components']:
            center=body.position+rot@(np.array(f['offset'])*scale)
            local=(center-origin)/scale;delta=local-root
            pixel=np.array((size[0]*.5+delta@right*ppm,size[1]*.5-delta@up*ppm))
            x=g[0]+(pixel[0]-crop[0])/crop[2]*g[2];y=g[1]+(pixel[1]-crop[1])/crop[3]*g[3]
            sprite=_image(f['sprite'],tint)
            sx=g[2]/crop[2];sy=g[3]/crop[3]
            sprite=pygame.transform.smoothscale(sprite,(max(1,round(sprite.get_width()*sx)),max(1,round(sprite.get_height()*sy))))
            initial=rotation_matrix(f['rest_orientation'])
            turn=rot if meta.get('compound') else rot@initial.T
            direction=turn@up;angle=-math.degrees(math.atan2(direction@right,direction@up))
            sprite=pygame.transform.rotate(sprite,angle)
            surface.blit(sprite,sprite.get_rect(center=(round(x),round(y))))
