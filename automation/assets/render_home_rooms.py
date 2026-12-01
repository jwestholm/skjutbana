"""Seven bright fixed-room plates and explicit floor/furniture/wall anchors."""
import bpy
import json
import math
import numpy as np
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

home=bpy.context.scene;root=Path(home['asset_root']);specs=json.loads(home['prop_definitions'])
rooms=[]
# Reference camera is calibrated like the runtime; runtime can reproject the
# static plate from its depth map if installation dimensions change.
reference=dict(wall_distance_m=6.3,viewport_physical_width_cm=90.,viewport_physical_height_cm=70.,viewport_bottom_world_cm=105.)
distance=50.;eye=(reference['viewport_bottom_world_cm']+reference['viewport_physical_height_cm']/2)/100
palettes={'living':(.45,.55,.36),'kitchen':(.35,.52,.49),'bathroom':(.40,.56,.63),
          'bedroom':(.57,.41,.47),'study':(.40,.47,.61),'hall':(.62,.51,.36),'utility':(.44,.55,.38)}
def material(name,color):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=.8
    return m
white=material('Room fixed ivory',(.85,.84,.77));oak=material('Room fixed oak',(.38,.24,.11));fabric=material('Room fixed upholstery',(.29,.43,.39))
def box(pos,size,mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos);o=bpy.context.object;o.scale=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    bevel=o.modifiers.new('Furniture edges','BEVEL');bevel.width=.012;bevel.segments=2
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    return o

for index,(kind,color) in enumerate(palettes.items()):
    scene=bpy.data.scenes.new('Home room '+kind);bpy.context.window.scene=scene
    scene.render.engine=home.render.engine;scene.render.resolution_x=800;scene.render.resolution_y=600;scene.render.resolution_percentage=100
    scene.view_settings.exposure=-.7
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new('Room daylight '+kind);scene.world.use_nodes=True
    bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.8,.84,.87,1);bg.inputs[1].default_value=.85
    wall=material('Room '+kind+' wall',color)
    box((0,0,-.045),(5.8,3.8,.09),oak if kind not in ('bathroom','kitchen','utility') else white)
    # A real opening behind the breakable window, rather than glass pasted on
    # a solid wall. Fixed outside scenery remains visible after it shatters.
    left,right=-2.245,-1.555;bottom,top=1.245,2.105
    box(((-2.9+left)/2,1.9,1.4),(left+2.9,.09,2.8),wall)
    box(((right+2.9)/2,1.9,1.4),(2.9-right,.09,2.8),wall)
    box((-1.9,1.9,bottom/2),(right-left,.09,bottom),wall)
    box((-1.9,1.9,(top+2.8)/2),(right-left,.09,2.8-top),wall)
    sky=material('Room outside sky '+kind,(.56,.73,.82))
    box((-1.9,2.1,1.68),(.9,.015,1.0),sky)
    view='front'
    for x in (-2.9,2.9):box((x,0,1.4),(.09,3.8,2.8),wall)
    # Broad opening with a foreground jamb: looking into a room rather than
    # floating above a dollhouse. The loose window on the rear wall still breaks.
    for x in (-2.86,2.86):box((x,-1.86,1.4),(.14,.14,2.8),white)
    box((0,-1.86,2.73),(5.8,.14,.14),white)
    # Fixed work surfaces; all loose decoration comes from the prop catalog.
    back_height={'living':.52,'bedroom':.72,'study':.74,'hall':.80,'utility':.90}.get(kind,.85)
    back_width={'living':3.6,'bedroom':2.0,'study':3.4,'hall':2.2,'bathroom':1.8,'utility':4.0}.get(kind,4.6)
    back_center={'bedroom':-.8,'bathroom':.6,'hall':.2}.get(kind,0.)
    box((back_center,1.15,back_height-.035),(back_width,.62,.07),white)
    for x in (back_center-back_width/2+.1,back_center+back_width/2-.1):box((x,1.15,back_height/2),(.065,.54,back_height),oak)
    front_table=kind in ('living','kitchen','study')
    front_height=.42 if kind=='living' else .74
    if front_table:
        box((0,-.50,front_height-.035),(2.6,.65,.07),oak)
        for x in (-1.18,1.18):
            for y in (-.75,-.25):box((x,y,front_height/2),(.065,.065,front_height),oak)
    if kind in ('kitchen','bathroom','utility'):
        box((back_center,1.15,back_height/2),(back_width-.1,.58,back_height-.07),white)
        count=max(1,round(back_width/.9))
        for i in range(count):
            x=back_center-back_width/2+(i+.5)*back_width/count
            box((x,.85,back_height/2),(back_width/count-.05,.018,back_height-.15),oak if kind=='kitchen' else wall)
    box((.4,1.72,1.55),(3.0,.26,.045),white)
    if kind=='bedroom':
        box((1.65,.1,.23),(1.25,1.75,.42),oak);box((1.65,.1,.47),(1.24,1.74,.10),fabric)
        box((1.65,.98,.50),(1.30,.07,1.0),oak)
        box((1.65,-.24,.535),(1.24,1.03,.035),wall)
    if kind=='living':
        box((-2.0,.25,.19),(1.2,1.1,.38),fabric)
        box((-2.52,.25,.62),(.18,1.1,.80),fabric)
        for y in (-.03,.53):box((-1.96,y,.41),(1.0,.52,.06),fabric)
        for y in (-.30,.80):box((-1.98,y,.37),(1.2,.12,.38),fabric)
    if kind=='bathroom':
        box((1.8,1.14,.56),(.65,.55,1.10),white)
    bpy.ops.object.camera_add();camera=bpy.context.object;scene.camera=camera
    camera.data.type='PERSP';camera.data.sensor_fit='HORIZONTAL';camera.data.sensor_width=36.
    camera.data.lens=36.*reference['wall_distance_m']/(reference['viewport_physical_width_cm']/100)
    camera.data.clip_end=200.;scene.render.pixel_aspect_x=(90./800)/(70./600);scene.render.pixel_aspect_y=1.
    target=Vector((0,0,eye));camera.location=Vector((0,-distance,eye))
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    for pos,power in [((0,-2,5),1400),((-3,0,4),950),((3,2,4),1000)]:
        bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=5
        o.rotation_euler=(Vector((0,0,.4))-o.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update();anchors=[]
    def anchor(name,support,pos,bounds=None):
        point=world_to_camera_view(scene,camera,Vector(pos));up=world_to_camera_view(scene,camera,Vector(pos)+Vector((0,0,1)))
        ground=world_to_camera_view(scene,camera,Vector((pos[0],pos[1],0)))
        if .06<point.x<.94 and .22<1-point.y<.92:
            anchors.append(dict(id=name,support=support,world=list(pos),anchor=[float(point.x),float(1-point.y)],
                unit_height=abs(float(up.y-point.y)),floor_y=float(1-ground.y),view_id=view,support_bounds=bounds))
    for row,y in enumerate((-1.35,.35)):
        for j,x in enumerate((-2.35,-1.55,-.75,.75,1.55,2.35)):
            if kind=='bedroom' and .95<x<2.4 and -.8<y<1.:continue
            if kind=='living' and x<-1.15 and -.4<y<1.:continue
            anchor(f'floor{row}-{j}','floor',(x,y,0.),[-2.75,2.75,-1.75,1.80])
    for j,x in enumerate(np.linspace(back_center-back_width/2+.25,back_center+back_width/2-.25,6)):
        anchor('back'+str(j),'tv_bench' if kind=='living' else 'bench',(float(x),1.15,back_height),[back_center-back_width/2,back_center+back_width/2,.84,1.46])
    if front_table:
        for j,x in enumerate((-.95,-.35,.35,.95)):anchor('table'+str(j),'table',(x,-.5,front_height),[-1.3,1.3,-.825,-.175])
    for j,x in enumerate((-.8,0.,.8,1.6)):anchor('shelf'+str(j),'shelf',(x,1.72,1.5725),[-1.1,1.9,1.59,1.85])
    for j,x in enumerate((-.8,.2,1.1,2.1)):anchor('wall'+str(j),'wall',(x,1.84,1.70))
    anchor('window','window',(-1.9,1.84,1.2))
    common={
        'living':['home_book_stack','home_candle'],
        'kitchen':['home_tissue_box','home_storage_tote'],
        'bathroom':['home_drinking_glass','home_candle','home_storage_tote'],
        'bedroom':['home_picture_frame','home_vase','home_book_stack','home_drinking_glass'],
        'study':['home_picture_frame','home_vase','home_candle'],
        'hall':['home_picture_frame','home_vase','home_flower_pot','home_mirror','home_candle','home_book_stack'],
        'utility':['home_soap_dispenser','home_tissue_box','home_clothes_basket','home_radiator','home_storage_tote','home_kettle','home_desk_organizer']}
    allowed=list(dict.fromkeys([k for k,s in specs.items() if s['room']==kind]+common[kind]+['home_window']))
    repeat=[k for k in allowed if specs[k]['height_m']<.6 and 'wall' not in specs[k]['supports']] or allowed
    scene.render.filepath=str(root/('room_'+kind+'.png'));bpy.ops.render.render(write_still=True)
    # Axial depth from the evaluated meshes, matching the same perspective
    # camera. Barycentric 1/z interpolation preserves planar surfaces.
    width,height=800,600;depth=np.full((height,width),np.inf,dtype='f4')
    fx=width*reference['wall_distance_m']/(90./100);fy=height*reference['wall_distance_m']/(70./100)
    deps=bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if obj.type!='MESH':continue
        evaluated=obj.evaluated_get(deps);mesh=evaluated.to_mesh();mesh.calc_loop_triangles()
        xyz=np.array([evaluated.matrix_world@v.co for v in mesh.vertices]);zz=xyz[:,1]+distance
        xy=np.stack((width/2+xyz[:,0]/zz*fx,height/2-(xyz[:,2]-eye)/zz*fy),axis=1)
        for tri in mesh.loop_triangles:
            ids=list(tri.vertices);points=xy[ids];a,b,c=points
            determinant=np.cross(b-a,c-a)
            if abs(determinant)<1e-8:continue
            lo=np.maximum(np.floor(points.min(0)).astype(int),0);hi=np.minimum(np.ceil(points.max(0)).astype(int)+1,(width,height))
            if np.any(lo>=hi):continue
            yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]];xx=xx+.5-a[0];yy=yy+.5-a[1]
            u=(xx*(c[1]-a[1])-(c[0]-a[0])*yy)/determinant;v=((b[0]-a[0])*yy-xx*(b[1]-a[1]))/determinant
            inside=(u>=0)&(v>=0)&(u+v<=1)
            inv=1/zz[ids];value=1/(inv[0]+u*(inv[1]-inv[0])+v*(inv[2]-inv[0]))
            block=depth[lo[1]:hi[1],lo[0]:hi[0]];np.minimum(block,np.where(inside,value,np.inf),out=block)
        evaluated.to_mesh_clear()
    np.savez_compressed(root/('room_'+kind+'.depth.npz'),depth=depth)
    rooms.append(dict(id=kind+'_home',template=kind,image='room_'+kind+'.png',depth_map='room_'+kind+'.depth.npz',
        reference=dict(distance_m=distance,geometry=reference),distance_m=distance,
        view_id=view,anchors=anchors,kinds=allowed,repeat_kinds=repeat,required_kinds=['home_window']))
bpy.context.window.scene=home
(root/'rooms.json').write_text(json.dumps(dict(schema='shared-home-rooms-1',rooms=rooms),indent=2))
print('Seven fixed room plates:',[(r['template'],len(r['anchors'])) for r in rooms])
