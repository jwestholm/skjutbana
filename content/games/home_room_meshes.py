"""Offscreen presentation of existing shared GLBs for the room camera.

Uses the trench's GLB loader; ObjectManager and DebrisPhysics retain authority.
The ID pass exposes exactly the visible displayed surface, not AABB hitboxes.
"""
from pathlib import Path
import sys,math
import numpy as np
import pygame
from src.engine.game_objects.props import ASSET_ROOT,prop_definition,fragment_transforms,_mask_shape,active_prop_lights,_swim_pose
from src.engine.game_objects.physics import rotation_matrix

class RoomMeshes:
    def __init__(self,size):
        import moderngl
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'assets/games/infinite_trench/3d'))
        from field_props import VERT,PropModel
        self.PropModel=PropModel;self.gl=moderngl;self.size=size
        self.ctx=moderngl.create_standalone_context(backend='egl',require=330)
        fragment='''#version 330
uniform sampler2D albedo,scene_depth;uniform vec4 color;
uniform vec3 emission,eye,forward;uniform int id_mode;uniform float object_id;
uniform vec2 surface_material;
uniform int lamp_count;uniform vec3 lamp_positions[8];
in vec3 wp,wn;in vec2 texcoord;out vec4 frag;
void main(){vec4 c=texture(albedo,texcoord)*color;if(c.a<.005)discard;
float depth=dot(wp-eye,forward);float fixed_depth=texelFetch(scene_depth,ivec2(gl_FragCoord.xy),0).r;
if(depth>fixed_depth+.012)discard;
if(id_mode!=0){frag=vec4(object_id,0,0,1);return;}
vec3 n=normalize(wn);if(!gl_FrontFacing)n=-n;
if(c.a<.999){float rim=pow(1.-abs(dot(n,normalize(eye-wp))),5.);frag=vec4(mix(c.rgb,vec3(.95),rim*.35),min(1.,c.a+rim*.15));return;}
float key=max(dot(n,normalize(vec3(-.8,1.,.35))),0.);
vec3 light=vec3(.48+.48*key+.12*max(n.y,0.));
for(int i=0;i<lamp_count;i++){vec3 d=lamp_positions[i]-wp;float r=length(d);light+=vec3(1.,.72,.43)*max(dot(n,normalize(d)),.1)*.35/(1.+r*r);}
float roughness=clamp(surface_material.x,.15,1.);float metal=surface_material.y;
vec3 half_dir=normalize(normalize(vec3(-.8,1.,.35))+normalize(eye-wp));
float highlight=pow(max(dot(n,half_dir),0.),mix(100.,4.,roughness));
vec3 sheen=mix(vec3(.035),c.rgb,metal)*highlight*.35;
frag=vec4(pow(max(c.rgb*light+sheen+emission,vec3(0)),vec3(1./2.2)),c.a);}
'''
        self.program=self.ctx.program(vertex_shader=VERT,fragment_shader=fragment)
        self.program['albedo']=0;self.program['scene_depth']=1
        self.color=self.ctx.texture(size,4);self.depth=self.ctx.depth_renderbuffer(size)
        self.fbo=self.ctx.framebuffer([self.color],self.depth)
        # Smooth colour coverage only. Part IDs stay single-sampled at the
        # actual game pixel centres, preserving exact physical-query ownership.
        software=any(name in self.ctx.info.get('GL_RENDERER','').lower() for name in ('llvmpipe','softpipe','software'))
        self.samples=min(2 if software else 4,self.ctx.max_samples)
        self.smooth_color=self.ctx.renderbuffer(size,components=4,samples=self.samples)
        self.smooth_depth=self.ctx.depth_renderbuffer(size,samples=self.samples)
        self.smooth_fbo=self.ctx.framebuffer([self.smooth_color],self.smooth_depth)
        self.ids=self.ctx.texture(size,1,dtype='f4');self.id_fbo=self.ctx.framebuffer([self.ids],self.depth)
        self.fixed=self.ctx.texture(size,1,dtype='f4');self.fixed.filter=(moderngl.NEAREST,moderngl.NEAREST)
        self.models={};self.triangles={};self.definitions={};self.last_key=None;self.image=None

    def definition(self,kind):
        # prop_definition deliberately returns a deep caller-owned copy. Keep
        # one per renderer rather than JSON-copying every part on every frame.
        if kind not in self.definitions:self.definitions[kind]=prop_definition(kind)
        return self.definitions[kind]

    def model(self,kind,damaged=False):
        key=(kind,damaged)
        if key not in self.models:
            spec=self.definition(kind);path=spec['damaged_model_3d'] if damaged else spec['model_3d']
            self.models[key]=self.PropModel(self.ctx,self.program,ASSET_ROOT/path)
        return self.models[key]

    def vertices(self,kind):
        if kind not in self.triangles:
            model=self.model(kind)
            self.triangles[kind]=np.concatenate([tri@model.rest[name][:3,:3].T+model.rest[name][:3,3] for name,tri in model.triangles.items()]).reshape(-1,3)
        return self.triangles[kind]

    def intact_geometry(self,kind):
        """Real root-space node geometry for whole supported-object falls."""
        from src.engine.game_objects.physics import support_points
        model=self.model(kind);parts={}
        for node,tri in model.triangles.items():
            rest=model.rest[node];xyz=tri.reshape(-1,3)@rest[:3,:3].T+rest[:3,3]
            lo,hi=xyz.min(0),xyz.max(0);center=(lo+hi)/2
            parts.setdefault(model.node_part[node],[]).append(dict(node=node,part=model.node_part[node],
                position=center.tolist(),center_local=center.tolist(),half_extents=np.maximum((hi-lo)/2,.001).tolist(),
                orientation=[1.,0.,0.,0.],rest_matrix=rest.tolist(),support_points=support_points(xyz-center).tolist()))
        return parts

    def render(self,objects,physics,vp,eye,forward,background_depth,*,update_hit_shapes=True):
        import moderngl
        self.program['vp'].write(np.asarray(vp,'f4').T.tobytes());self.program['eye'].value=tuple(eye);self.program['forward'].value=tuple(forward)
        self.fixed.write(np.flipud(background_depth).astype('f4').tobytes());self.fixed.use(1)
        lights=active_prop_lights(objects);positions=[l['position_m'] for l in lights[:8]]
        lit_instances={light['instance_id'] for light in lights}
        object_sources={obj.object_id:obj for obj in objects}
        self.program['lamp_count'].value=len(positions)
        self.program['lamp_positions'].write(np.array(positions+[[0,0,0]]*(8-len(positions)),'f4').tobytes())
        records=[];code_to_obj={};code=0
        for obj in objects:
            if obj.metadata.get('prop_released') or not obj.visible:continue
            code+=1;code_to_obj[code]=obj
            kind=obj.metadata['prop_kind'];spec=self.definition(kind)
            damaged=bool(obj.damage_model.depleted and spec['parts'][obj.part_id].get('damaged_sprite'))
            model=self.model(kind,damaged)
            heading=obj.metadata.get('prop_heading',0.);root=np.eye(4)
            if obj.metadata.get('prop_transform') is not None:root=np.asarray(obj.metadata['prop_transform'])
            else:
                root[:3,:3]=rotation_matrix((math.cos(heading/2),0,math.sin(heading/2),0))*obj.metadata['prop_scale']
                w=obj.world;root[:3,3]=[w.world_x_m,w.world_y_m,w.world_z_m]
            for name,part,vao,tex,color,emission in model.draws:
                if part!=obj.part_id:continue
                tint=obj.metadata.get('room_part_tints',{}).get(part)
                if spec.get('light') and obj.entity_id not in lit_instances:emission=(0.,0.,0.)
                local=model.rest[name].copy()
                if spec['parts'][part].get('animation')=='swim':
                    nodes=[f['node'] for f in spec['parts'][part]['fragments']]
                    offset,flip=_swim_pose(nodes.index(name) if name in nodes else 0,obj.metadata.get('prop_animation_frame',0))
                    local[:3,3]+=offset
                    if flip:local[:3,0]*=-1
                records.append((root@local,vao,tex,tuple(tint) if tint else color,emission,code,model.surface_materials[vao.glo]))
        for body in physics.bodies.values():
            kind=body.metadata.get('prop_kind')
            if not kind:continue
            source=object_sources.get(body.metadata.get('object_id'))
            tints=source.metadata.get('room_part_tints',{}) if source else {}
            for name,matrix in fragment_transforms(body):
                model=self.model(kind)
                if name not in model.node_part:model=self.model(kind,True)
                for node,part,vao,tex,color,emission in model.draws:
                    if node==name:
                        # Broken electrical parts cannot keep glowing, and an
                        # instance-coloured shade keeps its colour as it falls.
                        if self.definition(kind).get('light'):emission=(0.,0.,0.)
                        records.append((matrix,vao,tex,tuple(tints.get(part,color)),emission,0,model.surface_materials[vao.glo]))
        def draw(record):
            matrix,vao,tex,color,emission,identity,material=record
            self.program['model'].write(np.asarray(matrix,'f4').T.tobytes());self.program['color'].value=color
            self.program['emission'].value=emission;self.program['object_id'].value=identity
            self.program['surface_material'].value=material
            tex.use(0);vao.render()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.smooth_fbo.use();self.smooth_fbo.depth_mask=True;self.smooth_fbo.clear(0,0,0,0,depth=1)
        self.program['id_mode'].value=0;self.ctx.disable(moderngl.BLEND)
        opaque=[r for r in records if r[3][3]>=.999];transparent=[r for r in records if r[3][3]<.999]
        for record in opaque:draw(record)
        self.ctx.enable(moderngl.BLEND);self.ctx.blend_func=(moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA,moderngl.ONE,moderngl.ONE_MINUS_SRC_ALPHA)
        self.smooth_fbo.depth_mask=False
        for record in sorted(transparent,key=lambda r:np.linalg.norm(r[0][:3,3]-eye),reverse=True):draw(record)
        self.smooth_fbo.depth_mask=True;self.ctx.disable(moderngl.BLEND)
        self.ctx.copy_framebuffer(self.fbo,self.smooth_fbo)
        rgba=np.frombuffer(self.fbo.read(components=4),np.uint8).reshape(self.size[1],self.size[0],4)[::-1].copy()
        # GPU blending already produces premultiplied RGBA. SDL can composite
        # it directly, avoiding full-frame float conversion/unpremultiplication.
        if update_hit_shapes:
            self.id_fbo.use();self.id_fbo.depth_mask=True;self.id_fbo.clear(0,0,0,0,depth=1);self.program['id_mode'].value=1
            for record in records:draw(record)
            ids=np.frombuffer(self.id_fbo.read(components=1,dtype='f4'),np.float32).reshape(self.size[1],self.size[0])[::-1].copy()
            ids[:64]=0  # PANG's opaque HUD is not a displayed target surface.
            self.id_buffer=ids
            self.object_codes={o.object_id:code for code,o in code_to_obj.items()}
            for identity,obj in code_to_obj.items():
                g=obj.geometry;x,y,w,h=map(round,(g.x,g.y,g.width,g.height))
                mask=ids[y:y+h,x:x+w]==identity
                if mask.shape!=(h,w):raise ValueError('Projected prop outside room viewport')
                shape=_mask_shape(mask) if self.definition(obj.metadata['prop_kind'])['parts'][obj.part_id].get('selectable',True) else None
                if shape is not None:
                    from dataclasses import replace
                    shape=replace(shape,touch_radius=obj.metadata.get('prop_touch_radius',0.))
                obj.hit_shape=shape;obj.metadata['prop_visible_render']=True
        self.image=pygame.image.frombuffer(rgba.tobytes(),self.size,'RGBA').copy()
        for identity,obj in code_to_obj.items():
            g=obj.geometry
            for u,v in obj.metadata.get('prop_impacts',()):
                x,y=round(g.x+u*g.width),round(g.y+v*g.height)
                if 0<=x<self.size[0] and 64<=y<self.size[1] and self.id_buffer[y,x]==identity:
                    radius=max(1,min(3,round(g.width*.013)))
                    pygame.draw.circle(self.image,(145,139,123,255),(x,y),radius+1)
                    pygame.draw.circle(self.image,(32,35,34,255),(x,y),radius)
        return self.image

    def close(self):
        for model in self.models.values():model.release()
        for obj in (self.fbo,self.smooth_fbo,self.id_fbo,self.color,self.smooth_color,self.smooth_depth,self.ids,self.depth,self.fixed,self.program):obj.release()
        self.ctx.release()
