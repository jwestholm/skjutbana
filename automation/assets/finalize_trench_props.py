"""Pack rendered part silhouettes and fragment sprites into shared prop data."""
from pathlib import Path
import json
import struct
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[2]/'assets/props/trench_field'

def polygons(mask):
    contours,hierarchy=cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:return []
    result=[]
    for index,c in enumerate(contours):
        if hierarchy[0,index,3]!=-1 or cv2.contourArea(c)<1:continue
        outer=c[:,0,:].tolist();child=int(hierarchy[0,index,2])
        while child!=-1:
            hole=contours[child][:,0,:].tolist()
            if len(hole)>=3:
                # Join a hole to its surrounding contour with a zero-area
                # bridge. The existing polygon even/odd test preserves the
                # opening; a lantern cage must not get a solid rectangular hitbox.
                distance=((np.array(outer)[:,None,:]-np.array(hole)[None,:,:])**2).sum(2)
                a,b=np.unravel_index(distance.argmin(),distance.shape)
                loop=hole[b:]+hole[:b+1]
                outer=outer[:a+1]+loop+[outer[a]]+outer[a+1:]
            child=int(hierarchy[0,child,0])
        if len(outer)>=3:result.append(outer)
    return result

def build(root=None,kinds=None):
    ROOT=Path(root) if root is not None else globals()['ROOT']
    catalog={'schema':'shared-props-1','units':'metres, Y up','props':{}}
    views={}
    for path in sorted([*ROOT.glob('*/definition.json'),*ROOT.glob('*/views/*/definition.json')]):
        if kinds is not None and path.relative_to(ROOT).parts[0] not in kinds:continue
        kind=path.relative_to(ROOT).parts[0];prefix=path.parent.relative_to(ROOT).as_posix()
        spec=json.loads(path.read_text());raw={};union=None
        blob=(ROOT/spec['model_3d']).read_bytes();length=struct.unpack_from('<I',blob,12)[0]
        gl=json.loads(blob[20:20+length])
        spec['preview_clips_3d']=[a.get('name','') for a in gl.get('animations',[])]
        spec['animation_3d']='engine_debris_physics'
        for part in spec['parts']:
            image=cv2.imread(str(path.parent/(part+'_01.png')),cv2.IMREAD_UNCHANGED)
            if image is None or image.shape[2]!=4:raise ValueError('missing RGBA '+kind+'/'+part)
            raw[part]=image;mask=(image[:,:,3]>=(8 if spec['parts'][part].get('selectable') is False or spec['parts'][part]['material']=='glass' else 128)).astype('uint8')
            union=mask if union is None else union|mask
        yy,xx=np.where(union);h,w=union.shape
        x0=max(0,int(xx.min())-2);y0=max(0,int(yy.min())-2);x1=min(w,int(xx.max())+3);y1=min(h,int(yy.max())+3)
        spec['crop']=[x0,y0,x1-x0,y1-y0];spec['render_size']=[w,h]
        for layer,(part,p) in enumerate(spec['parts'].items()):
            image=raw[part];cut=image[y0:y1,x0:x1];mask=(cut[:,:,3]>=(8 if p.get('selectable') is False or p['material']=='glass' else 128)).astype('uint8')
            shapes=polygons(mask)
            if not 1<=len(shapes)<=8:raise ValueError(f'{kind}/{part}: {len(shapes)} collision components')
            p['polygons']=[[[float(x/cut.shape[1]),float(y/cut.shape[0])] for x,y in poly] for poly in shapes]
            p['sprite']=f'{prefix}/{part}.png';p['layer']=p.get('layer',layer)
            cv2.imwrite(str(ROOT/p['sprite']),cut)
            damage=path.parent/(part+'_damaged_01.png')
            if damage.is_file():
                damaged=cv2.imread(str(damage),cv2.IMREAD_UNCHANGED)
                p['damaged_sprite']=f'{prefix}/{part}_damaged.png'
                cv2.imwrite(str(ROOT/p['damaged_sprite']),damaged[y0:y1,x0:x1])
                spec['damaged_model_3d']=f'{kind}/{kind}_damaged.glb'
            fragment_file=path.parent/(part+('_damaged' if damage.is_file() else '')+'_fragments.json')
            fragments=json.loads(fragment_file.read_text());p['fragments']=[]
            source=cv2.imread(str(damage),cv2.IMREAD_UNCHANGED) if damage.is_file() else image
            for index,f in enumerate(fragments):
                fm=np.zeros((h,w),dtype='uint8')
                for triangle in f.pop('triangles'):
                    points=np.round(np.asarray(triangle)*np.array((w,h))).astype('i4')
                    cv2.fillConvexPoly(fm,points,255)
                alpha=np.minimum(fm,source[:,:,3]);fy,fx=np.where(alpha)
                if not len(fx):continue
                cx,cy=np.round(np.array(f['pixel_center'])*np.array((w,h))).astype(int)
                radius=max(abs(int(fx.min())-cx),abs(int(fx.max())-cx),abs(int(fy.min())-cy),abs(int(fy.max())-cy))+2
                sprite=np.zeros((radius*2+1,radius*2+1,4),dtype='uint8')
                bx0,by0=max(0,cx-radius),max(0,cy-radius);bx1,by1=min(w,cx+radius+1),min(h,cy+radius+1)
                block=source[by0:by1,bx0:bx1].copy();block[:,:,3]=alpha[by0:by1,bx0:bx1]
                sprite[by0-cy+radius:by1-cy+radius,bx0-cx+radius:bx1-cx+radius]=block
                suffix='_damaged' if damage.is_file() else ''
                f['sprite']=f'{prefix}/{part}{suffix}_piece_{index:03d}.png';cv2.imwrite(str(ROOT/f['sprite']),sprite)
                p['fragments'].append(f)
            if not p['fragments'] and not p.get('fixed'):raise ValueError('no visible pieces '+kind+'/'+part)
        if path.parent.parent.name=='views':views.setdefault(kind,{})[path.parent.name]=spec
        else:catalog['props'][kind]=spec
    for kind,variants in views.items():
        spec=json.loads(json.dumps(variants.get('iso_left',next(iter(variants.values())))))
        spec['views']=variants;catalog['props'][kind]=spec
    (ROOT/'catalog.json').write_text(json.dumps(catalog,separators=(',',':'),ensure_ascii=False))
    print('Shared catalog:',[(k,len(v['parts'])) for k,v in catalog['props'].items()])

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--root');args=parser.parse_args();build(args.root)
