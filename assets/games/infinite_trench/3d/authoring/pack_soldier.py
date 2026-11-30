"""Pack Blender's rest snapshot without changing the game's palette contract."""
from pathlib import Path
import json
import struct
import numpy as np

def pack(work, output):
    work=Path(work);parts=np.load(work/'skin.npz');materials=json.loads((work/'materials.json').read_text())
    data=bytearray();views=[];accessors=[];images=[];textures=[];mats=[];primitives=[]
    def view(raw):
        data.extend(b'\0'*((-len(data))%4));offset=len(data);data.extend(raw)
        views.append(dict(buffer=0,byteOffset=offset,byteLength=len(raw)));return len(views)-1
    def acc(a,typ,component=5126):
        a=np.ascontiguousarray(a,dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[component])
        spec=dict(bufferView=view(a.tobytes()),componentType=component,count=len(a),type=typ)
        if typ=='VEC3':spec.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
        accessors.append(spec);return len(accessors)-1
    for i,meta in enumerate(materials):
        pbr=dict(baseColorFactor=meta['color'],roughnessFactor=.85,metallicFactor=.0)
        if meta['image']:
            images.append(dict(bufferView=view((work/meta['image']).read_bytes()),mimeType='image/png'))
            textures.append(dict(source=len(images)-1,sampler=0));pbr['baseColorTexture']=dict(index=len(textures)-1)
        mats.append(dict(name=meta['name'],pbrMetallicRoughness=pbr))
        v=parts[f'v{i}'];idx=parts[f'i{i}'];attrs={}
        for name,sl,typ,comp in [('POSITION',slice(0,3),'VEC3',5126),('NORMAL',slice(3,6),'VEC3',5126),
                               ('TEXCOORD_0',slice(6,8),'VEC2',5126),('JOINTS_0',slice(8,12),'VEC4',5123),
                               ('WEIGHTS_0',slice(12,16),'VEC4',5126)]:attrs[name]=acc(v[:,sl],typ,comp)
        primitives.append(dict(attributes=attrs,indices=acc(idx,'SCALAR',5125),material=i))
    # All rest vertices are already in the game's metre coordinate space;
    # TacticalEnemyRenderer supplies deformation matrices directly each frame.
    bind=acc(np.tile(np.eye(4,dtype='f4').T.flatten(),(16,1)),'MAT4')
    gl=dict(asset=dict(version='2.0',generator='Skyttegrav Blender soldier authoring'),
            scene=0,scenes=[dict(nodes=list(range(17)))],
            nodes=[dict(name='Russian infantry',mesh=0,skin=0)]+[dict(name=str(i)) for i in range(16)],
            skins=[dict(joints=list(range(1,17)),inverseBindMatrices=bind)],meshes=[dict(primitives=primitives)],
            materials=mats,images=images,textures=textures,samplers=[dict(magFilter=9729,minFilter=9987)],
            accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(data))])
    encoded=json.dumps(gl,separators=(',',':')).encode();encoded+=b' '*((-len(encoded))%4)
    data.extend(b'\0'*((-len(data))%4))
    blob=struct.pack('<4sII',b'glTF',2,28+len(encoded)+len(data))+struct.pack('<I4s',len(encoded),b'JSON')+encoded+struct.pack('<I4s',len(data),b'BIN\0')+data
    Path(output).write_bytes(blob)
    print(f'{output}: {len(blob):,} bytes, {len(primitives)} batches')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('work');p.add_argument('output');args=p.parse_args()
    pack(args.work,args.output)
