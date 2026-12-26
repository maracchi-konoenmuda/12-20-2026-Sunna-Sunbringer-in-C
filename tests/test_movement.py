"""tools/movement.py: the bones of somebody made up, whichever form it is; how they go in a clip and in a movement file; and legs that are to reach a place."""

import math
import pathlib
import sys
import tempfile
import unittest

import numpy as np

import made_up
import made_up_dance
from hidden_run import ROOT
from made_up_dance import both

sys.path.insert(0, str(ROOT / "tools"))
import movement  # noqa: E402

FORMS = {"Sunbringer.character": ("Bip001", ""), "Sunbringer.Lindverne.form": ("Bip002", "Wis_"), "Sunbringer.Campus-Lead.form": ("Bip003", "Cpl_")}
DANCE = "MainCity_Stand_Dancing01_Loop"


def turned(q, v):
    """By sums of its own, and not by those of the tools."""
    x, y, z, w = q
    return both(both(q, (*v, 0)), (-x, -y, -z, w))[:3]


class Movements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna movement ")
        cls.addClassCleanup(folder.cleanup)
        cls.folder = pathlib.Path(folder.name)
        (cls.folder / "Sunna.character").write_bytes(made_up_dance.figure())
        cls.her = movement.Figure(cls.folder / "Sunna.character")
        cls.dance = cls.her.clip(DANCE)

    def test_each_bone_has_one_name_whoever_has_it(self):
        for file, (bip, mark) in FORMS.items():
            with self.subTest(file):
                (self.folder / file).write_bytes(made_up_dance.figure(1.2, bip, mark=mark))
                form = movement.Figure(self.folder / file)
                self.assertEqual(list(form.at), list(self.her.at))
                self.assertEqual(form.data.bones[form.hips][0], bip)
                self.assertEqual([form.data.bones[i][0] for i in form.legs[1]], [f"{bip} R {bone}" for bone in ("Thigh", "Calf", "Foot", "Toe0")])
                self.assertAlmostEqual(form.long[0], 1.2 * (0.33 + 0.35), places=5)

    def test_two_bones_of_one_name_are_refused(self):
        """One of them would hide the other."""
        bones = [made_up.bone(name, -1 if i == 0 else 0) for i, name in enumerate(("Bip001", "Bip001 L Hand", "Bip002 L Hand"))]
        (self.folder / "Two.character").write_bytes(made_up.character(bones=bones, parts=[made_up.part("body", *made_up.box((0, 0, 0), (1, 1, 1)))]))
        with self.assertRaisesRegex(movement.Wrong, "two bones"):
            movement.Figure(self.folder / "Two.character")

    def test_left_is_her_own_left(self):
        """She looks along z."""
        left = movement.to_the_left(np.array([0.0, 1.0]))
        for bone in ("Foot", "Hand", "UpperArm"):
            apart = self.her.built_place[self.her.at[f"L {bone}"]] - self.her.built_place[self.her.at[f"R {bone}"]]
            self.assertGreater(apart[[0, 2]] @ left, 0.1)
        self.assertEqual(movement.to_the_left(np.array([[0.0, 1.0], [-1.0, 0.0]])).tolist(), [[-1, 0], [0, -1]], "and once more to the left is back")

    def test_where_the_bones_are_by_sums_of_another_hand(self):
        frames = [0, 100, 739]
        at, rounds = self.dance.world(frames)
        few, _ = self.dance.world(frames, only=[self.her.at["L Hand"]])
        for row, f in enumerate(frames):
            for name in ("L Hand", "R Toe0", "Skn_L_Eye", movement.ROOT):
                i, place, turn = self.her.at[name], (0, 0, 0), (0, 0, 0, 1)
                while i >= 0:  # from the bone up to the one that carries all
                    own, how = (those[i][f] for those in (self.dance.places, self.dance.turns))
                    place, turn, i = tuple(a + b for a, b in zip(own, turned(how, place))), both(how, turn), self.her.bones[i][1]
                self.assertLess(np.abs(at[self.her.at[name]][row] - place).max(), 1e-6, name)
                self.assertLess(1 - abs(float(rounds[self.her.at[name]][row] @ turn)), 1e-9, name)
        self.assertEqual(sorted(self.her.bones[i][0] for i in few), sorted(["Bone_Root", "Bip", "Pelvis", "Spine", "Spine1", "Spine2", "L Clavicle", "L UpperArm", "L Forearm", "L Hand"]))
        self.assertTrue((few[self.her.at["L Hand"]] == at[self.her.at["L Hand"]]).all())

    def test_a_clip_has_all_her_bones_and_what_it_leaves_still_is_as_it_was_built(self):
        self.assertEqual((len(self.dance), self.dance.rate, len(self.dance.turns)), (740, 60, len(self.her.bones)))
        foot = self.her.at["L Foot"]
        self.assertEqual(np.ptp(self.dance.turns[foot], axis=0).max(), 0)
        self.assertLess(np.abs(self.dance.places[foot] - self.her.bones[foot][2][:3]).max(), 1e-9)
        self.assertGreater(np.ptp(self.dance.turns[self.her.at["L UpperArm"]], axis=0).max(), 0.3)
        with self.assertRaisesRegex(movement.Wrong, "Sunna.character has no clip whose name ends with Swims"):
            self.her.clip("Swims")

    def test_an_outfit_has_what_it_leaves_out_from_the_default_one(self):
        """It has a bone more, so that all behind that one have another number."""
        bones = made_up_dance.bones()
        more = bones[:2] + [("Ctr_Ribbon", "Bip001", (0, 0, 0.1), (0, 0, 0, 1))] + bones[2:]
        at, there = ({bone[0]: i for i, bone in enumerate(those)} for those in (bones, more))
        made = lambda those, numbers: [made_up.bone(name, numbers.get(parent, -1), place, turn) for name, parent, place, turn in those]
        up, ahead = made_up_dance.about("z", 40), made_up_dance.about("y", 30)
        body = [made_up.part("body", *made_up.box((0, 0, 0), (1, 1, 1)))]
        waves = made_up.clip("Her_Waves", made_up.OTHER, [made_up.track(made_up.ROTATION, at[f"Bip001 {x} UpperArm"], up) for x in "LR"], 5)
        default = made_up.character(bones=made(bones, at), parts=body, clips=[waves])
        outfit = made_up.character(bones=made(more, there), parts=body, clips=[made_up.worn(waves, made_up.track(made_up.ROTATION, there["Bip001 R UpperArm"], ahead))], textures=[], outfit="Moonlit",
                                   over=(default, ([at.get(bone[0], -1) for bone in more], [0], [], [0])))
        (self.folder / "Her.character").write_bytes(default)
        (self.folder / "Her.Moonlit.outfit").write_bytes(outfit)
        her = movement.Figure(self.folder / "Her.character", self.folder / "Her.Moonlit.outfit")
        waves = her.clip("Waves")
        for name, turn in (("L UpperArm", up), ("R UpperArm", ahead), ("Ctr_Ribbon", (0, 0, 0, 1))):
            self.assertLess(np.abs(waves.turns[her.at[name]] - turn).max(), 1e-6, name)

    def test_who_has_no_clip_for_standing_in_town_is_not_judged_by_another(self):
        (self.folder / "Fights.character").write_bytes(made_up_dance.figure(clips=("Her_Fight_Idle_Loop",)))
        with self.assertRaisesRegex(movement.Wrong, "MC_Idle_Loop"):
            movement.Figure(self.folder / "Fights.character").stands()

    def test_what_is_written_is_read_again(self):
        few = {self.her.at[name] for name in (movement.ROOT, "Spine", "L UpperArm", "R Forearm", "Skn_L_Eye")}
        ours = movement.Movement(self.her, {i: way for i, way in self.dance.places.items() if i == self.her.hips}, {i: turn for i, turn in self.dance.turns.items() if i in few}, {"Fac_Eye_Close": np.linspace(0, 1, 740)}, 60)
        ours.write(self.folder / "C.motion")
        again = movement.read(self.folder / "C.motion", self.her)
        self.assertEqual((len(again), again.rate, set(again.turns), list(again.shapes)), (740, 60, few, ["Fac_Eye_Close"]))
        self.assertLess(np.abs(again.shapes["Fac_Eye_Close"] - ours.shapes["Fac_Eye_Close"]).max(), 1e-6)
        for i in few:
            for there, was in ((again.places[i], self.dance.places[i]), (again.turns[i], self.dance.turns[i])):  # also where a bone is of which only the turn was given
                self.assertLess(np.abs(there - was).max(), 1e-6)
        again.write(self.folder / "again.motion")
        whole = self.folder / "C.motion", self.folder / "again.motion"
        self.assertEqual(len(whole[0].read_bytes()), len(whole[1].read_bytes()))

    def test_a_bone_that_only_goes_and_does_not_turn_is_written_too(self):
        away = np.linspace([0, 0, 0], [0, 0, 0.1], 20)
        i, spine = self.her.at["L Hand"], self.her.at["Spine"]
        movement.Movement(self.her, {i: away}, {spine: self.dance.turns[spine][:20]}, {}).write(self.folder / "goes.motion")
        movement.Movement(self.her, {i: away}, {}, {}).write(self.folder / "only goes.motion")
        for file, bones in (("goes.motion", {i, spine}), ("only goes.motion", {i})):
            again = movement.read(self.folder / file, self.her)
            self.assertEqual((len(again), set(again.turns)), (20, bones))
            self.assertLess(np.abs(again.places[i] - away).max(), 1e-6)
            self.assertLess(np.abs(again.turns[i] - self.her.bones[i][2][3:7]).max(), 1e-6)
            hips = again.part(5, 10, (0, 0, 1)).places[self.her.hips]
            self.assertLess(np.abs(hips - self.her.bones[self.her.hips][2][:3] - [0, 0, 1]).max(), 1e-6, "her hips stay as they were built, and are moved with her")
            self.assertEqual(len(hips), 10)

    def test_a_file_of_another_figure_is_refused_but_for_the_bones_that_are_wanted(self):
        self.dance.write(self.folder / "all.motion")
        bones = [bone for bone in made_up_dance.bones() if "Eye" not in bone[0]]
        at = {bone[0]: i for i, bone in enumerate(bones)}
        (self.folder / "Blind.character").write_bytes(made_up.character(bones=[made_up.bone(name, at.get(parent, -1), place, turn) for name, parent, place, turn in bones], parts=[made_up.part("body", *made_up.box((0, 0, 0), (1, 1, 1)))]))
        blind = movement.Figure(self.folder / "Blind.character")
        with self.assertRaisesRegex(movement.Wrong, "another figure.*Skn_L_Eye"):
            movement.read(self.folder / "all.motion", blind)
        arms = movement.read(self.folder / "all.motion", blind, "[LR] (UpperArm|Hand)")
        self.assertEqual({blind.bones[i][0] for i in arms.turns}, {"L UpperArm", "R UpperArm", "L Hand", "R Hand"})
        self.assertLess(np.abs(arms.turns[blind.at["L UpperArm"]] - self.dance.turns[self.her.at["L UpperArm"]]).max(), 1e-6)
        with self.assertRaisesRegex(movement.Wrong, "no movement file"):
            movement.read(self.folder / "Sunna.character", self.her)

    def test_it_is_cut_and_joined_at_the_same_frames(self):
        parts = self.dance.part(0, 100), self.dance.part(100, 640, (0, 0, 0.5))
        whole = movement.joined(parts)
        self.assertEqual([len(one) for one in (*parts, whole)], [100, 640, 740])
        for i, turn in whole.turns.items():
            self.assertTrue((turn == self.dance.turns[i]).all())
        moved = whole.places[self.her.hips] - self.dance.places[self.her.hips]
        self.assertEqual((np.abs(moved[:100]).max(), moved[100:].min(0).tolist(), moved[100:].max(0).tolist()), (0, [0, 0, 0.5], [0, 0, 0.5]))
        self.assertEqual({name: len(much) for name, much in whole.shapes.items()}, {name: 740 for name in made_up_dance.SHAPES})

    def test_a_leg_reaches_its_place_and_bends_only_as_a_knee_does(self):
        leg, hip = self.her.legs[0], np.array([[-0.08, 0.77, 0.0]] * 3)
        ankles = np.array([[-0.08, 0.12, 0.0], [-0.1, 0.3, 0.25], [-0.08, 0.0, 0.6]])  # as she stands; lifted and ahead; further than it reaches
        thigh = np.tile(self.her.built_turn[leg[0]], (3, 1))
        upper, lower = self.her.bent_leg(leg, thigh, hip, ankles)
        ends = np.array([np.add(np.add(one, turned(a, (0.33, 0, 0))), turned(b, (0.35, 0, 0))) for one, a, b in zip(hip, upper, lower)])
        self.assertLess(np.abs(ends - ankles)[:2].max(), 1e-6)
        way, long = ankles[2] - hip[2], np.linalg.norm(ends[2] - hip[2])
        self.assertAlmostEqual(long, 0.68 * 0.9995, places=6)
        self.assertLess(np.abs((ends[2] - hip[2]) / long - way / np.linalg.norm(way)).max(), 1e-6, "towards it all the same")
        for a, b in zip(upper, lower):
            x, y, z, w = both((-a[0], -a[1], -a[2], a[3]), b)
            self.assertLess(math.hypot(x, y), 1e-9, "about no other axis")
            self.assertGreater(z * w, 0, "and to its own side")

    def test_her_hips_come_down_only_where_a_leg_does_not_reach_and_softly(self):
        count, offs = 200, [np.array([-0.08, -0.03, 0.0]), np.array([0.08, -0.03, 0.0])]
        hips = np.tile([0, 0.80, 0], (count, 1))
        ankles = [np.tile([off[0], 0.12, 0], (count, 1)) for off in offs]
        ankles[0][95:105, 2] = 0.3  # one foot goes far ahead for a moment
        ways = lambda hips: [ankle - hips - off for off, ankle in zip(offs, ankles)]
        self.assertGreater(np.linalg.norm(ways(hips)[0], axis=1).max(), self.her.long[0])
        lower = self.her.within_reach(hips, ways)
        self.assertLessEqual(max(np.linalg.norm(way, axis=1).max() for way in ways(lower)), self.her.long[0])
        down = hips[:, 1] - lower[:, 1]
        self.assertGreater(down.max(), 0.04)
        self.assertLess(np.abs(np.r_[down[:70], down[130:]]).max(), 1e-9)
        self.assertLess(np.abs(np.diff(down, 2)).max(), 0.004)
        self.assertEqual(np.abs((lower - hips)[:, [0, 2]]).max(), 0, "and only down")


if __name__ == "__main__":
    unittest.main()
