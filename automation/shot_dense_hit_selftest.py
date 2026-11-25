"""CPU fixtures only; never start camera, app, or projector."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
from types import SimpleNamespace as S
import unittest
from unittest.mock import patch, Mock
import numpy as np
import cv2
from src.engine.shot_dense_hit import viewport_region, select_pre, deliver
from src.engine.input.object_hit_v2223 import (ObjectHitRegistryV2223, ObjectShotSnapshotV2223,
    GameHitRegionV240, CameraHitRegionV240)
from src.engine.camera.object_physical_query import ObjectPhysicalQuery
from automation.shot_dense_offline import classify


def fixture():
    reg=GameHitRegionV240('viewport',0,0,360,240,metadata={'dense_shot':True,
        'physical_query':{'mode':'OBJECT','evidence_method':'dense','result_semantics':'OBJECT_HIT'}})
    snap=ObjectShotSnapshotV2223(1,2.,2.,(),game_regions=(reg,),
        camera_regions=(CameraHitRegionV240('viewport',0,0,360,240),),
        transform_available=True,viewport_xywh=(0,0,360,240))
    pre=np.full((240,360),140,np.uint8)
    frames=[S(timestamp=t,frame_bgr=pre.copy()) for t in (1.82,1.87,1.91)]
    post=pre.copy();cv2.circle(post,(160,120),3,35,-1)
    return snap,frames,post


class Tests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{},clear=True);self.env.start()
    def tearDown(self): self.env.stop()

    def test_default_off_and_scoped_eligibility(self):
        scene=S(game=S())
        self.assertIsNotNone(viewport_region(scene,[],{},(20,10,360,240)))      # default on (2026-11-25)
        os.environ['SKJUTBANA_SHOT_DENSE']='0'
        self.assertIsNone(viewport_region(scene,[],{},(20,10,360,240)))
        os.environ['SKJUTBANA_SHOT_DENSE']='1'
        self.assertIsNotNone(viewport_region(scene,[],{},(20,10,360,240)))
        self.assertIsNone(viewport_region(S(),[],{},(20,10,360,240)))
        for extra in ({'shot_input_mode':'SHOT_ONLY'},{'precision_flash':'on'}):
            self.assertIsNone(viewport_region(S(game=S(),**extra),[],{},(0,0,360,240)))
        for precision in ('ZONE','OBJECT','EXACT','shot_only'):
            self.assertIsNone(viewport_region(S(game=S(),hit_precision=precision),[],{},(0,0,360,240)))
        # ZONE with a ceasefire series flash (Kompetensprov): live shots use the adapter
        self.assertIsNotNone(viewport_region(S(game=S(),hit_precision='ZONE',hit_aggregation='series'),[],{},(0,0,360,240)))
        self.assertIsNotNone(viewport_region(scene,[GameHitRegionV240('all',0,0,360,240)],{},(0,0,360,240)))
        # plain search-context regions -> adapter; regions with a physical query keep their owner
        self.assertIsNotNone(viewport_region(scene,[GameHitRegionV240('target',0,0,50,50)],{},(0,0,360,240)))
        self.assertIsNone(viewport_region(scene,[GameHitRegionV240('target',0,0,50,50,
            metadata={'physical_query':{'mode':'OBJECT'}})],{},(0,0,360,240)))
        self.assertIsNone(viewport_region(scene,[],{'legacy':True},(0,0,360,240)))

    def test_exact_pre_cutoff_and_previous_shot(self):
        frames=[S(timestamp=t) for t in (1.5,1.7,1.8,1.9,1.92,1.93,1.99)]
        self.assertEqual([f.timestamp for f in select_pre(frames,2.)],[1.8,1.9,1.92])
        self.assertEqual(select_pre(frames,2.,1.8),[])

    def test_missing_and_newer_pre_abstain(self):
        snap,pre,post=fixture()
        for frames in (pre[:2],pre+[S(timestamp=1.95,frame_bgr=post)]):
            q=ObjectPhysicalQuery(snap,frames,camera_to_game=lambda x,y:(x,y))
            self.assertTrue(q.final);self.assertEqual(q.result['status'],'UNCERTAIN')

    def test_three_late_unique_frames_and_one_result(self):
        snap,pre,post=fixture()
        q=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
        for ts in (2.10,2.34,2.35,2.35,2.39):
            q.observe(S(timestamp=ts,frame_bgr=post),delivered_ts=ts)
            self.assertFalse(q.final)
        q.observe(S(timestamp=2.43,frame_bgr=post),delivered_ts=2.43)
        self.assertEqual(q.result['status'],'PHYSICAL_HIT')
        xy=q.result['hypotheses'][0]['camera_xy']
        self.assertLess(np.linalg.norm(np.array(xy)-(160,120)),2)
        result=q.result
        self.assertIs(q.observe(S(timestamp=2.5,frame_bgr=post),delivered_ts=2.5),result)

    def test_dark_content_is_not_trusted(self):
        snap,_,_=fixture()
        dark=np.full((240,360),20,np.uint8)
        pre=[S(timestamp=t,frame_bgr=dark.copy()) for t in (1.82,1.87,1.91)]
        post=dark.copy();cv2.circle(post,(160,120),3,8,-1)
        q=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
        for ts in (2.10,2.34,2.35,2.39,2.43):
            q.observe(S(timestamp=ts,frame_bgr=post),delivered_ts=ts)
        self.assertEqual(q.result['status'],'UNCERTAIN')

    def test_saturated_core_is_not_a_pellet_hole(self):
        # animation (content leaving a spot) darkens the core fully; real holes 0.10-0.48 (2026-11-25)
        snap,pre,_=fixture()
        post=pre[0].frame_bgr.copy();cv2.circle(post,(160,120),3,0,-1)
        q=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
        for ts in (2.10,2.34,2.35,2.39,2.43):
            q.observe(S(timestamp=ts,frame_bgr=post),delivered_ts=ts)
        top=(getattr(q,'dense_peaks',None) or [{}])[0]
        if top.get('core',0) > 0.75:
            self.assertEqual(q.result['status'],'UNCERTAIN')
            os.environ['SKJUTBANA_SHOT_DENSE_MAX_CORE']='1.5'          # gate off -> the same image is accepted
            q2=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
            for ts in (2.10,2.34,2.35,2.39,2.43):
                q2.observe(S(timestamp=ts,frame_bgr=post),delivered_ts=ts)
            self.assertEqual(q2.result['status'],'PHYSICAL_HIT')
        else:
            self.fail(f"fixture core {top.get('core')} not saturated")

    def test_transient_and_blank_abstain(self):
        snap,pre,post=fixture()
        for posts in ((post,post,pre[0].frame_bgr),(pre[0].frame_bgr,)*3):
            q=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
            for ts,pixels in zip((2.35,2.39,2.43),posts):
                q.observe(S(timestamp=ts,frame_bgr=pixels),delivered_ts=ts)
            self.assertEqual(q.result['status'],'UNCERTAIN')

    def test_legacy_object_pixel_budget_unchanged(self):
        snap,pre,post=fixture()
        snap.game_regions=()
        q=ObjectPhysicalQuery(snap,pre)
        self.assertFalse(q.dense_shot);self.assertFalse(q.dense_enabled)

    def test_delivery_once_reserved_event_and_mapping_guard(self):
        snap,pre,post=fixture()
        snap.object_query=S(result={'status':'PHYSICAL_HIT','hypotheses':[{'camera_xy':[160,120],'game_xy':[160,120]}]})
        event=S(shot_id=1,state='dense_pending')
        scanner=S(audio_events=[event],enabled=True)
        candidate=S(game_x=160.,game_y=120.,screen_x=160.,screen_y=120.)
        with patch('src.engine.input.hit_input.hit_input') as hi:
            hi._build_event_from_camera.return_value=candidate
            deliver(snap,scanner);deliver(snap,scanner)
            hi._notify.assert_called_once_with(candidate)
            self.assertEqual(candidate.shot_id,1)
        for state,enabled,xy in [('dense_pending',True,999),('dense_pending',False,160),('missed',True,160)]:
            event.state=state;scanner.enabled=enabled;candidate.game_x=xy
            with patch('src.engine.input.hit_input.hit_input') as hi:
                hi._build_event_from_camera.return_value=candidate
                deliver(snap,scanner);hi._notify.assert_not_called()

    def test_registry_reserves_before_scanner_and_publishes_once(self):
        snap,pre,post=fixture();registry=ObjectHitRegistryV2223();registry._snapshots[1]=snap
        scanner=S(audio_events=[S(shot_id=1,state='pending')],known_holes=(),enabled=True)
        camera=S(get_ring_snapshot=lambda:pre)
        with patch('src.engine.shot_critical_v2223.select_recent_pre_frame_v2223',return_value=pre[-1]):
            registry.begin_object_query(1,scanner,camera)
        self.assertEqual(scanner.audio_events[0].state,'dense_pending')
        self.assertEqual(snap.object_query.pre_times,[1.82,1.87,1.91])
        camera.get_ring_snapshot=lambda:pre+[S(timestamp=t,frame_bgr=post) for t in (2.35,2.39,2.43)]
        with patch('src.engine.shot_dense_hit.deliver') as emit:
            registry.advance_object_queries(scanner,camera,now=2.44)
            registry.advance_object_queries(scanner,camera,now=2.45)
            emit.assert_called_once()

    def test_mask_unavailable_fails_closed(self):
        os.environ['SKJUTBANA_OBJECT_RENDER_MASK']='1'
        snap,pre,post=fixture()
        q=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
        with patch('automation.physical_render_history.dense_render_mask',return_value=(None,{'reason':'missing'})):
            for ts in (2.35,2.39,2.43):q.observe(S(timestamp=ts,frame_bgr=post),delivered_ts=ts)
        self.assertEqual(q.result['reason'],'render_mask_unavailable')

    def test_snapshot_opt_in_reuses_frozen_registry_mapping(self):
        reg=ObjectHitRegistryV2223()
        scene=S(game=S(),get_hit_regions=lambda:[])
        with patch.object(reg,'_load_viewport_xywh',return_value=(20,10,360,240)), \
             patch.object(reg,'_camera_transformers',return_value=('fixture',lambda x,y:(x,y),lambda x,y:(x,y))), \
             patch('src.engine.input.hit_input.hit_input.frozen_camera_to_screen',return_value=lambda x,y:(x,y)):
            os.environ['SKJUTBANA_SHOT_DENSE']='0'
            baseline=reg.snapshot(1,2.,scene)
            self.assertEqual(baseline.game_regions,())
            os.environ['SKJUTBANA_SHOT_DENSE']='1'
            snap=reg.snapshot(2,3.,scene)
            self.assertEqual(len(snap.game_regions),1)
            self.assertIs(snap.dense_shot_scene,scene)
            self.assertEqual(snap.object_camera_to_game(180,130),(160,120))

    def test_scene_change_cancels_even_finished_unpublished_hit(self):
        from src.engine.shot_dense_hit import cancel_changed_scene
        snap,pre,post=fixture()
        snap.dense_shot_scene=object()
        snap.object_query=Mock(published=False)
        reg=S(_snapshots={1:snap})
        cancel_changed_scene(reg,snap.dense_shot_scene,S(enabled=True))
        snap.object_query.finish.assert_not_called()
        cancel_changed_scene(reg,object(),S(enabled=True))
        snap.object_query.finish.assert_called_once_with('UNCERTAIN','dense_shot_scene_changed_or_disabled')
        self.assertEqual(snap.object_query.hypotheses,[])

    def test_reserved_event_is_not_finished_by_controller(self):
        from src.engine.shot_critical_v2223 import ShotCriticalControllerV2223
        controller=ShotCriticalControllerV2223()
        timing=S(detector_done_ts=None,hit_state="pending")
        controller.timings[1]=timing
        controller.update_finished(S(audio_events=[S(shot_id=1,state='dense_pending')]))
        self.assertIsNone(timing.detector_done_ts)

    def test_raw_winner_and_all_pair_consensus(self):
        from src.engine.shot_dense_hit import consensus
        snap,pre,post=fixture()
        q=ObjectPhysicalQuery(snap,pre,camera_to_game=lambda x,y:(x,y))
        tile=q.tiles[0];tile['dense_post']=[post.astype(np.float32)]*3
        peaks=[dict(cx=160,cy=120,s=24),dict(cx=220,cy=150,s=23)]
        kwargs=dict(min_core=.15,strong_core=.4,max_bip=1.8,min_s=11,min_ratio=1.15)
        self.assertFalse(consensus(peaks,q.tiles,**kwargs))
        peaks[1]['s']=12
        self.assertTrue(consensus(peaks,q.tiles,**kwargs))
        tile['dense_post'][-1]=pre[0].frame_bgr.astype(np.float32)
        self.assertFalse(consensus(peaks,q.tiles,**kwargs))

    def test_distance_only_scoring(self):
        self.assertEqual(classify([6,0],[0,0]),('correct',6))
        self.assertEqual(classify([7,0],[0,0]),('far',7))
        self.assertEqual(classify(None,[0,0]),('uncertain',None))

if __name__=='__main__': unittest.main()
