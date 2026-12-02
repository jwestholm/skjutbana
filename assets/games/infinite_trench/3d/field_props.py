"""Trench presentation of shared engine props, with shot-frozen mesh picking.

No camera/detector authority. All damage uses the existing ObjectManager; all
falling pieces use the engine DebrisPhysics and its shared 2D/3D transforms.
"""
from pathlib import Path
from dataclasses import dataclass
from types import SimpleNamespace as S
import io
import sys
import math
import numpy as np
from PIL import Image

REPO=Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:sys.path.insert(0,str(REPO))
from src.engine.game_objects import ObjectManager,ObjectGeometry,WorldPlacement
from src.engine.game_objects.props import (ASSET_ROOT,spawn_prop,prop_definition,
    PropEffects,fragment_transforms,active_prop_lights)
from src.engine.game_objects.physics import DebrisPhysics,rotation_matrix
from gltf_actor import GLBDocument,_compose,_mat_from_gltf
from shot_geometry import WorldShotMesh,trace_world,cover_name

VERT='''#version 330
uniform mat4 vp,model;
in vec3 position,normal; in vec2 uv;
out vec3 wp,wn; out vec2 texcoord;
void main(){vec4 p=model*vec4(position,1);wp=p.xyz;
wn=normalize(transpose(inverse(mat3(model)))*normal);texcoord=uv;gl_Position=vp*p;}
'''
FRAG='''#version 330
uniform sampler2D albedo;uniform vec4 color;
uniform vec3 emission;
uniform vec3 eye;uniform float fog_strength;
uniform int lamp_count;uniform vec3 lamp_positions[8];
in vec3 wp,wn;in vec2 texcoord;out vec4 frag;
void main(){vec4 c=texture(albedo,texcoord)*color;if(c.a<.005)discard;
float sky=.35+.25*max(wn.y,0.);float sun=max(dot(normalize(wn),normalize(vec3(.35,.25,.93))),0.);
vec3 light=vec3(sky+.33*sun);
for(int i=0;i<lamp_count;i++){vec3 d=lamp_positions[i]-wp;float r=length(d);
light+=vec3(1,.56,.24)*max(dot(normalize(wn),normalize(d)),.15)*1.5/(1.+r*r*2.);}
float f=1.-exp(-length(wp-eye)*.012*fog_strength);
frag=vec4(mix(c.rgb*light+emission,vec3(.24,.29,.32),clamp(f,0.,.88)),c.a);}
'''

def projected_prop_regions(frame):
    """Conservative SEARCH circles only; exact damage still uses 3D triangles."""
    result=[];vp=np.asarray(frame.view_projection)
    for part in getattr(frame,'prop_parts',()):
        snap=part.snapshot
        if not snap or snap['lifecycle']!='active':continue
        mesh=part.mesh
        xyz=np.concatenate((mesh.p0,mesh.p0+mesh.edge1,mesh.p0+mesh.edge2))
        clip=np.column_stack((xyz,np.ones(len(xyz))))@vp.T
        clip=clip[clip[:,3]>.01]
        if not len(clip):continue
        ndc=clip[:,:2]/clip[:,3,None]
        lo=ndc.min(0);hi=ndc.max(0)
        if np.any(lo>1) or np.any(hi<-1):continue
        lo=np.maximum(lo,-1);hi=np.minimum(hi,1)
        x0=(lo[0]+1)*frame.width/2-.5;x1=(hi[0]+1)*frame.width/2-.5
        y0=(1-hi[1])*frame.height/2-.5;y1=(1-lo[1])*frame.height/2-.5
        result.append(dict(instance_id=snap['entity_id'],part_id=snap['part_id'],
                           x=float((x0+x1)/2),y=float((y0+y1)/2),r=float(math.hypot(x1-x0,y1-y0)/2)))
    return result

def scene_shot_outcome(frame,xy,source,*,enemy=None,prop=None):
    """Preserve a spatial scene result separately from enemy scoring."""
    result=dict(schema='trench-scene-hit-1',kind='unresolved',source=source,
                game_xy=None if xy is None else [float(v) for v in xy])
    if frame is None or xy is None:return result
    if enemy is not None:
        return dict(result,kind='enemy',enemy_id=enemy[0],part_id=enemy[1])
    from enemy_system import ray_from_screen
    origin,direction=ray_from_screen(*xy,frame.width,frame.height,frame.view_projection)
    impact=trace_world(origin,direction,90.,getattr(frame,'world_shot_meshes',()))
    if impact is None:return dict(result,kind='miss')
    point=[float(origin[i]+direction[i]*impact.distance) for i in range(3)]
    for part in getattr(frame,'prop_parts',()):
        if part.snapshot is None:continue
        hit=part.mesh.first_hit(origin,direction,90.)
        if hit and abs(hit.distance-impact.distance)<.0005:
            snap=part.snapshot
            return dict(result,kind='prop',instance_id=snap['entity_id'],part_id=snap['part_id'],
                prop_kind=snap['metadata']['prop_kind'],world_xyz=point,damage_applied=prop is not None,
                state=prop.state if prop is not None else snap['state'])
    return dict(result,kind='background',world_xyz=point,material=cover_name(impact.layer))

@dataclass(frozen=True)
class FrozenPropPart:
    object_id:str
    snapshot:dict | None
    mesh:WorldShotMesh

class PropModel:
    """GPU geometry and immutable exact triangles, shared by all instances."""
    def __init__(self,ctx,program,path,*,load_pbr=False):
        doc=GLBDocument(path);gl=doc.json;nodes=gl['nodes'];parents={}
        for i,n in enumerate(nodes):
            for child in n.get('children',[]):parents[child]=i
        matrices={}
        def matrix(i):
            if i not in matrices:
                n=nodes[i];local=(_mat_from_gltf(n['matrix']) if 'matrix' in n else
                    _compose(n.get('translation',(0,0,0)),n.get('rotation',(0,0,0,1)),n.get('scale',(1,1,1))))
                matrices[i]=matrix(parents[i])@local if i in parents else local
            return matrices[i]
        textures={};self.draws=[];self.triangles={};self.node_part={};self.rest={};self.resources=[];self.surface_materials={};self.surface_maps={}
        def texture(info):
            if not info or info.get('texCoord',0)!=0:
                return None  # Geometry currently supplies TEXCOORD_0 only.
            index=info['index']
            if index not in textures:
                im=Image.open(io.BytesIO(doc.image_bytes(gl['textures'][index]['source']))).convert('RGBA')
                tex=ctx.texture(im.size,4,im.tobytes());tex.build_mipmaps()
                textures[index]=tex;self.resources.append(tex)
            return textures[index]
        for ni,n in enumerate(nodes):
            if 'mesh' not in n:continue
            name=n['name'];part=n.get('extras',{}).get('prop_part')
            if not part:continue
            self.node_part[name]=part;self.rest[name]=matrix(ni)
            for p in gl['meshes'][n['mesh']]['primitives']:
                a=p['attributes'];pos=doc.accessor(a['POSITION']).astype('f4')
                normal=doc.accessor(a['NORMAL']).astype('f4')
                uv=doc.accessor(a['TEXCOORD_0']).astype('f4') if 'TEXCOORD_0' in a else np.zeros((len(pos),2),'f4')
                indices=doc.accessor(p['indices']).astype('u4') if 'indices' in p else np.arange(len(pos),dtype='u4')
                material=gl.get('materials',[])[p['material']] if 'material' in p else {}
                pbr=material.get('pbrMetallicRoughness',{});color=tuple(pbr.get('baseColorFactor',(1,1,1,1)))
                emission=np.asarray(material.get('emissiveFactor',(0,0,0)))*material.get('extensions',{}).get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1.)
                image_index=pbr.get('baseColorTexture',{}).get('index')
                if image_index not in textures:
                    im=(Image.open(io.BytesIO(doc.image_bytes(gl['textures'][image_index]['source']))).convert('RGBA')
                        if image_index is not None else Image.new('RGBA',(1,1),'white'))
                    tex=ctx.texture(im.size,4,im.tobytes());tex.build_mipmaps();textures[image_index]=tex;self.resources.append(tex)
                vb=ctx.buffer(np.column_stack((pos,normal,uv)).astype('f4').tobytes());ib=ctx.buffer(indices.tobytes())
                vao=ctx.vertex_array(program,[(vb,'3f 3f 2f','position','normal','uv')],ib)
                self.surface_materials[vao.glo]=(float(pbr.get('roughnessFactor',1.)),float(pbr.get('metallicFactor',1.)))
                if load_pbr:
                    self.surface_maps[vao.glo]=dict(
                        normal=texture(material.get('normalTexture')),
                        normal_scale=float(material.get('normalTexture',{}).get('scale',1.)),
                        mr=texture(pbr.get('metallicRoughnessTexture')),
                        ao=texture(material.get('occlusionTexture')),
                        ao_strength=float(material.get('occlusionTexture',{}).get('strength',1.)),
                        emissive=texture(material.get('emissiveTexture')),
                        albedo_srgb=image_index is not None,
                        alpha_mode={'OPAQUE':0,'MASK':1,'BLEND':2}.get(material.get('alphaMode','OPAQUE'),2),
                        alpha_cutoff=float(material.get('alphaCutoff',.5)) if material.get('alphaMode')=='MASK' else .005)
                self.resources.extend((vb,ib,vao));self.draws.append((name,part,vao,textures[image_index],color,tuple(emission)))
                self.triangles.setdefault(name,[]).append(pos[indices].reshape(-1,3,3))
        self.triangles={k:np.concatenate(v) for k,v in self.triangles.items()}

    def release(self):
        for r in reversed(self.resources):r.release()

class FieldProps:
    def __init__(self,ctx,layout):
        self.ctx=ctx;self.program=ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
        self.program['albedo']=0;self.models={};self.specs={};self.layout=layout;self.reset()

    def reset(self):
        if hasattr(self,'effects'):self.effects.close()
        if hasattr(self,'manager'):self.manager.clear()
        else:self.manager=ObjectManager()
        self.effects=PropEffects(self.manager,DebrisPhysics(self._floor))
        self.instances={};self.supports={};self.shot_serial=0;self.frozen_cache={}
        self.debris_cache={};self.dormant={};self.support_surfaces={}

    def _floor(self,x,z):
        # Explicit local support plane per item. Geometry/collisions between
        # pieces or trench walls are outside this engine solver's scope.
        if not self.supports:return 0.
        ground=min(self.supports.values(),key=lambda p:(x-p[0])**2+(z-p[2])**2)[1]
        for s in self.support_surfaces.values():
            if abs(x-s['center_x'])<=s['half_x'] and abs(z-s['center_z'])<=s['half_z']:
                ground=max(ground,s['surface_y'])
        return ground

    def _model(self,kind,damaged=False):
        key=(kind,damaged)
        if key not in self.models:
            d=self.specs.setdefault(kind,prop_definition(kind));path=d.get('damaged_model_3d') if damaged else d['model_3d']
            self.models[key]=PropModel(self.ctx,self.program,ASSET_ROOT/path)
        return self.models[key]

    def sync(self,start,end):
        # Infinite streaming must not accumulate active physics or static mesh
        # caches forever. Damage and dormant piece poses remain per instance.
        for key,body in list(self.effects.physics.bodies.items()):
            identity=body.metadata['instance_id']
            if not start<=float(identity.rsplit(':',1)[-1])<end:
                self.dormant.setdefault(identity,[]).append(body)
                del self.effects.physics.bodies[key]
        for key in list(self.frozen_cache):
            obj=self.manager.get(key[0])
            if obj is None or not start<=float(obj.entity_id.rsplit(':',1)[-1])<end:del self.frozen_cache[key]
        for identity,kind,origin,heading,scale,floor in self.layout(start,end):
            if identity in self.instances:
                for body in self.dormant.pop(identity,[]):self.effects.physics.add(body)
                continue
            self._model(kind)
            d=prop_definition(kind)
            if d.get('damaged_model_3d'):self._model(kind,True)
            parts=spawn_prop(self.manager,kind,identity,ObjectGeometry(0,0,1,1),owner='trench_props',
                world=WorldPlacement(world_x_m=origin[0],world_y_m=origin[1],world_z_m=origin[2]),scale=scale,heading=heading)
            self.instances[identity]=(kind,np.array(origin),heading,scale,parts)
            if isinstance(floor,dict):
                self.support_surfaces[identity]=dict(floor);floor=floor['ground_y']
            self.supports[identity]=(origin[0],floor,origin[2])

    def update(self,dt):self.effects.physics.update(dt)

    def _placements(self,start,end):
        for identity,(kind,origin,heading,scale,parts) in self.instances.items():
            # Route culling is separate from persistent state. Never reset an
            # item merely because the player moved beyond its chunk.
            route=float(identity.rsplit(':',1)[-1])
            if not start<=route<end:continue
            transform=np.eye(4);transform[:3,:3]=rotation_matrix((math.cos(heading/2),0,math.sin(heading/2),0))*scale
            transform[:3,3]=origin
            regular=self._model(kind);damaged=None
            for obj in parts:
                if obj.metadata.get('prop_released'):continue
                damaged_part=obj.damage_model.depleted and self.specs[kind]['parts'][obj.part_id].get('damaged_sprite')
                model=self._model(kind,True) if damaged_part else regular
                for name,p in model.node_part.items():
                    if p==obj.part_id:yield model,name,transform@model.rest[name],obj
        for body in self.effects.physics.bodies.values():
            instance=self.instances.get(body.metadata['instance_id'])
            if instance is None:continue
            route=float(body.metadata['instance_id'].rsplit(':',1)[-1])
            if not start<=route<end:continue
            for name,matrix in fragment_transforms(body):
                regular=self._model(body.metadata['prop_kind'])
                model=self._model(body.metadata['prop_kind'],True) if name not in regular.node_part else regular
                yield model,name,matrix,None

    def freeze(self,start,end):
        # Static placements are cached; immutable CPU meshes survive streaming
        # and later destruction. Released debris is visual-only for damage.
        grouped={}
        for model,name,matrix,obj in self._placements(start,end):
            if obj is None:continue
            key=(obj.object_id,obj.generation,obj.state)
            if key in self.frozen_cache:continue
            tri=model.triangles[name];world=tri@matrix[:3,:3].T+matrix[:3,3]
            grouped.setdefault(key,[]).append(world)
        for key,groups in grouped.items():
            obj=self.manager.get(key[0]);tri=np.concatenate(groups);vertices=np.zeros((tri.size//3,9),'f4')
            vertices[:,:3]=tri.reshape(-1,3)
            material=self.specs[obj.metadata['prop_kind']]['parts'][obj.part_id]['material']
            vertices[:,8]={'metal':10,'wood':18,'fabric':19,'glass':10,'plastic':10,'paper':18,'ceramic':10}[material]
            self.frozen_cache[key]=FrozenPropPart(obj.object_id,obj.object_snapshot_metadata(),WorldShotMesh(vertices))
        result=[]
        for identity,(_,_,_,_,parts) in self.instances.items():
            if not start<=float(identity.rsplit(':',1)[-1])<end:continue
            for obj in parts:
                if not obj.metadata.get('prop_released'):
                    p=self.frozen_cache.get((obj.object_id,obj.generation,obj.state))
                    if p:result.append(p)
        # A visible released part still occludes the fictional world. It has no
        # new damage target, but must not allow a shot through a fallen can.
        debris=[];cache_key=[]
        for body in self.effects.physics.bodies.values():
            if start<=float(body.metadata['instance_id'].rsplit(':',1)[-1])<end:
                cache_key.append((body.body_id,body.position.tobytes(),body.orientation.tobytes()))
                for name,matrix in fragment_transforms(body):
                    regular=self._model(body.metadata['prop_kind'])
                    model=self._model(body.metadata['prop_kind'],True) if name not in regular.node_part else regular
                    tri=model.triangles[name];debris.append((tri@matrix[:3,:3].T+matrix[:3,3]).reshape(-1,3))
        if debris:
            key=tuple(cache_key)
            if key not in self.debris_cache:
                coords=np.concatenate(debris);vertices=np.zeros((len(coords),9),'f4');vertices[:,:3]=coords;vertices[:,8]=10
                self.debris_cache={key:FrozenPropPart('',None,WorldShotMesh(vertices))}
            result.append(self.debris_cache[key])
        return tuple(result)

    def hit(self,x,y,frame,origin,direction):
        candidates=[]
        for p in frame.prop_parts:
            if p.snapshot is None:continue
            h=p.mesh.first_hit(origin,direction,90.)
            if h:candidates.append((h.distance,p,h))
        if not candidates:return None
        distance,p,hit=min(candidates,key=lambda v:v[0])
        # World occlusion includes the prop's own surface. Stop just before it;
        # a bank, another item or structural wall in front always wins.
        if any(m.first_hit(origin,direction,distance-.0005,target_epsilon=.0001) is not None for m in frame.world_shot_meshes):return None
        obj=self.manager.get(p.object_id)
        if obj is None or not obj.hittable or obj.generation!=p.snapshot['generation']:return None
        i=hit.triangle_index;mesh=p.mesh
        tri=np.array((mesh.p0[i],mesh.p0[i]+mesh.edge1[i],mesh.p0[i]+mesh.edge2[i]))
        mat=np.asarray(frame.view_projection).reshape(4,4)
        clip=np.column_stack((tri,np.ones(3)))@mat.T
        if np.any(clip[:,3]<=0):return None
        ndc=clip[:,:2]/clip[:,3,None]
        # ray_from_screen samples pixel centres (x+.5,y+.5). Express the
        # projected triangle in that same input convention, without a margin.
        points=np.column_stack(((ndc[:,0]+1)*frame.width/2-.5,(1-ndc[:,1])*frame.height/2-.5)).tolist()
        snap=dict(p.snapshot,shape={'kind':'polygon','points':points})
        self.shot_serial+=1
        region=S(metadata={'v250_game_object':True,'v250_object_snapshot':snap})
        frozen=S(shot_id=self.shot_serial,game_regions=(region,))
        self.manager._snapshot_provider=lambda sid:frozen if sid==frozen.shot_id else None
        result=self.manager.resolve_hit(S(shot_id=self.shot_serial,game_x=x,game_y=y),active_only=True)
        self.effects.flush() # verified game decision has closed the frozen query
        return obj if result.interactions else None

    def lights(self,start,end):
        return [tuple(l['position_m']) for l in active_prop_lights(self.manager.objects)
                if start<=float(l['instance_id'].rsplit(':',1)[-1])<end]

    def draw(self,vp,eye,fog,lights,start,end):
        import moderngl
        self.program['vp'].write(np.asarray(vp,dtype='f4').T.tobytes())
        self.program['eye'].value=tuple(eye);self.program['fog_strength'].value=fog
        self.program['lamp_count'].value=min(8,len(lights))
        if lights:self.program['lamp_positions'].write(np.asarray(list(lights[:8])+[(0,0,0)]*(8-min(8,len(lights))),dtype='f4').tobytes())
        opaque=[];transparent=[]
        for model,name,matrix,obj in self._placements(start,end):
            for node,part,vao,tex,color,emission in model.draws:
                if node==name:
                    record=(matrix,vao,tex,color,emission)
                    (transparent if color[3]<.999 else opaque).append(record)
        def render(record):
            matrix,vao,tex,color,emission=record
            self.program['model'].write(matrix.astype('f4').T.tobytes())
            self.program['color'].value=color;self.program['emission'].value=emission;tex.use(0);vao.render()
        for record in opaque:render(record)
        if transparent:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func=(moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA)
            depth_mask=self.ctx.fbo.depth_mask;self.ctx.fbo.depth_mask=False
            try:
                transparent.sort(key=lambda r:float(np.sum((r[0][:3,3]-eye)**2)),reverse=True)
                for record in transparent:render(record)
            finally:self.ctx.fbo.depth_mask=depth_mask

    def release(self):
        self.effects.close()
        for model in self.models.values():model.release()
        self.program.release()
