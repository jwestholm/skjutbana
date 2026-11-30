"""Real EGL draw + exact frozen-mesh damage for the shared trench props."""
import os
os.environ.setdefault('LIBGL_ALWAYS_SOFTWARE','1')
import sys
from pathlib import Path
import unittest
from types import SimpleNamespace as S
import numpy as np
import moderngl

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'assets/games/infinite_trench/3d'))
from field_props import FieldProps
from trench_3d_test import perspective,view_from,shared_prop_layout,dugout_shared_props,branch_length,branch_type,DAILY_FOOTPRINTS
from enemy_system import ray_from_screen
from shot_geometry import WorldShotMesh

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.ctx=moderngl.create_standalone_context(backend='egl',require=330)
    @classmethod
    def tearDownClass(cls):cls.ctx.release()
    def setUp(self):
        self.props=FieldProps(self.ctx,lambda a,b:((f'fixture:0:{i*2:.6f}',k,(i*2.,0.,0.),0.,1.,0.) for i,k in enumerate(('field_lantern','field_lantern')) if a<=i*2<b))
        self.props.sync(-1,5)
    def tearDown(self):self.props.release()
    def frame(self,eye=(0,.24,-1.5),target=(0,.21,0),parts=None):
        vp=perspective(55,1.,.03,20.)@view_from(eye,target)
        frozen=self.props.freeze(-1,5) if parts is None else parts
        return S(width=512,height=512,view_projection=vp,prop_parts=frozen,world_shot_meshes=tuple(p.mesh for p in frozen))
    def point(self,frame,part):
        # Choose the centroid of an actually front-visible mesh triangle.
        candidates=[p for p in frame.prop_parts if p.snapshot and p.snapshot['entity_id']=='fixture:0:0.000000' and p.snapshot['part_id']==part]
        for p in candidates:
            for tri in zip(p.mesh.p0,p.mesh.edge1,p.mesh.edge2):
                center=tri[0]+(tri[1]+tri[2])/3
                clip=frame.view_projection@np.r_[center,1.]
                ndc=clip[:2]/clip[3];x,y=(ndc[0]+1)*frame.width/2-.5,(1-ndc[1])*frame.height/2-.5
                origin,direction=ray_from_screen(x,y,frame.width,frame.height,frame.view_projection)
                first=[(h.distance,q) for q in frame.prop_parts if (h:=q.mesh.first_hit(origin,direction,20.))]
                if first and min(first,key=lambda a:a[0])[1] is p:return x,y,origin,direction
        self.fail('no visible triangle for '+part)
    def test_real_glass_hit_turns_off_only_this_lamp_and_survives_revisit(self):
        frame=self.frame();x,y,o,d=self.point(frame,'globe')
        result=self.props.hit(x,y,frame,o,d)
        self.assertIsNotNone(result);self.assertEqual(result.part_id,'globe')
        self.assertEqual(len(self.props.lights(-1,5)),1)
        self.assertGreater(len(self.props.effects.physics.bodies),0)
        self.props.sync(200,300)
        self.assertFalse(self.props.effects.physics.bodies);self.assertFalse(self.props.frozen_cache)
        self.props.sync(-1,5)
        self.assertTrue(self.props.effects.physics.bodies)
        self.assertEqual(len(self.props.lights(-1,5)),1)
        self.assertIsNone(self.props.hit(x,y,frame,o,d))
        self.props.reset();self.props.sync(-1,5)
        self.assertEqual(len(self.props.lights(-1,5)),2)
        self.assertIsNone(self.props.hit(x,y,frame,o,d)) # old generation
    def test_real_wall_in_front_blocks_prop_damage(self):
        frame=self.frame();x,y,o,d=self.point(frame,'globe')
        wall=np.zeros((6,9),'f4');wall[:,:3]=[(-1,-1,-.7),(1,-1,-.7),(1,2,-.7),(-1,-1,-.7),(1,2,-.7),(-1,2,-.7)];wall[:,8]=0
        frame.world_shot_meshes+=(WorldShotMesh(wall),)
        self.assertIsNone(self.props.hit(x,y,frame,o,d));self.assertEqual(len(self.props.lights(-1,5)),2)
    def test_small_distant_triangle_uses_pixel_centre_convention(self):
        frame=self.frame(eye=(.3,.24,-6.))
        x,y,o,d=self.point(frame,'globe')
        self.assertIsNotNone(self.props.hit(x,y,frame,o,d))

    def test_rotated_dented_prop_releases_at_its_actual_3d_transform(self):
        from src.engine.game_objects.physics import rotation_matrix
        from src.engine.game_objects.props import fragment_transforms
        import math
        self.props.layout=lambda a,b:(('can:0.000000','drink_can',(3.,0.,4.),1.2,1.,0.),)
        self.props.reset();self.props.sync(-1,1)
        obj=self.props.manager.objects[0]
        self.props.manager.resolve_hit(S(shot_id=None,game_x=.5,game_y=.5))
        self.props.effects.flush();self.assertFalse(obj.hittable)
        transform=np.eye(4);transform[:3,:3]=rotation_matrix((math.cos(.6),0.,math.sin(.6),0.));transform[:3,3]=(3,0,4)
        model=self.props._model('drink_can',True)
        for body in self.props.effects.physics.bodies.values():
            for name,matrix in fragment_transforms(body):np.testing.assert_allclose(matrix,transform@model.rest[name],atol=2e-6)
    def test_all_catalog_models_draw_intact_and_terminal_material_variants(self):
        import json
        from src.engine.game_objects.props import ASSET_ROOT
        catalog=json.loads((ASSET_ROOT/'catalog.json').read_text())['props']
        color=self.ctx.texture((256,256),4);depth=self.ctx.depth_renderbuffer((256,256));fbo=self.ctx.framebuffer([color],depth);fbo.use()
        self.ctx.enable(moderngl.DEPTH_TEST)
        try:
            for kind,spec in catalog.items():
                with self.subTest(kind=kind):
                    self.props.layout=lambda a,b,k=kind:((f'asset:{k}:0.000000',k,(0.,0.,0.),0.,1.,0.),)
                    self.props.reset();self.props.sync(-1,1)
                    h=spec['height_m'];eye=(h*1.6,h*1.1,h*2.6)
                    vp=perspective(45,1.,.005,20.)@view_from(eye,(0,h*.48,0))
                    fbo.clear(.08,.08,.08,1.)
                    self.props.draw(vp,eye,0.,[], -1,1)
                    pixels=np.frombuffer(fbo.read(components=3),dtype='u1').reshape(256,256,3)
                    self.assertGreater(np.count_nonzero(pixels.max(2)-pixels.min(2)>3),200)
                    self.assertTrue(self.props.freeze(-1,1))
                    if spec.get('damaged_model_3d'):self.assertTrue(self.props._model(kind,True).draws)
        finally:fbo.release();depth.release();color.release()
    def test_seeded_existing_anchors_are_unique_and_include_washer(self):
        items=list(shared_prop_layout(0,200));self.assertEqual(len(items),len({p[0] for p in items}))
        self.assertIn('washing_machine',{p[1] for p in items})
        self.assertTrue(any('sandbag' in p[1] for p in items))

    def test_all_daily_types_are_placed_and_chunk_partition_does_not_duplicate_them(self):
        wanted=set(DAILY_FOOTPRINTS)-{'ammo_tin_small','ammo_crate_wood','fuel_jerrycan','washing_machine','field_radio'}
        whole=list(shared_prop_layout(0,5000))
        self.assertFalse(wanted-{p[1] for p in whole})
        self.assertEqual(len(whole),len({p[0] for p in whole}))
        partition=[p for start in range(0,320,80) for p in shared_prop_layout(start,start+80)]
        self.assertEqual({p[0] for p in shared_prop_layout(0,320)},{p[0] for p in partition})
        self.assertEqual(len(partition),len({p[0] for p in partition}))

    def test_shelf_support_stops_at_edge_and_ground_remains_below(self):
        surface=dict(ground_y=-.1,surface_y=.5,center_x=0.,center_z=0.,half_x=.4,half_z=.2)
        self.props.layout=lambda a,b:(('supported:0.000000','metal_mug',(0.,.5,0.),0.,1.,surface),)
        self.props.reset();self.props.sync(-1,1)
        self.assertEqual(self.props._floor(0.,0.),.5)
        self.assertEqual(self.props._floor(.41,0.),-.1)
        self.assertEqual(self.props._floor(0.,.21),-.1)
        from src.engine.game_objects.physics import DebrisBody
        body=self.props.effects.physics.add(DebrisBody('support-test',[.6,.8,0.],[.025,.025,.025]))
        for _ in range(180):self.props.update(1/60)
        self.assertAlmostEqual(body.corners()[:,1].min(),-.1,delta=.003)

if __name__=='__main__':unittest.main()
