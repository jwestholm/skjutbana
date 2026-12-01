"""Export one native room plate, camera, fixed depth and shared prop placements."""
import bpy,json,math
import numpy as np
from pathlib import Path
from mathutils import Vector
scene=bpy.context.scene
root=Path(__file__).resolve().parents[2]/'assets/props/home_rooms'
kind=globals().get('ROOM_KIND','living');camera=scene.camera
reference=dict(wall_distance_m=6.3,viewport_physical_width_cm=90.,viewport_physical_height_cm=70.,viewport_bottom_world_cm=105.)
scene.render.pixel_aspect_x=(90/scene.render.resolution_x)/(70/scene.render.resolution_y);scene.render.pixel_aspect_y=1.
items=json.loads(scene['photo_items']);surfaces=json.loads(scene['photo_surfaces'])
for o in scene.objects:
    if o.get('prop_kind'):o.hide_render=True
scene.render.filepath=str(root/('photo_'+kind+'.png'));bpy.ops.render.render(write_still=True)
w,h=scene.render.resolution_x,scene.render.resolution_y
view=np.asarray(camera.matrix_world.inverted());proj=np.asarray(camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),x=w,y=h,scale_x=scene.render.pixel_aspect_x,scale_y=scene.render.pixel_aspect_y))
depth=np.full((h,w),np.inf,dtype='f4');deps=bpy.context.evaluated_depsgraph_get()
for obj in scene.objects:
    if obj.type!='MESH' or obj.hide_render:continue
    evaluated=obj.evaluated_get(deps);mesh=evaluated.to_mesh();mesh.calc_loop_triangles()
    xyz=np.array([evaluated.matrix_world@v.co for v in mesh.vertices]);cam=np.column_stack((xyz,np.ones(len(xyz))))@view.T;z=-cam[:,2]
    clip=cam@proj.T
    with np.errstate(divide='ignore',invalid='ignore'):xy=(clip[:,:2]/clip[:,3,None]*[1,-1]+1)*[w/2,h/2]
    for tri in mesh.loop_triangles:
        ids=list(tri.vertices)
        if np.any(z[ids]<.03):continue
        points=xy[ids];a,b,c=points;d=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(d)<1e-8:continue
        lo=np.maximum(0,np.floor(points.min(0)).astype(int));hi=np.minimum((w,h),np.ceil(points.max(0)).astype(int)+1)
        if np.any(lo>=hi):continue
        yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]];xx=xx+.5-a[0];yy=yy+.5-a[1]
        u=(xx*(c[1]-a[1])-(c[0]-a[0])*yy)/d;v=((b[0]-a[0])*yy-xx*(b[1]-a[1]))/d
        iz=1/z[ids];value=1/(iz[0]+u*(iz[1]-iz[0])+v*(iz[2]-iz[0]));block=depth[lo[1]:hi[1],lo[0]:hi[0]]
        np.minimum(block,np.where((u>=0)&(v>=0)&(u+v<=1),value,np.inf),out=block)
    evaluated.to_mesh_clear()
np.savez_compressed(root/('photo_'+kind+'.depth.npz'),depth=depth)
rotation=camera.matrix_world.to_3x3();basis={name:list(rotation@Vector(axis)) for name,axis in [('right',(1,0,0)),('up',(0,1,0)),('forward',(0,0,-1))]}
basis['eye']=list(camera.location);basis['range_depth_ratio']=reference['wall_distance_m']/(reference['viewport_physical_width_cm']/100)*camera.data.sensor_width/camera.data.lens/50.
path=root/'rooms.json';manifest=json.loads(path.read_text());old=next(r for r in manifest['rooms'] if r['template']==kind)
room=dict(old,image='photo_'+kind+'.png',depth_map='photo_'+kind+'.depth.npz',camera=basis,items=items,surfaces=surfaces,
          anchors=[entry['anchor'] for entry in items],reference=dict(distance_m=50.,geometry=reference),required_kinds=[])
manifest['rooms']=[room if r['template']==kind else r for r in manifest['rooms']]
path.write_text(json.dumps(manifest,indent=2));(root/'ready.json').unlink(missing_ok=True)
for o in scene.objects:
    if o.get('prop_kind'):o.hide_render=False
bpy.data.libraries.write(str(root/('photo_'+kind+'.blend')),{scene},fake_user=True,compress=True)
print('Exported photographic room:',kind,len(items),'placement candidates')
