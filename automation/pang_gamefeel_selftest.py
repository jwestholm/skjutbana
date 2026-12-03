"""PANG round fairness, presentation cadence and protected-shot regression checks."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('SKJUTBANA_PANG_LOG',os.path.join(__import__('tempfile').gettempdir(),'skjutbana_selftest_pang.log'))  # never the player's log
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace as S
import numpy as np
import pygame
from content.games.light_targets_game import LightTargetsGame


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):pygame.init();cls.screen=pygame.display.set_mode((800,600))
    @classmethod
    def tearDownClass(cls):pygame.quit()
    def setUp(self):
        self.history=patch.dict(os.environ,{'SKJUTBANA_PANG_ROOM_HISTORY':'/tmp/pang_gamefeel_test_history.json'})
        self.history.start();self.game=LightTargetsGame(None,self.screen.get_rect());self.game.on_enter()
        self.game.sound_enabled=False;self.game.rng.seed(314)
    def tearDown(self):self.game.on_exit();self.history.stop()
    def room(self,template='living'):
        g=self.game;room=next(r for r in g.art.rooms if r['template']==template)
        g.art.select_room(room);g._choose_room_layout=lambda:g._choose_layout();g._next_target();g.phase='live';g.render(self.screen)
    def point(self,obj):
        import cv2
        g=self.game;code=g.art._meshes.object_codes.get(obj.object_id)
        mask=(g.art._meshes.id_buffer==code).astype('uint8')
        distance=cv2.distanceTransform(mask,cv2.DIST_L2,5);y,x=np.unravel_index(distance.argmax(),distance.shape)
        return (x+.5,y+.5) if distance[y,x]>0 and len(g.manager._current_hits(x+.5,y+.5))==1 else None
    def shoot(self,obj):
        point=self.point(obj);self.assertIsNotNone(point)
        self.game.phase='live';self.game._on_hit(S(game_x=point[0],game_y=point[1],is_simulated=True,shot_id=91))
        self.assertEqual(self.game.last_outcome,'HIT')
    def test_unknown_does_not_spend_ammo_reset_combo_or_damage(self):
        self.room();g=self.game;g.used[0]=2;g.scores[0]=375;g.streak=3
        g._effects_before=len(g.manager.effect_requests)
        states=[o.damage_model.depleted for o in g.manager.objects]
        g._finish('UNKNOWN',123,dict(reason='uncertain_test'),None)
        self.assertEqual((g.used[0],g.scores[0],g.streak),(2,375,3))
        self.assertEqual(states,[o.damage_model.depleted for o in g.manager.objects])
        self.assertIn('skottet räknas inte',g.feedback)
    def test_same_room_for_both_players_has_independent_identity_and_damage(self):
        g=self.game;g.players=2;g.shots_per_player=1;g.start();g.phase='live';g.render(self.screen)
        signature=lambda:[(i['kind'],tuple(i['geometry'].aabb),tuple(i['anchor']['world'])) for i in g.items]
        first=signature();ids={o.object_id for o in g.manager.objects}
        obj=next(o for o in g.manager.objects if o.hittable and self.point(o))
        self.shoot(obj);g.render(self.screen);g.art.effects.flush()
        for _ in range(600):g.art.effects.physics.update(1/60)
        g._reaction_start_mono=time.monotonic()-4;g.update(1/60)
        self.assertEqual(g.player,1)
        self.assertEqual(signature(),first);self.assertFalse(ids&{o.object_id for o in g.manager.objects})
        self.assertTrue(all(not o.damage_model.depleted for o in g.manager.objects))
        self.assertEqual(g.used[1],0)
    def test_karoliner_paintings_hang_and_canvas_costs_its_price(self):
        from pathlib import Path
        from content.games.pang_damage import part_values
        pack=Path(__file__).resolve().parents[1]/'assets/props/karoliner_private/room_items.json'
        if not pack.is_file():self.skipTest('private Karoliner pack not built on this machine')
        g=self.game
        for template,kind in (('living','home_karoliner_bred_kavallerichock'),('kitchen','home_karoliner_dricker_ol'),('hall','home_karoliner_kronan'),('bedroom','home_karoliner_ara')):
            self.room(template)
            canvas=next(o for o in g.manager.objects if o.metadata.get('prop_kind')==kind and o.part_id=='canvas')
            before=g.scores[0];self.shoot(canvas)
            expected=round(part_values(kind,list(g.art.objects[kind]['parts']))['canvas']/10)*10
            self.assertEqual(g.scores[0]-before,expected,template);self.assertIn('original',g.feedback)
    def free_surface_point(self,kind):
        g=self.game;ids=g.art._meshes.id_buffer;h,w=ids.shape
        for y in range(h-8,80,-7) if kind=='floor' else range(90,h-8,7):
            for x in range(20,w-20,7):
                if ids[y,x]==0 and g.art.surface_at(x+.5,y+.5)==kind and not g.manager._current_hits(x+.5,y+.5):return x+.5,y+.5
        self.fail('no free '+kind)
    def test_walls_and_floor_are_targets_with_repair_prices(self):
        g=self.game;self.room('living')
        for kind,label,sek in (('wall','Tapet',150),('floor','Parkettgolv',450),('ceiling','Innertak',200)):
            x,y=self.free_surface_point(kind);before=g.scores[0]
            g.phase='live';g._on_hit(S(game_x=x,game_y=y,is_simulated=True,shot_id=None))
            self.assertEqual(g.last_outcome,'HIT',kind);self.assertEqual(g.scores[0]-before,sek,kind)
            self.assertIn(label,g.feedback);self.assertIn((x,y),g.art.surface_scars)
    def test_scan_decides_a_wall_hole_after_object_path_abstains(self):
        from unittest.mock import patch
        from src.engine.illum_assist import illum_assist
        g=self.game;self.room('living');self.assertEqual(g.illum_assist,'scan')
        x,y=self.free_surface_point('wall');g.phase='waiting';g.active_shot=7;g.active_peak=100.
        g._scan_wait=dict(sid=7,peak=100.,result=dict(object_decision=dict(state='UNKNOWN')),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
        measure=dict(kind='measure',peak_ts=100.1,valid=True,holes=[dict(game_xy=[x,y],mass=9.)])
        with patch.object(illum_assist,'results_since',return_value=(1,[measure])):g._poll_scan()
        self.assertEqual(g.last_outcome,'HIT');self.assertEqual(g.scores[0],150);self.assertIsNone(g._scan_wait)
        # A valid scan with no new hole is a miss, not a silent retry.
        g.phase='waiting';g.active_shot=8
        g._scan_wait=dict(sid=8,peak=200.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
        with patch.object(illum_assist,'results_since',return_value=(2,[dict(kind='measure',peak_ts=200.,valid=True,holes=[])])):g._poll_scan()
        self.assertEqual(g.last_outcome,'MISS')
    def test_slow_scan_still_decides_a_wall_hole(self):
        # Live 2026-12-02: analysis under detector load landed 50 ms after the deadline -> UNKNOWN.
        from unittest.mock import patch
        from src.engine.illum_assist import illum_assist
        g=self.game;self.room('living');x,y=self.free_surface_point('wall')
        g.phase='waiting';g.active_shot=9;g.active_peak=300.
        g._scan_wait=dict(sid=9,peak=300.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()-.05)
        with patch.object(illum_assist,'results_since',return_value=(3,[])),patch.object(illum_assist,'working_on',return_value=True):
            g._poll_scan()
        self.assertIsNotNone(g._scan_wait);self.assertEqual(g.phase,'waiting')      # still waiting for the busy scan
        measure=dict(kind='measure',peak_ts=300.,valid=True,holes=[dict(game_xy=[x,y],mass=9.)])
        with patch.object(illum_assist,'results_since',return_value=(4,[measure])):g._poll_scan()
        self.assertEqual(g.last_outcome,'HIT');self.assertEqual(g.scores[0],150)
        # Bounded: an idle scan (or one past the extra time) still ends as the object path's outcome.
        g.phase='waiting';g.active_shot=10
        g._scan_wait=dict(sid=10,peak=400.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()-g.SCAN_EXTRA_S-.1)
        with patch.object(illum_assist,'results_since',return_value=(5,[])),patch.object(illum_assist,'working_on',return_value=True):
            g._poll_scan()
        self.assertIsNone(g._scan_wait);self.assertEqual(g.last_outcome,'UNKNOWN')
    def test_no_skjut_while_own_sound_blocks_shot_input(self):
        from content.games.light_targets_game import audio_peak_detector,PRE_SETTLE_S
        g=self.game;self.room('kitchen');g._arm_shot();g._scan_ready=lambda:True
        g.phase='settling';g.presented_ts=time.time();g.presented_mono=time.monotonic()-PRE_SETTLE_S-.1
        with patch.object(audio_peak_detector,'_input_holdoff_until',time.time()+5.):
            g.update(0);self.assertEqual(g.phase,'settling')
        with patch.object(audio_peak_detector,'_input_holdoff_until',time.time()-1.):
            g.update(0);self.assertEqual(g.phase,'live')
    def test_echo_peak_object_hit_decides_the_shot(self):
        # First real round 2026-12-02: the 2nd audio peak (0.28/0.40 s) truncated the 1st peak's query
        # (0-1 POST frames, UNKNOWN) while its own query found the hole -> 5 s scan instead of ~1 s.
        from types import SimpleNamespace as NS
        g=self.game;self.room('kitchen');g.phase='live';g.ready_wall_ts=None
        obj=next(o for o in g.manager.objects if o.hittable and self.point(o))
        g.on_object_shot_frozen(NS(shot_id=21,peak_ts=1000.));self.assertEqual(g.phase,'waiting')
        snap=lambda sid:NS(game_regions=tuple(g.get_hit_regions()),object_gameplay={})
        unknown=dict(final=True,shot_id=21,peak_ts=1000.,object_decision=dict(state='UNKNOWN'),reason='insufficient_or_unresolved_change')
        hit=lambda sid,peak:dict(final=True,shot_id=sid,peak_ts=peak,object_decision=dict(state='OBJECT_HIT',object_id=obj.object_id))
        with patch('content.games.light_targets_game.hit_context_snapshot_for_shot',side_effect=snap):
            g._on_object_event(dict(event='physical.object_result',data=unknown))
            self.assertIsNotNone(g._scan_wait)                                  # would wait ~5 s for the scan
            with patch.object(g.manager,'resolve_object_query',return_value=(None,None)):
                g._on_object_event(dict(event='physical.object_result',data=dict(unknown,shot_id=22,peak_ts=1000.3)))
            self.assertIsNotNone(g._scan_wait);self.assertEqual(g.used[0],0)  # an unsure echo changes nothing
            with patch.object(g.manager,'resolve_object_query',return_value=(NS(interactions=[NS(object_id=obj.object_id)]),dict(game_xy=[1.,2.]))):
                g._on_object_event(dict(event='physical.object_result',data=hit(23,1000.9)))   # outside FOLLOW_S
                self.assertEqual(g.used[0],0)
                g._on_object_event(dict(event='physical.object_result',data=hit(24,1000.28)))
        self.assertIsNone(g._scan_wait);self.assertEqual(g.last_outcome,'HIT');self.assertEqual(g.used[0],1)
        self.assertIs(g.illum_wants_measure(1000.),False);self.assertIs(g.illum_wants_measure(1000.28),False)
        self.assertLessEqual(g.REACTION_HOLD_S,.5)
    def test_skjut_without_a_confirmed_scan_baseline_never_waits_for_or_awards_from_the_scan(self):
        # Codex review 2026-12-03: after the 12 s fallback the engine does not measure the shot (no confirmed
        # reference): a non-hit is UNKNOWN at once, never a 7 s wait and never a stale-baseline award.
        from types import SimpleNamespace as NS
        g=self.game;self.room('kitchen')
        g.phase='settling';g.presented_ts=time.time();g.presented_mono=time.monotonic()-5;g.phase_at=time.monotonic()-20
        g._scan_ready=lambda:False;g.update(0);self.assertEqual(g.phase,'live');self.assertFalse(g._baseline_ok)
        g.ready_wall_ts=None
        g.on_object_shot_frozen(NS(shot_id=31,peak_ts=2000.));self.assertEqual(g.phase,'waiting')
        unknown=dict(final=True,shot_id=31,peak_ts=2000.,object_decision=dict(state='UNKNOWN'),reason='dense_no_accepted_dot')
        with patch('content.games.light_targets_game.hit_context_snapshot_for_shot',return_value=NS(game_regions=tuple(g.get_hit_regions()),object_gameplay={})):
            g._on_object_event(dict(event='physical.object_result',data=unknown))
        self.assertIsNone(g._scan_wait);self.assertEqual(g.last_outcome,'UNKNOWN');self.assertEqual(g.used[0],0)
    def test_no_skjut_before_the_scan_is_ready_but_bounded(self):
        from content.games.light_targets_game import PRE_SETTLE_S
        from src.engine.illum_assist import illum_assist
        g=self.game;self.room('kitchen');g._arm_shot();self.assertEqual(g.illum_assist,'scan')
        g.phase='settling';g.phase_at=time.monotonic();g.presented_ts=time.time();g.presented_mono=time.monotonic()-PRE_SETTLE_S-.1
        with patch.object(illum_assist,'ref',None):
            g.update(0);self.assertEqual(g.phase,'settling')                 # still taking its reference
            g.phase_at-=g.SCAN_READY_MAX_S;g.update(0);self.assertEqual(g.phase,'live')   # but never forever
    def test_arrow_keys_browse_rooms(self):
        g=self.game;key=lambda k:g.handle_event(pygame.event.Event(pygame.KEYDOWN,key=k))
        ids=[r['id'] for r in g.art.rooms];g.phase='intro'
        key(pygame.K_RIGHT);first=g._forced_room['id'];key(pygame.K_RIGHT);second=g._forced_room['id']
        self.assertEqual(ids.index(second),(ids.index(first)+1)%len(ids));self.assertIn('Rum:',g.feedback)
        g.start();self.assertEqual(g.art.room_id,second);self.assertIsNone(g._forced_room)
        g.phase='live';g.active_shot=None;key(pygame.K_LEFT)                  # before the first shot: switch now
        self.assertEqual(g.art.room_id,first);self.assertTrue(g.items)
        g.used[0]=1;g.phase='live';key(pygame.K_RIGHT)                        # after a shot: stays
        self.assertEqual(g.art.room_id,first);self.assertIn('före första skottet',g.feedback)
    def test_scan_takes_the_darkest_new_spot(self):
        from unittest.mock import patch
        from src.engine.illum_assist import illum_assist
        g=self.game;self.room('living');wx,wy=self.free_surface_point('wall')
        g.phase='waiting';g.active_shot=31;g.active_peak=800.
        g._scan_wait=dict(sid=31,peak=800.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
        faint=dict(game_xy=[wx,wy],mass=9.9,peak=.16);hole=dict(game_xy=[wx+40,wy],mass=8.1,peak=.33)
        with patch.object(illum_assist,'results_since',return_value=(10,[dict(kind='measure',peak_ts=800.,valid=True,holes=[faint,hole])])):
            g._poll_scan()
        self.assertEqual(g._known_holes[-1],(wx+40,wy))
        # only faint spots (0.07-0.13: band-edge rows on a no-hole control 2026-12-03, but also 3 real hits that
        # evening) -> never awarded, never MISS: UNKNOWN (re-shoot)
        g.phase='waiting';g.active_shot=32;g.active_peak=810.
        g._scan_wait=dict(sid=32,peak=810.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
        spots=[dict(game_xy=[wx+80,wy],mass=13.5,peak=.086),dict(game_xy=[wx+120,wy],mass=6.4,peak=.072),dict(game_xy=[wx+160,wy],mass=48.,peak=.28)]
        with patch.object(illum_assist,'results_since',return_value=(11,[dict(kind='measure',peak_ts=810.,valid=True,holes=spots)])):
            g._poll_scan()
        self.assertEqual(g.last_outcome,'UNKNOWN');self.assertNotIn((wx+80,wy),g._known_holes)
        # a big smear alone (text, mass 40+) is not a hole -> MISS
        g.phase='waiting';g.active_shot=33;g.active_peak=820.
        g._scan_wait=dict(sid=33,peak=820.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
        with patch.object(illum_assist,'results_since',return_value=(12,[dict(kind='measure',peak_ts=820.,valid=True,holes=spots[2:])])):
            g._poll_scan()
        self.assertEqual(g.last_outcome,'MISS')
    def test_settling_that_never_reaches_skjut_logs_its_gates_once(self):
        import io, contextlib
        g=self.game;self.room('kitchen');g._arm_shot();g.presented_ts=None;g.phase_at=time.monotonic()-20
        out=io.StringIO()
        with contextlib.redirect_stdout(out):g.update(1/60);g.update(1/60)
        self.assertEqual(out.getvalue().count('SETTLE-STUCK'),1);self.assertIn('"presented": false',out.getvalue())
    def test_scan_blind_edge_uses_the_object_path_hole(self):
        # Live 2026-12-02: the scan does not see holes within ~15-25 px of the viewport edge; a table-leg hit at
        # y 566 (object path PHYSICAL_HIT, two objects -> UNKNOWN) became MISS.
        from unittest.mock import patch
        from src.engine.illum_assist import illum_assist
        g=self.game;self.room('kitchen');ids=g.art._meshes.id_buffer;h,w=ids.shape
        codes={v:k for k,v in g.art._meshes.object_codes.items()}
        edge=next(((x+.5,y+.5) for y in range(h-6,h-20,-1) for x in range(40,w-40,3) if ids[y,x] and len(g.manager._current_hits(x+.5,y+.5))>=1),None)
        if edge is None:self.skipTest('no object at the bottom edge in this layout')
        for xy,expect in ((edge,'HIT'),((w/2,h/2),'MISS')):
            g.phase='waiting';g.active_shot=30;g.active_peak=700.
            res=dict(status='PHYSICAL_HIT',hypotheses=[dict(game_xy=list(xy))])
            g._scan_wait=dict(sid=30,peak=700.,result=res,hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
            with patch.object(illum_assist,'results_since',return_value=(9,[dict(kind='measure',peak_ts=700.,valid=True,holes=[])])):
                g._poll_scan()
            self.assertEqual(g.last_outcome,expect,(xy,expect))       # interior: the scan's "no hole" stands
    def test_invalid_scan_is_not_a_miss(self):
        # Live 2026-12-02: a pass with 2 lit frames (invalid) but the right hole -> the rug hit was called MISS.
        from unittest.mock import patch
        from src.engine.illum_assist import illum_assist
        g=self.game;self.room('living');x,y=self.free_surface_point('wall')
        g.phase='waiting';g.active_shot=11;g.active_peak=500.;g.used[0]=1
        g._scan_wait=dict(sid=11,peak=500.,result=dict(),hypothesis=None,outcome='UNKNOWN',deadline=time.monotonic()+5)
        bad=dict(kind='measure',peak_ts=500.,valid=False,min_lit_frames=2,holes=[dict(game_xy=[x,y],mass=6.)])
        with patch.object(illum_assist,'results_since',return_value=(6,[bad])):g._poll_scan()
        self.assertEqual(g.last_outcome,'UNKNOWN');self.assertEqual(g.used[0],1)      # not counted, not a miss
    def test_scan_point_on_a_part_seam_goes_to_the_visible_part(self):
        g=self.game;self.room('bathroom');ids=g.art._meshes.id_buffer;h,w=ids.shape;found=None
        import numpy as np
        edges=np.argwhere((ids[1:-1,1:-1]>0)&((ids[1:-1,2:]!=ids[1:-1,1:-1])|(ids[2:,1:-1]!=ids[1:-1,1:-1])))+1  # part borders only
        for y,x in edges[::7]:
            if y<80:continue
            if True:
                hits=g.manager._current_hits(x+.5,y+.5)
                if len(hits)>1 and g.art.visible_object_at(x+.5,y+.5) in {v['object_id'] for v in hits}:found=(x+.5,y+.5);break
            if found:break
        if found is None:self.skipTest('no overlapping part shapes in this layout')
        owner=g.art.visible_object_at(*found);g.phase='waiting';g.active_shot=None
        g._resolve_point(found[0],found[1],None,None,simulated=True)
        self.assertEqual(g.last_outcome,'HIT');self.assertTrue(g.manager.get(owner).damage_model.layers[0].current<g.manager.get(owner).damage_model.layers[0].maximum)
    def test_hit_plays_material_crash_with_input_holdoff(self):
        from unittest.mock import patch
        from types import SimpleNamespace as N
        g=self.game;self.room('kitchen');g.sound_enabled=True
        g._crash=N(get=lambda key:N(get_length=lambda:.4),sounds={})
        obj=next(o for o in g.manager.objects if o.metadata.get('prop_kind')=='home_window' and o.part_id.startswith('glass') and self.point(o))
        self.shoot(obj);self.assertEqual(g._crash_key,'glass')
        g._reaction_visible=True;g._reaction_presented=True;g._sfx=None
        with patch('content.games.light_targets_game.audio_peak_detector.play_feedback',return_value={'status':'DISPATCHED'}) as play:
            g.on_frame_presented(time.time())
        self.assertEqual(play.call_args.kwargs['cue'],'glass');self.assertGreater(play.call_args.kwargs['holdoff_s'],0)
    def test_shelf_collapse_charges_fallen_things_and_drops_broken_ones(self):
        g=self.game;self.room('study');links=g.art.effects.support_links
        shelf=next((src for ent,srcs in links.items() for src in srcs if 'bookcase' in src),None)
        if shelf is None:self.skipTest('nothing on the bookcase in this layout')
        riders=[ent for ent,srcs in links.items() if shelf in srcs]
        broken=next(o for o in g.manager.objects if o.entity_id==riders[0])
        g.manager.apply_environment_damage(broken.object_id,1000.,cause='test');g.art.effects.flush()
        self.assertTrue(broken.damage_model.depleted)
        g.manager.apply_environment_damage(shelf,1000.,cause='test');g.art.effects.flush()
        # The already-broken piece falls with the others instead of hanging in the air.
        self.assertTrue(broken.metadata.get('prop_released'))
        g.phase='result';g._sync_destruction_goal()
        fallen=[l for l in g.ledgers[0].lines if l.item.endswith('nedfallen')]
        self.assertTrue(fallen);self.assertTrue(all(l.action=='Kedjereaktion' and l.sek>0 for l in fallen))
        before=g.ledgers[0].total;g._sync_destruction_goal();self.assertEqual(g.ledgers[0].total,before)
    def test_debris_resting_on_a_shelf_falls_when_the_shelf_breaks(self):
        # Live 2026-12-02: a shot razor's pieces lay asleep on the bathroom shelf and stayed in the air
        # after the shelf was shot away.
        g=self.game;self.room('bathroom');links=g.art.effects.support_links;physics=g.art.effects.physics
        shelf=next((src for ent,srcs in links.items() for src in srcs if 'wall_shelf' in src),None)
        if shelf is None:self.skipTest('nothing on a wall shelf in this layout')
        rider=next(o for o in g.manager.objects if o.entity_id==next(e for e,s in links.items() if shelf in s))
        g.manager.apply_environment_damage(rider.object_id,1000.,cause='test');g.art.effects.flush()
        for _ in range(int(8/(1/60))):g.art.effects.physics.update(1/60)
        mine=[b for b in physics.bodies.values() if b.metadata.get('instance_id')==rider.entity_id]
        self.assertTrue(mine);self.assertTrue(all(b.sleeping for b in mine))
        rest=min(float(b.position[1]) for b in mine);self.assertGreater(rest,.3)   # lying on the shelf, not the floor
        g.manager.apply_environment_damage(shelf,1000.,cause='test');g.art.effects.flush()
        for _ in range(int(8/(1/60))):g.art.effects.physics.update(1/60)
        self.assertLess(max(float(b.position[1]) for b in mine),rest-.2)
    def test_pendant_lamp_falls_whole_and_breaks_what_it_lands_on(self):
        g=self.game;found=None
        for seed in (314,1,2):
            g.rng.seed(seed);self.room('kitchen')
            lamp=next(i for i in g.items if i['anchor']['support']=='ceiling' and 'mount' in i['parts'])
            events=[];g.manager.events.subscribe(lambda e:events.append(e))
            g.manager.apply_environment_damage(lamp['parts']['mount'],1000.,cause='test');g.art.effects.flush()
            shade=g.manager.get(lamp['parts']['shade'])
            # Falls whole: the shade is released as one falling body, not shattered in mid-air.
            self.assertTrue(shade.metadata.get('prop_released'));self.assertFalse(shade.damage_model.depleted)
            self.assertIn(lamp['entity_id'],[e.payload.get('entity_id') for e in events if e.event_type=='prop.support_lost'])
            for _ in range(600):g.art.effects.update(1/60)
            self.assertTrue(shade.damage_model.depleted)                     # broke where it landed
            struck=[e for e in events if e.event_type=='prop.struck']
            if struck:found=(struck,events);break
        self.assertIsNotNone(found,'the kitchen pendant lamp lands on nothing in three layouts')
        struck=found[0][0];hit=g.manager.get(struck.object_id)
        self.assertEqual(struck.payload['by'],lamp['entity_id']);self.assertTrue(hit.damage_model.depleted)
        g.phase='result';g._sync_destruction_goal()
        # What it landed on is on the invoice as a chain reaction.
        self.assertTrue(any(l.object_id==hit.object_id and l.action=='Kedjereaktion' for l in g.ledgers[0].lines))
    def test_book_stack_top_is_named_as_a_book(self):
        from content.games.pang_damage import part_label
        self.assertEqual(part_label('home_book_stack','top'),'Böcker – översta')
        self.assertEqual(part_label('furn_kitchen_table','top_0'),'Köksbord – skiva')
    def test_shot_part_knocks_down_the_rest_which_costs_as_fallen(self):
        from content.games.pang_damage import item_price_and_name
        g=self.game;self.room('kitchen')
        cands=[o for o in g.manager.objects if g.art.objects.get(o.metadata.get('sprite_kind'),{}).get('fall_together')
               and len(g.art.objects[o.metadata['sprite_kind']]['parts'])>1 and self.point(o)]
        if not cands:self.skipTest('no visible fall-together item with several parts in this layout')
        obj=cands[0];kind=obj.metadata['prop_kind'];price,name=item_price_and_name(kind)
        self.shoot(obj);g.art.effects.flush()
        rest=[o for o in g.manager.objects if o.entity_id==obj.entity_id and o is not obj]
        self.assertTrue(all(o.metadata.get('prop_released') for o in rest))
        g.phase='result';g._sync_destruction_goal()
        fallen=[l for l in g.ledgers[0].lines if l.item==name+' – nedfallen']
        self.assertEqual(len(fallen),1);self.assertEqual(fallen[0].action,'Kedjereaktion')
        self.assertLessEqual(g.ledgers[0].total,price+10)   # never more than the thing is worth (rounding)
        before=g.ledgers[0].total;g._sync_destruction_goal();self.assertEqual(g.ledgers[0].total,before)
    def test_sweep_starts_once_the_object_path_has_decided_no_object(self):
        from types import SimpleNamespace as NS
        g=self.game;self.room('kitchen');g.phase='waiting';g.active_shot=40;g.active_peak=900.
        q=lambda final,state:NS(object_query=NS(final=final,result={'object_decision':{'state':state}}))
        with patch('content.games.light_targets_game.hit_context_snapshot_for_shot',return_value=q(False,'UNKNOWN')):
            self.assertIsNone(g.illum_wants_measure(900.1))            # still measuring: never disturb it
        with patch('content.games.light_targets_game.hit_context_snapshot_for_shot',return_value=q(True,'OBJECT_HIT')):
            self.assertIsNone(g.illum_wants_measure(900.1))            # an object hit is coming: no band
        with patch('content.games.light_targets_game.hit_context_snapshot_for_shot',return_value=q(True,'UNKNOWN')):
            self.assertIs(g.illum_wants_measure(900.1),True)           # decided "no object": sweep now
    def test_scan_runs_only_when_it_decides_something(self):
        g=self.game;self.room('kitchen')
        g._scan_wait=dict(peak=100.);self.assertIs(g.illum_wants_measure(100.2),True);g._scan_wait=None
        g.phase='waiting';g.active_peak=200.;self.assertIsNone(g.illum_wants_measure(200.1))
        g.phase='result';g._object_decided=300.;self.assertIs(g.illum_wants_measure(300.1),False)
        self.assertIs(g.illum_wants_measure(400.),True)   # a peak the game ignored: let the reference absorb it
    def test_every_shot_is_played(self):
        g=self.game;g.shots_per_player=5;self.room('kitchen')
        g.used[0]=2;g.phase='result';g.last_outcome='HIT'
        g._reaction_start_mono=time.monotonic()-10;g.update(0)
        self.assertNotEqual(g.phase,'finished')
        g.used[0]=5;g.phase='result';g._reaction_start_mono=time.monotonic()-10;g.update(0)
        self.assertEqual(g.phase,'finished')
    def test_score_is_damage_cost_in_kronor_bulb_then_fixture(self):
        from content.games.pang_damage import part_values
        g=self.game;self.room('kitchen')
        lamp=[o for o in g.manager.objects if o.metadata.get('prop_kind','').startswith('home_ceiling') and self.point(o)]
        bulb=next((o for o in lamp if o.part_id=='bulb'),None)
        if bulb is None:self.skipTest('no visible bulb in this layout')
        self.shoot(bulb)
        self.assertEqual(g.scores[0],25);self.assertIn('25 kr',g.feedback);self.assertTrue(g._popups)
        g.art.effects.flush();g.art._refresh_meshes()
        mount=next(o for o in g.manager.objects if o.entity_id==bulb.entity_id and o.part_id=='mount')
        values=part_values(mount.metadata['prop_kind'],list(g.art.objects[mount.metadata['prop_kind']]['parts']))
        before=g.scores[0];self.shoot(mount)
        self.assertGreater(g.scores[0]-before,0);self.assertEqual(g.scores[0],g.ledgers[0].total)
        self.assertLessEqual(g.ledgers[0].total,sum(values.values())+1)
    def test_chain_damage_is_charged_once(self):
        from types import SimpleNamespace as N
        g=self.game;self.room('kitchen');ledger=g.ledgers[0]
        obj=next(o for o in g.manager.objects if o.damage_model and not o.damage_model.depleted and o.metadata.get('prop_kind'))
        g.manager.apply_environment_damage(obj.object_id,1000.,cause='test')
        g.phase='result';g._sync_destruction_goal();first=ledger.total
        self.assertGreater(first,0);self.assertIn('KEDJEREAKTION',g.feedback);self.assertEqual(g.scores[0],first)
        g._sync_destruction_goal();self.assertEqual(ledger.total,first)
    def test_nonterminal_metal_hit_is_not_called_smashed(self):
        self.room('kitchen');g=self.game
        obj=next(o for o in g.manager.objects if o.metadata.get('prop_kind')=='home_fridge' and o.part_id=='case')
        self.shoot(obj);self.assertFalse(obj.damage_model.depleted)
        self.assertIn('BULA',g.feedback);self.assertNotIn('KROSSAT',g.feedback)
        self.assertEqual(g.entity_states()[obj.entity_id],'hit')
        first=g.scores[0];self.assertGreater(first,0);self.assertEqual(g.ledgers[0].lines[-1].action,'Reparation')
        g.art.effects.flush();g.art._refresh_meshes()
        self.shoot(obj);self.assertEqual(len(g._variety_entities),0)
        self.assertGreater(g.scores[0]-first,0);self.assertEqual(g.ledgers[0].lines[-1].action,'Reparation')
    def test_camera_animation_is_not_quantized_to_twenty_fps(self):
        self.room('kitchen');g=self.game
        obj=next(o for o in g.manager.objects if o.metadata.get('prop_kind')=='home_window' and o.part_id=='glass')
        self.shoot(obj);now=time.monotonic();g.reaction_at=now;g._reaction_start_mono=now
        with patch('time.monotonic',return_value=now),patch.object(g.art,'render',wraps=g.art.render) as render:
            g.render(self.screen)
            with patch('time.monotonic',return_value=now+.01):g.render(self.screen)
            self.assertEqual(render.call_count,2)
        self.assertGreater(g.art.effects.physics.elapsed,0.)
        self.assertEqual(g.get_hit_regions(),())
        self.assertFalse(g.art._mesh_shapes_current)
    def test_airborne_debris_delays_rearm_then_refreshes_exact_stable_ids(self):
        self.room('kitchen');g=self.game
        obj=next(o for o in g.manager.objects if o.metadata.get('prop_kind')=='home_window' and o.part_id=='glass')
        self.shoot(obj);g.render(self.screen)
        body=next(iter(g.art.effects.physics.bodies.values()));body.position[1]+=1.
        g._reaction_start_mono=time.monotonic()-4;g.update(1/60)
        self.assertEqual(g.phase,'result');self.assertFalse(g.art.reaction_complete())
        for _ in range(600):g.art.effects.physics.update(1/60)
        self.assertTrue(g.art.reaction_complete());g.update(1/60)
        self.assertEqual(g.phase,'settling');g.render(self.screen)
        self.assertTrue(g.art._mesh_shapes_current)
        ids=g.art._meshes.id_buffer.copy();g.art._refresh_meshes()
        np.testing.assert_array_equal(ids,g.art._meshes.id_buffer)

    def test_unknown_on_last_attempt_rearms_instead_of_finishing(self):
        self.room('kitchen');g=self.game;g.used[0]=g.shots_per_player-1;g.streak=4
        g._effects_before=len(g.manager.effect_requests);g._finish('UNKNOWN',123,None,None)
        g.render(self.screen);g._reaction_start_mono=time.monotonic()-1.1;token=g.token;g.update(1/60)
        self.assertEqual(g.phase,'settling');self.assertGreater(g.token,token)
        self.assertEqual(g.used[0],g.shots_per_player-1);self.assertEqual(g.streak,4)

    def test_empty_aquarium_does_not_restart_an_ambient_fish_hop(self):
        g=self.game;room=next(r for r in g.art.rooms if r['template']=='living')
        from copy import deepcopy
        room=deepcopy(room)
        for entry in room['items']:
            if 'home_aquarium' in entry.get('alternatives',[]):entry['alternatives']=['home_aquarium']
        g.art.select_room(room);g._choose_room_layout=lambda:g._choose_layout();g._next_target()
        self.assertTrue(g.art.has_ambient());g.phase='live';g.render(self.screen)
        glass=next(o for o in g.manager.objects if o.metadata.get('prop_kind')=='home_aquarium' and o.part_id=='glass')
        self.shoot(glass);g.art.effects.flush();self.assertFalse(g.art.has_ambient())
        for _ in range(900):g.art.effects.physics.update(1/60)
        self.assertTrue(g.art.reaction_complete());g._arm_shot();self.assertEqual(g.phase,'settling')

    def test_glow_context_is_rebuilt_from_the_new_presented_surface(self):
        self.room('kitchen');g=self.game
        with patch.object(g,'_uses_glow',return_value=True):
            g._arm_shot();self.assertIsNone(g.get_precision_glow_context())
            g.render(self.screen);g.on_frame_presented(time.time());first=g.get_precision_glow_context()
            self.assertIsNotNone(first)
            glass=next(o for o in g.manager.objects if o.metadata.get('prop_kind')=='home_window' and o.part_id=='glass')
            self.shoot(glass);self.assertIsNone(g.get_precision_glow_context())
            g.art.effects.flush()
            for _ in range(600):g.art.effects.physics.update(1/60)
            g._arm_shot();self.assertIsNone(g.get_precision_glow_context())
            g.render(self.screen);g.on_frame_presented(time.time());second=g.get_precision_glow_context()
            self.assertNotEqual(first['key'],second['key'])
            self.assertNotIn(glass.object_id,{r.object_id for r in second['regions']})


    def test_board_audit_before_first_and_after_last_shot_of_every_round(self):
        """Real-session mode: white board photo at round start (blocks SKJUT!) and after the last shot."""
        from src.engine import board_audit as ba
        calls=[];fake=S(state='idle')
        def request(label,viewport=None,**k):
            calls.append(label);fake.state='white';return {'started':True}
        fake.request=request
        g=self.game
        with patch.object(ba,'board_audit',fake),patch.dict(os.environ,{'SKJUTBANA_BOARD_AUDIT':'1'}):
            g.shots_per_player=1;g.start();g.render(self.screen)
            g.phase='settling';g.presented_ts=g.presented_mono=time.monotonic()-5;g._scan_ready=lambda:True
            g.update(1/60);self.assertEqual(calls,['round_start']);self.assertEqual(g.phase,'settling')   # no SKJUT! yet
            fake.state='idle';g.update(1/60);g.update(1/60);self.assertEqual(g.phase,'live')
            obj=next(o for o in g.manager.objects if o.hittable and self.point(o));self.shoot(obj)
            self.assertTrue(g.board_audit_dirty)
            g.render(self.screen);g._reaction_start_mono=time.monotonic()-9;g.art.reaction_complete=lambda:True
            g.update(1/60);self.assertEqual(g.phase,'finished');g.update(1/60)
            self.assertEqual(calls,['round_start','round_end']);self.assertFalse(g.board_audit_dirty)
        with patch.dict(os.environ,{'SKJUTBANA_BOARD_AUDIT':'0'}):                          # normal play: never
            calls.clear();g.start();g.update(1/60);self.assertEqual(calls,[])

    def test_board_audit_never_blocks_the_round_for_long(self):
        from src.engine import board_audit as ba
        fake=S(state='processing',request=lambda *a,**k:{'started':False})
        g=self.game
        with patch.object(ba,'board_audit',fake),patch.dict(os.environ,{'SKJUTBANA_BOARD_AUDIT':'1'}):
            g.start();self.assertTrue(g._audit_busy())
            g._audit_asked-=g.AUDIT_GIVE_UP_S+1;self.assertFalse(g._audit_busy());self.assertIsNone(g._audit_label)

if __name__=='__main__':unittest.main()
