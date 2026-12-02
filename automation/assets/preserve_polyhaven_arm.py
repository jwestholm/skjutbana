"""Preserve local Poly Haven ARM red/AO that Blender's MR repack drops.

Only explicit *_arm* source images qualify; arbitrary glTF MR red is NOT AO.
No image processing: original JPEG/PNG bytes and UV coordinates are preserved.
"""
import hashlib
import json
from pathlib import Path
import struct

def patch_arm(glb,source):
    glb,source=Path(glb),Path(source)
    original=json.loads(source.read_text());raw=glb.read_bytes()
    magic,version,length=struct.unpack_from('<III',raw)
    if magic!=0x46546c67 or version!=2 or length!=len(raw):raise ValueError('Expected GLB2')
    size,kind=struct.unpack_from('<II',raw,12)
    if kind!=0x4e4f534a:raise ValueError('Expected JSON first')
    doc=json.loads(raw[20:20+size]);offset=20+size
    n,kind=struct.unpack_from('<II',raw,offset)
    if kind!=0x004e4942:raise ValueError('Expected binary buffer')
    binary=bytearray(raw[offset+8:offset+8+n]);count=0;cache={}
    source_mats={m['name']:m for m in original.get('materials',[]) if 'name' in m}
    for mat in doc.get('materials',[]):
        name=mat.get('name','');src=source_mats.get(name)
        if src is None:src=source_mats.get(name.rsplit('.',1)[0])
        if src is None:continue
        info=src.get('pbrMetallicRoughness',{}).get('metallicRoughnessTexture')
        if not info:continue
        image=original['images'][original['textures'][info['index']]['source']]
        uri=image.get('uri','')
        if '_arm' not in Path(uri).stem.lower():continue
        if uri not in cache:
            data=(source.parent/uri).read_bytes()
            digest=hashlib.sha256(data).hexdigest()
            existing=next((i for i,t in enumerate(doc.get('textures',[]))
                if doc['images'][t['source']].get('extras',{}).get('original_arm_sha256')==digest),None)
            if existing is not None:cache[uri]=existing
        if uri not in cache:
            data=(source.parent/uri).read_bytes()
            binary.extend(b'\0'*(-len(binary)%4));begin=len(binary);binary.extend(data)
            view=len(doc.setdefault('bufferViews',[]));doc['bufferViews'].append(dict(buffer=0,byteOffset=begin,byteLength=len(data)))
            index=len(doc.setdefault('images',[]));doc['images'].append(dict(bufferView=view,mimeType='image/png' if Path(uri).suffix.lower()=='.png' else 'image/jpeg',name=Path(uri).stem+' original ARM',extras=dict(original_arm_sha256=hashlib.sha256(data).hexdigest())))
            tex=len(doc.setdefault('textures',[]));doc['textures'].append(dict(source=index));cache[uri]=tex
        new=dict(index=cache[uri],texCoord=info.get('texCoord',0))
        mat.setdefault('pbrMetallicRoughness',{})['metallicRoughnessTexture']=new
        mat['occlusionTexture']=dict(new,strength=src.get('occlusionTexture',{}).get('strength',1.))
        count+=1
    if count:
        binary.extend(b'\0'*(-len(binary)%4));doc['buffers'][0]['byteLength']=len(binary)
        payload=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode();payload+=b' '*(-len(payload)%4)
        out=struct.pack('<III',magic,2,12+8+len(payload)+8+len(binary))+struct.pack('<II',len(payload),0x4e4f534a)+payload+struct.pack('<II',len(binary),0x004e4942)+binary
        glb.write_bytes(out)
    return count
