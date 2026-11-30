"""Offline candidate-scope and scene-outcome checks, no camera or GL context."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as S
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'assets/games/infinite_trench/3d'))
from content.games.infinite_trench_holes import FlashHoleFinder
from field_props import scene_shot_outcome,FrozenPropPart,projected_prop_regions
from shot_geometry import WorldShotMesh

class Tests(unittest.TestCase):
    def measured(self,enemy_hole,prop_hole,*,secondary=True,targets=None):
        pre=np.full((200,200,3),40,dtype='u1');lit=np.full_like(pre,130)
        if enemy_hole:lit[58:63,48:53]=40
        if prop_hole:lit[136:145,146:155]=40
        frames=[S(acquisition={'read_complete_monotonic':10+t},frame_bgr=im)
                for t,im in ((-.2,pre),(-.1,pre),(.2,lit),(.3,lit),(.4,lit),(.5,lit))]
        f=FlashHoleFinder(200,200);f._area=(0,0,200,200,np.ones((200,200),bool))
        f._to_game=lambda x,y:(float(x),float(y));f._inside=lambda g:True;f.q_ref=np.ones((200,200),dtype='f4')
        return f.find_frames(frames,10.,targets=[(50,60,8)] if targets is None else targets,
                             secondary_targets=[(150,140,12)] if secondary else None)
    def test_enemy_priority_even_when_prop_hole_is_stronger(self):
        r=self.measured(True,True);self.assertEqual(r['status'],'HOLE');self.assertEqual(r['selection_scope'],'enemy')
        self.assertLess(np.hypot(r['x']-50,r['y']-60),3)
    def test_prop_uses_observed_xy_when_no_enemy_hole_is_found(self):
        r=self.measured(False,True);self.assertEqual(r['status'],'HOLE');self.assertEqual(r['selection_scope'],'prop')
        self.assertLess(np.hypot(r['x']-150,r['y']-140),3)
        self.assertEqual(self.measured(False,True,secondary=False)['status'],'NO_HOLE')
    def test_visible_prop_can_be_hit_without_any_enemy_on_screen(self):
        self.assertEqual(self.measured(False,True,targets=[])['selection_scope'],'prop')
    def test_no_image_change_cannot_create_a_prop_hit(self):
        self.assertEqual(self.measured(False,False)['status'],'NO_HOLE')
    def mesh(self,z):
        v=np.zeros((3,9),'f4');v[:,:3]=[(-.8,-.8,z),(.8,-.8,z),(0,.8,z)];v[:,8]=10
        return WorldShotMesh(v)
    def test_outcomes_keep_enemy_prop_background_miss_and_unresolved_distinct(self):
        mesh=self.mesh(.2);snapshot=dict(entity_id='lamp-A',part_id='globe',lifecycle='active',state='intact',metadata={'prop_kind':'field_lantern'})
        part=FrozenPropPart('lamp-A:globe',snapshot,mesh)
        frame=S(width=100,height=100,view_projection=np.eye(4),prop_parts=(part,),world_shot_meshes=(mesh,))
        xy=(49.5,49.5)
        obj=S(state='broken')
        p=scene_shot_outcome(frame,xy,'mouse_simulated',prop=obj)
        self.assertEqual(p['kind'],'prop');self.assertEqual(p['instance_id'],'lamp-A');self.assertEqual(p['game_xy'],list(xy))
        self.assertTrue(p['damage_applied']);self.assertEqual(p['part_id'],'globe')
        self.assertEqual(scene_shot_outcome(frame,xy,'mouse_simulated',enemy=(4,'head'))['kind'],'enemy')
        frame.prop_parts=()
        self.assertEqual(scene_shot_outcome(frame,xy,'mouse_simulated')['kind'],'background')
        frame.world_shot_meshes=()
        self.assertEqual(scene_shot_outcome(frame,xy,'mouse_simulated')['kind'],'miss')
        self.assertEqual(scene_shot_outcome(frame,None,'camera')['kind'],'unresolved')
        self.assertEqual(len(projected_prop_regions(S(width=100,height=100,view_projection=np.eye(4),prop_parts=(part,)))),1)

if __name__=='__main__':unittest.main()
