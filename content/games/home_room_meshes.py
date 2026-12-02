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

SHADOW_LIGHT=np.array((-.28,1.,.22))/np.linalg.norm((-.28,1.,.22))  # soft, mostly overhead room light
SHADOW_GLSL='''
uniform sampler2D shadow_map;uniform mat4 light_vp;uniform vec3 light_dir;uniform float light_range,light_span,shadow_strength;
const vec2 taps[12]=vec2[](vec2(-.326,-.406),vec2(-.840,-.074),vec2(-.696,.457),vec2(-.203,.621),vec2(.962,-.195),vec2(.473,-.480),
vec2(.519,.767),vec2(.185,-.893),vec2(.507,.064),vec2(.896,.412),vec2(-.322,-.933),vec2(-.792,-.598));
// Contact shadow: dark and tight where an object touches, soft and faint as the gap grows.
float shadow_at(vec3 p,vec3 n){
 if(shadow_strength<=0.)return 0.;
 float ndl=dot(n,light_dir);if(ndl<=0.)return 0.;float bias=.015+.035*(1.-ndl);
 vec4 l=light_vp*vec4(p+n*.02,1.);vec3 c=l.xyz*.5+.5;
 if(any(lessThan(c,vec3(0.)))||any(greaterThan(c,vec3(1.))))return 0.;
 float receiver=c.z*light_range;float search=.06/light_span;float blockers=0.,count=0.;
 for(int i=0;i<12;i++){float d=texture(shadow_map,c.xy+taps[i]*search).r*light_range;if(d<receiver-bias){blockers+=d;count+=1.;}}
 if(count<1.)return 0.;
 float gap=receiver-blockers/count;float radius=clamp(.012+gap*.30,.012,.30)/light_span;float hit=0.;
 for(int i=0;i<12;i++){vec2 o=taps[i]*radius;float d1=texture(shadow_map,c.xy+o).r*light_range;float d2=texture(shadow_map,c.xy-o.yx*.7).r*light_range;
  hit+=(d1<receiver-bias?1.:0.)+(d2<receiver-bias?1.:0.);}
 return shadow_strength*hit/24.*exp(-gap/.55);}
'''

DETAIL_ROOT=Path('/data/skjutbana/assets/polyhaven_textures')  # CC0 Poly Haven, see SOURCES.md there
DETAIL_SETS=('ash_veneer','rough_linen','metal_plate')
# material -> (layer, tile metres, albedo grain, normal strength, roughness mix)
DETAIL={'wood':(0,1.4,1.,.55,.5),'fabric':(1,.45,.8,1.,.6),'metal':(2,.35,0.,.15,.4),
        'plastic':(2,.25,0.,.06,.2),'paper':(1,.08,.12,.15,.3)}

class RoomMeshes:
    def __init__(self,size):
        import moderngl
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'assets/games/infinite_trench/3d'))
        from field_props import VERT,PropModel
        self.PropModel=PropModel;self.gl=moderngl;self.size=size
        self.ctx=moderngl.create_standalone_context(backend='egl',require=330)
        fragment='''#version 330
uniform sampler2D albedo,scene_depth;uniform vec4 color;
uniform vec3 emission,eye,forward;uniform int id_mode;uniform float object_id,camera_floor;
uniform vec2 surface_material;
uniform sampler2D pbr_normal,pbr_mr,pbr_ao,pbr_emissive;
uniform vec4 pbr_flags;uniform float pbr_normal_scale,pbr_ao_strength;uniform int pbr_emissive_on;uniform float pbr_alpha_cutoff;uniform int pbr_alpha_mode;
uniform sampler2DArray detail_diff,detail_nor,detail_rough;uniform int detail_layer;uniform vec4 detail;uniform float detail_mean;uniform mat4 model,model_inv;
uniform int lamp_count;uniform vec3 lamp_positions[8];uniform int floor_mode,is_wood;
in vec3 wp,wn;in vec2 texcoord;out vec4 frag;
'''+SHADOW_GLSL+'''
vec3 mapped_normal(vec3 n){
 vec2 a=dFdx(texcoord),b=dFdy(texcoord);float det=a.x*b.y-a.y*b.x;
 if(abs(det)<1.e-8)return n;
 vec3 dx=dFdx(wp),dy=dFdy(wp);
 vec3 t=(dx*b.y-dy*a.y)/det;t-=n*dot(n,t);
 if(dot(t,t)<1.e-10)return n;t=normalize(t);
 vec3 raw_b=(-dx*b.x+dy*a.x)/det;
 vec3 bt=cross(n,t)*(dot(cross(n,t),raw_b)<0.?-1.:1.);
 vec3 local=texture(pbr_normal,texcoord).xyz*2.-1.;local.xy*=pbr_normal_scale;
 return normalize(mat3(t,bt,n)*local);}
void main(){vec4 texel=texture(albedo,texcoord);
vec4 c=texel*color;if(pbr_alpha_mode==0)c.a=1.;
if(c.a<pbr_alpha_cutoff)discard;
if(pbr_alpha_mode==1)c.a=1.;
float depth=dot(wp-eye,forward);float fixed_depth=texelFetch(scene_depth,ivec2(gl_FragCoord.xy),0).r;
if(depth>fixed_depth+.012)discard;
if(id_mode!=0){frag=vec4(object_id,0,0,1);return;}
if(pbr_flags.w>.5)c.rgb=pow(max(texel.rgb,vec3(0.)),vec3(2.2))*color.rgb;
vec3 n=normalize(wn);if(!gl_FrontFacing)n=-n;
if(pbr_flags.x>.5)n=mapped_normal(n);
if(c.a<.999){float rim=pow(1.-abs(dot(n,normalize(eye-wp))),5.);frag=vec4(mix(c.rgb,vec3(.95),rim*.35),min(1.,c.a+rim*.15));return;}
// Target materials: light enough that even the side facing away from the key light
// (light ~.62) stays camera-visible. Hue first (dark wood -> light ash), then whiten.
float rough_mod=1.;
if(detail_layer>=0){
 // Triplanar real-texture detail in the piece's own space: it travels with falling debris.
 vec3 op=(model_inv*vec4(wp,1.)).xyz/detail.x;vec3 on=normalize(transpose(mat3(model))*n);
 vec3 w=pow(abs(on),vec3(4.));w/=w.x+w.y+w.z;float L=float(detail_layer);
 vec3 dx=texture(detail_diff,vec3(op.zy,L)).rgb,dy=texture(detail_diff,vec3(op.xz,L)).rgb,dz=texture(detail_diff,vec3(op.xy,L)).rgb;
 // Painted (unsaturated) surfaces show no grain colour, only bare wood/fabric does.
 float chroma=max(c.r,max(c.g,c.b))-min(c.r,min(c.g,c.b));float grain=detail.y*(detail_layer==0?smoothstep(.06,.25,chroma):1.);
 float lum=dot(dx*w.x+dy*w.y+dz*w.z,vec3(.299,.587,.114));c.rgb*=mix(1.,clamp(lum/detail_mean,.45,1.7),grain);
 vec2 tx=texture(detail_nor,vec3(op.zy,L)).xy*2.-1.,ty=texture(detail_nor,vec3(op.xz,L)).xy*2.-1.,tz=texture(detail_nor,vec3(op.xy,L)).xy*2.-1.;
 vec3 on2=normalize(on+detail.z*(vec3(0.,tx.y,tx.x)*w.x+vec3(ty.x,0.,ty.y)*w.y+vec3(tz.x,tz.y,0.)*w.z));
 n=normalize(mat3(model)*on2);
 float r=texture(detail_rough,vec3(op.zy,L)).r*w.x+texture(detail_rough,vec3(op.xz,L)).r*w.y+texture(detail_rough,vec3(op.xy,L)).r*w.z;
 rough_mod=mix(1.,.5+r,detail.w);}
// Lifted wood turns orange/pink: real light oak/ash is less saturated (with or without detail maps).
if(is_wood==1)c.rgb=mix(vec3(dot(c.rgb,vec3(.299,.587,.114))),c.rgb,.7);
const vec3 W=vec3(16.,115.,35.);
if(object_id>.5&&camera_floor>0.&&floor_mode==0){
 float need=(camera_floor-37.)/.62;float have=dot(c.rgb,W);
 if(have<need){float k=min(min(need/max(have,.001),1.4),.95/max(max(c.r,max(c.g,c.b)),.001));
  if(k>1.)c.rgb*=k;have=dot(c.rgb,W);
  // Whiten toward a pastel of the same hue: warm wood stays warm, grey stays grey.
  vec3 pastel=mix(vec3(1.),c.rgb/max(max(c.r,max(c.g,c.b)),.001),.35);float top=dot(pastel,W);
  if(have<need)c.rgb=mix(c.rgb,pastel,clamp((need-have)/max(top-have,1.),0.,1.));}}
float key=max(dot(n,normalize(vec3(-.8,1.,.35))),0.);
// Rooms are full of bounce light: generous ambient, softer key.
float ao=pbr_flags.z>.5?mix(1.,texture(pbr_ao,texcoord).r,pbr_ao_strength):1.;
vec3 light=vec3(.58*ao+.40*key+.10*max(n.y,0.));
for(int i=0;i<lamp_count;i++){vec3 d=lamp_positions[i]-wp;float r=length(d);light+=vec3(1.,.72,.43)*max(dot(n,normalize(d)),.1)*.35/(1.+r*r);}
vec2 rm=pbr_flags.y>.5?texture(pbr_mr,texcoord).gb:vec2(1.);
float roughness=clamp(surface_material.x*rough_mod*rm.x,.15,1.);float metal=surface_material.y*rm.y;
vec3 half_dir=normalize(normalize(vec3(-.8,1.,.35))+normalize(eye-wp));
float highlight=pow(max(dot(n,half_dir),0.),mix(100.,4.,roughness));
vec3 sheen=mix(vec3(.035),c.rgb,metal)*highlight*.35;
light*=1.-.6*shadow_at(wp,n)*smoothstep(.2,.55,dot(n,light_dir));
vec3 glow=pbr_emissive_on!=0?pow(texture(pbr_emissive,texcoord).rgb,vec3(2.2)):vec3(1.);
vec3 lin=clamp(c.rgb*light+sheen+emission*glow,0.,1.);
// Camera floor: a hole only shows where enough light is projected behind it, and the
// camera sees mostly green (colorsafe.camera_level = 16R+115G+35B+37 in linear light).
// Lift too-dark TARGET surfaces toward white until that level is reached.
float level=dot(lin,vec3(16.,115.,35.))+37.;
// Soft knee keeps shading: levels 37..knee map to floor..knee. Brighten keeping the hue
// first (dark wood -> light oak), and only whiten what scaling cannot reach (black).
const float knee=120.;
// Pictures (paper: paintings, books): lift linearly so black reaches the floor and the image keeps its contrast.
if(object_id>.5&&camera_floor>0.&&floor_mode==1){float a=(camera_floor-37.)/166.;lin=a+(1.-a)*lin;level=camera_floor;}
if(object_id>.5&&camera_floor>0.&&floor_mode==0&&level<knee){
 float target=camera_floor+(level-37.)*(knee-camera_floor)/(knee-37.);
 float k=min(min((target-37.)/max(level-37.,.001),4.),.95/max(max(lin.r,max(lin.g,lin.b)),.001));
 if(k>1.)lin*=k;float now=dot(lin,vec3(16.,115.,35.))+37.;
 if(now<target)lin=mix(lin,vec3(1.),(target-now)/max(166.-(now-37.),1.));}
frag=vec4(pow(lin,vec3(1./2.2)),c.a);}
'''
        self.program=self.ctx.program(vertex_shader=VERT,fragment_shader=fragment)
        self.program['albedo']=0;self.program['scene_depth']=1;self.program['shadow_map']=2
        for unit,name in enumerate(('pbr_normal','pbr_mr','pbr_ao','pbr_emissive'),6):self.program[name]=unit
        # Keep sampler targets on distinct units even without the optional /data cache.
        self.program['detail_diff']=3;self.program['detail_nor']=4;self.program['detail_rough']=5
        self._load_detail()
        # Depth-only shadow casters; transparent/cut-out texels do not cast.
        self.shadow_program=self.ctx.program(vertex_shader=VERT,fragment_shader='''#version 330
uniform sampler2D albedo;uniform vec4 color;in vec3 wp,wn;in vec2 texcoord;out vec4 frag;
void main(){if(texture(albedo,texcoord).a*color.a<.5)discard;frag=vec4(wp+wn,1);}''')
        self.shadow_program['albedo']=0
        self.shadow_size=2048
        self.shadow_depth=self.ctx.depth_texture((self.shadow_size,self.shadow_size))
        self.shadow_depth.compare_func='';self.shadow_depth.filter=(moderngl.NEAREST,moderngl.NEAREST)
        self.shadow_depth.repeat_x=False;self.shadow_depth.repeat_y=False
        self.shadow_fbo=self.ctx.framebuffer(depth_attachment=self.shadow_depth)
        # Background receivers: premultiplied black over the plate, colour only.
        self.ground_program=self.ctx.program(vertex_shader='''#version 330
in vec2 corner;void main(){gl_Position=vec4(corner,0,1);}''',fragment_shader='''#version 330
uniform sampler2D scene_depth;uniform mat4 inverse_vp;uniform vec3 eye,forward;uniform vec2 viewport;out vec4 frag;
'''+SHADOW_GLSL+'''
void main(){float d=texelFetch(scene_depth,ivec2(gl_FragCoord.xy),0).r;if(!(d<1.e5))discard;
vec2 ndc=gl_FragCoord.xy/viewport*2.-1.;vec4 a=inverse_vp*vec4(ndc,-1,1);vec4 b=inverse_vp*vec4(ndc,1,1);
vec3 ray=b.xyz/b.w-a.xyz/a.w;vec3 p=eye+ray*(d/dot(ray,forward));
vec3 n=normalize(cross(dFdx(p),dFdy(p)));if(dot(n,eye-p)<0.)n=-n;
float s=shadow_at(p,n)*.55*smoothstep(.3,.75,dot(n,light_dir));if(s<.004)discard;frag=vec4(0,0,0,s);}''')
        self.ground_program['scene_depth']=1;self.ground_program['shadow_map']=2
        self.ground_quad=self.ctx.buffer(np.array([-1,-1,3,-1,-1,3],'f4').tobytes())
        self.ground_vao=self.ctx.vertex_array(self.ground_program,[(self.ground_quad,'2f','corner')])
        import os
        # Grey 128 on the camera (~73.2); 0 disables (look-only review).
        self.camera_floor=float(os.environ.get('SKJUTBANA_PANG_CAMERA_FLOOR','74'))
        self.shadow_strength=1.;self._shadow_frame=None;self._shadow_vaos={};self._flat_vaos=set()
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
        self._pbr_maps={};self.models={};self.triangles={};self.definitions={};self.last_key=None;self.image=None

    def definition(self,kind):
        # prop_definition deliberately returns a deep caller-owned copy. Keep
        # one per renderer rather than JSON-copying every part on every frame.
        if kind not in self.definitions:self.definitions[kind]=prop_definition(kind)
        return self.definitions[kind]

    def model(self,kind,damaged=False):
        key=(kind,damaged)
        if key not in self.models:
            spec=self.definition(kind);path=spec['damaged_model_3d'] if damaged else spec['model_3d']
            model=self.models[key]=self.PropModel(self.ctx,self.program,ASSET_ROOT/path,load_pbr=True)
            self._pbr_maps.update(model.surface_maps)
            draw_vaos={vao.glo for _,_,vao,_,_,_ in model.draws}
            # Floor coverings (rugs, mats) lie flat: they must not outline themselves.
            rest=np.concatenate([tri.reshape(-1,3)@model.rest[name][:3,:3].T+model.rest[name][:3,3] for name,tri in model.triangles.items()])
            if float(np.ptp(rest[:,1]))<.03:self._flat_vaos.update(draw_vaos)
            for i,resource in enumerate(model.resources):
                if getattr(resource,'glo',None) in draw_vaos and isinstance(resource,self.gl.VertexArray):
                    vb,ib=model.resources[i-2],model.resources[i-1]
                    self._shadow_vaos[resource.glo]=self.ctx.vertex_array(self.shadow_program,[(vb,'3f 3f 2f','position','normal','uv')],ib)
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

    def _load_detail(self):
        """Tileable photographed material detail; missing files simply disable it."""
        from PIL import Image
        self.detail_textures=None;self.detail_means=[1.]*len(DETAIL_SETS)
        try:
            maps={}
            for kind,mode in (('diff','RGB'),('nor_gl','RGB'),('rough','L')):
                layers=[np.asarray(Image.open(DETAIL_ROOT/f'{name}_{kind}_1k.jpg').convert(mode).resize((1024,1024)),np.uint8) for name in DETAIL_SETS]
                maps[kind]=layers
        except OSError:return
        self.detail_means=[float((np.asarray(d,np.float32)@np.array((.299,.587,.114),np.float32)).mean()/255.) for d in maps['diff']]
        textures=[]
        for unit,(kind,comps) in zip((3,4,5),(('diff',3),('nor_gl',3),('rough',1))):
            tex=self.ctx.texture_array((1024,1024,len(DETAIL_SETS)),comps,np.stack(maps[kind]).tobytes())
            tex.build_mipmaps();tex.anisotropy=8.;tex.use(unit);textures.append(tex)
        self.detail_textures=textures
        self.program['detail_diff']=3;self.program['detail_nor']=4;self.program['detail_rough']=5

    def _light_frame(self,vp,eye,forward,background_depth):
        """Orthographic light covering the room's actual plate surfaces."""
        key=(id(background_depth),np.asarray(vp).tobytes())
        if self._shadow_frame and self._shadow_frame[0]==key:return self._shadow_frame[1]
        h,w=background_depth.shape;ys,xs=np.mgrid[0:h:6,0:w:6];d=background_depth[ys,xs]
        ok=np.isfinite(d)&(d<30.);xs,ys,d=xs[ok]+.5,ys[ok]+.5,d[ok]
        inverse=np.linalg.inv(np.asarray(vp,float));ndc=np.column_stack((xs/w*2-1,1-ys/h*2))
        a=np.column_stack((ndc,-np.ones(len(d)),np.ones(len(d))))@inverse.T;b=np.column_stack((ndc,np.ones(len(d)),np.ones(len(d))))@inverse.T
        ray=b[:,:3]/b[:,3:]-a[:,:3]/a[:,3:];points=np.asarray(eye)+ray*(d/(ray@np.asarray(forward)))[:,None]
        if not len(points):
            # No plate depth (synthetic scenes): no receivers, so no shadows.
            frame=(np.eye(4),1.,1.,inverse,False);self._shadow_frame=(key,frame);return frame
        z=-SHADOW_LIGHT;x=np.cross((0.,0.,1.),z);x/=np.linalg.norm(x);y=np.cross(z,x)
        view=np.eye(4);view[:3,:3]=np.stack((x,y,-z));local=points@view[:3,:3].T
        lo=local.min(0)-(.3,.3,.3);hi=local.max(0)+(.3,.3,3.)  # casters above the plate (lamps) stay inside
        span=float(max(hi[0]-lo[0],hi[1]-lo[1]));center=(lo+hi)/2;near,far=-hi[2],-lo[2]
        proj=np.eye(4);proj[0,0]=proj[1,1]=2/span;proj[0,3]=-2*center[0]/span;proj[1,3]=-2*center[1]/span
        proj[2,2]=-2/(far-near);proj[2,3]=-(far+near)/(far-near)
        frame=(proj@view,float(far-near),span,inverse,True);self._shadow_frame=(key,frame);return frame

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
                records.append((root@local,vao,tex,tuple(tint) if tint else color,emission,code,model.surface_materials[vao.glo],spec['parts'][part].get('material')))
        for body in physics.bodies.values():
            kind=body.metadata.get('prop_kind')
            if not kind:continue
            source=object_sources.get(body.metadata.get('object_id'))
            tints=source.metadata.get('room_part_tints',{}) if source else {}
            for name,matrix in fragment_transforms(body):
                model=self.model(kind,bool(self.definition(kind).get('broken_use_damaged_materials')))
                if name not in model.node_part:model=self.model(kind,True)
                for node,part,vao,tex,color,emission in model.draws:
                    if node==name:
                        # Broken electrical parts cannot keep glowing, and an
                        # instance-coloured shade keeps its colour as it falls.
                        if self.definition(kind).get('light'):emission=(0.,0.,0.)
                        records.append((matrix,vao,tex,tuple(tints.get(part,color)),emission,0,model.surface_materials[vao.glo],self.definition(kind)['parts'].get(part,{}).get('material')))
        light_vp,light_range,light_span,inverse_vp,receivers=self._light_frame(vp,eye,forward,background_depth)
        strength=float(self.shadow_strength) if receivers else 0.
        self.program['camera_floor'].value=self.camera_floor
        for program in (self.program,self.ground_program):
            program['light_vp'].write(np.asarray(light_vp,'f4').T.tobytes());program['light_range'].value=light_range
            program['light_span'].value=light_span;program['light_dir'].value=tuple(map(float,SHADOW_LIGHT));program['shadow_strength'].value=strength
        if strength>0:
            # Presentation only: shadows never enter the exact ID pass below.
            self.shadow_fbo.use();self.shadow_fbo.clear(depth=1.);self.ctx.enable(moderngl.DEPTH_TEST);self.ctx.disable(moderngl.BLEND)
            self.shadow_program['vp'].write(np.asarray(light_vp,'f4').T.tobytes())
            for matrix,vao,tex,color,*_ in records:
                if color[3]<.999 or vao.glo in self._flat_vaos:continue
                self.shadow_program['model'].write(np.asarray(matrix,'f4').T.tobytes());self.shadow_program['color'].value=color
                tex.use(0);self._shadow_vaos[vao.glo].render()
        self.shadow_depth.use(2)
        def draw(record):
            matrix,vao,tex,color,emission,identity,material,kind=record
            maps=self._pbr_maps.get(vao.glo,{})
            # UV-authored PBR replaces triplanar fallback, rather than double-texturing.
            # Only full PBR assets (normal/MR maps) are colour-managed and skip the triplanar detail; plain
            # albedo-only props keep the established look (sRGB decode made lifted oak read pink).
            pbr=maps.get('normal') is not None or maps.get('mr') is not None
            detail=DETAIL.get(kind) if self.detail_textures and not pbr else None
            flags=tuple(float(maps.get(k) is not None) for k in ('normal','mr','ao'))+(float(pbr and maps.get('albedo_srgb',False)),)
            self.program['pbr_flags'].value=flags
            self.program['pbr_normal_scale'].value=maps.get('normal_scale',1.)
            self.program['pbr_ao_strength'].value=maps.get('ao_strength',1.)
            self.program['pbr_emissive_on'].value=int(maps.get('emissive') is not None)
            self.program['pbr_alpha_cutoff'].value=maps.get('alpha_cutoff',.005)
            self.program['pbr_alpha_mode'].value=maps.get('alpha_mode',2)
            for unit,key in enumerate(('normal','mr','ao','emissive'),6):
                (maps.get(key) or tex).use(unit)
            self.program['detail_layer'].value=detail[0] if detail else -1
            self.program['floor_mode'].value=1 if kind=='paper' else 0
            self.program['is_wood'].value=int(kind=='wood')
            if detail:
                self.program['detail'].value=detail[1:];self.program['detail_mean'].value=self.detail_means[detail[0]]
                self.program['model_inv'].write(np.linalg.inv(np.asarray(matrix,float)).astype('f4').T.tobytes())
            self.program['model'].write(np.asarray(matrix,'f4').T.tobytes());self.program['color'].value=color
            self.program['emission'].value=emission;self.program['object_id'].value=identity
            self.program['surface_material'].value=material
            self.program['camera_floor'].value=(self.camera_floor if identity and not code_to_obj[identity].damage_model.depleted else 0.)
            tex.use(0);vao.render()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.smooth_fbo.use();self.smooth_fbo.depth_mask=True;self.smooth_fbo.clear(0,0,0,0,depth=1)
        self.program['id_mode'].value=0;self.ctx.disable(moderngl.BLEND)
        if strength>0:
            self.ctx.disable(moderngl.DEPTH_TEST);self.smooth_fbo.depth_mask=False
            self.ground_program['inverse_vp'].write(np.asarray(inverse_vp,'f4').T.tobytes())
            self.ground_program['eye'].value=tuple(eye);self.ground_program['forward'].value=tuple(forward)
            self.ground_program['viewport'].value=tuple(map(float,self.size));self.ground_vao.render(moderngl.TRIANGLES)
            self.smooth_fbo.depth_mask=True;self.ctx.enable(moderngl.DEPTH_TEST)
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
        for vao in self._shadow_vaos.values():vao.release()
        for tex in self.detail_textures or ():tex.release()
        for model in self.models.values():model.release()
        for obj in (self.shadow_fbo,self.shadow_depth,self.shadow_program,self.ground_vao,self.ground_quad,self.ground_program):obj.release()
        for obj in (self.fbo,self.smooth_fbo,self.id_fbo,self.color,self.smooth_color,self.smooth_depth,self.ids,self.depth,self.fixed,self.program):obj.release()
        self.ctx.release()
