"""Headless checks for authored soldier skin and segment-space animation."""
import copy
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[1]/'assets/games/infinite_trench/3d'
sys.path.insert(0,str(ROOT))
from skeletal_pose import _matrix, _bind_joints
from gltf_actor import GLBCharacter, TacticalEnemyRenderer
from enemy_system import EnemyAgent, EnemySpec


class SoldierRigTest(unittest.TestCase):
    def test_segment_rotation_maps_both_joint_endpoints(self):
        # Translation of the anchor must not determine rotation of the limb.
        start=np.array((.2,.9,.1));tip=np.array((.2,.5,.1))
        new=np.array((.3,.92,.15));end=new+np.array((0.,-.32,.24))
        m=_matrix(start,new,tip,end)
        np.testing.assert_allclose(m@np.r_[start,1.],np.r_[new,1.],atol=1e-6)
        np.testing.assert_allclose(m@np.r_[tip,1.],np.r_[end,1.],atol=1e-6)
        np.testing.assert_allclose(m[:3,:3].T@m[:3,:3],np.eye(3),atol=1e-6)

    def test_fixed_anchor_still_rotates(self):
        start=np.array((0.,.8,0.));tip=start+np.array((0.,-.4,0.));end=start+np.array((0.,0.,.4))
        m=_matrix(start,start,tip,end)
        np.testing.assert_allclose(m@np.r_[tip,1.],np.r_[end,1.],atol=1e-6)

    def test_knee_and_ankle_chains_stay_connected(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'));base=_bind_joints()
        for mode in ('stand','walk','run','aim','prone','kneel'):
            for t in np.linspace(0,2,31):
                actor.total_time=float(t)
                p=TacticalEnemyRenderer.living_palette(actor,mode)
                for side,n in enumerate((9,12)):
                    knee=np.r_[base['knees'][side],1.];ankle=np.r_[base['ankles'][side],1.]
                    np.testing.assert_allclose(p[n]@knee,p[n+1]@knee,atol=1e-5)
                    np.testing.assert_allclose(p[n+1]@ankle,p[n+2]@ankle,atol=1e-5)

    def test_palette_has_no_gameplay_side_effects(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'));before=copy.deepcopy(actor.__dict__)
        for mode in ('stand','walk','run','aim','fire'):
            p=TacticalEnemyRenderer.living_palette(actor,mode)
            self.assertEqual(p.shape,(16,4,4));self.assertTrue(np.isfinite(p).all())
            np.testing.assert_allclose(np.linalg.det(p[:,:3,:3]),np.ones(16),atol=1e-5)
        self.assertEqual(before,actor.__dict__)

    def test_game_asset_contract(self):
        a=GLBCharacter(ROOT/'assets/characters/tactical/soldier.glb')
        self.assertEqual(a.joint_count,16);self.assertGreater(a.height,1.7);self.assertLess(a.height,1.95)
        for p in a.primitives:
            self.assertTrue(np.isfinite(p.vertices).all())
            np.testing.assert_allclose(p.vertices[:,12:16].sum(axis=1),1,atol=1e-5)
        # The existing dropped-rifle support code consumes the final primitive.
        gun=a.primitives[-1].vertices
        np.testing.assert_array_equal(gun[:,8],15)
        np.testing.assert_allclose(gun[:,12],1)
        self.assertTrue(all(np.all(p.vertices[:,8]!=15) for p in a.primitives[:-1]))

    def test_weapon_raises_and_preview_recoils(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'))
        grip=np.array((.02,1.02,.27,1.))
        low=TacticalEnemyRenderer.living_palette(actor,'stand')[15]@grip
        high=TacticalEnemyRenderer.living_palette(actor,'aim')[15]@grip
        self.assertGreater(high[1]-low[1],.4)
        actor.total_time=0.;kick=TacticalEnemyRenderer.living_palette(actor,'fire')[15]@grip
        actor.total_time=.5;rest=TacticalEnemyRenderer.living_palette(actor,'fire')[15]@grip
        self.assertGreater(rest[2]-kick[2],.03)

    def test_prone_head_looks_forward_and_body_is_low(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'))
        p=TacticalEnemyRenderer.living_palette(actor,'prone');base=_bind_joints()
        head=p[2]@np.r_[base['head'],1.]
        self.assertLess(head[1],.55)
        self.assertGreater((p[2,:3,:3]@np.array((0.,0.,1.)))[2],.95)
        self.assertLess((p[0]@np.r_[base['pelvis'],1.])[1],.35)

    def test_death_uses_runtime_release_and_stays_settled(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'))
        r=TacticalEnemyRenderer.__new__(TacticalEnemyRenderer)
        r.asset=GLBCharacter(ROOT/'assets/characters/tactical/soldier.glb')
        def sample():return r.collect_instances([actor],lambda spec:(0.,0.,0.),lambda route:0.)[0][1]
        sample();actor.dead=True;actor.state='dead';actor.state_time=2.
        settled=sample();actor.state_time=3.;later=sample()
        np.testing.assert_allclose(settled,later,atol=1e-6)
        gun=r._skin_contact(r._contact_parts[1][0],later)
        self.assertGreaterEqual(gun[:,1].min(),.007)
        self.assertLess(gun[:,1].max(),.25)

    def test_blended_pose_keeps_elbows_wrists_and_head_attached(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'));b=_bind_joints()
        source=TacticalEnemyRenderer.living_palette(actor,'aim')
        target=TacticalEnemyRenderer.living_palette(actor,'prone')
        for fraction in np.linspace(0,1,61):
            p=TacticalEnemyRenderer.blend_palette(source,target,float(fraction))
            for side,n in enumerate((3,6)):
                elbow=np.r_[b['elbows'][side],1.];hand=np.r_[b['hands'][side],1.]
                np.testing.assert_allclose(p[n]@elbow,p[n+1]@elbow,atol=1e-5)
                np.testing.assert_allclose(p[n+1]@hand,p[n+2]@hand,atol=1e-5)
            head=(p[2]@np.r_[b['head'],1.])[:3];chest=(p[1]@np.r_[b['torso'],1.])[:3]
            self.assertGreater(np.linalg.norm(head-chest),.48)

    def test_dying_arm_chains_keep_length_on_every_sample(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'));actor.pose_aim=1.
        r=TacticalEnemyRenderer.__new__(TacticalEnemyRenderer)
        r.asset=GLBCharacter(ROOT/'assets/characters/tactical/soldier.glb');b=_bind_joints()
        def sample():return r.collect_instances([actor],lambda spec:(0.,0.,0.),lambda route:0.)[0][1]
        sample();actor.dead=True
        for time in np.linspace(0,1.5,91):
            actor.state_time=float(time);p=sample()
            for side,n in enumerate((3,6)):
                elbow=np.r_[b['elbows'][side],1.];hand=np.r_[b['hands'][side],1.]
                np.testing.assert_allclose(p[n]@elbow,p[n+1]@elbow,atol=1e-5)
                np.testing.assert_allclose(p[n+1]@hand,p[n+2]@hand,atol=1e-5)

    def test_settled_heels_touch_floor_with_linked_legs(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'));actor.pose_aim=1.
        r=TacticalEnemyRenderer.__new__(TacticalEnemyRenderer)
        r.asset=GLBCharacter(ROOT/'assets/characters/tactical/soldier.glb');b=_bind_joints()
        def sample():return r.collect_instances([actor],lambda spec:(0.,0.,0.),lambda route:0.)[0][1]
        sample();actor.dead=True;actor.state_time=2.;p=sample()
        contact,owner=r._contact_parts[0]
        for side,n in enumerate((9,12)):
            foot=r._skin_contact(contact[owner==n+2],p)
            self.assertGreaterEqual(foot[:,1].min(),0.)
            self.assertLess(foot[:,1].min(),.025)
            knee=np.r_[b['knees'][side],1.];ankle=np.r_[b['ankles'][side],1.]
            np.testing.assert_allclose(p[n]@knee,p[n+1]@knee,atol=1e-5)
            np.testing.assert_allclose(p[n+1]@ankle,p[n+2]@ankle,atol=1e-5)

    def test_prone_boots_extend_without_a_half_turn(self):
        actor=EnemyAgent(EnemySpec(0,32.,-.18,'unaware'))
        r=TacticalEnemyRenderer.__new__(TacticalEnemyRenderer)
        r.asset=GLBCharacter(ROOT/'assets/characters/tactical/soldier.glb');r._prepare_contacts()
        p=r.living_palette(actor,'prone');contact,owner=r._contact_parts[0]
        for n in (11,14):
            toe=p[n,:3,:3]@np.array((0.,0.,1.))
            self.assertGreater(toe[2],.3)  # no 180-degree yaw
            self.assertLess(toe[1],-.7)  # toes extend down towards support
            points=r._skin_contact(contact[owner==n],p)
            self.assertGreaterEqual(points[:,1].min(),0.)
            self.assertLess(points[:,1].min(),.03)


if __name__=='__main__':unittest.main()
