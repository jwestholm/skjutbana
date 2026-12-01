"""Seven bright fixed-room plates and explicit floor/furniture/wall anchors."""
import bpy
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from home_room_furniture import decorate
import json
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

home=bpy.context.scene;root=Path(home['asset_root']);specs=json.loads(home['prop_definitions'])
(root/'ready.json').unlink(missing_ok=True)
rooms=[]
selected=globals().get('ROOM_KINDS')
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
nodes=oak.node_tree.nodes;links=oak.node_tree.links
coord=nodes.new('ShaderNodeTexCoord');mapping=nodes.new('ShaderNodeVectorMath');mapping.operation='MULTIPLY';mapping.inputs[1].default_value=(2.,65.,3.)
links.new(coord.outputs['Generated'],mapping.inputs[0]);noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=4.;noise.inputs['Detail'].default_value=2.
links.new(mapping.outputs[0],noise.inputs['Vector']);ramp=nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color=(.14,.065,.022,1);ramp.color_ramp.elements[1].color=(.50,.32,.13,1)
links.new(noise.outputs['Fac'],ramp.inputs[0]);links.new(ramp.outputs[0],next(n for n in nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])

def box(pos,size,mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos);o=bpy.context.object;o.scale=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    bevel=o.modifiers.new('Furniture edges','BEVEL');bevel.width=.012;bevel.segments=2
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    return o

for index,(kind,color) in enumerate(palettes.items()):
    if selected and kind not in selected:continue
    old=bpy.data.scenes.get('Home room '+kind)
    if old:bpy.data.scenes.remove(old)
    scene=bpy.data.scenes.new('Home room '+kind);bpy.context.window.scene=scene
    scene.render.engine=home.render.engine;scene.render.resolution_x=800;scene.render.resolution_y=600;scene.render.resolution_percentage=100
    scene.view_settings.exposure=-.7
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new('Room daylight '+kind);scene.world.use_nodes=True
    bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.8,.84,.87,1);bg.inputs[1].default_value=.35
    wall=material('Room '+kind+' wall',color)
    if kind in ('living','bedroom','study','hall'):
        from home_room_furniture import wallpaper
        wallpaper(wall,kind,color)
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
    for x in (-2.86,2.86):box((x,-1.86,1.47),(.14,.14,2.94),white)
    box((0,-1.86,2.87),(5.8,.14,.14),white)
    # Fixed work surfaces; all loose decoration comes from the prop catalog.
    back_height={'living':.52,'bedroom':.82,'study':.74,'hall':.80,'utility':.90,'kitchen':.90}.get(kind,.85)
    back_width={'living':2.5,'bedroom':1.6,'study':3.4,'hall':1.8,'bathroom':1.8,'utility':3.2,'kitchen':3.7}.get(kind,4.6)
    back_center={'living':1.1,'bedroom':-.8,'bathroom':.6,'hall':-.2,'kitchen':-.35,'utility':-.4}.get(kind,0.)
    box((back_center,1.15,back_height-.035),(back_width,.62,.07),white)
    for x in (back_center-back_width/2+.1,back_center+back_width/2-.1):box((x,1.15,(back_height-.07)/2),(.065,.54,back_height-.07),oak)
    front_table=kind in ('living','kitchen','study')
    front_height=.42 if kind=='living' else .74
    table_x,table_width,table_depth={'living':(-.50,1.50,.70),'kitchen':(-.35,1.80,.90),'study':(.25,1.70,.70)}.get(kind,(0.,0.,0.))
    if front_table:
        box((table_x,-.50,front_height-.035),(table_width,table_depth,.07),oak)
        for x in (table_x-table_width/2+.10,table_x+table_width/2-.10):
            for y in (-.50-table_depth/2+.08,-.50+table_depth/2-.08):
                box((x,y,(front_height-.07)/2),(.065,.065,front_height-.07),oak)
    if kind in ('kitchen','bathroom','utility'):
        box((back_center,1.15,back_height/2),(back_width-.1,.58,back_height-.07),white)
        count=max(1,round(back_width/.9))
        for i in range(count):
            x=back_center-back_width/2+(i+.5)*back_width/count
            box((x,.85,back_height/2),(back_width/count-.05,.018,back_height-.15),oak if kind=='kitchen' else wall)
    shelf_x,shelf_width,shelf_z={
        'living':(1.05,2.4,1.68),'kitchen':(.30,1.8,1.72),
        'bathroom':(-.65,1.1,1.48),'bedroom':(-.8,1.6,1.60),
        'study':(.25,2.8,1.55),'hall':(-.45,1.5,1.58),'utility':(.4,3.,1.60)}[kind]
    box((shelf_x,1.72,shelf_z),(shelf_width,.26,.045),oak if kind in ('study','hall') else white)
    if kind=='bedroom':
        box((1.25,.1,.23),(1.25,1.75,.42),oak);box((1.25,.1,.47),(1.24,1.74,.10),fabric)
        box((1.25,.98,.50),(1.30,.07,1.0),oak)
        box((1.25,-.24,.535),(1.24,1.03,.035),wall)
    if kind=='living':
        # Facing into the seating group, below the window, not a featureless
        # cube seen from its side.
        box((-1.70,1.03,.22),(1.85,.78,.34),fabric)
        box((-1.70,1.36,.63),(1.85,.16,.68),fabric)
        for x in (-2.60,-.80):box((x,1.03,.47),(.14,.83,.43),fabric)
        for x in (-2.27,-1.70,-1.13):box((x,.99,.43),(.53,.65,.13),fabric)
    surfaces=decorate(kind,box,material,wall,white,oak,fabric,back_center,back_width,back_height,(shelf_x,shelf_width,shelf_z),(table_x,table_width,table_depth,front_height))
    bpy.ops.object.camera_add();camera=bpy.context.object;scene.camera=camera
    camera.data.type='PERSP';camera.data.sensor_fit='HORIZONTAL';camera.data.sensor_width=36.
    camera.data.lens=36.*reference['wall_distance_m']/(reference['viewport_physical_width_cm']/100)
    camera.data.clip_end=200.;scene.render.pixel_aspect_x=(90./800)/(70./600);scene.render.pixel_aspect_y=1.
    target=Vector((0,0,eye));camera.location=Vector((0,-distance,eye))
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    for pos,power in [((0,-3.0,2.4),650),((-2.1,1.3,1.8),80),((2.3,-1.2,2.3),100)]:
        bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=5
        o.rotation_euler=(Vector((0,0,.4))-o.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update();anchors=[]
    def anchor(name,support,pos,bounds=None):
        point=world_to_camera_view(scene,camera,Vector(pos));up=world_to_camera_view(scene,camera,Vector(pos)+Vector((0,0,1)))
        ground=world_to_camera_view(scene,camera,Vector((pos[0],pos[1],0)))
        if .06<point.x<.94 and (.22<1-point.y<.92 or support=='ceiling'):
            anchors.append(dict(id=name,support=support,world=list(pos),anchor=[float(point.x),float(1-point.y)],
                unit_height=abs(float(up.y-point.y)),floor_y=float(1-ground.y),view_id=view,support_bounds=bounds))
    for row,y in enumerate((-1.35,.35)):
        for j,x in enumerate((-2.35,-1.55,-.75,.75,1.55,2.35)):
            if kind=='bedroom' and .55<x<1.9 and -.8<y<1.:continue
            if kind=='living' and x<-1.15 and -.4<y<1.:continue
            anchor(f'floor{row}-{j}','floor',(x,y,0.),[-2.75,2.75,-1.75,1.80])
    for j,x in enumerate(np.linspace(back_center-back_width/2+.25,back_center+back_width/2-.25,6)):
        anchor('back'+str(j),'tv_bench' if kind=='living' else 'bench',(float(x),1.15,back_height),[back_center-back_width/2,back_center+back_width/2,.84,1.46])
    if front_table:
        for j,x in enumerate(np.linspace(table_x-table_width/2+.20,table_x+table_width/2-.20,4)):
            anchor('table'+str(j),'table',(float(x),-.5,front_height),[table_x-table_width/2,table_x+table_width/2,-.5-table_depth/2,-.5+table_depth/2])
    for j,x in enumerate(np.linspace(shelf_x-shelf_width/2+.18,shelf_x+shelf_width/2-.18,4)):
        anchor('shelf'+str(j),'shelf',(float(x),1.72,shelf_z+.0225),[shelf_x-shelf_width/2,shelf_x+shelf_width/2,1.59,1.85])
    for j,x in enumerate((-.8,.2,1.1,2.1)):anchor('wall'+str(j),'wall',(x,1.84,1.70))
    anchor('window','window',(-1.9,1.84,1.2))
    ceiling_kind={'living':'home_ceiling_linen','bedroom':'home_ceiling_linen',
                  'hall':'home_ceiling_metal','kitchen':'home_ceiling_metal',
                  'bathroom':'home_ceiling_opal','study':'home_ceiling_linear','utility':'home_ceiling_linear'}[kind]
    ceiling_x={'living':.35,'kitchen':0.,'bathroom':.8,'bedroom':.2,'study':.5,'hall':0.,'utility':.5}[kind]
    anchor('ceiling','ceiling',(ceiling_x,-.45,2.80))
    if kind=='kitchen':anchor('hood','hood',(.95,1.58,1.79))
    if kind=='bathroom':
        anchor('basin','basin',(1.80,1.13,.80),[1.475,2.125,.855,1.60])
        anchor('toilet','fixture_floor',(-2.20,.95,0.))
    if kind in ('kitchen','utility'):anchor('appliance_bay','floor',(2.10,1.12,0.),[1.65,2.60,.70,1.55])
    if kind=='bedroom':
        anchor('wardrobe_bay','floor',(2.39,.95,0.),[1.90,2.88,.50,1.55])
        anchor('bedside_bay','floor',(.30,.55,0.),[.02,.58,.30,.80])
        anchor('dresser_bay','floor',(-2.20,.35,0.),[-2.75,-1.65,-.05,.80])
    if kind=='living':anchor('bookcase_bay','floor',(2.35,.35,0.),[1.94,2.77,.05,.70])
    common={
        'living':['home_book_stack','home_candle'],
        'kitchen':['home_tissue_box','home_storage_tote'],
        'bathroom':['home_drinking_glass','home_candle','home_storage_tote'],
        'bedroom':['home_picture_frame','home_vase','home_book_stack','home_drinking_glass'],
        'study':['home_picture_frame','home_vase','home_candle'],
        'hall':['home_picture_frame','home_vase','home_flower_pot','home_mirror','home_candle','home_book_stack'],
        'utility':['home_soap_dispenser','home_tissue_box','home_clothes_basket','home_radiator','home_storage_tote','home_kettle','home_desk_organizer']}
    allowed=list(dict.fromkeys([k for k,s in specs.items() if s['room']==kind]+common[kind]+['home_window',ceiling_kind]))
    repeat=[k for k in allowed if specs[k]['height_m']<.6 and not set(specs[k]['supports'])&{'wall','ceiling','hood','basin','fixture_floor'}] or allowed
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
        view_id=view,anchors=anchors,kinds=allowed,repeat_kinds=repeat,required_kinds=['home_window']+{
            'living':['home_tv'],'kitchen':['home_fridge'],'bathroom':['home_mirror'],
            'bedroom':['home_bedside_lamp'],'study':['home_monitor'],
            'hall':['home_shoe_rack'],'utility':['home_washing_machine']}.get(kind,[])+[ceiling_kind]+({'kitchen':['home_extractor_hood'],'bathroom':['home_basin_tap','home_toilet']}.get(kind,[])),
        kind_anchor_ids={'home_fridge':['appliance_bay']} if kind=='kitchen' else
                        {'home_washing_machine':['appliance_bay']} if kind=='utility' else
                        {'home_wardrobe':['wardrobe_bay'],'home_bedside_drawer':['bedside_bay'],
                         'home_dresser':['dresser_bay'],'home_coat_stand':['wardrobe_bay'],
                         'home_standing_mirror':['wardrobe_bay']} if kind=='bedroom' else
                        {'home_small_bookshelf':['bookcase_bay']} if kind=='living' else {},
        surfaces=surfaces,
        floor_obstacles=[s['bounds'] for s in surfaces if s['id']!='display_shelf']+
            ({'living':[[-2.70,-.70,.60,1.50]],'bedroom':[[.60,1.90,-.8,1.05]],
              'bathroom':[[-2.45,-1.95,.5,1.55],[1.45,2.15,.85,1.45]],
              'study':[[-.16,.36,-.22,.30]]}.get(kind,[])),
        blocked_anchors={'kitchen':['back4','back5','wall2','shelf3'],'bathroom':['back5','wall3'],
                         'hall':['wall2','wall3','shelf3']}.get(kind,[])))
bpy.context.window.scene=home
if selected:
    previous=json.loads((root/'rooms.json').read_text())['rooms']
    by_id={r['id']:r for r in rooms};rooms=[by_id.get(r['id'],r) for r in previous]
(root/'rooms.json').write_text(json.dumps(dict(schema='shared-home-rooms-1',rooms=rooms),indent=2))
if not selected:bpy.data.libraries.write(str(root/'home_rooms.blend'),{bpy.data.scenes['Home room '+r['template']] for r in rooms},fake_user=True,compress=True)
print('Seven fixed room plates:',[(r['template'],len(r['anchors'])) for r in rooms])
