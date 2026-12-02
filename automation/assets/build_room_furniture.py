"""Extract native room furnishings into shared, individually breakable props.

Keeps architecture fixed; every selected furnishing is exported from its real
mesh, with named structural parts and original world placement. No hitboxes.
"""
import bpy,json,math,runpy,traceback
import numpy as np
from pathlib import Path
from collections import defaultdict
from mathutils import Matrix,Vector
BASE=Path(__file__).parent;ROOT=BASE.parents[1]/'assets/props/home_furniture';ROOT.mkdir(parents=True,exist_ok=True)
HOME=ROOT.parent/'home_rooms';manifest=json.loads((HOME/'rooms.json').read_text())
report=Path('/tmp/pang_furniture_build_20261202.json');state=dict(status='scheduled',completed=[],remaining=list(globals().get('ROOM_KINDS',[r['template'] for r in manifest['rooms']])));report.write_text(json.dumps(state))
asset=bpy.data.scenes.get('Home furniture props') or bpy.data.scenes.new('Home furniture props')
asset['asset_root']=str(ROOT);definitions=json.loads((ROOT/'authoring_specs.json').read_text()) if (ROOT/'authoring_specs.json').exists() else {};placements=json.loads((ROOT/'placements.json').read_text()) if (ROOT/'placements.json').exists() else {};materials={}

def material(source):
    if source.name in materials:return materials[source.name]
    m=source.copy();m.name='Prop '+source.name
    b=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if b and b.inputs['Base Color'].is_linked and not any(n.type=='TEX_IMAGE' for n in m.node_tree.nodes):
        c=np.array(b.inputs['Base Color'].default_value[:3]);rng=np.random.default_rng(sum(map(ord,source.name)))
        y,x=np.mgrid[:256,:256];grain=.90+.08*np.sin(x*.45+4*np.sin(y*.025))+rng.normal(0,.012,x.shape)
        rgba=np.ones((256,256,4),dtype='f4');rgba[:,:,:3]=np.clip(grain[:,:,None]*c,0,1)
        im=bpy.data.images.new('Furniture grain '+source.name,width=256,height=256,alpha=True);im.pixels.foreach_set(rgba.ravel());im.pack()
        for link in list(b.inputs['Base Color'].links):m.node_tree.links.remove(link)
        tex=m.node_tree.nodes.new('ShaderNodeTexImage');tex.image=im;m.node_tree.links.new(tex.outputs['Color'],b.inputs['Base Color'])
    materials[source.name]=m;return m

def classify(kind,o):
    x,y,z=o.location;dx,dy,dz=o.dimensions;name=o.name;mat=' '.join(m.name.lower() for m in o.data.materials if m)
    if kind=='living':
        if name.startswith(('Sofa frame','Upholstered arm','Chaise base','Sofa foot')):return 'sofa','leg' if name.startswith('Sofa foot') else 'frame'
        if name.startswith(('Seat cushion','Back cushion','Chaise cushion','Linen throw pillow')):return name.split('.')[0].lower().replace(' ','_')+'_'+name.rsplit('.',1)[-1],'cushion'
        if name.startswith(('Round oak table','Table leg')):return 'coffee_table','leg' if name.startswith('Table leg') else 'top' if z>.3 else 'shelf'
        if name.startswith('Cabinet '):return 'display_cabinet','door' if 'doors' in name else 'shelf' if 'shelf' in name else 'frame'
        if name.startswith('Soft curtain'):return 'curtain_'+('left' if y<0 else 'right'),'fabric'
        if name.startswith('Wool area rug'):return 'rug','fabric'
        if name.startswith('Window sill'):return 'window_sill','top'
        return None
    if max(dx,dy,dz)>4.4:return None
    if any(w in mat for w in ('backsplash','ceramic','tile')):return None
    if z<.035:
        if 'rug' in mat or 'runner' in mat:return 'rug','fabric'
        # Stripes sit on top of the hall runner.
        if kind=='hall' and abs(dx-1.08)<.02 and dy<.04:return 'rug','fabric'
        return None
    if kind=='hall' and y>=1.775 and z<1.01:return None
    if (abs(x)>2.70 or y>1.82):
        if abs(x+1.9)<.02 and abs(y-1.94)<.02 and abs(dz-.055)<.01:return 'window_sill','top'
        return None
    if 'linen' in mat and dz>1. and dx<.06:return 'curtain_'+('left' if x<-1.9 else 'right'),'fabric'
    if 'brass' in mat and dx>1. and dy<.06 and dz<.06:return 'curtain_rail','frame'
    if kind=='study' and -.15<y<.45 and abs(x-.25)<.55 and z<1.15:return 'chair','seat' if dz<.12 and dx>.4 else 'back' if dz>.45 and dy<.12 else 'leg'
    if kind=='kitchen':
        chair=min((-.95,.25),key=lambda xx:abs(x-xx))
        if abs(x-chair)<.24 and -.20<y<.23 and (abs(dx-.035)<.003 or abs(dx-.42)<.01 or abs(dx-.43)<.01):return 'chair_'+str(round(chair,2)).replace('-','m').replace('.','_'),'leg' if dz>.35 and dx<.06 else 'seat' if dz<.1 else 'back'
    if kind=='bedroom' and x>.45 and y<1.1 and z<1.1:
        if 'linen' in mat and dz>.15:return 'pillow_'+str(round(x,2)).replace('.','_'),'cushion'
        return 'bed','mattress' if 'upholstery' in mat or 'linen' in mat else 'leg' if dx<.1 else 'frame'
    if kind=='hall' and x>1.4 and 1.65<y<1.775:return 'door','handle' if max(dx,dy,dz)<.1 else 'panel'
    if kind=='utility' and y>1.76:return 'peg_rail','peg' if dx<.2 else 'frame'
    table={'kitchen':(-.35,1.8,.90,.74),'study':(.25,1.7,.70,.74)}.get(kind)
    if table:
        tx,tw,td,th=table
        if tx-tw/2-.05<x<tx+tw/2+.05 and -.5-td/2-.08<y<-.5+td/2+.08 and z<th+.05:
            if dy<.06 and dx>.2:return 'table','drawer' if dz>.05 else 'handle'
            return 'table','top' if dz<.1 and dx>.5 else 'leg' if dx<.1 else 'frame'
    if kind=='study' and y>.8:return 'bookcase','shelf' if dz<.08 and dx>.2 else 'frame'
    if y>1.5 and dz<.1 and dy>.15:return 'wall_shelf','top'
    if kind=='bathroom' and x>1.44 and .8<y<1.5 and z<.85:return 'basin_cabinet','frame'
    if .76<y<1.51 and z<1.1:
        return 'rear_cabinet','door' if dy<.06 and dz>.1 else 'handle' if dy<.06 else 'top' if dz<.1 and dx>.5 else 'leg' if dx<.1 else 'frame'
    if kind=='hall' and y>1.5:return None
    # Remaining non-architectural furnishing details are still real props.
    return 'detail_'+name.lower().replace('.','_'),'body'


def build(kind):
    room=next(r for r in manifest['rooms'] if r['template']==kind)
    if kind=='living':scene=next(s for s in reversed(list(bpy.data.scenes)) if s.name.startswith('Living room — photographic reference'))
    else:scene=bpy.data.scenes['Home room '+kind]
    bpy.context.window.scene=scene
    groups=defaultdict(list)
    for o in scene.objects:
        if o.type!='MESH' or (o.get('prop_kind') and not o.get('furniture_source')):continue
        selection=classify(kind,o)
        if selection:groups[selection[0]].append((o,selection[1]))
    for obj in list(asset.objects):
        if str(obj.get('prop_kind','')).startswith('furn_'+kind+'_'):bpy.data.objects.remove(obj,do_unlink=True)
    for k in list(definitions):
        if k.startswith('furn_'+kind+'_'):definitions.pop(k)
    entries=[]
    for group,objects in groups.items():
        k='furn_'+kind+'_'+group
        bpy.context.window.scene=asset
        root=bpy.data.objects.new(k,None);asset.collection.objects.link(root);root['prop_kind']=k
        xyz=np.array([o.matrix_world@Vector(v) for o,_ in objects for v in o.bound_box]);origin=np.r_[xyz[:,:2].mean(0),xyz[:,2].min()]
        parts={};counts=defaultdict(int);copied=[];nodes={}
        # Pleats/trim belonging to one physical component stay one part.
        for original,role in objects:
            if role in ('frame','fabric'):part=role
            else:part=role+'_'+str(counts[role]);counts[role]+=1
            obj=original.copy();obj.data=original.data.copy();obj.animation_data_clear();asset.collection.objects.link(obj)
            obj.parent=None;obj.matrix_world=Matrix.Translation(-Vector(origin))@original.matrix_world
            bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
            bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);obj.select_set(False);obj.parent=root
            obj.name=k+'.'+part+'.'+str(len(copied));obj['prop_kind']=k;obj['prop_part']=part
            for i,m in enumerate(obj.data.materials):obj.data.materials[i]=material(m)
            mat=' '.join(m.name.lower() for m in obj.data.materials if m)
            typ='fabric' if any(s in mat for s in ('linen','upholstery','sofa','rug','runner','curtain','wool')) or role in ('cushion','fabric','mattress') else 'metal' if any(s in mat for s in ('metal','brass','steel','enamel')) else 'wood'
            parts.setdefault(part,dict(material=typ,integrity=2 if role=='frame' else 1,detach=[],effect='fabric_detach' if typ=='fabric' else 'metal_fall' if typ=='metal' else 'wood_split',whole_on_break=True))
            copied.append(obj);original['furniture_source']=True;original['furniture_kind']=k;original['prop_kind']=k;original['prop_part']=part
        # Cabinet handles belong to the door they are physically mounted on.
        for obj in copied:
            p=obj['prop_part']
            if p.startswith('handle'):
                doors=[q for q in copied if q['prop_part'].startswith(('door','drawer','panel'))]
                if doors:
                    center=np.mean([v.co[:] for v in obj.data.vertices],0)
                    door=min(doors,key=lambda q:np.linalg.norm(np.mean([v.co[:] for v in q.data.vertices],0)-center))
                    obj['prop_part']=door['prop_part'];parts.pop(p,None)
        path=ROOT/k;path.mkdir(exist_ok=True)
        bpy.ops.object.select_all(action='DESELECT');root.select_set(True)
        for obj in copied:obj.select_set(True)
        bpy.context.view_layer.objects.active=root
        bpy.ops.export_scene.gltf(filepath=str(path/(k+'.glb')),export_format='GLB',use_selection=True,use_active_scene=True,export_extras=True,export_animations=False)
        for obj in copied:obj.select_set(False)
        root.select_set(False)
        lo=xyz.min(0)-origin;hi=xyz.max(0)-origin
        defs=dict(label=group.replace('_',' ').capitalize(),room=kind,supports=['floor','wall'],span_m=float(max(hi-lo))*1.6,
            height_m=float(hi[2]-lo[2]),footprint_m=(hi-lo)[:2].tolist(),bounds_m=[lo.tolist(),hi.tolist()],
            model_3d=k+'/'+k+'.glb',authoring='home_furniture.blend',parts=parts,animation_3d='engine_debris_physics',
            collapse_on=[p for p in parts if p.startswith('leg')]+(['frame'] if 'frame' in parts else []),furniture=True)
        definitions[k]=defs
        entries.append(dict(kind=k,anchor=dict(id='furniture_'+group,support='floor',world=origin.tolist(),furniture=True),group=group))
        root.location=((len(definitions)%8)*4.,(len(definitions)//8)*4.,0.)
    placements[kind]=entries
    bpy.context.window.scene=scene
    room['furniture']=entries
    # Save the clean architecture/depth with furnishing meshes omitted.
    runpy.run_path(str(BASE/'export_photo_room.py'),init_globals={'ROOM_KIND':kind})
    return room


def tick():
    kind=state['remaining'][0];previous=json.loads((HOME/'rooms.json').read_text());state.update(status='exporting',current=kind);report.write_text(json.dumps(state))
    try:
        room=build(kind)
        # export_photo_room reads its own manifest; merge the furniture entries.
        path=HOME/'rooms.json';current=json.loads(path.read_text())
        for r in current['rooms']:
            if r['template']==kind:
                r['furniture']=room['furniture']
                r['items']=next(old['items'] for old in previous['rooms'] if old['template']==kind)
                r['kinds']=[k for k in r['kinds'] if not k.startswith('furn_'+kind+'_')]+[entry['kind'] for entry in room['furniture']]
        path.write_text(json.dumps(current,indent=2))
        (ROOT/'authoring_specs.json').write_text(json.dumps(definitions,indent=2))
        (ROOT/'placements.json').write_text(json.dumps(placements,indent=2))
        state['completed'].append(kind);state['remaining'].pop(0);state['status']='complete' if not state['remaining'] else 'scheduled'
        if not state['remaining']:
            for i,k in enumerate(definitions):
                root=next(o for o in asset.objects if o.type=='EMPTY' and o.get('prop_kind')==k);root.location=((i%8)*4.,(i//8)*4.,0.)
            bpy.data.libraries.write(str(ROOT/'home_furniture.blend'),{asset},fake_user=True,compress=True)
        report.write_text(json.dumps(state));return 1. if state['remaining'] else None
    except Exception:
        state.update(status='failed',error=traceback.format_exc());report.write_text(json.dumps(state));return None
bpy.app.timers.register(tick,first_interval=1.)
print('Scheduled native room-furniture extraction for seven rooms')
