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

from .geometry import ObjectGeometry,HitShapeSpec,WorldPlacement,mask_polygons,MAX_UNION_PARTS
from .presets import make_breakable_object
from .events import EffectAction,ReactionRule
from .physics import DebrisPhysics,DebrisBody,rotation_matrix,rotation_quaternion,quaternion_product

ASSET_ROOT=Path(__file__).resolve().parents[3]/'assets/props/trench_field'
# Falling whole props that pass through another prop damage it (opt-in, PropEffects.enable_strikes).
STRIKE_MIN_SPEED=1.0      # m/s downward; slow tipping/settling never strikes
STRIKE_SCALE=.5           # damage = mass_kg * speed * hardness * scale, in shot-damage units (a shot is 1)
STRIKE_MAX=3.
STRIKE_HARDNESS={'metal':1.2,'wood':1.,'ceramic':.8,'glass':.8,'plastic':.6,'paper':.3,'fabric':.1}

@lru_cache(maxsize=1)
def _catalog():
    result=json.loads((ASSET_ROOT/'catalog.json').read_text())['props']
    def paths(value,root):
        if isinstance(value,dict):
            return {k:str(root/v) if k in ('sprite','damaged_sprite','model_3d','damaged_model_3d','depth_map','damaged_depth_map') and isinstance(v,str)
                    else paths(v,root) for k,v in value.items()}
        if isinstance(value,list):return [paths(v,root) for v in value]
        return value
    for path in sorted(ASSET_ROOT.parent.glob('*/catalog.json')):
        if path.parent==ASSET_ROOT:continue
        for kind,spec in json.loads(path.read_text())['props'].items():
            if kind in result:raise ValueError('duplicate prop kind across packs: '+kind)
            result[kind]=paths(spec,path.parent)
    return result

def _definition(kind,view='default'):
    spec=_catalog()[kind]
    if view in (None,'default',spec.get('view_id')):return spec
    return spec['views'][view]

def _object_definition(obj):return _definition(obj.metadata['prop_kind'],obj.metadata.get('prop_view','default'))

def prop_definition(kind,view='default'):
    """Return a caller-owned definition; never expose shared mutable state."""
    return json.loads(json.dumps(_definition(kind,view)))

def reload_prop_assets():
    """Cold game-entry refresh after an asset build; never call during a shot."""
    for cached in (_catalog,_image,_visible_shapes,_part_depth,_fragment_record,_fragment_axes):cached.cache_clear()

def spawn_prop(manager,kind,instance_id,geometry,*,owner='',world=None,scale=1.,shapes=None,touch_radius=0.,heading=0.,view='default'):
    spec=_definition(kind,view)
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
        if p.get('selectable') is False:obj.hit_shape=None
        if p.get('detach'):obj.reactions.append(ReactionRule.on('object.broken',EffectAction.break_parts(*p['detach']),once=True))
        if p.get('terminal_state'):obj.reactions.append(ReactionRule.on('object.broken',EffectAction.set_state(p['terminal_state']),once=True))
        obj.world=world
        obj.metadata.update(prop_kind=kind,prop_instance_id=instance_id,prop_scale=float(scale),
                            prop_sprite=p['sprite'],prop_3d=spec['model_3d'],prop_heading=float(heading),prop_view=view,prop_touch_radius=float(touch_radius))
        manager.add(obj);result.append(obj)
    return tuple(result)

def active_prop_lights(objects):
    groups={}
    for o in objects:
        if 'prop_kind' in o.metadata:groups.setdefault((o.owner,o.entity_id),{})[o.part_id]=o
    result=[]
    for (_,instance),parts in groups.items():
        sample=next(iter(parts.values()));spec=_object_definition(sample);light=spec.get('light')
        if not light or not all(p in parts and parts[p].active and not parts[p].damage_model.depleted for p in light['requires']):continue
        origin=_origin(sample);angle=sample.metadata.get('prop_heading',0.)*.5
        rotation=rotation_matrix((math.cos(angle),0.,math.sin(angle),0.))
        position=origin+rotation@np.array(light['offset_m'])*sample.metadata['prop_scale']
        result.append(dict(light,instance_id=instance,position_m=position.tolist()))
    return tuple(result)

def obj_material(obj):return getattr(getattr(obj,'ballistic_body',None),'material_id',None)

def _origin(obj):
    w=obj.world
    return np.array((w.world_x_m or 0.,w.world_y_m or 0.,w.world_z_m or 0.)) if w else np.zeros(3)


class PropEffects:
    """Scene-owned bridge: queue damage events, then explicitly release debris.

    Call flush() only when the game's physical query/protected window is closed.
    close() removes the listener; reset a scene by constructing a new bridge.
    """
    def __init__(self,manager,physics=None):
        self.manager=manager;self.physics=physics or DebrisPhysics();self.pending=[];self.pending_impacts=[]
        self.support_links={};self.intact_geometry={};self._fallen=set();self._collapsed=set()
        self.supports_enabled=False;self.strike_targets=set();self._struck=set();self._box_cache={}
        manager.events.subscribe(self._event)

    def close(self):self.manager.events.unsubscribe(self._event)

    def _event(self,event):
        if event.event_type=='shot.hit':
            obj=self.manager.get(event.object_id)
            if obj and obj.metadata.get('prop_visible_render'):
                self.pending_impacts.append((obj.object_id,float(event.payload['game_x']),float(event.payload['game_y'])))
            return
        if event.event_type!='object.broken':return
        obj=self.manager.get(event.object_id)
        if obj and 'prop_kind' in obj.metadata and not obj.metadata.get('prop_queued'):
            obj.metadata['prop_queued']=True;self.pending.append(obj.object_id)

    def flush(self):
        impacts,self.pending_impacts=self.pending_impacts,[]
        for oid,x,y in impacts:
            obj=self.manager.get(oid)
            if obj is None:continue
            g=obj.geometry;marks=obj.metadata.setdefault('prop_impacts',[])
            marks.append([(x-g.x)/max(g.width,1.),(y-g.y)/max(g.height,1.)]);del marks[:-24]
        pending,self.pending=self.pending,[]
        for oid in pending:
            obj=self.manager.get(oid)
            if obj is None or obj.metadata.get('prop_released'):continue
            spec=_object_definition(obj)
            if spec['parts'][obj.part_id].get('fixed'):continue
            if spec.get('fall_together'):
                intact=[o for o in self.manager.objects if o.owner==obj.owner and o.entity_id==obj.entity_id and o.active]
                if spec['parts'][obj.part_id].get('whole_on_break'):intact.append(obj)
                if intact:self._compound(intact,spec)
                # The unbroken rest tumbles down with it; games may price that (mechanics only, no rule here).
                if any(o is not obj for o in intact):
                    self.manager._emit(obj,'prop.knocked_down',payload=dict(cause='fall_together',entity_id=obj.entity_id))
                if obj.metadata.get('prop_released'):continue
            self._release(obj,spec)
        if self.supports_enabled:self._update_supports()
        # Debris already at rest on something that just broke must not hang in the air.
        if pending:self.physics.wake_unsupported()

    def link_support(self, entity_id, supporting_object_ids):
        """Explicit fictional support links supplied by a game, never shot XY."""
        self.supports_enabled=True;self.support_links[str(entity_id)]=tuple(supporting_object_ids)

    def register_intact_geometry(self, kind, parts):
        spec=_definition(kind)
        for part,fragments in parts.items():self.intact_geometry[(spec['model_3d'],part)]=fragments

    def _fall_entity(self, objects):
        sample=objects[0];key=(sample.owner,sample.entity_id)
        active=[o for o in objects if o.active and not o.damage_model.depleted and not o.metadata.get('prop_released')]
        # Already-broken pieces still drawn in place (e.g. a shot router body) must not hang in the air.
        broken=[o for o in objects if o.damage_model.depleted and o.visible and not o.metadata.get('prop_released')]
        self._fallen.add(key)
        spec=_object_definition(sample)
        for o in broken:self._release(o,spec)
        self.support_links.pop(sample.entity_id,None)
        if not active:return bool(broken)
        self._compound(active,spec,restorable=True)
        self.manager._emit(sample,'prop.support_lost',payload=dict(cause='support',entity_id=sample.entity_id))
        return True

    def _update_supports(self):
        groups={}
        for obj in self.manager.objects:groups.setdefault((obj.owner,obj.entity_id),[]).append(obj)
        # A finite graph can cascade only once per entity. Cycles cannot loop.
        for _ in range(len(groups)+1):
            changed=False
            for key,objects in groups.items():
                spec=_object_definition(objects[0]);collapse=spec.get('collapse_on',())
                failed={o.object_id for o in objects if o.part_id in collapse and o.damage_model.depleted}
                if failed-self._collapsed:
                    self._collapsed.update(failed);changed=self._fall_entity(objects) or changed
                supports=self.support_links.get(key[1],())
                if supports and any((p:=self.manager.get(oid)) is None or p.owner==key[0] and (p.damage_model.depleted or p.metadata.get('prop_released')) for oid in supports):
                    changed=self._fall_entity(objects) or changed
            if not changed:break

    def update(self,dt):
        """Advance opted-in reactions only after the game's protected window."""
        self.flush();self.physics.update(dt)
        if self.strike_targets:self._strikes()
        if self.supports_enabled:self._restore_supported()

    def enable_strikes(self,entity_ids):
        """Opt-in mechanic: a falling whole prop (compound body) damages the first part of these entities it
        passes through, once per body and entity, as environment damage (never a shot). Games price it."""
        self.strike_targets=set(entity_ids)

    def _part_box(self,obj):
        """World AABB (m) of an intact part, from registered intact geometry and its current pose."""
        spec=_object_definition(obj);frags=self.intact_geometry.get((spec.get('model_3d'),obj.part_id))
        if not frags:return None
        meta=obj.metadata;pose=meta.get('prop_transform')
        cached=self._box_cache.get(obj.object_id)
        if cached is not None and cached[0] is pose:return cached[1]     # pose lists are replaced, never mutated
        if pose is not None:m=np.asarray(pose);rot=m[:3,:3];t=m[:3,3]
        else:
            a=meta.get('prop_heading',0.)*.5;rot=rotation_matrix((math.cos(a),0.,math.sin(a),0.))*meta['prop_scale'];t=_origin(obj)
        signs=np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)],dtype=float)
        pts=np.concatenate([np.asarray(f['position'])+signs*np.asarray(f['half_extents']) for f in frags])@rot.T+t
        box=(pts.min(0),pts.max(0));self._box_cache[obj.object_id]=(pose,box);return box

    def _strikes(self):
        movers=[b for b in self.physics.bodies.values() if b.metadata.get('compound') and not b.sleeping
                and -float(b.velocity[1])>=STRIKE_MIN_SPEED]
        if not movers:return
        targets=[]
        for obj in self.manager.objects:
            if obj.entity_id not in self.strike_targets or not obj.active or obj.damage_model is None:continue
            if obj.damage_model.depleted or obj.metadata.get('prop_released'):continue
            box=self._part_box(obj)
            if box is not None:targets.append((obj,box))
        struck=False
        for b in movers:
            pts=b.corners();lo,hi=pts.min(0),pts.max(0);source=b.metadata.get('instance_id');parts={}
            for obj,box in targets:
                if obj.entity_id==source or (b.body_id,obj.entity_id) in self._struck:continue
                if (lo<box[1]-.005).all() and (hi>box[0]+.005).all():parts.setdefault(obj.entity_id,[]).append((box,obj))
            for entity,hits in parts.items():
                # The falling thing meets the highest part first (glass before the water it holds).
                box,obj=max(hits,key=lambda h:(round(float(h[0][1][1]),2),obj_material(h[1])=='glass'))
                self._struck.add((b.body_id,entity))
                if obj.damage_model.depleted:continue          # already broken by another falling thing
                speed=float(np.linalg.norm(b.velocity))
                amount=min(STRIKE_MAX,b.metadata.get('strike_mass',1.)*speed*b.metadata.get('strike_hardness',.6)*STRIKE_SCALE)
                self.manager.apply_environment_damage(obj.object_id,amount,cause='falling_object')
                self.manager._emit(obj,'prop.struck',payload=dict(entity_id=entity,by=source,speed=speed,amount=amount))
                struck=True
        if struck:self.flush()

    def _restore_supported(self):
        for body in list(self.physics.bodies.values()):
            if not body.metadata.get('restorable'):continue
            impact=body.metadata.get('impact_break') and body.metadata.get('contact_impact_speed',0.)>=1.2
            if not impact and not body.sleeping:
                points=body.corners();ceiling=float(points[:,1].max())+.004
                gap=float((points[:,1]-self.physics.heights(body,points,ceiling)).min())
                if not (-.003<=gap<=.008 and np.linalg.norm(body.velocity)<.05 and np.linalg.norm(body.angular_velocity)<.35):continue
            rot=rotation_matrix(body.orientation);scale=body.metadata['scale'];root=np.eye(4)
            root[:3,:3]=rot*scale;root[:3,3]=body.position-rot@(np.asarray(body.metadata['root_center'])*scale)
            objects=[self.manager.get(oid) for oid in body.metadata['restore_ids']]
            for obj in objects:
                if obj is None or obj.removed:continue
                obj.metadata['prop_transform']=root.tolist();obj.metadata.pop('prop_released',None)
                obj.active=not obj.damage_model.depleted
                if obj.world:obj.world=replace(obj.world,world_x_m=float(root[0,3]),world_y_m=float(root[1,3]),world_z_m=float(root[2,3]))
            self.physics.bodies.pop(body.body_id,None)
            if impact:
                for obj in objects:
                    if obj is not None:self.manager.apply_environment_damage(obj.object_id,1000.,cause='fall_impact')
                self.flush()

    def _base_metadata(self,obj):
        return dict(instance_id=obj.entity_id,owner=obj.owner,prop_kind=obj.metadata['prop_kind'],
                    object_id=obj.object_id,origin=_origin(obj).tolist(),scale=obj.metadata['prop_scale'],
                    geometry=list(obj.geometry.aabb),tint=obj.metadata.get('prop_tint'),heading=obj.metadata.get('prop_heading',0.),view=obj.metadata.get('prop_view','default'),screen_projection=obj.metadata.get('prop_screen_projection'),root_matrix=obj.metadata.get('prop_transform'))

    def _orient_body(self,body,meta,origin):
        """Rotate an instance's debris about its world origin, in metre space."""
        if meta.get('root_matrix') is not None:
            matrix=np.asarray(meta['root_matrix']);scale=meta['scale'];rot=matrix[:3,:3]/scale
            body.position=matrix[:3,:3]@((body.position-origin)/scale)+matrix[:3,3]
            body.orientation=quaternion_product(rotation_quaternion(rot),body.orientation)
            body.velocity=rot@body.velocity;body.angular_velocity=rot@body.angular_velocity
            return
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
        if part.get('animation')=='swim':
            fragments=[]
            for i,source in enumerate(part['fragments']):
                offset,flip=_swim_pose(i,obj.metadata.get('prop_animation_frame',0))
                f={**source,'position':(np.asarray(source['position'])+offset).tolist(),'mirror_x':flip}
                if flip:
                    w,x,y,z=source['orientation'];f['orientation']=[-y,z,w,-x]
                fragments.append(f)
        cluster_size=max(1,int(part.get('shard_cluster_size',3 if part['material'] in ('glass','ceramic') else 1)))
        for index,start in enumerate(range(0,len(fragments),cluster_size)):
            group=fragments[start:start+cluster_size]
            velocity=rng.uniform(-.18,.18,3);velocity[1]=.12
            if spec['parts'][obj.part_id]['material']=='metal':velocity*=4.;velocity[1]=.8
            angular=rng.uniform(-2.5,2.5,3)
            if spec['parts'][obj.part_id]['material']=='metal':angular*=2.
            if part.get('settle_on_damage'):
                velocity=np.zeros(3);angular=np.zeros(3)
            if part.get('debris_motion')=='water_drop':velocity=np.array((rng.uniform(-.25,.25),.02,.40));angular=np.zeros(3)
            if len(group)==1:
                f=group[0];center=np.array(f['position']);half=np.array(f['half_extents'])
                orientation=np.array(f['orientation']);components=[dict(f,offset=[0,0,0],rest_orientation=f['orientation'])]
                if f.get('support_points'):
                    points=np.asarray(f['support_points']);com=points.mean(0)
                    center+=rotation_matrix(orientation)@com
                    half=np.maximum(abs(points-com).max(0),.001)
                    components[0]['offset']=(-com).tolist()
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
                metadata={**meta,'components':components,'compound':len(group)>1,
                          'motion':part.get('debris_motion'),'motion_started':self.physics.elapsed})
            contacts=[]
            for f in group:
                if not f.get('support_points'):contacts=[];break
                points=np.asarray(f['support_points'])
                if len(group)>1:points=points@rotation_matrix(f['orientation']).T+np.array(f['position'])-center
                else:points=points+np.asarray(components[0]['offset'])
                contacts.extend(points*scale)
            if contacts:
                body.set_contact_points(contacts)
            self._orient_body(body,meta,origin);self.physics.add(body)
        obj.metadata['prop_released']=True

    def _compound(self,objects,spec,*,restorable=False):
        sample=objects[0];meta=self._base_metadata(sample);scale=meta['scale'];fragments=[]
        for obj in objects:
            part=spec['parts'][obj.part_id]
            fragments.extend(self.intact_geometry.get((spec.get('model_3d'),obj.part_id),part.get('intact_fragments',part['fragments'])) if restorable else part['fragments'])
        corners=[]
        for f in fragments:
            half=np.array(f['half_extents']);rot=rotation_matrix(f['orientation']);center=np.array(f['position'])
            corners.extend(np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)])*half@rot.T+center)
        corners=np.array(corners);center=(corners.min(0)+corners.max(0))*.5;half=(corners.max(0)-corners.min(0))*.5
        components=[dict(f,offset=(np.array(f['position'])-center).tolist(),rest_orientation=f['orientation']) for f in fragments]
        body=DebrisBody(sample.entity_id+':attached',np.array(meta['origin'])+center*scale,half*scale,
            velocity=np.array((.12,0.,.08)) if restorable else np.array((.18,.25,.3)),
            angular_velocity=np.array((-.65,.15,.8)) if restorable else np.array((-4.,.8,3.5)),
            mass=max(.2,sum(float(spec['parts'][o.part_id].get('mass_kg',1.)) for o in objects)) if restorable else .2,restitution=.02,
            metadata={**meta,'components':components,'compound':True,'restorable':restorable,
                'strike_mass':sum(float(spec['parts'][o.part_id].get('mass_kg',1.)) for o in objects),
                'strike_hardness':max(STRIKE_HARDNESS.get(spec['parts'][o.part_id].get('material'),.6) for o in objects),
                'restore_ids':[o.object_id for o in objects] if restorable else [],'root_center':center.tolist(),
                'impact_break':restorable and not spec.get('furniture') and any(spec['parts'][o.part_id]['material'] in ('glass','ceramic') for o in objects)})
        if all(f.get('support_points') for f in fragments):
            body.set_contact_points(np.concatenate([
                (np.asarray(f['support_points'])@rotation_matrix(f['orientation']).T+np.array(f['position'])-center)*scale for f in fragments]))
        self._orient_body(body,meta,np.array(meta['origin']));self.physics.add(body)
        for obj in objects:obj.active=False;obj.metadata['prop_released']=True
        return body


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

def prepare_prop_images(kind,tint=None,view='default'):
    tint=tuple(tint) if tint else None
    for p in _definition(kind,view)['parts'].values():
        _image(p['sprite'],tint)
        for f in p['fragments']:_image(f['sprite'],tint)

def _swim_pose(index,frame):
    phase=frame/30.*math.tau/4+index*2.1
    return np.array((.055*math.sin(phase),.009*math.sin(phase*2),0.)),math.cos(phase)<0

def _swimming_part(image,part,spec,frame):
    """Animate authored fish fragments inside the glass, in local metre space."""
    import pygame
    result=pygame.Surface(image.get_size(),pygame.SRCALPHA)
    depth=np.full((image.get_height(),image.get_width()),np.inf,dtype='f4')
    ppm=spec['render_size'][0]/spec['projection']['span_m'];crop=spec['crop']
    right=np.asarray(spec['projection']['right']);up=np.asarray(spec['projection']['up']);back=np.cross(right,up)
    for i,f in enumerate(part['fragments']):
        offset,flip=_swim_pose(i,frame)
        center=np.array(f['pixel_center'])*spec['render_size']-crop[:2]
        center+=np.array((offset@right,-offset@up))*ppm
        sprite=_image(f['sprite'])
        if flip:sprite=pygame.transform.flip(sprite,True,False)
        rect=sprite.get_rect(center=tuple(np.rint(center).astype(int)));result.blit(sprite,rect)
        clipped=rect.clip(result.get_rect())
        if clipped.width and clipped.height:
            alpha=pygame.surfarray.array_alpha(sprite).T
            cut=alpha[clipped.y-rect.y:clipped.bottom-rect.y,clipped.x-rect.x:clipped.right-rect.x]>0
            block=depth[clipped.y:clipped.bottom,clipped.x:clipped.right]
            block[cut]=-float((np.asarray(f['position'])+offset)@back)
    return result,depth

@lru_cache(maxsize=256)
def _visible_shapes(kind,view,states,animation_frame=0):
    import pygame
    spec=_definition(kind,view);occupied=None;result={};records=[]
    with_depth=all(p.get('depth_map') for p in spec['parts'].values())
    for name,damaged,released in states:
        p=spec['parts'][name];image=_image(p.get('damaged_sprite',p['sprite']) if damaged else p['sprite'])
        alpha=pygame.surfarray.array_alpha(image).T
        depth=None
        if with_depth:
            path=p.get('damaged_depth_map',p['depth_map']) if damaged else p['depth_map']
            depth=_part_depth(path).copy()
            # AA boundary pixels can touch a triangle without containing its
            # centre. Extend depth only to the already-rendered occupied edge.
            import cv2
            edge=(alpha>=(8 if p['material']=='glass' else 128))&~np.isfinite(depth)
            if edge.any():depth[edge]=cv2.erode(depth,np.ones((3,3),'uint8'))[edge]
            if p.get('animation')=='swim' and not released:
                image,depth=_swimming_part(image,p,spec,animation_frame)
                alpha=pygame.surfarray.array_alpha(image).T
        records.append((name,image,alpha,depth,released))
    if with_depth:
        for i,(name,image,alpha,depth,released) in enumerate(records):
            visible=alpha>=(8 if spec['parts'][name]['material']=='glass' else 128);draw_mask=alpha>0
            if released:visible[:]=False;draw_mask[:]=False
            else:
                for j,(other_name,_,other,z,other_released) in enumerate(records):
                    if i==j or other_released:continue
                    with np.errstate(invalid='ignore'):
                        nearer=(z<depth-1e-6)|((abs(z-depth)<=1e-6)&(j>i))
                    threshold=8 if spec['parts'][other_name]['material']=='glass' else 128
                    visible&=~(nearer&(other>=threshold));draw_mask&=~(nearer&(other>=254))
            result[name]=dict(shape=_mask_shape(visible) if spec['parts'][name].get('selectable',True) else None,image=None)
        # Composite at each pixel's actual mesh depth, including transparent
        # foreground glass. A global part-order cannot represent all views.
        depths=np.stack([r[3] for r in records]);order=np.argsort(depths,axis=0)
        colors=np.stack([pygame.surfarray.array3d(r[1]).transpose(1,0,2) for r in records]).astype('f4')/255.
        alphas=np.stack([r[2] if not r[4] else np.zeros_like(r[2]) for r in records]).astype('f4')/255.
        h,w=alphas.shape[1:];yy,xx=np.mgrid[:h,:w];rgb=np.zeros((h,w,3),'f4');a=np.zeros((h,w),'f4')
        for rank in range(len(records)-1,-1,-1):
            indices=order[rank];front=alphas[indices,yy,xx]
            rgb=colors[indices,yy,xx]*front[:,:,None]+rgb*(1-front[:,:,None]);a=front+a*(1-front)
        rgba=np.zeros((h,w,4),'uint8');rgba[:,:,:3]=np.clip(rgb/np.maximum(a[:,:,None],1e-8)*255,0,255);rgba[:,:,3]=np.clip(a*255,0,255)
        result['_composite']=pygame.image.frombuffer(rgba.tobytes(),(w,h),'RGBA').copy()
        return result
    for name,damaged,released in reversed(states):
        part=spec['parts'][name]
        image=_image(part.get('damaged_sprite',part['sprite']) if damaged else part['sprite'])
        alpha=pygame.surfarray.array_alpha(image).T>=128
        if occupied is None:occupied=np.zeros_like(alpha)
        if released:result[name]=dict(shape=None,image=None);continue
        visible=alpha&~occupied;occupied|=alpha
        result[name]=_visible_part(image,visible,np.ones_like(visible))
    return result

@lru_cache(maxsize=256)
def _part_depth(path):
    with np.load(ASSET_ROOT/path) as data:depth=data['depth'].copy()
    depth.setflags(write=False);return depth

def _visible_part(image,mask,draw_mask):
    import pygame
    shape=_mask_shape(mask)
    rendered=image.copy();alpha=pygame.surfarray.pixels_alpha(rendered);alpha[~draw_mask.T]=0;del alpha
    return dict(shape=shape,image=rendered)

def _mask_shape(mask):
    polygons=mask_polygons(mask)
    if len(polygons)>MAX_UNION_PARTS:raise ValueError(f'too many visible shape components: {len(polygons)}')
    shapes=[HitShapeSpec.polygon(tuple((x/mask.shape[1],y/mask.shape[0]) for x,y in p)) for p in polygons]
    return shapes[0] if len(shapes)==1 else HitShapeSpec.union(*shapes) if shapes else None

def refresh_prop_visible_shapes(objects):
    """2D-only foreground occupancy matching draw_prop_parts' actual order.

    Call outside protected queries. A hidden intact part remains ACTIVE and can
    be revealed later; it simply has no currently visible selectable pixels.
    Frozen old shapes are immutable snapshots. 3D games use their mesh rays.
    """
    groups={}
    for obj in objects:groups.setdefault((obj.owner,obj.entity_id),[]).append(obj)
    for parts in groups.values():
        parts.sort(key=lambda o:(o.z_index,o.object_id));sample=parts[0]
        states=tuple((o.part_id,bool(o.damage_model.depleted),bool(o.metadata.get('prop_released'))) for o in parts)
        shapes=_visible_shapes(sample.metadata['prop_kind'],sample.metadata.get('prop_view','default'),states,sample.metadata.get('prop_animation_frame',0))
        for obj in parts:
            shape=shapes[obj.part_id]['shape']
            obj.hit_shape=replace(shape,touch_radius=obj.metadata.get('prop_touch_radius',0.)) if shape is not None else None
            obj.metadata['prop_visible_render']=True

def draw_prop_parts(surface,objects):
    import pygame
    objects=tuple(objects)
    clipped={};groups={}
    for obj in objects:
        if obj.metadata.get('prop_visible_render'):groups.setdefault((obj.owner,obj.entity_id),[]).append(obj)
    for parts in groups.values():
        parts.sort(key=lambda o:(o.z_index,o.object_id));sample=parts[0]
        states=tuple((o.part_id,bool(o.damage_model.depleted),bool(o.metadata.get('prop_released'))) for o in parts)
        images=_visible_shapes(sample.metadata['prop_kind'],sample.metadata.get('prop_view','default'),states,sample.metadata.get('prop_animation_frame',0))
        if '_composite' in images:
            first=next((o.object_id for o in parts if o.visible and not o.metadata.get('prop_released')),None)
            clipped.update({o.object_id:images['_composite'] if o.object_id==first else None for o in parts})
        else:clipped.update({o.object_id:images[o.part_id]['image'] for o in parts})
    # A 2D presentation of the same per-instance light state used by 3D games.
    # The game's frozen-frame/query gate remains responsible for display timing.
    for light in active_prop_lights(objects):
        obj=next(o for o in objects if o.entity_id==light['instance_id'] and o.part_id==light['part'])
        spec=_object_definition(obj);projection=spec['projection'];g=obj.geometry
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
        part=_object_definition(obj)['parts'][obj.part_id]
        sprite=part.get('damaged_sprite',obj.metadata['prop_sprite']) if obj.damage_model.depleted else obj.metadata['prop_sprite']
        image=_image(sprite,tuple(tint) if tint else None)
        if obj.object_id in clipped:image=clipped[obj.object_id]
        if image is None:continue
        image=pygame.transform.smoothscale(image,(max(1,round(g.width)),max(1,round(g.height))))
        surface.blit(image,(round(g.x),round(g.y)))
    # Exact shot positions, per instance. Apply only after flush(), never while
    # collecting a frozen reference/shot window. These are surface scars, not
    # detector evidence or new hit coordinates.
    for obj in objects:
        if not obj.visible or obj.metadata.get('prop_released'):continue
        g=obj.geometry;material=_object_definition(obj)['parts'][obj.part_id]['material']
        for u,v in obj.metadata.get('prop_impacts',()):
            x=round(g.x+u*g.width);y=round(g.y+v*g.height)
            radius=max(1,min(3,round(g.width*.013)))
            pygame.draw.circle(surface,(145,139,123),(x,y),radius+1)
            pygame.draw.circle(surface,(32,35,34),(x,y),radius)
            if material in ('wood','glass','ceramic'):
                for a in (.35,2.1,3.8,5.2):
                    end=(round(x+math.cos(a)*(radius+4)),round(y+math.sin(a)*(radius+5)))
                    pygame.draw.line(surface,(80,80,74),(x,y),end,1)

@lru_cache(maxsize=16)
def _glow(radius,color):
    import pygame
    image=pygame.Surface((radius*2+2,radius*2+2),pygame.SRCALPHA)
    for r in range(radius,0,-max(1,radius//32)):
        alpha=round(36*(1-r/radius)**2)
        pygame.draw.circle(image,(*color,alpha),(radius+1,radius+1),r)
    return image

def draw_prop_preview(surface,kind,rect,tint=None,view='default'):
    import pygame
    tint=tuple(tint) if tint else None
    for part in sorted(_definition(kind,view)['parts'].values(),key=lambda p:p['layer']):
        image=_image(part['sprite'],tint)
        surface.blit(pygame.transform.smoothscale(image,(max(1,rect.width),max(1,rect.height))),rect.topleft)

def fragment_transforms(body):
    """Mesh-node transforms for any 3D renderer, from the SAME physics bodies."""
    rot=rotation_matrix(body.orientation);scale=body.metadata['scale']
    for f in body.metadata['components']:
        if 'rest_matrix' in f:
            root=np.eye(4);root[:3,:3]=rot*scale
            center=np.array(f['position'])-np.array(f['offset'])
            root[:3,3]=body.position-rot@(center*scale)
            yield f['node'],root@np.asarray(f['rest_matrix'])
            continue
        local_rot=rotation_matrix(f['rest_orientation']) if body.metadata.get('compound') else np.eye(3)
        rotation=rot@np.diag(body.metadata.get('deformation_scale',(1.,1.,1.)))@local_rot
        center=body.position+rot@(np.array(f['offset'])*scale)
        matrix=np.eye(4);matrix[:3,:3]=rotation*scale
        matrix[:3,3]=center-rotation@(np.array(f['center_local'])*scale)
        yield f['node'],matrix

@lru_cache(maxsize=2048)
def _fragment_record(kind,view,node):
    for part in _definition(kind,view)['parts'].values():
        for f in part['fragments']:
            if f['node']==node:return f
    return None

@lru_cache(maxsize=2048)
def _fragment_axes(kind,view,node):
    f=_fragment_record(kind,view,node)
    points=np.asarray(f.get('support_points',())) if f else ()
    if len(points)<3:return None
    _,values,axes=np.linalg.svd(points-points.mean(0),full_matrices=False)
    # Flat glass, panels and thin fish use their real mesh plane. A bulky
    # object keeps its volume-oriented sprite presentation.
    if values[-1]>.30*values[0]:return None
    return axes[:2].T

def _warp_debris_sprite(sprite,transform):
    import pygame
    import cv2
    u,s,v=np.linalg.svd(transform);transform=u@np.diag(np.maximum(s,.015))@v
    w,h=sprite.get_size();corners=np.array([[-w/2,-h/2],[w/2,-h/2],[w/2,h/2],[-w/2,h/2]])@transform.T
    extent=np.maximum(1,np.ceil(np.max(abs(corners),axis=0)*2).astype(int))
    affine=np.column_stack((transform,extent/2-transform@np.array((w/2,h/2))))
    pixels=np.frombuffer(pygame.image.tobytes(sprite,'RGBA'),dtype='uint8').reshape(h,w,4).astype('f4')/255.
    pixels[:,:,:3]*=pixels[:,:,3,None]
    warped=cv2.warpAffine(pixels,affine,tuple(extent),flags=cv2.INTER_LINEAR)
    warped[:,:,:3]/=np.maximum(warped[:,:,3,None],1e-8)
    rgba=np.clip(warped*255,0,255).astype('uint8')
    return pygame.image.frombuffer(rgba.tobytes(),tuple(extent),'RGBA').copy()

def draw_prop_debris(surface,physics,*,occlusion_depth=None):
    import pygame
    for body in physics.bodies.values():
        meta=body.metadata
        if 'prop_kind' not in meta:continue
        spec=_definition(meta['prop_kind'],meta.get('view','default'));projection=spec['projection'];right=np.array(projection['right']);up=np.array(projection['up'])
        origin=np.array(meta['origin']);scale=meta['scale'];g=meta['geometry'];crop=spec['crop'];size=spec['render_size']
        ppm=size[0]/projection['span_m'];root=np.array(projection['center']);rot=rotation_matrix(body.orientation)
        tint=tuple(meta['tint']) if meta.get('tint') else None
        for f in meta['components']:
            center=body.position+rot@(np.array(f['offset'])*scale)
            local=(center-origin)/scale;delta=local-root
            pixel=np.array((size[0]*.5+delta@right*ppm,size[1]*.5-delta@up*ppm))
            x=g[0]+(pixel[0]-crop[0])/crop[2]*g[2];y=g[1]+(pixel[1]-crop[1])/crop[3]*g[3]
            sprite=_image(f['sprite'],tint)
            if f.get('mirror_x'):sprite=pygame.transform.flip(sprite,True,False)
            sx=g[2]/crop[2];sy=g[3]/crop[3]
            screen=meta.get('screen_projection')
            if screen:
                delta=center-np.asarray(screen['eye']);depth=float(delta@screen['forward'])
                if depth<=.1:continue
                x=screen['center'][0]+float(delta@screen['right'])*screen['focal'][0]/depth
                y=screen['center'][1]-float(delta@screen['up'])*screen['focal'][1]/depth
                sx=screen['focal'][0]/depth*scale/ppm;sy=screen['focal'][1]/depth*scale/ppm
            if meta.get('deformation_scale'):
                sx*=meta['deformation_scale'][0];sy*=meta['deformation_scale'][1]
            sprite=pygame.transform.smoothscale(sprite,(max(1,round(sprite.get_width()*sx)),max(1,round(sprite.get_height()*sy))))
            initial=rotation_matrix(f['rest_orientation'])
            turn=rot if meta.get('compound') else rot@initial.T
            axes=_fragment_axes(meta['prop_kind'],meta.get('view','default'),f['node'])
            if axes is not None:
                source_basis=np.stack((right,-up))@initial@axes
                # An edge-on source contains too few pixels to rotate fairly.
                # Reuse a better authored view of the SAME fragment/GLB node.
                if np.linalg.cond(source_basis)>20:
                    for alternative in _definition(meta['prop_kind']).get('views',{}):
                        record=_fragment_record(meta['prop_kind'],alternative,f['node'])
                        if record is None:continue
                        ap=_definition(meta['prop_kind'],alternative)['projection']
                        candidate=np.stack((ap['right'],-np.asarray(ap['up'])))@initial@axes
                        if np.linalg.cond(candidate)<np.linalg.cond(source_basis):
                            source_basis=candidate;sprite=_image(record['sprite'],tint)
                            if f.get('mirror_x'):sprite=pygame.transform.flip(sprite,True,False)
                            sprite=pygame.transform.smoothscale(sprite,(max(1,round(sprite.get_width()*sx)),max(1,round(sprite.get_height()*sy))))
                if np.linalg.cond(source_basis)<20:
                    current=rot@initial if meta.get('compound') else rot
                    target_basis=np.stack((right,-up))@current@axes
                    stretch=np.diag((sx,sy))
                    transform=stretch@target_basis@np.linalg.inv(source_basis)@np.linalg.inv(stretch)
                    sprite=_warp_debris_sprite(sprite,transform)
                else:
                    direction=turn@up;sprite=pygame.transform.rotate(sprite,-math.degrees(math.atan2(direction@right,direction@up)))
            else:
                direction=turn@up;sprite=pygame.transform.rotate(sprite,-math.degrees(math.atan2(direction@right,direction@up)))
            rect=sprite.get_rect(center=(round(x),round(y)))
            if occlusion_depth is not None and screen:
                # Fragment sprites are already a presentation approximation.
                # Compare their projected centre depth with fixed scenery so
                # rear debris does not paint across a foreground table/sofa.
                clipped=rect.clip(surface.get_rect())
                if clipped.width and clipped.height:
                    hidden=occlusion_depth[clipped.y:clipped.bottom,clipped.x:clipped.right]+.02<depth
                    sprite=sprite.copy();alpha=pygame.surfarray.pixels_alpha(sprite)
                    patch=alpha[clipped.x-rect.x:clipped.right-rect.x,clipped.y-rect.y:clipped.bottom-rect.y]
                    patch[hidden.T]=0;del patch,alpha
            surface.blit(sprite,rect)
