"""PANG authored rooms, legacy fallback and simulated room presentation."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ['SKJUTBANA_PHYSICAL_TRACE_DISABLE']='1'
import hashlib,json,tempfile
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch,Mock
import cv2
import numpy as np
from PIL import Image
import pygame
from content.games.home_room_art import HomeRoomArt
from content.games.light_targets_game import LightTargetsGame, OBJECTS_PER_ROOM, PRE_SETTLE_S
from automation.light_room_palette import camera_level
from content.games.light_room_art import ASSET_ROOT,LightRoomArt
from content.games.light_room_audio import cue_wave
from src.engine.game_objects.geometry import shape_contains
from src.engine.input.hit_regions import object_hit_registry_v2223


def part_point(game,kind,part):
    obj=next(o for o in game.manager.objects if o.metadata['sprite_kind']==kind and o.part_id==part)
    spec=game.art.objects[kind]['parts'][part]
    mask=np.asarray(Image.open(ASSET_ROOT/spec['mask'])).copy()
    _,_,_,point=cv2.minMaxLoc(cv2.distanceTransform(mask,cv2.DIST_L2,5))
    h,w=mask.shape;g=obj.geometry
    return obj,(g.x+point[0]/w*g.width,g.y+point[1]/h*g.height)


class RoomTestCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)
        environment = patch.dict(os.environ, {
            'SKJUTBANA_BOARD_AUDIT': '0',
            'SKJUTBANA_PANG_LOG': str(self.scratch / 'pang.log'),
            'SKJUTBANA_PANG_ROOM_HISTORY': str(self.scratch / 'room_history.json'),
        })
        environment.start()
        self.addCleanup(environment.stop)
        pygame.init()
        self.addCleanup(pygame.quit)
        cancel = patch.object(object_hit_registry_v2223, 'cancel_object_queries')
        cancel.start()
        self.addCleanup(cancel.stop)

    def create_game(self, viewport):
        game = LightTargetsGame('', viewport)
        game.on_enter()
        self.addCleanup(game.on_exit)
        game.rng.seed(11)
        return game


class RoomTests(RoomTestCase):
    def test_unavailable_glow_offers_a_return_to_the_intro(self):
        game = self.create_game(pygame.Rect(0, 0, 760, 580))
        game.object_highlight = True
        game.phase = 'settling'
        game.on_precision_glow_state({'state': 'surface_changed', 'ready': False})
        self.assertEqual(game.phase, 'settling')
        game.on_precision_glow_state({'state': 'invalid_glow_context:ValueError', 'ready': False})
        self.assertEqual(game.phase, 'unsupported')
        self.assertFalse(game.wants_mouse_simulated_hits)
        game.render(pygame.Surface((760, 580)))
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_g))
        self.assertEqual(game.phase, 'intro')
        self.assertFalse(game.object_highlight)

    def test_mouse_command_queues_window_events_only_for_valid_positions(self):
        from src.engine.app import App
        app = NS(screen=pygame.Surface((800, 600)))
        cmd = Mock(command="mouseClick", args={"x": 799, "y": 599})
        with patch.object(pygame.event, 'post') as post:
            App._handle_automation_event(app, NS(automation_command=cmd))
            events = [call.args[0] for call in post.call_args_list]
            self.assertEqual([e.type for e in events], [pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP])
            self.assertTrue(all(e.pos == (799, 599) and e.button == 1 for e in events))
            cmd.reply_success.assert_called_once_with({"queued": True, "pos": [799, 599]})
            for args in ({"x": -1, "y": 0}, {"x": 800, "y": 1}, {"x": True, "y": 1}, {}):
                cmd.reset_mock()
                cmd.args = args
                post.reset_mock()
                App._handle_automation_event(app, NS(automation_command=cmd))
                cmd.reply_error.assert_called_once()
                post.assert_not_called()

    def test_authored_window_round_uses_the_rendered_part(self):
        viewport = pygame.Rect(20, 10, 760, 580)
        game = self.create_game(viewport)
        self.assertIsInstance(game.art, HomeRoomArt)
        game.sound_enabled = False
        game._forced_room = next(room for room in game.art.rooms if room['template'] == 'kitchen')
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertEqual(game.art.room_template, 'kitchen')
        self.assertEqual(game.phase, 'settling')
        self.assertFalse(game.wants_mouse_simulated_hits)

        screen = pygame.Surface((800, 620))
        margin_color = (13, 30, 65)
        screen.fill(margin_color)
        game.render(screen)
        self.assertEqual(screen.get_at((19, 10))[:3], margin_color)
        self.assertEqual(screen.get_at((780, 10))[:3], margin_color)
        game.on_frame_presented(100.0)
        game.presented_mono -= PRE_SETTLE_S + 0.1
        with patch.object(game, '_scan_ready', return_value=True):
            game.update(0)
        game.render(screen)
        self.assertTrue(game.wants_mouse_simulated_hits)

        window = next(item for item in game.items if item['kind'] == 'home_window')
        panes = {oid for part, oid in window['parts'].items()
                 if part == 'glass' or part.startswith('glass_region_')}
        self.assertEqual(len(panes), 12)
        regions = {region.object_id: region for region in game.get_hit_regions()}
        meshes = game.art._meshes
        for object_id in sorted(panes & regions.keys()):
            mask = (meshes.id_buffer == meshes.object_codes[object_id]).astype(np.uint8)
            distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
            y, x = np.unravel_index(distance.argmax(), distance.shape)
            point = (x + 0.5, y + 0.5)
            owners = [hit['object_id'] for hit in game.manager._current_hits(*point)]
            if distance[y, x] >= 2.0 and owners == [object_id]:
                break
        else:
            self.fail('authored kitchen window has no unambiguous visible pane')

        self.assertEqual(game.art.visible_object_at(*point), object_id)
        shape = regions[object_id].metadata['v250_object_snapshot']['shape']
        self.assertTrue(shape_contains(shape, *point))
        game._on_hit(NS(is_simulated=True, game_x=point[0], game_y=point[1], shot_id=None))
        self.assertEqual(game.last_outcome, 'HIT')
        self.assertEqual(game.used[0], 1)
        self.assertFalse(game.wants_mouse_simulated_hits)
        self.assertEqual({oid for oid in window['parts'].values() if not game.manager.get(oid).active}, {object_id})

    def test_missing_shared_pack_uses_the_legacy_adapter(self):
        with patch('content.games.home_room_art.ROOT', self.scratch / 'unbuilt_pack'):
            game = self.create_game(pygame.Rect(0, 0, 760, 580))
        self.assertIsInstance(game.art, LightRoomArt)


class LegacyRoomTests(RoomTestCase):
    def setUp(self):
        super().setUp()
        # These fixtures exercise sprites and manifests from the fallback pack.
        self.art_factory=patch('content.games.light_targets_game.room_art',
            side_effect=lambda size, natural=False: LightRoomArt(size,natural=natural))
        self.art_factory.start();self.addCleanup(self.art_factory.stop)
        self.g=self.create_game(pygame.Rect(20,10,760,580))
        self.g._scan_ready=lambda:True;self.screen=pygame.Surface((800,620))
    def live(self):
        self.g.start();self.g.render(self.screen);self.g.on_frame_presented(99.)
        self.g.presented_mono-=2;self.g.update(0);self.g.ready_wall_ts=0.;self.g.render(self.screen)
        self.assertEqual(self.g.phase,'live')
    def finish_animation(self):
        self.g.reaction_at-=2;self.g.render(self.screen);self.g._reaction_start_mono-=2;self.g.update(0)
    def test_assets_partition_palette_and_hashes(self):
        m=self.g.art.manifest
        for name,digest in m['files_sha256'].items():self.assertEqual(hashlib.sha256((ASSET_ROOT/name).read_bytes()).hexdigest(),digest)
        self.assertTrue({'vase','jar','bowl','bottle','lamp'}<=set(m['objects']))
        for name,spec in m['objects'].items():
            total=None
            for part,p in spec['parts'].items():
                img=np.asarray(Image.open(ASSET_ROOT/p['sprite']).convert('RGBA'));mask=np.asarray(Image.open(ASSET_ROOT/p['mask']))>0
                self.assertTrue(np.array_equal(mask,img[:,:,3]>0));self.assertGreaterEqual(float(camera_level(img[:,:,:3][mask]).min()),124)
                hit=np.asarray(Image.open(ASSET_ROOT/p['hit_sprite']).convert('RGBA'))
                self.assertTrue(np.array_equal(hit[:,:,3],img[:,:,3]))
                self.assertGreaterEqual(float(camera_level(hit[:,:,:3][mask]).min()),124)
                h,w=mask.shape;polygon=np.zeros((h,w),np.uint8)
                for poly in p['polygons']:cv2.fillPoly(polygon,[np.rint(np.array(poly)*(w,h)).astype(np.int32)],1)
                self.assertTrue(np.array_equal(polygon>0,mask),(name,part))
                total=mask.astype(int) if total is None else total+mask
                self.assertEqual(len(p['frames']),12)
            self.assertLessEqual(total.max(),1,'visible-part masks must not invent overlapping depth')
        room=np.asarray(Image.open(ASSET_ROOT/'room.png'))
        if m.get('rooms'):
            # R7 intentionally restores natural contrast outside active targets.
            self.assertLess(float(camera_level(room[:,:,:3]).min()),120)
        else:self.assertGreaterEqual(float(camera_level(room[:,:,:3]).min()),124)
    def test_layouts_use_real_supports_without_overlap_or_hud_collision(self):
        for size in ((640,480),(760,580),(1280,720)):
            game=LightTargetsGame('',pygame.Rect(0,0,*size));game.on_enter()
            try:
                game.rng.seed(11);anchors=set();supports=set()
                for _ in range(4):
                    game._next_target();self.assertEqual(len(game.items),OBJECTS_PER_ROOM,size)
                    for i,a in enumerate(game.items):
                        ga=a['geometry'];anchors.add(a['anchor']['id']);supports.add(a['anchor']['support']);self.assertGreaterEqual(ga.y,104)
                        for b in game.items[i+1:]:self.assertFalse(pygame.Rect(ga.aabb).colliderect(pygame.Rect(b['geometry'].aabb)),size)
                self.assertGreaterEqual(len(anchors),8);self.assertTrue({'shelf','sill','table','floor'}<=supports)
            finally:game.on_exit()
    def test_pre_wait_and_stale_audio(self):
        self.g.start();self.g.render(self.screen);self.g.on_frame_presented(100.)
        with patch('content.games.light_targets_game.time.monotonic',return_value=self.g.presented_mono+1.69):self.g.update(0)
        self.assertEqual(self.g.phase,'settling');self.assertEqual(self.g.get_hit_regions(),())
        with patch('content.games.light_targets_game.time.monotonic',return_value=self.g.presented_mono+1.71),patch('content.games.light_targets_game.time.time',return_value=102.):self.g.update(0)
        self.g.on_object_shot_frozen(NS(shot_id=1,peak_ts=101.));self.assertIsNone(self.g.active_shot)
        self.g.on_object_shot_frozen(NS(shot_id=2,peak_ts=102.1));self.assertEqual(self.g.active_shot,2)
    def test_vase_parts_have_distinct_consequences_and_points(self):
        for part,want in [('flower',{'flower'}),('neck',{'neck','flower'}),('body',{'body','neck','flower'})]:
            self.live();obj,xy=part_point(self.g,'vase',part);entity=obj.entity_id
            self.g._on_hit(NS(is_simulated=True,game_x=xy[0],game_y=xy[1],shot_id=None))
            self.assertEqual({o.part_id for o in self.g.manager.objects if o.entity_id==entity and not o.active},want)
            self.assertGreater(self.g.scores[0],0)  # shared-room prices are checked in pang_gamefeel_selftest
            self.assertTrue(all(o.active for o in self.g.manager.objects if o.entity_id!=entity))
    def test_real_manager_reaction_and_sound_wait_for_post_and_flip(self):
        self.live();regions=self.g.get_hit_regions();obj,xy=part_point(self.g,'vase','body')
        snap=NS(shot_id=42,peak_ts=100.,game_regions=regions,object_gameplay={});self.g.manager._snapshot_provider=lambda sid:snap
        before=pygame.surfarray.array3d(self.screen).copy();self.g.on_object_shot_frozen(snap)
        result=dict(final=True,shot_id=42,mode='OBJECT',status='PHYSICAL_HIT',result_semantics='OBJECT_HIT',object_decision=dict(state='OBJECT_HIT',object_id=obj.object_id,hypothesis=dict(confirmed=True,game_xy=xy,camera_xy=xy)))
        with patch('content.games.light_targets_game.hit_context_snapshot_for_shot',return_value=snap),patch('content.games.light_targets_game.time.time',return_value=100.1),patch('content.games.light_targets_game.time.monotonic',return_value=20.),patch('content.games.light_targets_game.audio_peak_detector.play_feedback') as sound:
            self.g._on_object_event(dict(event='physical.object_result',data=result));self.g.render(self.screen);self.g.on_frame_presented(100.51)
            self.assertTrue(np.array_equal(before,pygame.surfarray.array3d(self.screen)));sound.assert_not_called()
            self.assertNotIn('reaction_presented_ts',snap.object_gameplay)
        with patch('content.games.light_targets_game.time.monotonic',return_value=20.71),patch('content.games.light_targets_game.hit_context_snapshot_for_shot',return_value=snap),patch('content.games.light_targets_game.audio_peak_detector.play_feedback',return_value={'status':'TEST'}) as sound:
            self.g.render(self.screen);self.g.on_frame_presented(101.21);self.g.on_frame_presented(101.3)
            sound.assert_called_once();self.assertEqual(snap.object_gameplay['reaction_presented_ts'],101.21)
        self.assertGreater(self.g.scores[0],0);self.assertEqual(len(self.g._effect_ids),3)
        old_layout=self.g.layout_id;remaining={o.object_id for o in self.g.manager.objects if o.active}
        self.finish_animation();self.assertEqual(self.g.phase,'settling');self.assertEqual(self.g.layout_id,old_layout)
        self.assertEqual({o.object_id for o in self.g.manager.objects if o.active},remaining)
    def test_unknown_never_breaks_but_has_distinct_feedback(self):
        self.live();before=pygame.surfarray.array3d(self.screen).copy()
        for _ in range(3):self.g.update(.1);self.g.render(self.screen)
        self.assertTrue(np.array_equal(before,pygame.surfarray.array3d(self.screen)))
        self.g._finish('UNKNOWN',None,dict(reason='test'),None,simulated=True);self.g.render(self.screen)
        with patch('content.games.light_targets_game.audio_peak_detector.play_feedback',return_value={'status':'TEST'}) as sound:
            self.g.on_frame_presented(10.);sound.assert_called_once()
            self.assertEqual(sound.call_args.kwargs['cue'],'unknown')
        self.assertFalse(self.g.broken_ids);self.assertTrue(all(o.visible for o in self.g.manager.objects))
    def test_audio_is_quiet_distinct_and_can_be_muted(self):
        waves=[cue_wave(c,16000) for c in ('shatter','topple','petal','miss','unknown')]
        self.assertTrue(all(w.dtype==np.int16 and np.abs(w.astype(int)).max()<=.161*32767 for w in waves))
        self.assertEqual(len({len(w) for w in waves}),5)
        self.g.handle_event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_m));self.assertFalse(self.g.sound_enabled)
    def test_part_ambiguity_never_uses_depth_in_preview(self):
        self.live();body=next(o for o in self.g.manager.objects if o.metadata['sprite_kind']=='vase' and o.part_id=='body')
        neck=next(o for o in self.g.manager.objects if o.entity_id==body.entity_id and o.part_id=='neck')
        b,n=body.shape_snapshot(),neck.shape_snapshot();points=b['points'] if b['kind']=='polygon' else b['parts'][0]['points']
        point=next((p for p in points if shape_contains(n,*p)),None);self.assertIsNotNone(point)
        self.g._on_hit(NS(is_simulated=True,game_x=point[0],game_y=point[1],shot_id=None))
        self.assertEqual(self.g.scores[0],0);self.assertTrue(all(o.active for o in self.g.manager.objects))
    def test_dense_rendered_room_targets_and_negative_controls(self):
        from automation.object_physical_query_selftest import frame,snapshot
        from src.engine.camera.object_physical_query import ObjectPhysicalQuery
        from src.engine.input.object_hit_v2223 import CameraHitRegionV240
        self.live();self.g.presented_ts=1.;game=self.g.get_hit_regions()
        cam=tuple(CameraHitRegionV240(r.object_id,r.x,r.y,r.width,r.height) for r in game);snap=snapshot(cam,game)
        pixels=pygame.surfarray.array3d(self.screen)[20:780,10:590];pre=np.ascontiguousarray(pixels.transpose(1,0,2)[:,:,::-1])
        cases=[]
        for kind,part in [('vase','body'),('vase','neck'),('vase','flower'),('jar','body'),('bottle','body'),('lamp','shade')]:
            obj,xy=part_point(self.g,kind,part);cases.append((xy,obj.object_id))
        cases.extend([(None,None),((740,550),None)])
        with patch.dict(os.environ,{'SKJUTBANA_OBJECT_DENSE_MODEL':''}):
            for xy,expected in cases:
                post=pre.copy()
                if xy is not None:cv2.circle(post,tuple(round(v) for v in xy),3,(30,30,30),-1)
                q=ObjectPhysicalQuery(snap,[frame(pre,t) for t in (1.8,1.9,1.94)],camera_to_game=lambda x,y:(x,y))
                for t in (2.36,2.40,2.44):result=q.observe(frame(post,t),delivered_ts=t+.001)
                decision=result['object_decision']
                if expected:self.assertEqual(decision.get('object_id'),expected)
                else:self.assertNotEqual(decision['state'],'OBJECT_HIT')
    def test_empty_room_refills_after_result(self):
        self.live();layout=self.g.layout_id
        obj=next(o for o in self.g.manager.objects if o.active)
        _,xy=part_point(self.g,obj.metadata['sprite_kind'],obj.part_id)
        self.g._on_hit(NS(is_simulated=True,game_x=xy[0],game_y=xy[1],shot_id=None))
        self.assertEqual(self.g.phase,'result')
        # Current PANG rules refill an empty room; the former clear-bonus UI no
        # longer exists. Isolate that transition from the damage-model coverage.
        for item in self.g.manager.objects:item.active=False
        self.finish_animation()
        self.assertEqual(self.g.layout_id,layout+1)
        self.assertTrue(any(o.active for o in self.g.manager.objects))

    def test_impact_side_changes_only_after_acceptance(self):
        sides=[]
        for direction in (-1,1):
            self.live();obj,xy=part_point(self.g,'vase','body')  # vase is guaranteed; jar now varies by furnishing
            xy=(xy[0]+direction*obj.geometry.width*.15,xy[1])
            self.g._on_hit(NS(is_simulated=True,game_x=xy[0],game_y=xy[1],shot_id=None))
            self.assertEqual(self.g.phase,'result');self.assertTrue(self.g._effect_ids)
            sides.append(self.g.effect_sides[obj.object_id])
        self.assertEqual(sides,[-1,1])

    def test_resting_debris_never_occludes_a_hittable_part(self):
        self.live();item=max(self.g.items,key=lambda i:i['geometry'].bottom)
        part=next(iter(item['parts']));broken=item['parts'][part];g=item['geometry']
        target=next(i for i in self.g.items if i is not item)
        obj=next(o for o in self.g.manager.objects if o.entity_id==target['entity_id'])
        spec=self.g.art.objects[target['kind']]['parts'][obj.part_id]
        mask=np.asarray(Image.open(ASSET_ROOT/spec['mask']));_,_,_,point=cv2.minMaxLoc(cv2.distanceTransform(mask,cv2.DIST_L2,5))
        h,w=mask.shape;tg=obj.geometry;xy=(round(tg.x+point[0]/w*tg.width),round(tg.y+point[1]/h*tg.height))
        before=pygame.Surface((760,580));after=pygame.Surface((760,580));self.g.art.render(before,self.g.items)
        fragment=pygame.Surface((760,580),pygame.SRCALPHA);fragment.fill((255,200,200,255))
        with patch.object(self.g.art,'frames',return_value=([fragment],(-round(g.x),-round(g.y)))):
            self.g.art.render(after,self.g.items,{broken})
        self.assertEqual(before.get_at(xy),after.get_at(xy))

    def test_part_identity_scoring(self):
        from automation.light_targets_score import score
        with tempfile.TemporaryDirectory() as td:
            log=Path(td)/'run.log';truth=Path(td)/'truth'
            log.write_text('[LAMP-RESULT] '+json.dumps(dict(source='OBJECT',owner='a',shot_id=1,outcome='HIT',object_id='vase_1:neck',game_version='ceramic-room-parts-2'))+' logger tail')
            truth.write_text(json.dumps(dict(shot_id=1,expected='HIT',truth_object='vase_1:flower')))
            out=score(log,truth);self.assertEqual(out['wrong_objects'],1);self.assertEqual(out['correct'],0)
            truth.write_text(json.dumps(dict(shot_id=1,expected='HIT')))
            with self.assertRaises(ValueError):score(log,truth)


class ReviewTests(unittest.TestCase):
    def test_review_checks_exact_pre_and_keeps_truth_out_of_decision(self):
        from automation.light_targets_review import review
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);session=root/'session';session.mkdir()
            (session/'session.json').write_text(json.dumps(dict(settings={'content/settings.json':dict(content=dict(
                viewport=[0,0,760,580],camera_calibration=dict(homography=np.eye(3).tolist())))})))
            log=root/'run.log';log.write_text('fixture')
            truth=root/'truth';truth.write_text(json.dumps(dict(kind='shot',shot_id=1,truth_object='vase')))
            frames=NS(ts=np.array([1.8]),cache={},fh=NS(close=Mock()))
            shot=dict(peak_ts=2.,pre_frame_ts=[1.8],object_id='vase')
            with patch('automation.light_targets_review.Frames',return_value=frames),patch('automation.light_targets_review.load_shots',return_value={1:shot}),patch('automation.light_targets_review.decide',return_value=('vase',[],'hit')) as decide:
                out=review(session,log,truth);self.assertEqual(out['correct'],1)
                self.assertEqual(out['negative_controls'],0)
                # Changing GT changes only evaluation; the detector receives identical inputs.
                truth.write_text(json.dumps(dict(kind='shot',shot_id=1,truth_object=None)))
                out=review(session,log,truth);self.assertEqual(out['false_awards'],1)
                self.assertEqual(decide.call_args_list[0].args[:2],decide.call_args_list[1].args[:2])
                frames.ts=np.array([1.7])
                with self.assertRaises(ValueError):review(session,log,truth)

if __name__=='__main__':unittest.main()
