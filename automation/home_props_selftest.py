"""Household pack integration: actual assets, visible hits and metre scaling.

Synthetic game/mesh checks only; these do not measure physical camera accuracy.
"""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('SKJUTBANA_PANG_LOG',os.path.join(__import__('tempfile').gettempdir(),'skjutbana_selftest_pang.log'))  # never the player's log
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
    def test_all_authored_furniture_has_three_views_and_breakable_parts(self):
        pack=ROOT.parent/'home_furniture';catalog=json.loads((pack/'catalog.json').read_text())['props']
        self.assertGreaterEqual(len(catalog),50)
        rooms=json.loads((ROOT/'rooms.json').read_text())['rooms']
        self.assertEqual(set(catalog),{entry['kind'] for room in rooms for entry in room['furniture']})
        for kind,spec in catalog.items():
            self.assertTrue((pack/spec['model_3d']).is_file(),kind)
            self.assertEqual(set(spec['views']),{'front','iso_left','iso_right'})
            self.assertTrue(spec['parts'])
            self.assertTrue(all(not p.get('fixed') and p['integrity']>0 for p in spec['parts'].values()))
            for view in spec['views'].values():
                for part in view['parts'].values():
                    self.assertTrue((pack/part['sprite']).is_file())
                    self.assertTrue((pack/part['depth_map']).is_file())

    def test_bathroom_toilet_has_a_floor_base_and_opal_encloses_its_bulb(self):
        from automation.assets.bake_prop_depths import triangles
        toilet=triangles(ROOT/self.catalog['home_toilet']['model_3d'])
        bowl=toilet['bowl'].reshape(-1,3)
        self.assertAlmostEqual(float(bowl[:,1].min()),0.,places=5)
        foot=bowl[np.abs(bowl[:,1])<.001]
        self.assertGreater(float(np.ptp(foot[:,0])),.20)
        self.assertGreater(float(np.ptp(foot[:,2])),.30)
        cistern=toilet['cistern'].reshape(-1,3)
        self.assertLess(float(cistern[:,1].min()),float(bowl[:,1].max()))
        opal=triangles(ROOT/self.catalog['home_ceiling_opal']['model_3d'])
        shade=opal['shade'].reshape(-1,3);bulb=opal['bulb'].reshape(-1,3)
        self.assertTrue(np.all(bulb.min(0)>shade.min(0)))
        self.assertTrue(np.all(bulb.max(0)<shade.max(0)))

    def test_lamp_shade_keeps_instance_colour_and_broken_bulb_is_not_luminous(self):
        from content.games.home_room_meshes import RoomMeshes
        from src.engine.game_objects import WorldPlacement
        from src.engine.game_objects.physics import DebrisPhysics
        meshes=RoomMeshes((400,400));manager=ObjectManager();effects=PropEffects(manager,DebrisPhysics())
        try:
            parts=spawn_prop(manager,'home_ceiling_linen','black pendant',ObjectGeometry(0,0,400,400),
                             world=WorldPlacement(world_x_m=0.,world_y_m=0.,world_z_m=0.))
            for obj in parts:obj.metadata['room_part_tints']={'shade':[.018,.021,.023,1.]}
            def render():
                return meshes.render(manager.objects,effects.physics,np.diag((1.,1.,-1.,1.)),np.array((0.,.4,2.)),
                                     np.array((0.,0.,-1.)),np.full((400,400),np.inf))
            intact=render();before=pygame.surfarray.array3d(intact).transpose(1,0,2)
            shade=next(o for o in parts if o.part_id=='shade');bulb=next(o for o in parts if o.part_id=='bulb')
            bulb_mask=meshes.id_buffer==meshes.object_codes[bulb.object_id]
            shade_mask=meshes.id_buffer==meshes.object_codes[shade.object_id]
            self.assertTrue(bulb_mask.any());self.assertTrue(shade_mask.any())
            # Opaque exterior edges have fractional colour coverage, while
            # ownership is still an integer part ID at the pixel centre.
            alpha=pygame.surfarray.array_alpha(intact).T
            self.assertTrue(((alpha>0)&(alpha<255)).any())
            y,x=np.argwhere(shade_mask)[len(np.argwhere(shade_mask))//2]
            manager.resolve_hit(S(game_x=x+.5,game_y=y+.5))
            self.assertFalse(active_prop_lights(manager.objects))
            effects.flush();broken=render()
            after=pygame.surfarray.array3d(broken).transpose(1,0,2)
            self.assertLess(float(after[bulb_mask].mean()),float(before[bulb_mask].mean())*.75)
            self.assertGreater(int(((after.max(2)<80)&shade_mask).sum()),int(shade_mask.sum())//5)
        finally:effects.close();meshes.close()

    @classmethod
    def setUpClass(cls):
        pygame.init();pygame.display.set_mode((800,600))
        cls.catalog=json.loads((ROOT/'catalog.json').read_text())['props']

    def test_hundred_distinct_models_three_views_and_existing_resources(self):
        from automation.assets.bake_prop_depths import triangles
        self.assertGreaterEqual(len(self.catalog),100)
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
            # Hundreds of native RGBA/depth maps are inspected sequentially;
            # retain only this kind rather than the whole catalog's bitmaps.
            from src.engine.game_objects.props import _image,_part_depth
            _visible_shapes.cache_clear();_image.cache_clear();_part_depth.cache_clear()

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

    def test_room_fixtures_break_and_only_the_shot_lamp_goes_dark(self):
        targets={'home_ceiling_linen':'shade','home_ceiling_metal':'shade',
                 'home_ceiling_opal':'shade','home_ceiling_linear':'shade',
                 'home_extractor_hood':'case','home_basin_tap':'basin','home_toilet':'bowl'}
        for kind,part in targets.items():
            with self.subTest(kind=kind):
                manager=ObjectManager();effects=PropEffects(manager)
                try:
                    parts=spawn_prop(manager,kind,'shot',ObjectGeometry(0,0,320,320),view='front')
                    other=spawn_prop(manager,kind,'untouched',ObjectGeometry(350,0,320,320),view='front')
                    refresh_prop_visible_shapes(manager.objects)
                    obj=next(o for o in parts if o.part_id==part)
                    point=next((x+.5,y+.5) for y in range(320) for x in range(320) if shape_contains(obj.shape_snapshot(),x+.5,y+.5))
                    manager._snapshot_provider=lambda sid:S(shot_id=sid,game_regions=tuple(manager.get_hit_regions()))
                    for sid in range(1,6):
                        if obj.damage_model.depleted:break
                        manager.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=sid))
                    self.assertTrue(obj.damage_model.depleted)
                    self.assertTrue(all(o.active for o in other))
                    if self.catalog[kind].get('light'):
                        self.assertEqual([light['instance_id'] for light in active_prop_lights(manager.objects)],['untouched'])
                    self.assertFalse(effects.physics.bodies)
                    effects.flush();self.assertTrue(effects.physics.bodies)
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
        game=LightTargetsGame(None,pygame.Rect(0,0,800,600));game.art=HomeRoomArt((800,600));game.art.rooms=json.loads((ROOT/'layouts.json').read_text())['rooms']
        try:
            self.assertEqual(len(game.art.rooms),7)
            for room in game.art.rooms:
                game.art.select_room(room)
                for seed in range(4):
                    game.rng.seed(seed);items=game._choose_layout()
                    self.assertEqual(len(items),10,(room['id'],seed))
                    self.assertTrue(set(room['required_kinds'])<={i['kind'] for i in items})
                    for item in items:
                        self.assertTrue(game.art.placement_is_visible(item['kind'],item['anchor'],item['geometry']),(room['id'],item['kind']))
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

    def test_room_furniture_contacts_and_appliance_bays(self):
        from content.games.home_room_art import HomeRoomArt
        art=HomeRoomArt((800,600));art.rooms=json.loads((ROOT/'layouts.json').read_text())['rooms']
        try:
            for room in art.rooms:
                art.select_room(room)
                # Each authored table/bench/shelf anchor uses its actual top.
                for anchor in art.manifest['anchors']:
                    if anchor['support'] not in ('table','bench','tv_bench','shelf'):continue
                    x,y,z=anchor['world']
                    self.assertTrue(any(abs(z-s['height'])<1e-6 and
                        s['bounds'][0]<=x<=s['bounds'][1] and s['bounds'][2]<=y<=s['bounds'][3]
                        for s in room['surfaces']),(room['id'],anchor['id']))
                art.bind(ObjectManager(),[],'furniture-test')
                # A released piece lands on a finite support, while a piece
                # outside every work surface falls all the way to the floor.
                surface=next(s for s in room['surfaces'] if s['id']=='rear')
                left,right,front,back=surface['bounds'];x=(left+right)/2;y=(front+back)/2
                body=art.effects.physics.add(DebrisBody('on-table',[x,surface['height']+.35,-y],[.015,.015,.015]))
                floor=art.effects.physics.add(DebrisBody('on-floor',[2.7,.35,1.5],[.015,.015,.015]))
                for _ in range(240):art.effects.physics.update(1/60)
                self.assertAlmostEqual(body.corners()[:,1].min(),surface['height'],delta=.003)
                self.assertAlmostEqual(floor.corners()[:,1].min(),0.,delta=.003)
                for kind,ids in room.get('kind_anchor_ids',{}).items():
                    self.assertIsNone(art.placement_anchor(kind,next(a for a in art.manifest['anchors'] if a['id']=='floor0-0')))
                    self.assertIsNotNone(art.placement_anchor(kind,next(a for a in art.manifest['anchors'] if a['id']==ids[0])),(room['id'],kind))
        finally:art.close()

    def test_curtains_hang_from_a_destructible_rail_only(self):
        from content.games.light_targets_game import LightTargetsGame
        pygame.init();screen=pygame.display.set_mode((800,600))
        game=LightTargetsGame(None,screen.get_rect());game.on_enter();game.sound_enabled=False
        try:
            for template in ('living','study'):
                room=json.loads(json.dumps(next(r for r in game.art.rooms if r['template']==template)))
                game.art.select_room(room);game._choose_room_layout=lambda:game._choose_layout();game._next_target()
                curtains=[i for i in game.items if 'curtain' in i['kind'] and 'rail' not in i['kind']]
                self.assertEqual(len(curtains),2,template)
                links=game.art.effects.support_links
                if template=='living':
                    # The rod is photographic architecture: nothing can drop these.
                    self.assertTrue(all(c['entity_id'] not in links for c in curtains));continue
                rail=next(i for i in game.items if i['kind']=='furn_study_curtain_rail')
                for c in curtains:self.assertEqual(links[c['entity_id']],(rail['parts']['frame'],))
                lost=[];game.manager.events.subscribe(lambda e:lost.append(e.payload.get('entity_id')) if e.event_type=='prop.support_lost' else None)
                before=[(o.object_id,o.active) for o in game.manager.objects if o.entity_id not in {rail['entity_id']}|{c['entity_id'] for c in curtains}]
                game.manager.apply_environment_damage(rail['parts']['frame'],1000.,cause='test')
                game.art.effects.flush()
                self.assertEqual(sorted(set(lost)&{c['entity_id'] for c in curtains}),sorted(c['entity_id'] for c in curtains))
                for c in curtains:self.assertTrue(game.manager.get(c['parts']['fabric']).metadata.get('prop_released'))
                # Other room entities are untouched by the rail collapse.
                self.assertEqual(before,[(o.object_id,o.active) for o in game.manager.objects if any(o.object_id==b for b,_ in before)])
        finally:game.on_exit()

    def test_debris_is_hidden_by_fixed_scenery_without_changing_bodies(self):
        from content.games.home_room_art import HomeRoomArt
        from src.engine.game_objects.props import draw_prop_debris
        art=HomeRoomArt((800,600));art.rooms=json.loads((ROOT/'layouts.json').read_text())['rooms'];manager=ObjectManager()
        try:
            art.select_room(art.rooms[0]);kind='home_window'
            anchor=art.placement_anchor(kind,next(a for a in art.manifest['anchors'] if a['id']=='window'))
            geometry=art.geometry(kind,anchor)
            art.bind(manager,[dict(kind=kind,anchor=anchor,geometry=geometry,entity_id='window',parts={})],'depth-test')
            glass=next(o for o in manager.objects if o.part_id=='glass');g=glass.geometry
            point=next((x+.5,y+.5) for y in range(int(g.y),int(g.bottom)) for x in range(int(g.x),int(g.right)) if shape_contains(glass.shape_snapshot(),x+.5,y+.5))
            manager._snapshot_provider=lambda sid:S(shot_id=sid,game_regions=tuple(manager.get_hit_regions()))
            manager.resolve_hit(S(game_x=point[0],game_y=point[1],shot_id=1));art.effects.flush()
            self.assertTrue(art.effects.physics.bodies)
            poses=[b.position.copy() for b in art.effects.physics.bodies.values()]
            shown=pygame.Surface((800,600),pygame.SRCALPHA);hidden=shown.copy()
            draw_prop_debris(shown,art.effects.physics,occlusion_depth=np.full((600,800),np.inf))
            draw_prop_debris(hidden,art.effects.physics,occlusion_depth=np.zeros((600,800)))
            self.assertTrue(pygame.surfarray.array_alpha(shown).any())
            self.assertFalse(pygame.surfarray.array_alpha(hidden).any())
            for previous,body in zip(poses,art.effects.physics.bodies.values()):np.testing.assert_array_equal(previous,body.position)
        finally:art.close()

    def test_architectural_room_surfaces_are_visible_and_pending_frames_freeze(self):
        from content.games.home_room_art import HomeRoomArt
        from content.games.light_targets_game import LightTargetsGame
        game=LightTargetsGame(None,pygame.Rect(0,0,800,600));game.art=HomeRoomArt((800,600))
        game.font=pygame.font.Font(None,22);game.big=pygame.font.Font(None,38);game.sound_enabled=False
        surface=pygame.Surface((800,600))
        try:
            for room in game.art.rooms:
                if not room.get('camera'):continue
                game.art.select_room(room);game._choose_room_layout=lambda:game._choose_layout()
                game._next_target();self.assertGreaterEqual(len(game.items),10+len(room.get('furniture',[])),room['id'])
                for item in game.items:
                    self.assertTrue(all(game.manager.get(oid) is not None for oid in item['parts'].values()),(room['id'],item['kind']))
                    # Occluded furniture keeps identity without fabricated hit pixels.
                game.phase='live';game.render(surface);before=pygame.surfarray.array3d(surface).copy()
                # Warm animation frames must reuse definitions without changing
                # displayed silhouettes or their frozen physical-query shapes.
                from unittest.mock import patch
                ids=game.art._meshes.id_buffer.copy()
                with patch('content.games.home_room_meshes.prop_definition',side_effect=AssertionError('definition copied in warm render')):
                    game.art._refresh_meshes()
                np.testing.assert_array_equal(ids,game.art._meshes.id_buffer)
                game._frozen=surface.copy();game.phase='waiting';game.render(surface)
                np.testing.assert_array_equal(before,pygame.surfarray.array3d(surface))
                self.assertFalse(game.art._meshes.id_buffer[:64].any())
        finally:game.on_exit()

    def test_room_layouts_at_distance_limits(self):
        from content.games.home_room_art import HomeRoomArt
        from content.games.light_targets_game import LightTargetsGame
        game=LightTargetsGame(None,pygame.Rect(0,0,800,600));game.art=HomeRoomArt((800,600))
        try:
            for distance in (40.,100.):
                game.art.distance_m=distance
                for room in game.art.rooms:
                    game.art.select_room(room);game.rng.seed(0);items=game._choose_layout()
                    self.assertGreaterEqual(len(items),10+len(room.get('furniture',[])),(distance,room['id']))
                    self.assertTrue(set(room['required_kinds'])<={i['kind'] for i in items})
        finally:game.on_exit()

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
