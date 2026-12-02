"""Engine prop identity, damage, holes, floor support and shared debris tests."""
import unittest
import json
import struct
from types import SimpleNamespace as S
import numpy as np
from src.engine.game_objects import ObjectManager,ObjectGeometry,WorldPlacement,shape_contains,HitShapeSpec
from src.engine.game_objects.props import spawn_prop,PropEffects,active_prop_lights,prop_definition,fragment_transforms,ASSET_ROOT
from src.engine.game_objects.physics import DebrisPhysics,DebrisBody

class PhysicsTests(unittest.TestCase):
    def test_dense_mesh_shard_lands_and_sleeps_without_penetration(self):
        points=np.array([(x,y,z) for x in np.linspace(-.2,.2,7)
                         for z in np.linspace(-.13,.13,7) for y in (-.003,.003)])
        world=DebrisPhysics()
        shard=world.add(DebrisBody('dense glass',[0,1.3,0],[.2,.003,.13],
                                  angular_velocity=[1.2,.6,2.1],contact_points=points))
        for _ in range(600):world.update(1/60)
        self.assertTrue(shard.sleeping)
        self.assertGreaterEqual(shard.corners()[:,1].min(),-1e-5)
        self.assertLess(shard.corners()[:,1].min(),.003)
        self.assertAlmostEqual(np.linalg.norm(shard.orientation),1.,places=8)

    def test_rotating_piece_falls_from_height_and_sleeps_on_actual_corners(self):
        world=DebrisPhysics();body=world.add(DebrisBody('lamp shard',[0,1.7,0],[.04,.07,.005],angular_velocity=[1,2,3]))
        for _ in range(600):world.update(1/60)
        self.assertGreaterEqual(body.corners()[:,1].min(),-1e-5)
        self.assertLess(body.corners()[:,1].min(),.003);self.assertTrue(body.sleeping)
        np.testing.assert_allclose(np.linalg.norm(body.orientation),1,atol=1e-6)

    def test_stacked_shelves_do_not_lift_a_lower_piece_to_the_top(self):
        def surfaces(x,z,ceiling):
            return max([0.]+[h for h in (.5,1.,1.5) if abs(x)<.4 and abs(z)<.4 and h<=ceiling])
        world=DebrisPhysics(surface_height=surfaces)
        lower=world.add(DebrisBody('lower',[0,.65,0],[.025,.025,.025]))
        upper=world.add(DebrisBody('upper',[.1,1.7,0],[.025,.025,.025]))
        outside=world.add(DebrisBody('outside',[1.,1.7,0],[.025,.025,.025]))
        for _ in range(300):world.update(1/60)
        self.assertAlmostEqual(lower.corners()[:,1].min(),.5,delta=.003)
        self.assertAlmostEqual(upper.corners()[:,1].min(),1.5,delta=.003)
        self.assertAlmostEqual(outside.corners()[:,1].min(),0.,delta=.003)

    def test_fixed_step_is_frame_rate_independent(self):
        results=[]
        for rate in (30,60,120):
            w=DebrisPhysics();b=w.add(DebrisBody('can',[0,.8,0],[.03,.06,.03],velocity=[.2,.1,.1],angular_velocity=[1,2,.3]))
            for _ in range(rate*3):w.update(1/rate)
            results.append(b.matrix())
        for r in results[1:]:np.testing.assert_allclose(r,results[0],atol=1e-9)

    def test_chattering_shard_is_put_down_and_slept(self):
        # Regression 2026-12-02: window shards bounced forever on a narrow sill and blocked the next shot.
        edge=lambda x,z,ceiling=float('inf'):.7 if x<0 and .7<=ceiling else 0.
        w=DebrisPhysics(surface_height=edge);b=w.add(DebrisBody('shard',[0.,1.2,0.],[.04,.002,.03],velocity=[0.,0.,0.],angular_velocity=[30.,5.,20.]))
        b.restitution=.95
        for _ in range(60*7):w.update(1/60)
        self.assertTrue(b.sleeping)
        points=b.corners();gap=float((points[:,1]-w.heights(b,points,float(points[:,1].max())+.004)).min())
        self.assertLess(abs(gap),.003)

    def test_budget_identity_and_large_dt_are_explicit(self):
        w=DebrisPhysics(max_bodies=1);w.add(DebrisBody('one',[0,1,0],[.1,.1,.1]))
        with self.assertRaises(ValueError):w.add(DebrisBody('one',[0,1,0],[.1,.1,.1]))
        with self.assertRaises(OverflowError):w.add(DebrisBody('two',[0,1,0],[.1,.1,.1]))
        w.update(1.);self.assertAlmostEqual(w.dropped_time,.75)

class PropTests(unittest.TestCase):
    def setUp(self):self.m=ObjectManager();self.effects=PropEffects(self.m)
    def tearDown(self):self.effects.close()
    def hit_part(self,part):
        shape=part.shape_snapshot();g=part.geometry
        for y in np.linspace(g.y,g.bottom,101):
            for x in np.linspace(g.x,g.right,81):
                if shape_contains(shape,float(x),float(y)):
                    # Scope direct test to this part with a frozen snapshot;
                    # other fixtures separately test rendered front/back order.
                    snap=S(shot_id=41,game_regions=(part.get_hit_region(),))
                    self.m._snapshot_provider=lambda sid:snap
                    return self.m.resolve_hit(S(game_x=x,game_y=y,shot_id=41))
        self.fail('part has no occupied pixel')

    def test_broken_table_support_cascades_and_preserves_other_instance(self):
        table=spawn_prop(self.m,'furn_living_coffee_table','table',ObjectGeometry(0,0,200,100),world=WorldPlacement())
        vase=spawn_prop(self.m,'home_flower_pot','vase',ObjectGeometry(0,0,50,80),world=WorldPlacement(world_y_m=.65))
        other=spawn_prop(self.m,'furn_living_coffee_table','other',ObjectGeometry(300,0,200,100),world=WorldPlacement(world_x_m=3))
        top=next(o for o in table if o.part_id=='top_0')
        self.effects.link_support('vase',[top.object_id])
        leg=next(o for o in table if o.part_id=='leg_0')
        self.m.apply_environment_damage(leg.object_id,1000,cause='test_support_loss')
        self.effects.flush()
        self.assertTrue(all(not o.active for o in vase))
        self.assertTrue(all(o.active for o in other))
        self.assertEqual(len([b for b in self.effects.physics.bodies.values() if b.metadata.get('restorable')]),2)
        self.assertFalse(any(e.event_type=='shot.hit' for e in self.m.events.history))
        count=len(self.effects.physics.bodies)
        self.effects.flush();self.assertEqual(len(self.effects.physics.bodies),count)
        for _ in range(900):self.effects.update(1/60)
        self.assertFalse(any(b.metadata.get('restorable') for b in self.effects.physics.bodies.values()))
        self.assertTrue(any(o.metadata.get('prop_transform') is not None and o.active for o in table))
        self.assertTrue(all(b.corners()[:,1].min()>=-1e-5 for b in self.effects.physics.bodies.values()))

    def test_unique_lamps_and_light_follows_only_its_own_damage(self):
        a=spawn_prop(self.m,'field_lantern','a',ObjectGeometry(0,0,100,200),world=WorldPlacement(world_y_m=1.5))
        b=spawn_prop(self.m,'field_lantern','b',ObjectGeometry(200,0,100,200))
        self.assertEqual(len(active_prop_lights(self.m.objects)),2)
        globe=next(o for o in a if o.part_id=='globe');self.hit_part(globe)
        self.assertEqual(len(self.effects.physics.bodies),0) # query/effect boundary is explicit
        self.effects.flush();self.assertGreater(len(self.effects.physics.bodies),0)
        self.assertEqual([l['instance_id'] for l in active_prop_lights(self.m.objects)],['b'])
        self.assertTrue(all(o.active for o in b));self.assertTrue(next(o for o in a if o.part_id=='frame').active)

    def test_can_dents_as_one_rigid_piece(self):
        can=spawn_prop(self.m,'drink_can','can',ObjectGeometry(0,0,80,140))[0]
        self.hit_part(can);self.effects.flush()
        self.assertEqual(can.state,'dented');self.assertEqual(len(self.effects.physics.bodies),1)
        body=next(iter(self.effects.physics.bodies.values()))
        self.assertIn('damaged',body.metadata['components'][0]['sprite'])
        self.assertEqual(len(list(fragment_transforms(body))),1)

    def test_teddy_arm_detaches_but_other_parts_fall_together(self):
        parts=spawn_prop(self.m,'teddy_bear','bear',ObjectGeometry(0,0,150,200),world=WorldPlacement(world_y_m=1.1))
        arm=next(o for o in parts if o.part_id=='left_arm');self.hit_part(arm);self.effects.flush()
        bodies=list(self.effects.physics.bodies.values());self.assertEqual(len(bodies),2)
        whole=next(b for b in bodies if b.metadata.get('compound'))
        self.assertEqual(len(whole.metadata['components']),5)
        self.assertTrue(all(not o.hittable for o in parts))
        self.assertTrue(all(not o.damage_model.depleted for o in parts if o!=arm))

    def test_crate_board_does_not_explode_other_panels(self):
        parts=spawn_prop(self.m,'supply_crate','crate',ObjectGeometry(0,0,200,150))
        board=next(o for o in parts if o.part_id=='plank_1');self.hit_part(board);self.effects.flush()
        self.assertEqual(len(self.effects.physics.bodies),3)
        self.assertTrue(all(o.hittable for o in parts if o!=board))

    def test_degenerate_polygon_edge_cannot_hit_everywhere(self):
        shape=HitShapeSpec.polygon(((0,0),(1,0),(1,1),(0,1),(0,0))).snapshot(ObjectGeometry(100,100,20,20))
        self.assertTrue(shape_contains(shape,110,110));self.assertFalse(shape_contains(shape,-5,-5))

    def test_definitions_do_not_share_mutable_instance_state(self):
        d=prop_definition('drink_can');d['parts']['body']['integrity']=999
        a=spawn_prop(self.m,'drink_can','a',ObjectGeometry(0,0,80,100))[0]
        b=spawn_prop(self.m,'drink_can','b',ObjectGeometry(100,0,80,100))[0]
        self.assertEqual(a.damage_model.layers[0].maximum,1)
        self.hit_part(a);self.assertTrue(b.hittable)
        with self.assertRaises(ValueError):spawn_prop(self.m,'drink_can','b',ObjectGeometry(200,0,80,100))

    def test_ten_field_props_have_coherent_2d_and_3d_parts(self):
        kinds=('washing_machine','sandbag_jute','sandbag_olive','sandbag_pair',
               'ammo_crate_wood','ammo_box_steel','ammo_tin_small','fuel_jerrycan','field_radio','enamel_bucket')
        for kind in kinds:
            with self.subTest(kind=kind):
                d=prop_definition(kind);blob=(ASSET_ROOT/d['model_3d']).read_bytes()
                gl=json.loads(blob[20:20+struct.unpack_from('<I',blob,12)[0]])
                parts={n.get('extras',{}).get('prop_part') for n in gl['nodes'] if 'mesh' in n}
                self.assertEqual(parts,set(d['parts']))
                self.assertTrue(gl.get('images'),'packed material textures missing')
                for p in d['parts'].values():
                    self.assertTrue((ASSET_ROOT/p['sprite']).is_file())
                    self.assertTrue(p['polygons'])
                    if not p.get('fixed'):self.assertTrue(p['fragments'])

    def test_punctured_sack_settles_without_shattering_or_affecting_neighbour(self):
        parts=spawn_prop(self.m,'sandbag_pair','sacks',ObjectGeometry(0,0,200,100))
        left=next(p for p in parts if p.part_id=='left_bag');right=next(p for p in parts if p.part_id=='right_bag')
        self.hit_part(left);self.effects.flush()
        self.assertEqual(left.state,'punctured');self.assertTrue(right.hittable)
        bodies=list(self.effects.physics.bodies.values());self.assertEqual(len(bodies),1)
        self.assertEqual(bodies[0].mass,18.)
        for _ in range(240):self.effects.physics.update(1/60)
        self.assertGreaterEqual(bodies[0].corners()[:,1].min(),-1e-5)
        self.assertTrue(bodies[0].sleeping)

    def test_washer_glass_breaks_while_heavy_case_stays(self):
        parts=spawn_prop(self.m,'washing_machine','washer',ObjectGeometry(0,0,200,240))
        pane=next(p for p in parts if p.part_id=='door_glass');self.hit_part(pane);self.effects.flush()
        self.assertGreater(len(self.effects.physics.bodies),1)
        self.assertTrue(all(p.hittable for p in parts if p!=pane))
        case=next(p for p in parts if p.part_id=='case')
        for _ in range(6):self.hit_part(case)
        count=len(self.effects.physics.bodies);self.effects.flush()
        self.assertEqual(case.state,'dented');self.assertNotIn('prop_released',case.metadata)
        self.assertEqual(len(self.effects.physics.bodies),count)

    def test_falling_vessels_keep_supported_handles_and_caps_with_them(self):
        for kind in ('enamel_bucket','metal_mug','thermos','cook_pot','fuel_jerrycan','battery_box'):
            with self.subTest(kind=kind):
                m=ObjectManager();effects=PropEffects(m)
                try:
                    parts=spawn_prop(m,kind,kind,ObjectGeometry(0,0,200,240))
                    target=next(o for o in parts if o.part_id==('case' if kind=='battery_box' else 'body'))
                    spec=prop_definition(kind)['parts'][target.part_id]
                    # Reuse the scoped frozen fixture against this manager.
                    old=self.m;self.m=m
                    try:
                        for _ in range(spec['integrity']):self.hit_part(target)
                    finally:self.m=old
                    effects.flush();self.assertEqual(len(effects.physics.bodies),1)
                    body=next(iter(effects.physics.bodies.values()))
                    self.assertTrue(body.metadata['compound']);self.assertEqual(len(body.metadata['components']),len(parts))
                    self.assertTrue(all(p.metadata.get('prop_released') for p in parts))
                finally:effects.close()

    def test_work_light_extinguishes_on_lens_damage(self):
        parts=spawn_prop(self.m,'work_lamp','work-A',ObjectGeometry(0,0,200,240),heading=1.2)
        self.assertEqual(len(active_prop_lights(parts)),1)
        lens=next(o for o in parts if o.part_id=='lens');self.hit_part(lens);self.effects.flush()
        self.assertEqual(active_prop_lights(parts),())
        self.assertTrue(next(o for o in parts if o.part_id=='frame').hittable)

if __name__=='__main__':unittest.main()
