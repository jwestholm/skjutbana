"""Household pack integration: actual assets, visible hits and metre scaling.

Synthetic game/mesh checks only; these do not measure physical camera accuracy.
"""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import json
from pathlib import Path
import unittest
from types import SimpleNamespace as S
import numpy as np
import pygame
from src.engine.game_objects import ObjectManager,ObjectGeometry,shape_contains,HitShapeSpec
from src.engine.game_objects.props import (prop_definition,spawn_prop,PropEffects,
    refresh_prop_visible_shapes,active_prop_lights,_visible_shapes)
from src.engine.game_objects.physics import DebrisBody,DebrisPhysics

ROOT=Path(__file__).resolve().parents[1]/'assets/props/home_rooms'

class HomePropsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init();pygame.display.set_mode((800,600))
        cls.catalog=json.loads((ROOT/'catalog.json').read_text())['props']

    def test_hundred_distinct_models_three_views_and_existing_resources(self):
        from automation.assets.bake_prop_depths import triangles
        self.assertEqual(len(self.catalog),100)
        for kind,spec in self.catalog.items():
            with self.subTest(kind=kind):
                self.assertEqual(set(spec['views']),{'iso_left','iso_right','front'})
                self.assertGreater(spec['height_m'],.01)
                self.assertLess(spec['height_m'],2.5)
                vertices=np.concatenate(list(triangles(ROOT/spec['model_3d']).values())).reshape(-1,3)
                authored=vertices[:,[0,2,1]]*np.array((1.,-1.,1.))
                actual=[authored.min(0),authored.max(0)]
                np.testing.assert_allclose(spec['bounds_m'],actual,atol=1e-6)
                self.assertAlmostEqual(spec['height_m'],float(np.ptp(vertices[:,1])),delta=1e-6)
                for view,v in spec['views'].items():
                    self.assertTrue((ROOT/v['model_3d']).is_file())
                    self.assertEqual(set(v['parts']),set(spec['parts']))
                    for part in v['parts'].values():
                        for key in ('sprite','depth_map'):
                            self.assertTrue((ROOT/part[key]).is_file(),(kind,view,key))
                        self.assertTrue(part['fragments'])
                        self.assertTrue(all(f.get('support_points') for f in part['fragments']))

    def test_disconnected_visible_regions_keep_all_parts_and_empty_gaps(self):
        parts=[HitShapeSpec.rect(x=i/12,width=.4/12) for i in range(12)]
        shape=HitShapeSpec.union(*parts).snapshot(ObjectGeometry(0,0,120,10))
        for i in range(12):
            self.assertTrue(shape_contains(shape,i*10+2,5))
            self.assertFalse(shape_contains(shape,i*10+6,5))
        with self.assertRaises(ValueError):HitShapeSpec.union(*([HitShapeSpec.rect()]*65))

    def test_raw_authoring_frames_survive_runtime_pack_rebuilds(self):
        from PIL import Image
        for kind,spec in self.catalog.items():
            for view,v in spec['views'].items():
                raw={ROOT/kind/'views'/view/(name+'_01.png') for name in v['parts']}
                packed={ROOT/p['sprite'] for p in v['parts'].values()}
                self.assertFalse(raw&packed,(kind,view,'raw/runtime filename collision'))
                for path in raw:
                    with Image.open(path) as im:self.assertEqual(im.size,tuple(v['render_size']),(kind,view,path.name))

    def test_every_view_has_visible_selectable_parts_and_composite(self):
        for kind in self.catalog:
            for view in ('iso_left','iso_right','front'):
                with self.subTest(kind=kind,view=view):
                    m=ObjectManager();parts=spawn_prop(m,kind,'test',ObjectGeometry(0,0,320,320),view=view)
                    refresh_prop_visible_shapes(parts)
                    self.assertTrue(any(p.hittable for p in parts))
                    states=tuple((p.part_id,False,False) for p in sorted(parts,key=lambda o:(o.z_index,o.object_id)))
                    visible=_visible_shapes(kind,view,states)
                    self.assertIn('_composite',visible)
                    # A pixel belongs to at most one visible part. Inspect a
                    # regular grid, including transparent vessel openings.
                    for y in range(3,320,17):
                        for x in range(3,320,17):
                            count=sum(shape_contains(p.shape_snapshot(),x,y) for p in parts if p.hittable)
                            self.assertLessEqual(count,1,(kind,view,x,y))

    def test_tv_screen_goes_dark_only_in_its_own_instance(self):
        m=ObjectManager();effects=PropEffects(m)
        try:
            a=spawn_prop(m,'home_tv','a',ObjectGeometry(0,0,300,200))
            spawn_prop(m,'home_tv','b',ObjectGeometry(350,0,300,200))
            refresh_prop_visible_shapes(a)
            screen=next(p for p in a if p.part_id=='screen')
            point=next((x,y) for y in range(200) for x in range(300)
                       if shape_contains(screen.shape_snapshot(),x,y))
            m._snapshot_provider=lambda sid:S(shot_id=sid,game_regions=(screen.get_hit_region(),))
            m.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=51))
            effects.flush()
            self.assertEqual([x['instance_id'] for x in active_prop_lights(m.objects)],['b'])
            self.assertTrue(effects.physics.bodies)
        finally:effects.close()

    def test_tough_surface_records_exact_local_scar_only_after_flush(self):
        manager=ObjectManager();effects=PropEffects(manager)
        try:
            a=spawn_prop(manager,'home_fridge','a',ObjectGeometry(0,0,200,300))
            b=spawn_prop(manager,'home_fridge','b',ObjectGeometry(250,0,200,300))
            refresh_prop_visible_shapes(manager.objects)
            case=next(p for p in a if p.part_id=='case')
            point=next((x+.5,y+.5) for y in range(300) for x in range(200) if shape_contains(case.shape_snapshot(),x+.5,y+.5))
            frozen=S(shot_id=72,game_regions=(case.get_hit_region(),));manager._snapshot_provider=lambda sid:frozen
            manager.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=72))
            self.assertNotIn('prop_impacts',case.metadata)
            effects.flush()
            np.testing.assert_allclose(case.metadata['prop_impacts'],[[point[0]/200,point[1]/300]])
            self.assertTrue(case.active);self.assertFalse(effects.physics.bodies)
            self.assertTrue(all('prop_impacts' not in p.metadata for p in b))
        finally:effects.close()

    def test_real_mesh_contacts_do_not_suspend_round_piece_on_empty_box_corner(self):
        points=np.array([[.1*np.cos(t),.1*np.sin(t),0.] for t in np.linspace(0,2*np.pi,32)])
        world=DebrisPhysics();body=world.add(DebrisBody('round',[0,.8,0],[.1,.1,.001],
            angular_velocity=[1.,.5,.7],contact_points=points))
        for _ in range(420):world.update(1/60)
        self.assertGreaterEqual(body.corners()[:,1].min(),-1e-5)
        self.assertLess(body.corners()[:,1].min(),.003)

    def test_seven_rooms_fit_ten_items_at_true_scale(self):
        from content.games.home_room_art import HomeRoomArt
        from content.games.light_targets_game import LightTargetsGame
        game=LightTargetsGame(None,pygame.Rect(0,0,800,600));game.art=HomeRoomArt((800,600))
        try:
            self.assertEqual(len(game.art.rooms),7)
            for room in game.art.rooms:
                game.art.select_room(room)
                for seed in range(4):
                    game.rng.seed(seed);items=game._choose_layout()
                    self.assertEqual(len(items),10,(room['id'],seed))
                    self.assertIn('home_window',[i['kind'] for i in items])
                    game.art.bind(ObjectManager(),[dict(i,entity_id='room_'+str(j)) for j,i in enumerate(items)],'test')
                    surface=pygame.Surface((800,600));game.art.render(surface,items)
                    for item in items:
                        spec=game.art.objects[item['kind']];g=item['geometry'];anchor=item['anchor']
                        from content.games.home_room_projection import project
                        _,_,px,py,_=project(anchor['world'],game.art.distance_m,(800,600),game.art.projection)
                        source_ppm=spec['render_size'][0]/spec['projection']['span_m']
                        # Compare measured mesh dimensions with calibrated
                        # screen extent. Allow the authored crop's few pixels
                        # of AA padding and final integer pixel rounding.
                        self.assertAlmostEqual(g.height,spec['height_m']*py,delta=6/source_ppm*py+1)
                        self.assertAlmostEqual(g.width,spec['footprint_m'][0]*px,delta=6/source_ppm*px+1)
        finally:game.art.close()

    def test_distance_uses_existing_calibrated_projection(self):
        from content.games.home_room_projection import project,eye_height
        from src.engine.range_projection import RangeProjectionGeometry,projected_target_height_px
        cal=RangeProjectionGeometry(6.3,90.,70.,105.)
        self.assertAlmostEqual(eye_height(cal),1.4)
        a=project((0,0,0),50.,(800,600),cal)
        b=project((0,0,0),100.,(800,600),cal)
        self.assertAlmostEqual(a[3],2*b[3])
        self.assertAlmostEqual(a[3],projected_target_height_px(100.,50.,pygame.Rect(0,0,800,600),cal))
        farther=project((0,2,0),50.,(800,600),cal)
        self.assertLess(farther[3],a[3]);self.assertEqual(farther[4],52.)

    def test_window_damage_is_local_bounded_and_not_a_repeating_emitter(self):
        manager=ObjectManager();effects=PropEffects(manager)
        try:
            parts=spawn_prop(manager,'home_window','window',ObjectGeometry(0,0,300,380),view='front')
            refresh_prop_visible_shapes(parts)
            panes=[p for p in parts if p.part_id.startswith('glass')]
            self.assertEqual(len(panes),12)
            glass=panes[0];point=next((x+.5,y+.5) for y in range(380) for x in range(300) if shape_contains(glass.shape_snapshot(),x+.5,y+.5))
            frozen=S(shot_id=91,game_regions=(glass.get_hit_region(),))
            manager._snapshot_provider=lambda sid:frozen
            manager.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=91));effects.flush()
            count=len(effects.physics.bodies)
            self.assertGreater(count,0);self.assertLessEqual(count,3)
            self.assertEqual(sum(p.active for p in panes),11)
            manager.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=91),active_only=True);effects.flush()
            for _ in range(180):effects.flush();effects.physics.update(1/60)
            self.assertEqual(len(effects.physics.bodies),count)
            self.assertTrue(all(b.sleeping for b in effects.physics.bodies.values()))
        finally:effects.close()

if __name__=='__main__':unittest.main()
