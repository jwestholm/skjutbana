"""PBR side-channel contract: trench draw tuples and default texture IO stay stable."""
import io
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'assets/games/infinite_trench/3d'))
import field_props

class Resource:
    serial=0
    def __init__(self):
        Resource.serial+=1;self.glo=Resource.serial;self.releases=0
    def build_mipmaps(self):pass
    def release(self):self.releases+=1

class Context:
    def __init__(self):self.textures=[]
    def texture(self,*args):
        r=Resource();self.textures.append(r);return r
    def buffer(self,*args):return Resource()
    def vertex_array(self,*args):return Resource()

class Document:
    def __init__(self,path):
        self.json=dict(nodes=[dict(name='screen',mesh=0,extras=dict(prop_part='screen'))],
            meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,NORMAL=1,TEXCOORD_0=2),indices=3,material=0)])],
            materials=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicRoughnessTexture=dict(index=2),roughnessFactor=.8,metallicFactor=.4),
                            normalTexture=dict(index=1,scale=.7),occlusionTexture=dict(index=2,strength=.6),emissiveTexture=dict(index=3))],
            textures=[dict(source=i) for i in range(4)])
    def accessor(self,index):
        return [np.array([[0,0,0],[1,0,0],[0,1,0]]),np.tile([0,0,1],(3,1)),np.array([[0,0],[1,0],[0,1]]),np.array([0,1,2])][index]
    def image_bytes(self,index):
        b=io.BytesIO();Image.new('RGBA',(1,1),(128,128,255,255)).save(b,format='PNG');return b.getvalue()

class Tests(unittest.TestCase):
    def model(self,pbr):
        ctx=Context()
        with patch.object(field_props,'GLBDocument',Document):m=field_props.PropModel(ctx,None,'unused',load_pbr=pbr)
        return ctx,m
    def test_trench_default_keeps_six_fields_and_only_albedo(self):
        ctx,m=self.model(False)
        self.assertEqual(len(ctx.textures),1);self.assertEqual(len(m.draws[0]),6)
        self.assertEqual(m.surface_maps,{})
    def test_arm_reuses_texture_but_keeps_strength_and_factors(self):
        ctx,m=self.model(True);maps=m.surface_maps[m.draws[0][2].glo]
        self.assertEqual(len(ctx.textures),4);self.assertIs(maps['mr'],maps['ao'])
        self.assertEqual((maps['normal_scale'],maps['ao_strength']),(.7,.6))
        self.assertEqual(m.surface_materials[m.draws[0][2].glo],(.8,.4))
        self.assertTrue(maps['albedo_srgb']);self.assertEqual(len(m.draws[0]),6)
        m.release();self.assertTrue(all(r.releases==1 for r in m.resources))
    def test_cutout_is_opaque_after_its_own_alpha_test(self):
        class Cutout(Document):
            def __init__(self,path):
                super().__init__(path);self.json['materials'][0].update(alphaMode='MASK',alphaCutoff=.65)
        with patch.object(field_props,'GLBDocument',Cutout):m=field_props.PropModel(Context(),None,'unused',load_pbr=True)
        maps=m.surface_maps[m.draws[0][2].glo]
        self.assertEqual((maps['alpha_mode'],maps['alpha_cutoff']),(1,.65))

    def test_other_uv_set_is_not_silently_sampled_from_uv0(self):
        class OtherUV(Document):
            def __init__(self,path):
                super().__init__(path);self.json['materials'][0]['normalTexture']['texCoord']=1
        with patch.object(field_props,'GLBDocument',OtherUV):m=field_props.PropModel(Context(),None,'unused',load_pbr=True)
        self.assertIsNone(m.surface_maps[m.draws[0][2].glo]['normal'])


class ArmTests(unittest.TestCase):
    def fixture(self,root,arm=True):
        import json,struct
        image=io.BytesIO();Image.new('RGB',(1,1),(33,144,232)).save(image,format='PNG');data=image.getvalue()
        name='source_arm_1k.png' if arm else 'source_rough_1k.png'
        (root/name).write_bytes(data)
        source=dict(materials=[dict(name='surface',pbrMetallicRoughness=dict(metallicRoughnessTexture=dict(index=0)))],textures=[dict(source=0)],images=[dict(uri=name)])
        (root/'source.gltf').write_text(json.dumps(source))
        original=dict(asset=dict(version='2.0'),materials=source['materials'],buffers=[dict(byteLength=len(data))],bufferViews=[dict(buffer=0,byteOffset=0,byteLength=len(data))],images=[dict(bufferView=0,mimeType='image/png')],textures=[dict(source=0)])
        j=json.dumps(original).encode();j+=b' '*(-len(j)%4);binary=data+b'\0'*(-len(data)%4)
        out=struct.pack('<III',0x46546c67,2,28+len(j)+len(binary))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(binary),0x004e4942)+binary
        p=root/'model.glb';p.write_bytes(out);return p,root/'source.gltf',data
    def test_original_arm_bytes_red_and_idempotence(self):
        import tempfile
        from automation.assets.preserve_polyhaven_arm import patch_arm
        from gltf_actor import GLBDocument
        with tempfile.TemporaryDirectory() as d:
            p,source,data=self.fixture(Path(d));self.assertEqual(patch_arm(p,source),1)
            first=p.read_bytes();doc=GLBDocument(p);m=doc.json['materials'][0]
            self.assertEqual(m['occlusionTexture']['index'],m['pbrMetallicRoughness']['metallicRoughnessTexture']['index'])
            tex=doc.json['textures'][m['occlusionTexture']['index']]
            self.assertEqual(doc.image_bytes(tex['source']),data)
            self.assertEqual(patch_arm(p,source),1);self.assertEqual(p.read_bytes(),first)
    def test_generic_metallic_roughness_red_is_not_assumed_to_be_ao(self):
        import tempfile
        from automation.assets.preserve_polyhaven_arm import patch_arm
        with tempfile.TemporaryDirectory() as d:
            p,source,data=self.fixture(Path(d),False);before=p.read_bytes()
            self.assertEqual(patch_arm(p,source),0);self.assertEqual(p.read_bytes(),before)

class PhotoSceneTests(unittest.TestCase):
    def test_embedded_pbr_renders_without_external_detail_cache(self):
        import tempfile
        from content.games import home_room_meshes
        with tempfile.TemporaryDirectory() as d,patch.object(home_room_meshes,'DETAIL_ROOT',Path(d)):
            r=home_room_meshes.RoomMeshes((64,64))
            try:
                self.assertIsNone(r.detail_textures)
                spec=r.definition('home_tv')
                objects=[types.SimpleNamespace(object_id=p,entity_id='tv',part_id=p,visible=True,
                    damage_model=types.SimpleNamespace(depleted=False),
                    geometry=types.SimpleNamespace(x=0,y=0,width=64,height=64),
                    world=types.SimpleNamespace(world_x_m=0.,world_y_m=0.,world_z_m=0.),
                    metadata=dict(prop_kind='home_tv',prop_scale=1.,prop_heading=0.)) for p in spec['parts']]
                vp=np.eye(4);vp[0,0]=vp[1,1]=1.5;vp[1,3]=-.5;vp[2,2]=-.1
                with patch.object(home_room_meshes,'active_prop_lights',return_value=[]):
                    image=r.render(objects,types.SimpleNamespace(bodies={}),vp,np.array([0.,.5,2.]),
                        np.array([0.,0.,-1.]),np.full((64,64),np.inf,dtype='f4'),update_hit_shapes=False)
                import pygame
                self.assertGreater(int(pygame.surfarray.array_alpha(image).sum()),0)
                self.assertEqual(r.ctx.error,'GL_NO_ERROR')
            finally:r.close()

if __name__=='__main__':unittest.main()
