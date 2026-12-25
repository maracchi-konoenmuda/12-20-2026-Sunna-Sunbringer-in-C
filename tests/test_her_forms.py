"""Sunbringer's forms: how the game has her and Lindverne change into one another, and what is Campus Lead's own. Only who has them can run these."""

import math
import re
import statistics
import subprocess
import sys
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun
from those_here import FILES, OWN, of_the_body

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402


class InHerRoom(HiddenRun):
    def after(self, script):
        (self.folder / "script.txt").write_text(f"resize 480 360\npress H\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", "Sunbringer"], cwd=self.folder, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")


@unittest.skipUnless((OWN / "Sunbringer.Lindverne.form").exists(), "there is no game data of Sunbringer's form here")
class HerForms(InHerRoom):
    # By which clip each comes, and when whoever leaves is gone, in seconds.
    CHANGES = {"Lindverne": ("UI_EtoS2", "Sunbringer", 0.917), "Sunbringer": ("UI_S2toD", "Lindverne", 0.65)}
    TO = {"Lindverne": "press Form\n", "Sunbringer": "hold Shift\npress Form\nlet go Shift\n"}  # from the other of the two

    def test_whoever_leaves_is_gone_once_the_clip_has_her_under_the_ground(self):
        """That is after the last frame that has her hips above it: they stay under it from then on, and were above it all the time before."""
        for comes, (clip, leaves, gone) in self.CHANGES.items():
            data = measured.Data(next(file for file in FILES if file.stem == leaves))
            hers, = [c for c in data.clips if c["becomes"]]
            self.assertEqual((hers["name"].split("_Ani_")[1], hers["becomes"], round(hers["gone_at"], 3)), (clip, comes, gone))
            hips = data.bones[data.legs[0][0]][1]
            for pose in range(hers["frames"]):
                high = measured.places(data, hers, pose, [hips])[hips][1]
                self.assertEqual(high > 0, pose / hers["rate"] < gone + 0.001, f"{clip}, frame {pose}: {high}")

    def test_each_comes_by_the_clip_that_brings_her_and_the_other_is_gone(self):
        """In both outfits. She comes from under the ground, and once she stands she is where the other stood, the same way round. From a second after it began, when she is
        out of the ground, nothing of her body goes further than 12 cm in a 60th of a second: she whirls on, and passes into standing without a jump."""
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            for comes, (clip, leaves, gone) in self.CHANGES.items():
                with self.subTest(outfit=outfit, comes=comes):
                    script = wear + ("press Form\nwait 5\n" if leaves == "Lindverne" else "wait 1\n")
                    before = self.after(script)
                    self.after(script + self.TO[comes] + "".join(f"report {i}.txt\nwait 0.0166667\n" for i in range(240)) + "wait 1\n")
                    film, end = [self.report(f"{i}.txt") for i in range(240)], self.report("now.txt")
                    self.assertEqual({(report["character"], report["outfit"]) for report in film}, {(comes, outfit)})
                    for report in film:
                        seconds = float(report["moment"].split()[0])
                        if report["clip"].endswith(clip):
                            self.assertEqual("leaving" in report, seconds < gone - 0.0005, seconds)
                        else:
                            self.assertNotIn("leaving", report)
                        if "leaving" in report:
                            self.assertEqual((report["leaving"], report["she leaves by"].split("_Ani_")[1]), (f"{leaves} in {outfit}", clip))
                    self.assertTrue(film[0]["clip"].endswith(clip))
                    self.assertLess(of_the_body(film[0], "Pelvis")[1], -0.5)
                    self.assertGreater(min(of_the_body(report, "Pelvis")[1] for report in film[60:]), 0.5)
                    self.assertTrue(end["clip"].endswith("MC_Idle_Loop"))
                    (ax, _, az), (bx, _, bz) = of_the_body(before, "Pelvis"), of_the_body(end, "Pelvis")
                    self.assertLess(math.hypot(ax - bx, az - bz), 0.06)
                    self.assertEqual(before["facing"], end["facing"])
                    furthest = max((math.dist(*([float(x) for x in report[bone].split()] for report in (a, b))), bone, b["moment"])
                                   for a, b in zip(film[60:], film[61:]) for bone in a if bone.startswith("bone Bip") and "Prop" not in bone)
                    self.assertLess(furthest[0], 0.12, furthest)

    def test_from_a_mood_nobody_jumps_as_the_change_begins(self):
        """Whoever leaves passes into the clip from where the mood has her."""
        for begin, key, comes in (("", "3", "Lindverne"), ("press Form\nwait 5\n", "3", "Sunbringer")):
            script = f"{begin}press {key}\nwait 1.4\n"
            before, first = self.after(script), self.after(script + self.TO[comes])
            for bone in (name for name in before if name.startswith("bone ")):
                here, there = [float(x) for x in before[bone].split()], [float(x) for x in first[f"her {bone}"].split()]
                self.assertLess(math.dist(here, there), 0.001, bone)

    def test_driven_she_goes_on_at_the_other_s_own_pace(self):
        for pace, speeds in (("hold Ctrl\n", (1.03, 1.10)), ("", (5.18, 4.50)), ("hold Shift\n", (7.00, 6.63))):
            before = self.after(f"{pace}hold S\nwait 3\nreport a.txt\nwait 1\nreport b.txt\npress Form\nreport c.txt\nwait 1\nreport d.txt\nwait 1\n")
            self.assertEqual((before["character"], before["driven"], self.report("c.txt")["clip"] == self.report("d.txt")["clip"]), ("Lindverne", "yes", True))
            self.assertNotIn("leaving", self.report("c.txt"))
            for names, wanted in ((("a.txt", "b.txt"), speeds[0]), (("d.txt", "now.txt"), speeds[1])):
                self.assertAlmostEqual(math.dist(*([float(x) for x in self.report(name)["place"].split()] for name in names)), wanted, delta=0.03 * wanted, msg=pace)


@unittest.skipUnless((OWN / "Sunbringer.Campus-Lead.form").exists(), "there is no game data of Campus Lead here")
class CampusLead(InHerRoom):
    ROUND = ["Lindverne", "Campus Lead", "Sunbringer"]  # the game numbers the sizes of their figures 03, 02 and 01: that is Sunbringer, then these two
    BACK = "hold Shift\npress Form\nlet go Shift\n"
    # The clips of the menus in which the game has her weapon in the room. In all others it is under the floor; and her figure in town, which her moods are played on too, has none.
    ARMED = {"Default": {"Gacha_Start", "Gacha_Loop", "Gacha_Loop_02", "UI_CharSel_Loop_02", "UI_CharSel_Loop_03", "UI_MainPage_01"}}
    ARMED["Moonlit"] = ARMED["Default"] - {"UI_MainPage_01"}

    OF_MOONLIT = {"Default": (), "Moonlit": ("S3CH04_CampusPlayPose", "S3CH04_CampusRunPose")}  # two poses that only this outfit has

    def test_they_go_round_by_their_size_and_with_shift_the_other_way(self):
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            for keys, order in (("press Form\n", self.ROUND), (self.BACK, [*self.ROUND[1::-1], self.ROUND[2]])):
                self.after(wear + "".join(f"{keys}report {i}.txt\nwait 4\n" for i in range(3)))
                self.assertEqual([(self.report(f"{i}.txt")["character"], self.report(f"{i}.txt")["outfit"]) for i in range(3)], [(form, outfit) for form in order])

    def test_into_her_and_out_of_her_the_other_is_there_at_once_where_she_stood(self):
        """No clip of the game turns another into her alone, or her into another."""
        for file in FILES:
            if file.stem != "Sunna":
                self.assertNotIn("Campus Lead", {clip["becomes"] for clip in measured.Data(file).clips}, file.stem)
            if file.stem == "Campus-Lead":
                self.assertEqual({clip["becomes"] for clip in measured.Data(file).clips}, {""})
        for begin, keys, comes in (("press Form\nwait 5\n", "press Form\n", "Campus Lead"), ("", self.BACK, "Campus Lead"), (self.BACK, "press Form\n", "Sunbringer"), (self.BACK, self.BACK, "Lindverne")):
            with self.subTest(begin=begin, comes=comes):
                before = self.after(f"{begin}hold D\nwait 1\nlet go D\nwait 4\n")
                now = self.after(f"{begin}hold D\nwait 1\nlet go D\nwait 4\n{keys}")
                self.assertEqual((now["character"], now["facing"], now["place"]), (comes, before["facing"], before["place"]))
                self.assertNotIn("leaving", now)
                self.assertTrue(now["clip"].endswith("_MC_Idle_Loop"), now["clip"])
                self.assertGreater(of_the_body(now, "Pelvis")[1], 0.6)

    def test_her_weapon_is_seen_in_the_clips_that_have_it_in_the_room_and_in_no_other(self):
        """Each clip in turn, in both outfits, once she has passed into it. Where it is seen it is with her, but for the clips of a fight: in those it is seen in all but six."""
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            open_list = f"{self.BACK}{wear}press L\ntype _\n"
            rows = [about.split(" | ") for row, about in self.after(open_list).items() if row.startswith("row ")]
            clips = [(number, row[2]) for number, row in enumerate(rows) if len(row) == 4 and not row[3]]
            self.assertGreater(len(clips), 115)
            script, at = open_list, 1
            for number, _ in clips:
                script += "press Down\n" * (number - at) + f"press Enter\nwait 0.5\nreport {number}.txt\n"
                at = number
            self.after(script)
            armed, away = set(), set()
            fights = {clip["name"] for clip in measured.Data(next(file for file in FILES if file.stem == "Campus-Lead")).clips if clip["fights"]}
            for number, name in clips:
                report = self.report(f"{number}.txt")
                self.assertIn("CampusLead_Weapon", report["shown parts"] + report["hidden parts"], name)
                if name in fights:  # there it is drawn all the time, and is wherever the clip throws it
                    if "CampusLead_Weapon" not in report["shown parts"]:
                        away.add(name.split("_Ani_")[1])
                elif "CampusLead_Weapon" in report["shown parts"]:
                    self.assertEqual(report["clip"], name)
                    armed.add(name.split("_Ani_")[1])
                    low, high = ([float(x) for x in corner.split()] for corner in report["part CampusLead_Weapon fills"].split(" to "))
                    self.assertGreater(low[1], -0.06, name)
                    self.assertGreater(math.dist(low, high), 0.8, name)
                    self.assertLess(math.dist([(a + b) / 2 for a, b in zip(low, high)], of_the_body(report, "Pelvis")), 1.5, name)
            self.assertEqual(armed, self.ARMED[outfit], outfit)
            # Three say nothing of it; and in that as Lindverne's ultimate begins none of her is seen half a second into it. Nor is she then in the two by which she comes
            # into the second EX special attack: in each she is seen for the part that the game shows of it.
            self.assertEqual(away, {"SwitchIn_Attack_Ex_Start", "SwitchIn_Attack_Ex_Start01", "QuestStart", "S3CH04_CampusArguePose", "Attack_ExSp_01_Sw_02", "Attack_ExSp_02_Sw_02",
                                    *self.OF_MOONLIT[outfit]}, outfit)

    @unittest.skipUnless((OWN / "Sunna.character").exists(), "there is no game data of Sunna here, whose dance it is")
    def test_she_dances_sunnas_dance_on_key_1_as_sunna_does(self):
        """The owner chose it (docs/adr/0005): the game has none for her. At 60 moments all through it, in both outfits, her head and hands are where Sunna's are as seen from the hips, and a ball of a foot
        is over the same spot of the ground wherever Sunna's is down. Sunna's soles are 2.7 cm thicker: so much lower is all of her. Her sixth mood has the next key."""
        film = "press 1\nwait 1\n" + "".join(f"report {i}.txt\nwait 0.2\n" for i in range(60))
        (self.folder / "sunna.txt").write_text(f"resize 480 360\npress H\n{film}")
        subprocess.run([VIEWER, "--script", "sunna.txt", "--processor", "--character", "Sunna"], cwd=self.folder, check=True, timeout=120)
        sunna = [self.report(f"{i}.txt") for i in range(60)]
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            now, down = self.after(f"{self.BACK}{wear}{film}"), 0
            self.assertEqual((now["character"], now["outfit"]), ("Campus Lead", outfit))
            self.assertTrue(now["button Dance - Sunna's dance"].endswith(", key 1, on"))
            self.assertIn(", key 2,", now["button Mood  \u00b7  hold to go on - Thinking"])
            for i, hers in enumerate(sunna):
                own = self.report(f"{i}.txt")
                self.assertEqual((own["clip"], own["moment"]), (hers["clip"], hers["moment"]))
                (ax, ay, az), (bx, by, bz) = of_the_body(hers, "Pelvis"), of_the_body(own, "Pelvis")
                self.assertLess(math.dist((ax, ay - 0.027, az), (bx, by, bz)), 0.001)
                for part, limit in (("Head", 0.001), ("L Hand", 0.007), ("R Hand", 0.007)):
                    there, here = of_the_body(hers, part), of_the_body(own, part)
                    self.assertLess(math.dist((there[0] - ax, there[1] - ay, there[2] - az), (here[0] - bx, here[1] - by, here[2] - bz)), limit, f"{outfit} {part} {hers['moment']}")
                for ball in ("L Toe0", "R Toe0"):
                    there, here = of_the_body(hers, ball), of_the_body(own, ball)
                    if there[1] < 0.035:
                        down += 1
                        self.assertLess(math.dist((there[0], there[1] - 0.027, there[2]), here), 0.012, f"{outfit} {ball} {hers['moment']}")
            self.assertGreater(down, 50)

    @unittest.skipUnless((OWN / "Sunna.character").exists(), "there is no game data of Sunna here, whose dance it is")
    def test_every_lock_of_her_hair_goes_along_in_the_dance_and_none_flickers(self):
        """Those too that no settings name: they would stay stiff between the others. Skirt and petals do not flicker either."""
        data = measured.Data(OWN / "Sunbringer.Campus-Lead.form")
        dance = next(clip for clip in data.clips if clip["name"].endswith("_Dancing01_Loop"))
        locks = [i for i, (name, _, _) in enumerate(data.bones) if "_Hair" in name and "_Hairpin" not in name]
        self.assertGreater(len(locks), 30)
        self.assertEqual([data.bones[i][0] for i in locks if dance["tracks"].get((1, i), (0, 0))[1] < 2], [])
        # From one frame to the next, and from the last to the first, in degrees: how far it turns, and by how much more or less than the time before.
        round_after = round(dance["length"] * dance["rate"])
        for i, (name, _, _) in enumerate(data.bones):
            if any(part in name for part in ("_Hair", "_Wristband", "_Skirt")) and dance["tracks"].get((1, i), (0, 0))[1] > 1:
                keys = [data.key(dance, 1, i, frame % round_after, 4) for frame in range(round_after + 2)]
                steps = [math.degrees(2 * math.acos(min(1, abs(sum(a * b for a, b in zip(was, now_is)))))) for was, now_is in zip(keys, keys[1:])]
                self.assertLess(max(steps), 18, name)
                self.assertLess(max(abs(b - a) for a, b in zip(steps, steps[1:])), 7, name)

    @unittest.skipUnless((OWN / "Sunna.character").exists(), "there is no game data of Sunna here, whose dance it is")
    def test_as_she_dances_skirt_and_wristbands_go_along_and_her_wrists_do_not_spin(self):
        """At each of the 740 frames, in both outfits. Left to the settings alone the petals at her wrists hardly move and her skirt lets a lifted thigh through; and Sunna's hands flick over
        so fast that on bare arms it looks as if the wrist went round. Nothing of it jumps, either: not from one frame to the next, nor where the dance begins again."""
        def about(axis, along):
            """That way without what of it goes along the axis."""
            share = sum(a * b for a, b in zip(axis, along)) / sum(a * a for a in axis)
            return [b - share * a for a, b in zip(axis, along)]

        def between(a, b):
            return [y - x for x, y in zip(a, b)]

        def turn_between(axis, a, b):
            """How far it is from one way to another, about an axis, in degrees; to the left of it is less than nought."""
            across = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
            return math.degrees(math.atan2(sum(x * y for x, y in zip(across, axis)) / math.hypot(*axis), sum(x * y for x, y in zip(a, b))))
        petals = [f"Ctr_Cpl_{side}_Wristband_0{i}" for side in "LR" for i in range(1, 5)]
        strips = {"Ctr_Cpl_F_Skirt_0": 4, **{f"Ctr_Cpl_{side}_Skirt{which}_0": last for side in "LR" for which, last in (("A", 4), ("B", 3), ("C", 3))}}
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            now = self.after(f"{self.BACK}{wear}press 1\nwait 12.6499\nreport ends.txt\nwait 0.0002\nreport begins.txt\n" + "".join(f"report {i}.txt\nwait 0.0166667\n" for i in range(745)))
            self.assertEqual((now["character"], now["outfit"]), ("Campus Lead", outfit))
            film = [{name: [float(x) for x in value.split()] for name, value in self.report(f"{i}.txt").items() if name.startswith(("bone ", "end of "))} for i in range(745)]
            ends, begins = self.report("ends.txt"), self.report("begins.txt")
            self.assertEqual([one["moment"].split()[-1] for one in (ends, begins)], ["1", "2"], (ends["moment"], begins["moment"]))  # before and after it begins again
            for name in [name for name in ends if name.startswith("end of Ctr_Cpl_") and any(part in name for part in ("_Skirt", "_Hair", "_Wristband"))]:
                self.assertLess(math.dist(*([float(x) for x in one[name].split()] for one in (ends, begins))), 0.001, f"{outfit}: {name}")
            # A petal that does not move is always as far from the elbow, however the arm turns.
            for petal in petals if outfit == "Default" else []:
                far = [math.dist(at[f"end of {petal}"], at[f"bone Bip003 {petal[8]} Forearm"]) for at in film]
                self.assertGreater(statistics.stdev(far), 0.006, petal)
            # The back of her skirt lies on her as when she stands, or a little off as she leans and hops: it does not stand off her in a bump all the while.
            self.after(f"{self.BACK}{wear}wait 1\nreport stands.txt\n")
            stands = {name: [float(x) for x in value.split()] for name, value in self.report("stands.txt").items() if name.startswith(("bone ", "end of "))}
            for strip in ("R_SkirtB", "R_SkirtC", "L_SkirtC", "L_SkirtB"):
                off = [math.degrees(math.acos(-piece[1] / math.hypot(*piece))) for piece in (between(at[f"bone Ctr_Cpl_{strip}_01"], at[f"bone Ctr_Cpl_{strip}_02"]) for at in [stands, *film])]
                self.assertLess(statistics.mean(off[1:]) - off[0], 15, f"{outfit}: {strip}")
                self.assertLess(max(min(off[i:i + 90]) for i in range(1, len(off) - 90)) - off[0], 16, f"{outfit}: {strip}")
                # Nor does its hem stay up once it was swung up: within any second and a half it has come down again, or she is still leaning.
                end = f"end of Ctr_Cpl_{strip}_03"
                up = [math.degrees(math.acos(-piece[1] / math.hypot(*piece))) for piece in (between(at[f"bone Ctr_Cpl_{strip}_01"], at[end]) for at in [stands, *film])]
                self.assertLess(max(min(up[i:i + 90]) for i in range(1, len(up) - 90)) - up[0], 12, f"{outfit}: {strip}")
            # Her hand against her wristband, which goes along by half of what the hand turns about the forearm: how far within half a second. With Sunna's own turn it is 78 degrees.
            for side in "LR" if outfit == "Default" else "":
                turned = [0]
                for was, now_is in zip(film, film[1:]):
                    ways = []
                    for at in (was, now_is):
                        elbow, wrist, first, little = (at[f"bone Bip003 {side} {name}"] for name in ("Forearm", "Hand", "Finger1", "Finger4"))
                        arm = between(elbow, wrist)
                        ways.append((arm, about(arm, between(little, first)), about(arm, between(elbow, at[f"bone Ctr_Cpl_{side}_Wristband_01"]))))
                    turned.append(turned[-1] + turn_between(ways[0][0], ways[0][1], ways[1][1]) - turn_between(ways[0][0], ways[0][2], ways[1][2]))
                self.assertLess(max(max(turned[i:i + 31]) - min(turned[i:i + 31]) for i in range(len(turned) - 31)), 65, side)
            nearest, furthest, spin = (1, ""), (0, ""), (0, "")
            # Hair and petals do not jump either, as seen from her head and hands.
            for name in film[0]:
                on = "Head" if "_Hair" in name else f"{name[15:16]} Hand" if "_Wristband" in name else ""
                if on and name.startswith("end of Ctr_Cpl_"):
                    on = f"bone Bip003 {on}"
                    self.assertLess(max(math.dist(between(at[on], at[name]), between(was[on], was[name])) for was, at in zip(film, film[1:])), 0.05, f"{outfit}: {name}")
            for frame, at in enumerate(film):
                for strip, last in strips.items():
                    line = [at[f"bone {strip}{i}"] for i in range(2, last + 1)] + [at[f"end of {strip}{last}"]]
                    line += [[(x + y) / 2 for x, y in zip(a, b)] for a, b in zip(line, line[1:])]
                    for side in "LR":
                        hip, knee = at[f"bone Bip003 {side} Thigh"], at[f"bone Bip003 {side} Calf"]
                        thigh = between(hip, knee)
                        for place in line:
                            if 0.2 < sum(a * b for a, b in zip(thigh, between(hip, place))) / sum(a * a for a in thigh) < 1:
                                nearest = min(nearest, (math.hypot(*about(thigh, between(hip, place))), f"{outfit}, frame {frame}: {strip}, {side}"))
                    if frame:
                        hips, were = at["bone Bip003 Pelvis"], film[frame - 1]["bone Bip003 Pelvis"]
                        end = f"end of {strip}{last}"
                        furthest = max(furthest, (math.dist(between(hips, at[end]), between(were, film[frame - 1][end])), f"{outfit}, frame {frame}: {end}"))
                for side in "LR" if frame else "":
                    arm, hand, first, little = (f"bone Bip003 {side} {name}" for name in ("Forearm", "Hand", "Finger1", "Finger4"))
                    axis = between(at[arm], at[hand])
                    was, now_is = (about(axis, between(one[little], one[first])) for one in (film[frame - 1], at))
                    turn = math.acos(max(-1, min(1, sum(a * b for a, b in zip(was, now_is)) / math.hypot(*was) / math.hypot(*now_is))))
                    spin = max(spin, (math.degrees(turn), f"{outfit}, frame {frame}: {side}"))
            self.assertGreater(nearest[0], 0.07, nearest)
            self.assertLess(furthest[0], 0.04, furthest)
            self.assertLess(spin[0], 19, spin)


@unittest.skipUnless(all((OWN / name).exists() for name in ("Sunna.character", "Sunbringer.character", "Sunbringer.Lindverne.form")), "there is no game data of the three here")
class SunnasDanceInAnotherSize(InHerRoom):
    """The owner chose that Sunbringer and Lindverne perform it too (docs/adr/0006). They are larger than Sunna, so their steps are larger by as much as their legs are longer."""
    WHO = {"Sunbringer": ("Sunbringer.character", ""), "Lindverne": ("Sunbringer.Lindverne.form", "press Form\nwait 5\n")}
    # Of all that hangs on them, what is left to swing by the game's settings: the straps at Sunbringer's chest, which are not seen in it, and what holds Lindverne's hair. One bone of the cape is moved by no clip of hers.
    NOT_KEYED = {"Sunbringer": {f"Skn_{side}_Cape_B_0{i}" for side in "LR" for i in (3, 4, 5, 6)} | {"Skn_B_Cape_03"}, "Lindverne": {"Ctr_Wis_L_HairAcc_01", "Ctr_Wis_R_HairAcc_01"}}

    def test_they_take_sunnas_steps_as_much_larger_as_their_legs_are_longer(self):
        def leg(data):
            return sum(math.hypot(*built[:3]) for name, _, built in data.bones if name.endswith((" L Calf", " L Foot")))

        def way(report, a, b):
            (ax, ay, az), (bx, by, bz) = of_the_body(report, a), of_the_body(report, b)
            long = math.dist((ax, ay, az), (bx, by, bz))
            return (bx - ax) / long, (by - ay) / long, (bz - az) / long
        film = "press 1\nwait 1\n" + "".join(f"report {i}.txt\nwait 0.1\n" for i in range(120))
        (self.folder / "sunna.txt").write_text(f"resize 480 360\npress H\n{film}")
        subprocess.run([VIEWER, "--script", "sunna.txt", "--processor", "--character", "Sunna"], cwd=self.folder, check=True, timeout=120)
        sunna = [self.report(f"{i}.txt") for i in range(120)]
        for who, (file, come) in self.WHO.items():
            larger = leg(measured.Data(OWN / file)) / leg(measured.Data(OWN / "Sunna.character"))
            for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
                now = self.after(f"{come}{wear}{film}")
                self.assertEqual((now["character"], now["outfit"]), (who, outfit))
                self.assertTrue(now["button Dance - Sunna's dance"].endswith(", key 1, on"))
                most = {}
                for i, hers in enumerate(sunna):
                    own = self.report(f"{i}.txt")
                    self.assertEqual((own["clip"], own["moment"]), (hers["clip"], hers["moment"]))
                    for ball in ("L Toe0", "R Toe0"):
                        there, here = of_the_body(hers, ball), of_the_body(own, ball)
                        if there[1] < 0.035:
                            most["foot"] = max(most.get("foot", 0), math.dist((there[0] * larger, there[2] * larger), (here[0], here[2])))
                            most["high"] = max(most.get("high", 0), abs(here[1] - 0.005))
                    for a, b in (("Pelvis", "Neck"), ("Neck", "Head"), *((f"{x} {a}", f"{x} {b}") for x in "LR" for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand"), ("Thigh", "Calf"), ("Calf", "Foot")))):
                        most[b] = max(most.get(b, 0), math.degrees(math.acos(min(1, sum(x * y for x, y in zip(way(hers, a, b), way(own, a, b)))))))
                self.assertLess(most.pop("foot"), 0.015)  # metres, beside where Sunna's is
                self.assertLess(most.pop("high"), 0.012)  # and over the ground: Sunna's right foot goes into it, theirs does not
                # Degrees that any limb goes another way than Sunna's. In Moonlit one of Sunbringer's sleeves is thick, and that elbow goes out for her chest.
                if (who, outfit) == ("Sunbringer", "Moonlit"):
                    self.assertLess(max(most.pop(f"{side} {bone}") for side in "LR" for bone in ("Forearm", "Hand")), 36)
                self.assertLess(max(most.values()), 12.5, most)

    def test_a_foot_that_stands_is_flat_on_the_ground_from_the_ball_to_the_tip(self):
        """In both outfits, at each frame at which that foot of Sunna's stands: also when its heel is up. The twentieth of a second in which it comes down or leaves the ground is left out. Her clip bends her toes up by some 23 degrees all the time, which is seen on shoes with heels
        and not on her trainers; and it has her right foot go a centimetre into the ground."""
        def of_the_dance(data):
            return next(clip for clip in data.clips if clip["name"].endswith("_Dancing01_Loop"))

        sunna = measured.Data(OWN / "Sunna.character")
        dance = of_the_dance(sunna)
        down = []
        for places in measured.balls(sunna, dance):
            last = len(places) - 1
            near = [places[f][1] < 0.035 and math.dist(places[max(f - 1, 0)], places[min(f + 1, last)]) * dance["rate"] / 2 < measured.STILL for f in range(last + 1)]
            down.append([all(near[max(f - 3, 0):f + 4]) for f in range(last + 1)])
        for who, (file, _) in self.WHO.items():
            default = measured.Data(OWN / file)
            for outfit, data in (("Default", default), ("Moonlit", measured.Data(OWN / f"{file.rsplit('.', 1)[0]}.Moonlit.outfit", default))):
                hers, off, sunk, lower, lifted = of_the_dance(data), (0, ""), (0, ""), (0, ""), 0
                for side in (0, 1):
                    heel, front = measured.sole(data, side)
                    self.assertGreater(min(len(heel), len(front)), 3)
                    for frame in (frame for frame, is_down in enumerate(down[side]) if is_down):
                        bones = measured.drawn(data, hers, frame, data.legs[side][2:])
                        behind, before = ([measured.place_of(point, bones)[1] for point in points] for points in (heel, front))
                        where = f"{who} in {outfit}, {'LR'[side]}, frame {frame}"
                        off = max(off, (max(before), where))
                        # With the heel up what is under the ball sinks in, as in her own clips: some of it goes along with the foot, and not with the toes.
                        if min(behind) < 0.005:
                            sunk = max(sunk, (-min(before), where))
                        self.assertGreater(min(before), -0.01, where)
                        lower = max(lower, (min(before) - min(behind), where))
                        lifted += min(behind) > 0.01
                self.assertLess(off[0], 0.0051, off)  # half a centimetre: Lindverne's boot in Moonlit comes to 5.04 mm at one frame, with its heel up
                self.assertLess(sunk[0], 0.005, sunk)
                self.assertLess(lower[0], 0.001, lower)  # the heel: a millimetre is within how evenly a sole is built
                self.assertGreater(lifted, 80)
                # Nothing of the legs starts or stops with a jerk, nor where the dance begins again: from one frame to the next each turns nearly as far as the time before, in degrees. Sunna's own knee has the most, 12.
                round_after = round(hers["length"] * hers["rate"])
                for bone in (*data.legs[0], *data.legs[1]):
                    keys = [data.key(hers, 1, bone, frame % round_after, 4) for frame in range(round_after + 2)]
                    steps = [math.degrees(2 * math.acos(min(1, abs(sum(a * b for a, b in zip(was, now_is)))))) for was, now_is in zip(keys, keys[1:])]
                    self.assertLess(max(abs(b - a) for a, b in zip(steps, steps[1:])), 17, f"{who} in {outfit}: {data.bones[bone][0]}")

    def test_where_lindvernes_eyes_stay_shut_her_brows_and_mouth_are_as_in_her_happy_mood_and_sunbringers_face_is_sunnas(self):
        """In both outfits. The frames are those of Sunna's clip, read off its two wink shapes. Sunbringer's face is Sunna's all through. Of Lindverne's the lids are her own (LindvernesEyes
        below); her brows and her mouth are those of her mood while her eyes stay shut, and Sunna's wherever they are open or shut for a moment only."""
        def part(name):
            return "lids" if name.startswith("Fac_Eye_") else "brows and mouth"

        def faces(data, clip, frames):
            return [{name: (data.key(clip, 3, i, frame, 1) or (0,))[0] for i, name in enumerate(data.shapes)} for frame in frames]

        def furthest(face, other, which=("lids", "brows and mouth")):
            return max((abs(value - other.get(name, 0)), name) for name, value in face.items() if part(name) in which)

        def jumps(film):
            """The most that each shape goes from one frame to the next, also from the last to the first."""
            return {name: max(abs(now_is[name] - was[name]) for was, now_is in zip(film, film[1:] + film[:1])) for name in film[0]}
        stay_shut = [*range(41, 50), *range(281, 320), *range(361, 378)]
        shut_shortly = [163, 210, 468, 548, 579, 713]  # for less than a quarter of a second
        winks = [249, 572]
        open_between = [*range(0, 20), *range(64, 104), 112, 130, *range(144, 154), 188, *range(224, 232), *range(260, 265), *range(336, 350), *range(390, 420), *range(436, 456), *range(480, 524), *range(590, 700), *range(726, 738)]
        for who, (file, _) in self.WHO.items():
            default, sunna = measured.Data(OWN / file), measured.Data(OWN / "Sunna.character")
            for outfit, data in (("Default", default), ("Moonlit", measured.Data(OWN / f"{file.rsplit('.', 1)[0]}.Moonlit.outfit", default))):
                hers, theirs = (next(clip for clip in one.clips if clip["name"].endswith("_Dancing01_Loop")) for one in (data, sunna))
                round_after = round(hers["length"] * hers["rate"])
                film, sunnas = faces(data, hers, range(round_after)), faces(sunna, theirs, range(round_after))
                self.assertGreater(len(data.shapes), 40)
                if who == "Sunbringer":
                    self.assertEqual([frame for frame in range(round_after) if furthest(film[frame], sunnas[frame])[0] > 0], [], outfit)
                    continue
                mood = next(clip for clip in data.clips if clip["name"].endswith("_Gal_Happy_Loop"))
                happy, = faces(data, mood, [mood["frames"] // 2])
                for frame in stay_shut:
                    self.assertLess(furthest(film[frame], happy, ["brows and mouth"])[0], 0.03, f"{outfit}, frame {frame}: {furthest(film[frame], happy, ['brows and mouth'])}")
                for frame in shut_shortly + winks + open_between:
                    self.assertLess(furthest(film[frame], sunnas[frame], ["brows and mouth"])[0], 0.03, f"{outfit}, frame {frame}")
                # Nothing of her face goes faster from one frame to the next than the fastest of Sunna's own does.
                now, before = jumps(film), jumps([{name: face.get(name, 0) for name in film[0]} for face in sunnas])
                self.assertLessEqual(max(now.values()), max(before.values()), now)

    def test_sunbringers_two_straps_are_taken_off_while_she_dances(self):
        """The owner's choice; the game never hides them. What hangs from the two clasps at her collar, a chain and a strap each, shrinks into the clasp as the dance begins and grows out of it as it ends."""
        STRAPS = {side: [f"Skn_{side}_Cape_B_0{i}" for i in (3, 4, 5, 6)] for side in "LR"}

        def size(data, clip, bone):
            which = next(i for i, (name, _, _) in enumerate(data.bones) if name == bone)
            return [data.key(clip, 2, which, frame, 3) or data.bones[which][2][7:] for frame in range(clip["frames"])]

        def reach(report):
            """How far each strap goes from its clasp, in metres."""
            at = {name: [float(x) for x in value.split()] for name, value in report.items() if name.startswith(("bone ", "end of "))}
            return [max(math.dist(at[f"bone {first}"], at[name]) for name in (*(f"bone {bone}" for bone in others), f"end of {others[-1]}")) for first, *others in STRAPS.values()]
        data = measured.Data(OWN / "Sunbringer.character")
        carried = list(data.carried())
        for first, *others in STRAPS.values():
            straps = [bones for bones in carried if bones & {first, *others}]
            self.assertGreater(len(straps), 500)
            self.assertEqual([bones for bones in straps if not bones <= {first, *others}], [], "with the bones of the straps something else would go")
            for clip in data.clips:
                dances = clip["name"].endswith(("_Dancing01_Loop", "_Together_ReDreamingAngel"))
                if clip["frames"]:
                    sizes = size(data, clip, first)
                    self.assertEqual({sum(map(abs, one)) == 0 for one in sizes}, {dances}, clip["name"])
                if dances:
                    # What hangs on it has no size either, and lies where the first of them is: so the viewer draws it, and so it has to be measured.
                    number = {name: i for i, (name, _, _) in enumerate(data.bones)}
                    at = measured.places(data, clip, 60, [number[bone] for bone in (first, *others)])
                    self.assertEqual(max(math.dist(at[number[first]], place) for place in at.values()), 0)
                    for bone in (first[:-1] + "1", first[:-1] + "2", "Ctr_B_Cape_B_01", "Ctr_B_Cape_B_02", "Ctr_B_Cape_B_03"):
                        self.assertLess(max(abs(x - 1) for one in size(data, clip, bone) for x in one), 0.01, bone)

        frames = "".join(f"report {{0}} {i}.txt\nwait 0.0166667\n" for i in range(40))
        dance = "".join(f"report during {i}.txt\nwait 0.05\n" for i in range(280))
        self.after(f"wait 1\n{frames.format('stands')}press 1\n{frames.format('begins')}{dance}press 0\n{frames.format('ends')}wait 2\nreport after.txt\n"
                   f"press V\npress 1\nwait 5\npress V\n{frames.format('put on')}")
        begins, ends = ([reach(self.report(f"{when} {i}.txt")) for i in range(40)] for when in ("begins", "ends"))
        stands, after = reach(self.report("stands 0.txt")), reach(self.report("after.txt"))
        for side in (0, 1):
            self.assertGreater(stands[side], 0.25)
            self.assertAlmostEqual(after[side], stands[side], delta=0.03)
            for film, sign in ((begins, -1), (ends, 1)):
                steps = [(b[side] - a[side]) * sign for a, b in zip(film, film[1:])]
                self.assertGreater(min(steps), -0.01, "it only shrinks as the dance begins, and only grows as it ends")
                self.assertLess(max(steps), 0.05)
            self.assertEqual(max(at[side] for at in begins[23:]), 0)
            self.assertGreater(min(at[side] for at in ends[23:]), stands[side] - 0.03)
        for name in [f"during {i}.txt" for i in range(280)] + [f"put on {i}.txt" for i in range(40)]:
            report = self.report(name)
            self.assertEqual((report["outfit"], max(reach(report))), ("Default", 0), name)

    def test_sunbringers_skirt_in_moonlit_goes_along_and_no_thigh_comes_through_it(self):
        """Her animators moved it by hand in her own clips, by which it is measured here. Left to the settings alone her thighs came through it by up to 8 cm in the dance, at nearly every frame."""
        data = measured.Data(OWN / "Sunbringer.Moonlit.outfit", measured.Data(OWN / "Sunbringer.character"))
        dance, stands, walks, runs = (next(clip for clip in data.clips if clip["frames"] and clip["name"].endswith(name)) for name in ("_Dancing01_Loop", "_MC_Idle_Loop", "_MC_Walk_Loop", "_MC_Run_Loop"))
        round_after = round(dance["length"] * dance["rate"])

        # Of the points on her thighs and of the shorts and straps there, how many are a millimetre and more outside the skirt.
        thighs = measured.Thighs(data, "_Mot_Skirt_")
        self.assertGreater(min(map(len, thighs.under)), 500)
        through = {clip["name"]: [sum(far < -0.001 for side in (0, 1) for far in thighs.over(clip, frame, side)) for frame in range(min(clip["frames"], round_after))] for clip in (runs, dance)}
        ran, danced = through[runs["name"]], through[dance["name"]]
        self.assertLess(max(danced), 7, danced)
        self.assertLess(statistics.mean(danced), statistics.mean(ran) / 2)

        def apart(a, b):
            """Of two turns, in degrees."""
            return math.degrees(2 * math.acos(min(1, abs(sum(x * y for x, y in zip(a, b))))))

        def swing(keys):
            """How far they are from the middle of them all, on the mean."""
            near = [[x if sum(a * b for a, b in zip(key, keys[0])) >= 0 else -x for x in key] for key in keys]
            middle = [sum(each) for each in zip(*near)]
            middle = [x / math.hypot(*middle) for x in middle]
            return statistics.mean(apart(key, middle) for key in keys)
        strips = [i for i, (name, _, _) in enumerate(data.bones) if re.search("_Mot_Skirt_.*01$", name)]
        self.assertEqual(len(strips), 11)  # the belt over it among them
        swings = {clip["name"]: [] for clip in (walks, runs, dance)}
        for bone in strips:
            name = data.bones[bone][0]
            for clip in (walks, runs, dance):
                swings[clip["name"]].append(swing([data.key(clip, 1, bone, frame, 4) for frame in range(min(clip["frames"], round_after))]))
            turns, places = ([data.key(dance, moves, bone, frame % round_after, numbers) for frame in range(round_after + 2)] for moves, numbers in ((1, 4), (0, 3)))
            steps = [apart(a, b) for a, b in zip(turns, turns[1:])]
            self.assertLess(max(steps), 10, name)
            self.assertLess(max(abs(b - a) for a, b in zip(steps, steps[1:])), 4, name)
            self.assertLess(max(math.dist(a, b) for a, b in zip(places, places[1:])), 0.01, name)
            # It does not stay up once it was lifted: within any two seconds it lies nearly as when she stands again.
            off = [apart(turn, data.key(stands, 1, bone, 0, 4)) for turn in turns]
            self.assertLess(max(min(off[i:i + 120]) for i in range(len(off) - 120)), 15, name)
        walked, ran, danced = (statistics.mean(each) for each in swings.values())
        self.assertTrue(walked * 0.9 < danced < ran, (walked, danced, ran))

    def in_both_outfits(self):
        """Who it is and in which outfit, what is in the files, and the dance there."""
        for who, (file, _) in self.WHO.items():
            default = measured.Data(OWN / file)
            for outfit, data in (("Default", default), ("Moonlit", measured.Data(OWN / f"{file.rsplit('.', 1)[0]}.Moonlit.outfit", default))):
                yield f"{who} in {outfit}", data, next(clip for clip in data.clips if clip["name"].endswith("_Dancing01_Loop"))

    def assert_no_arm_goes_into_the_chest_and_hands_still_meet(self, who):
        """At every frame. Left as it was, a forearm went 4 cm into it as the arms crossed, a thumb 2.6 and an upper arm 5. An upper arm that lies at her side is always in her a little: in their own clips by up to 3 to 5 cm.
        Her chest keeps its shape for an upper arm, as in their own clips, and only turns inwards (#60). So where both squeeze it, nearly straight, at 3.2 and 4.2 seconds, they are 4.3 cm in
        Sunbringer and 3.8 in Lindverne: there an elbow has nowhere to go. To a forearm a side gives way by 2 cm as one piece, and the elbow goes out for the rest: but the thick sleeve of Sunbringer's Moonlit is 2.5 cm in
        her for a moment as her arms cross, with that elbow as far out as it goes."""
        sunna = measured.Data(OWN / "Sunna.character")
        theirs = next(clip for clip in sunna.clips if clip["name"].endswith("_Dancing01_Loop"))

        def between_hands(data, clip, frame):
            hands = [i for i, (name, _, _) in enumerate(data.bones) if name.endswith((" L Hand", " R Hand"))]
            return math.dist(*measured.places(data, clip, frame, hands).values())
        near = [frame for frame in range(0, round(theirs["length"] * theirs["rate"]), 2) if between_hands(sunna, theirs, frame) < 0.15]
        self.assertGreater(len(near), 20)
        for where, data, dance in self.in_both_outfits():
            if not where.startswith(who):
                continue
            shares = [between_hands(data, dance, frame) / between_hands(sunna, theirs, frame) for frame in near]
            self.assertLess(max(shares) - min(shares), 0.01, where)  # as near as Sunna's, and as much further apart all the time as their hands are larger
            arms, deepest = measured.Arms(data), {}
            self.assertGreater(min(len(arms.arms), len(arms.outer)), 1000)
            for frame in range(round(dance["length"] * dance["rate"])):
                for (is_upper, in_chest), (deep, side) in arms.deepest(dance, frame).items():
                    what = "forearm or hand" if not is_upper else "upper arm in her chest" if in_chest else "upper arm at her side"
                    deepest[what] = max(deepest.get(what, (0, "")), (deep, f"{where}, frame {frame}, {side}: {what}"))
            self.assertLess(deepest["forearm or hand"][0], 0.026 if where == "Sunbringer in Moonlit" else 0.01, deepest)
            self.assertLess(deepest["upper arm in her chest"][0], 0.044, deepest)
            self.assertLess(deepest["upper arm at her side"][0], 0.038, deepest)

    def test_no_arm_goes_into_sunbringers_chest_and_hands_that_meet_still_meet(self):
        self.assert_no_arm_goes_into_the_chest_and_hands_still_meet("Sunbringer")

    def test_no_arm_goes_into_lindvernes_chest_and_hands_that_meet_still_meet(self):
        self.assert_no_arm_goes_into_the_chest_and_hands_still_meet("Lindverne")

    def test_their_chest_goes_along_by_its_own_bones_and_no_further_than_in_their_own_clips(self):
        """Sunna has none of these bones, so they stayed still: the chest was as stiff as a statue's."""
        def turn_of(q, built):
            """As the line it is about, as long as it is far in degrees, as seen from how the bone was built."""
            x, y, z, w = measured.both((-built[0], -built[1], -built[2], built[3]), q)
            sine = math.hypot(x, y, z)
            far = math.degrees(2 * math.atan2(sine, abs(w))) * (1 if w >= 0 else -1) / (sine or 1)
            return x * far, y * far, z * far
        for where, data, dance in self.in_both_outfits():
            chest = [i for i, (name, _, _) in enumerate(data.bones) if re.search("_Chest_Cj_0[1-4]$", name)]
            self.assertEqual(len(chest), 8)
            round_after = round(dance["length"] * dance["rate"])

            def keys(clip, bone, frames):
                built = data.bones[bone][2]
                for frame in frames:
                    place, turn, size = (data.key(clip, moves, bone, frame, 4 if moves == 1 else 3) or built[slice(*part)] for moves, part in enumerate(((0, 3), (3, 7), (7, 10))))
                    yield [a - b for a, b in zip(place, built)], turn_of(turn, built[3:7]), size
            clips = [clip for clip in data.clips if clip["frames"] and clip is not dance]
            swings = {}
            for bone in chest:
                name = f"{where}: {data.bones[bone][0]}"
                own = [key for clip in clips for key in keys(clip, bone, range(clip["frames"]))]
                hers = list(keys(dance, bone, [frame % round_after for frame in range(round_after + 2)]))
                for what, slack in ((0, 1e-5), (1, 0.05), (2, 1e-4)):
                    for axis in range(3):
                        there, here = ([key[what][axis] for key in film] for film in (own, hers))
                        self.assertGreaterEqual(min(here), min(there) - slack, name)
                        self.assertLessEqual(max(here), max(there) + slack, name)
                # Nothing of it flickers, nor jumps where the dance begins again: from one frame to the next, and by how much more or less than the time before. As she runs it is as much.
                for what, step, jerk in ((0, 0.025, 0.016), (1, 8, 3.5), (2, 0.2, 0.15)):
                    steps = [[b - a for a, b in zip(was[what], now_is[what])] for was, now_is in zip(hers, hers[1:])]
                    self.assertLess(max(math.hypot(*one) for one in steps), step, name)
                    self.assertLess(max(math.dist(a, b) for a, b in zip(steps, steps[1:])), jerk, name)
                if name.endswith("_01"):
                    for clip in (dance, *(next(clip for clip in clips if clip["name"].endswith(f"_MC_{pace}_Loop")) for pace in ("Walk", "Run"))):
                        turns = [turn for _, turn, _ in keys(clip, bone, range(min(clip["frames"], round_after)))]
                        middle = [statistics.mean(each) for each in zip(*turns)]
                        swings.setdefault(clip["name"].split("_Ani_")[1], []).append(statistics.mean(math.dist(turn, middle) for turn in turns))
                    # It comes to rest when she does: in the half second in which she moves least it does so too, at less than half of what it does all along.
                    spine, = (i for i, (other, _, _) in enumerate(data.bones) if other.endswith(" Spine2"))
                    body = [measured.places(data, dance, frame, [spine])[spine] for frame in range(round_after)]
                    calm = min(range(round_after - 30), key=lambda f: sum(math.dist(a, b) for a, b in zip(body[f:f + 30], body[f + 1:f + 31])))
                    steps = [math.dist(a[1], b[1]) for a, b in zip(hers, hers[1:])]
                    self.assertLess(statistics.mean(steps[calm + 10:calm + 30]), statistics.mean(steps) / 2, name)
            danced, walked, ran = (statistics.mean(each) for each in swings.values())
            self.assertTrue(walked < danced < ran * 1.1, (where, swings))

    def test_their_chest_keeps_its_shape_where_an_arm_is_against_it(self):
        """The owner saw Sunbringer's chest pressed flat and creased where both her arms squeeze it (#60): each of its bones was pushed out of an arm's way by itself, by up to 7 cm, and made
        narrower. In their own clips it keeps its shape for an arm, which sinks into its side. So in the dance no bone of it is made wider or narrower, and the four of a side go together:
        each is where the turn of the first puts it, by the measure of their own clips, but for how far the side is set back as one piece for a forearm that lies across it. That is 2 cm at
        most: so far is a bone of theirs from where it is as she stands, in their own clips with an arm against her. Where both her upper arms squeeze it, from 3.0 to 3.3 and from 4.1 to 4.3
        seconds, it is set back by nothing: there it was pressed flat."""
        def about(q, built):
            """A turn as the line it is about, as long as it is far in radians, as seen from how the bone was built."""
            x, y, z, w = measured.both((-built[0], -built[1], -built[2], built[3]), q)
            sine = math.hypot(x, y, z)
            far = 2 * math.atan2(sine, abs(w)) * (1 if w >= 0 else -1) / (sine or 1)
            return x * far, y * far, z * far
        for where, data, dance in self.in_both_outfits():
            round_after = round(dance["length"] * dance["rate"])
            clips = [clip for clip in data.clips if clip["frames"] > 1 and clip is not dance]
            for side in "LR":
                bones = [next(i for i, (name, _, _) in enumerate(data.bones) if name.endswith(f"_{side}_Chest_Cj_0{k}")) for k in (1, 2, 3, 4)]
                built = [data.bones[bone][2] for bone in bones]

                def film(clip, frames):
                    """How far the first is turned about its y and its z, and where each is from where it was built."""
                    for frame in frames:
                        _, y, z = about(data.key(clip, 1, bones[0], frame, 4) or built[0][3:7], built[0][3:7])
                        yield y, z, [[a - b for a, b in zip(data.key(clip, 0, bone, frame, 3) or one[:3], one)] for bone, one in zip(bones, built)]
                # The measure: by how much each goes with the first one's turn, over all of their own clips that turn it.
                own = [key for keys in (list(film(clip, range(clip["frames"]))) for clip in clips) if len({key[:2] for key in keys}) > 1 for key in keys]
                self.assertGreater(len(own), 5000, where)
                yy, yz, zz = (sum(key[i] * key[j] for key in own) for i, j in ((0, 0), (0, 1), (1, 1)))
                whole = yy * zz - yz * yz
                hers, back = list(film(dance, range(round_after))), []  # of each bone, how far it is from where that turn puts it, frame by frame
                for k in range(4):
                    by = []
                    for axis in range(3):
                        with_y, with_z = (sum(key[i] * key[2][k][axis] for key in own) for i in (0, 1))
                        by.append(((with_y * zz - with_z * yz) / whole, (with_z * yy - with_y * yz) / whole))
                    back.append([[place[k][axis] - by[axis][0] * y - by[axis][1] * z for axis in range(3)] for y, z, place in hers])
                    sizes = {tuple(round(x, 4) for x in data.key(dance, 2, bones[k], frame, 3) or (1, 1, 1)) for frame in range(round_after)}
                    self.assertEqual(sizes, {(1, 1, 1)}, f"{where}: {data.bones[bones[k]][0]}")
                furthest = max((math.hypot(*one), frame) for frame, one in enumerate(back[0]))
                self.assertLess(furthest[0], 0.021, f"{where}, {side}, frame {furthest[1]}")
                apart = max((math.dist(one, first), frame, k) for k in (1, 2, 3) for frame, (one, first) in enumerate(zip(back[k], back[0])))
                self.assertLess(apart[0], 0.001, f"{where}, {side}: frame {apart[1]}, bone {apart[2] + 1}")
                squeezed = max((math.hypot(*back[0][frame]), frame) for frame in (*range(180, 200), *range(246, 260)))
                self.assertLess(squeezed[0], 0.001, f"{where}, {side}, frame {squeezed[1]}")

    def test_a_side_of_their_chest_turns_inwards_for_an_upper_arm_and_no_further_than_the_owner_chose(self):
        """The owner saw Sunbringer's upper arms go into a chest that did nothing for them, and accepted this (#60): the bone that the four of a side hang on turns towards her other side about a
        line that stands upright in her, by 15 degrees at most. It is as far as that at some moment for each, and for Sunbringer where both arms squeeze her, at 3.2 and 4.2 seconds; and for a
        good part of the dance it is not turned at all."""
        for where, data, dance in self.in_both_outfits():
            base = {side: next(i for i, (name, _, _) in enumerate(data.bones) if re.search(f"^Skn_.*{side}_Chest$", name)) for side in "LR"}
            self.assertEqual(data.bones[base["L"]][1], data.bones[base["R"]][1], where)
            for side, other in ("LR", "RL"):
                built = data.bones[base[side]][2]
                ahead = next(one for name, _, one in data.bones if name.endswith(f"_{side}_Chest_Cj_02"))[:3]  # the one straight before it
                across = [b - a for a, b in zip(built, data.bones[base[other]][2][:3])]
                far, inwards = [], []
                for frame in range(round(dance["length"] * dance["rate"])):
                    self.assertLess(math.dist((data.key(dance, 0, base[side], frame, 3) or built)[:3], built[:3]), 1e-5, (where, side, frame))
                    x, y, z, w = measured.both(data.key(dance, 1, base[side], frame, 4) or built[3:7], (-built[3], -built[4], -built[5], built[6]))
                    far.append(math.degrees(2 * math.atan2(math.hypot(x, y, z), abs(w))))
                    if far[-1] > 1:
                        self.assertLess(abs(z), 0.01 * math.hypot(x, y, z), (where, side, frame))  # she does not nod or lean by it
                        now, was = (measured.turned(q, ahead) for q in (measured.both((x, y, z, w), built[3:7]), built[3:7]))
                        inwards.append(sum((a - b) * c for a, b, c in zip(now, was, across)))
                self.assertLess(max(far), 15.01, (where, side))
                self.assertGreater(min([max(far)] + [far[frame] for frame in (192, 252) if where.startswith("Sunbringer")]), 14, (where, side))
                self.assertGreater(sum(one < 0.05 for one in far), len(far) / 4, (where, side))
                self.assertLess(max(abs(b - a) for a, b in zip(far, far[1:] + far[:1])), 2.6, (where, side))  # degrees from frame to frame
                self.assertGreater(min(inwards), 0, (where, side))

    def test_sunbringers_long_hair_bends_as_in_her_own_clips_and_comes_down_again(self):
        """It swung as one stiff piece: against one another its pieces turned less than half as far as when she only walks."""
        def swing(keys):
            """How far they are from the middle of them all, on the mean, in degrees."""
            near = [[x if sum(a * b for a, b in zip(key, keys[0])) >= 0 else -x for x in key] for key in keys]
            middle = [sum(each) for each in zip(*near)]
            long = math.hypot(*middle)
            return statistics.mean(math.degrees(2 * math.acos(min(1, abs(sum(a * b for a, b in zip(key, middle)) / long)))) for key in keys)
        for where, data, dance in self.in_both_outfits():
            if not where.startswith("Sunbringer"):
                continue
            walks, runs = (next(clip for clip in data.clips if clip["frames"] and clip["name"].endswith(f"_MC_{pace}_Loop")) for pace in ("Walk", "Run"))
            hair = [i for i, (name, _, _) in enumerate(data.bones) if re.search(measured.LONG_HAIR, name)]
            above = {i: data.bones[i][1] for i in hair}
            pieces, tips = [i for i in hair if above[i] in hair], [i for i in hair if i not in above.values()]
            self.assertEqual((len(hair), len(pieces), len(tips)), (29, 26, 12))
            head, hips = (next(i for i, (name, _, _) in enumerate(data.bones) if name.endswith(ending)) for ending in (" Head", " Pelvis"))

            def film(clip):
                """At each frame, and at two more where it goes round: where each tip is as seen from her head, how far it is from hanging straight down there, in degrees, and where it is as seen from her hips."""
                last = round(clip["length"] * clip["rate"])
                for frame in range(last + 2):
                    at = measured.stands(data, clip, frame % last, [*tips, *hair, head, hips])
                    seen = {}
                    for tip in tips:
                        first = tip
                        while first in pieces:
                            first = above[first]
                        end = [a + b for a, b in zip(at[tip][0], measured.turned(at[tip][1], (-0.16, 0, 0)))]
                        way = [a - b for a, b in zip(end, at[first][0])]
                        seen[tip] = end[1] - at[head][0][1], math.degrees(math.acos(-way[1] / math.hypot(*way))), [a - b for a, b in zip(end, at[hips][0])]
                    yield seen

            def bends(clip):
                last = round(clip["length"] * clip["rate"])
                return statistics.mean(swing([data.key(clip, 1, bone, frame, 4) for frame in range(last)]) for bone in pieces)

            def jerk(film):
                """The most that a tip's way in one frame differs from that in the one before, in metres."""
                return max(math.dist([b - a for a, b in zip(one[tip][2], two[tip][2])], [b - a for a, b in zip(two[tip][2], three[tip][2])]) for one, two, three in zip(film, film[1:], film[2:]) for tip in tips)
            walked, ran, danced = map(bends, (walks, runs, dance))
            self.assertTrue(walked <= danced <= ran, (where, walked, danced, ran))

            def recoils(clip):
                """How fast the pieces turn against one another, on the mean, in degrees a second."""
                last = round(clip["length"] * clip["rate"])
                keys = [[data.key(clip, 1, bone, frame, 4) for frame in range(last)] for bone in pieces]
                return statistics.mean(math.degrees(2 * math.acos(min(1, abs(sum(a * b for a, b in zip(*two)))))) for each in keys for two in zip(each, each[1:])) * clip["rate"]
            # It swings on, faster than as she walks (113 a second on the mean) and not as fast as when she comes to rest after her attacks (225) or runs (312). As one stiff piece it was 66.
            walked, danced, ran = map(recoils, (walks, dance, runs))
            self.assertTrue(walked * 1.2 < danced < ran, (where, walked, danced, ran))
            ran, danced = list(film(runs)), list(film(dance))
            # Her head begins at that bone, and is a quarter of a metre high. As she sprints they come to 18 centimetres.
            highest = max((seen[tip][0], frame, data.bones[tip][0]) for frame, seen in enumerate(danced) for tip in tips)
            self.assertLess(highest[0], 0.16, (where, highest))
            self.assertLess(jerk(danced), jerk(ran), where)
            # The locks swing together. The one down the middle of her back went half as fast again as the others, and passed through them.
            speeds = {tip: [math.dist(was[tip][2], now_is[tip][2]) for was, now_is in zip(danced, danced[1:])] for tip in tips}
            middle, = (tip for tip in tips if data.bones[tip][0] == "Ctr_B_Hair_D_C_04")
            others = statistics.mean(statistics.mean(speeds[tip]) for tip in tips if tip != middle)
            self.assertLess(abs(statistics.mean(speeds[middle]) / others - 1), 0.25, where)
            for tip in tips:  # as she stands or walks they are up to 48 degrees from it, over her back and the cape
                off = [seen[tip][1] for seen in danced]
                self.assertLess(max(min(off[i:i + 90]) for i in range(len(off) - 90)), 48, f"{where}: {data.bones[tip][0]}")

    def assert_no_lock_goes_into_her(self, outfit):
        """At no frame. The game's settings name no body for it; as it was it went 4 cm into a shoulder or an arm. In Moonlit one lock at her back is up to 2.3 cm in her for five frames at
        9.65 seconds, since her chest and elbows go another way there (#60); it was not to be seen from any of three sides, and the owner accepted it."""
        (data, dance), = ((data, dance) for where, data, dance in self.in_both_outfits() if where == f"Sunbringer in {outfit}")
        hair = measured.LongHair(data)
        self.assertGreater(min(len(hair.arms), len(hair.outer)), 2000)
        walks = next(clip for clip in data.clips if clip["frames"] and clip["name"].endswith("_MC_Walk_Loop"))
        walked = [max((deep for deep, _ in hair.deepest(walks, frame).values()), default=0) for frame in range(0, walks["frames"], 10)]
        self.assertEqual(max(walked), 0)
        deepest = max((deep, f"frame {frame}") for frame in range(round(dance["length"] * dance["rate"])) for deep, _ in [*hair.deepest(dance, frame).values(), (0, "")])
        self.assertLess(deepest[0], 0.024 if outfit == "Moonlit" else 0.01, deepest)

    def test_no_lock_of_sunbringers_long_hair_goes_into_her(self):
        self.assert_no_lock_goes_into_her("Default")

    def test_no_lock_of_sunbringers_long_hair_goes_into_her_in_moonlit(self):
        self.assert_no_lock_goes_into_her("Moonlit")

    def test_no_lock_of_sunbringers_long_hair_goes_through_her_cape(self):
        """At no frame. The game's settings have it lie on the cape; as it was it went right through."""
        for where, data, dance in self.in_both_outfits():
            if not where.startswith("Sunbringer"):
                continue
            cape = measured.BehindCape(data)
            self.assertEqual(len(cape.faces) > 1000, where.endswith("Default"))  # in Moonlit she has none
            if cape.faces:
                walks = next(clip for clip in data.clips if clip["frames"] and clip["name"].endswith("_MC_Walk_Loop"))
                walked = max(cape.deepest(walks, frame) for frame in range(0, walks["frames"], 5))
                through = max((cape.deepest(dance, frame), f"frame {frame}") for frame in range(round(dance["length"] * dance["rate"])))
                self.assertLess(through[0], walked + 0.001, (where, through))

    def test_all_that_hangs_on_them_goes_along_and_nothing_jumps_or_goes_into_the_floor(self):
        for who, (file, come) in self.WHO.items():
            data = measured.Data(OWN / file)
            dance = next(clip for clip in data.clips if clip["name"].endswith("_Dancing01_Loop"))
            hang = [i for i, (name, _, _) in enumerate(data.bones) if re.search("_(Hair|HairA|HairB|HairAcc|Cape|Skirt|String|Bow|Collar)_", name)]
            still = {data.bones[i][0] for i in hang if dance["tracks"].get((1, i), (0, 0))[1] < 2}
            self.assertGreater(len(hang), 130)
            self.assertEqual(still, self.NOT_KEYED[who])
            keyed = {data.bones[i][0] for i in hang} - still
            for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
                self.after(f"{come}{wear}press 1\nwait 12.65\n" + "".join(f"report {i}.txt\nwait 0.0166667\n" for i in range(745)))
                film = [self.report(f"{i}.txt") for i in range(745)]
                hips = [of_the_body(report, "Pelvis") for report in film]
                ends = [name for name in film[0] if name.startswith("end of ") and name[7:] in keyed]
                self.assertGreater(len(ends), 20)
                for name in ends:
                    at = [[float(x) for x in report[name].split()] for report in film]
                    self.assertGreater(min(place[1] for place in at), -0.02, f"{outfit}: {name}")
                    # As seen from her hips. A corner of the cape whips round at 12 metres a second as she turns, but it takes a quarter of a second to get so fast.
                    seen = [[a - b for a, b in zip(place, hip)] for place, hip in zip(at, hips)]
                    steps = [[b - a for a, b in zip(was, now_is)] for was, now_is in zip(seen, seen[1:])]
                    self.assertLess(max(math.dist(a, b) for a, b in zip(steps, steps[1:])), 0.07, f"{outfit}: {name}")


@unittest.skipUnless(all((OWN / name).exists() for name in ("Sunna.character", "Sunbringer.Lindverne.form")), "there is no game data of Lindverne and of Sunna here")
class LindvernesEyes(InHerRoom):
    """How Lindverne's lids go in Sunna's dance (docs/adr/0006), in both her outfits: as in her own happy face and her own Happy mood, and not as Sunna's clip has Sunna's."""

    def setUp(self):
        super().setUp()
        default = measured.Data(OWN / "Sunbringer.Lindverne.form")
        self.outfits = {"Default": default, "Moonlit": measured.Data(OWN / "Sunbringer.Lindverne.Moonlit.outfit", default)}
        self.sunna = measured.Data(OWN / "Sunna.character")

    @staticmethod
    def clip(data, ends, use=None):
        return next(clip for clip in data.clips if clip["name"].endswith(ends) and clip["frames"] and use in (None, clip["use"]))

    @staticmethod
    def faces(data, clip, frames=None):
        """How much of each shape of her face there is, frame by frame, as the game holds it: from 0 to 1."""
        return [{name: min(max((data.key(clip, 3, i, frame, 1) or (0,))[0], 0), 1) for i, name in enumerate(data.shapes)} for frame in (range(clip["frames"]) if frames is None else frames)]

    def test_her_lower_lids_are_never_further_up_in_the_dance_than_in_her_own_happy_face(self):
        """Sunna's clip pushes Sunna's lower lids up all through it, and nearly all the way for eleven of its twelve seconds: the owner saw that on Lindverne's open eyes. Her own
        happy face has nothing of that shape, and lifts their middle a little. Of what is one shape for both eyes, the dance has no more than her happy face, at any frame, but
        for what her Happy mood itself shuts and opens her eyes by."""
        theirs = self.faces(self.sunna, self.clip(self.sunna, "_Dancing01_Loop"))
        self.assertGreater(min(face["Fac_Eye_LowlidUp"] for face in theirs), 0.5)
        self.assertGreater(sum(face["Fac_Eye_LowlidUp"] > 0.9 for face in theirs), 650)
        for outfit, data in self.outfits.items():
            happy, = self.faces(data, self.clip(data, "_Gal_Facial_Happy", use=4), [0])
            self.assertEqual((happy["Fac_Eye_LowlidUp"], round(happy["Fac_Eye_MidUp"], 2), happy["Fac_Eye_Sad"], happy["Fac_Eye_HalfClose"]), (0, 0.34, 0, 0))
            film = self.faces(data, self.clip(data, "_Dancing01_Loop"))
            for name in ("Fac_Eye_LowlidUp", "Fac_Eye_MidUp", "Fac_Eye_Sad", "Fac_Eye_HalfClose"):
                most = max((face[name], frame) for frame, face in enumerate(film))
                self.assertLess(most[0], happy[name] + 0.001, f"{outfit}: {name} at frame {most[1]}")
            for frame in (100, 440, 650):  # far from where her eyes shut: there she has of them what Sunna has, up to what her happy face has
                self.assertGreater(theirs[frame]["Fac_Eye_MidUp"], 0.4)
                self.assertAlmostEqual(film[frame]["Fac_Eye_MidUp"], happy["Fac_Eye_MidUp"], delta=0.001, msg=f"{outfit}, frame {frame}")

    # Read off Sunna's clip: the frames at which neither of her eyes is on its way to be shut or back, nor within the fifth of a second before that and the two fifths after it
    # that Lindverne's mood takes.
    OPEN = [*range(0, 15), *range(77, 149), *range(404, 455), *range(494, 523), *range(605, 700)]

    def test_with_her_eyes_open_her_lids_are_sunnas_but_for_what_her_happy_face_has_less_of(self):
        """Away from where the dance shuts her eyes. Each eye's own two shapes are as in Sunna's clip, frame by frame: also where Sunna lowers her lids by half and does not shut
        them, at 1.9 and 2.2 s. What is one shape for both eyes is Sunna's too, up to what her happy face has of it; and nothing of her mood's way is there."""
        theirs = self.faces(self.sunna, self.clip(self.sunna, "_Dancing01_Loop"))
        self.assertGreater(min(max(theirs[frame][f"Fac_Eye_{eye}_Wink"] for frame in range(107, 137) if frame in self.OPEN) for eye in "LR"), 0.4)
        for outfit, data in self.outfits.items():
            happy, = self.faces(data, self.clip(data, "_Gal_Facial_Happy", use=4), [0])
            film = self.faces(data, self.clip(data, "_Dancing01_Loop"))
            for frame in self.OPEN:
                for name in (name for name in data.shapes if name.startswith("Fac_Eye_")):
                    sunnas = theirs[frame].get(name, 0)
                    wanted = sunnas if name.startswith(("Fac_Eye_L_", "Fac_Eye_R_")) else min(sunnas, happy[name])
                    self.assertAlmostEqual(film[frame][name], wanted, delta=0.001, msg=f"{outfit}, frame {frame}: {name}")

    # Read off her own Happy mood, frame by frame at 60 a second. In the clip by which it begins nothing of her eyes moves until frame 13; they are widest at 17, as good as shut at 25,
    # and rest from 34. In the one by which it ends they are still shut at 12, widest again at 23, and rest from 36.
    WIDEST, SHUT, RESTS, LEAVES, WIDE_AGAIN, OVER = 17, 25, 34, 12, 23, 36
    # Read off Sunna's clip: the first and the last frame at which both her eyes are as good as shut, each time. The first four last longer than her mood takes to come to rest.
    LONG, SHORT = [(37, 52), (161, 172), (279, 322), (359, 379)], [(209, 211), (467, 469), (712, 714)]

    def test_wherever_the_dance_shuts_both_her_eyes_her_lids_go_by_the_frames_of_her_own_happy_mood(self):
        """They are shut when Sunna's are, and begin to open when Sunna's do. On the way there each frame is one of the clip by which her mood begins, and on the way back one of the clip
        by which it ends, as fast as there, whatever time Sunna takes. From where her mood has her eyes widest to where it has them widest again, nothing of her lids is there that her mood
        does not move them by: the straight way from open to shut, which Sunna's clip goes, narrows her eyes to a crescent."""
        def apart(face, other, lids):
            return max((abs(face[name] - other[name]), name) for name in lids)
        for outfit, data in self.outfits.items():
            first, lasts, last = (self.faces(data, self.clip(data, f"_Gal_Happy_{part}")) for part in ("Start", "Loop", "End"))
            film = self.faces(data, self.clip(data, "_Dancing01_Loop"))
            lids = [name for name in data.shapes if name.startswith("Fac_Eye_")]
            own = {name for name in lids if any(face[name] > 0.001 for face in first + last)}
            self.assertEqual(own, {f"Fac_Eye_{name}" for name in ("L_Wink", "R_Wink", "L_Open", "R_Open", "Angry", "MidDown", "Close")})
            self.assertLess(apart(first[13], first[0], lids)[0], 0.001)
            self.assertGreater(min(first[self.SHUT][f"Fac_Eye_{eye}_Wink"] for eye in "LR"), 0.9)
            for shut_at, opens_at in self.LONG + self.SHORT:
                where = f"{outfit}, shut from {shut_at} to {opens_at}"
                for frame in range(self.WIDEST, self.SHUT + 1):
                    self.assertLess(apart(film[shut_at + frame - self.SHUT], first[frame], lids)[0], 0.005, f"{where}: frame {frame} of the way there")
                for frame in range(shut_at + self.WIDEST - self.SHUT, opens_at + self.WIDE_AGAIN - self.LEAVES + 1):
                    self.assertEqual({name for name in lids if film[frame][name] > 0.001} - own, set(), f"{where}: frame {frame}")
            for shut_at, opens_at in self.LONG:
                where = f"{outfit}, shut from {shut_at} to {opens_at}"
                for frame in range(self.SHUT, self.RESTS + 1):
                    self.assertLess(apart(film[shut_at + frame - self.SHUT], first[frame], lids)[0], 0.005, f"{where}: frame {frame} as it comes to rest")
                for frame in range(shut_at + self.RESTS - self.SHUT, opens_at + 1):
                    self.assertLess(apart(film[frame], lasts[len(lasts) // 2], lids)[0], 0.005, f"{where}: frame {frame}")
                for frame in range(self.LEAVES, self.WIDE_AGAIN + 1):
                    self.assertLess(apart(film[opens_at + frame - self.LEAVES], last[frame], lids)[0], 0.005, f"{where}: frame {frame} of the way back")
            # Shut for a moment only, her mood has not come to rest when Sunna's eyes open again: of the twelfth that her lids go further than they stay, what is left goes on top of the way back.
            for shut_at, opens_at in self.SHORT:
                for frame in range(self.LEAVES, self.WIDE_AGAIN + 1):
                    self.assertLess(apart(film[opens_at + frame - self.LEAVES], last[frame], lids)[0], 0.09, f"{outfit}, shut from {shut_at} to {opens_at}: frame {frame} of the way back")
                self.assertGreater(max(film[frame]["Fac_Eye_Close"] for frame in range(opens_at, opens_at + 12)), 0.8, outfit)  # the blink that her mood opens them through
            # From 9.07 s both are shut. The right one stays so until 9.67, while the left opens after 9.2 and is shut again from 9.63: they go there together, and come back together.
            for frame in range(self.WIDEST, self.SHUT + 1):
                self.assertLess(apart(film[544 + frame - self.SHUT], first[frame], lids)[0], 0.005, f"{outfit}, shut from 544: frame {frame} of the way there")
            for frame in (*range(544, 553), *range(578, 581)):
                self.assertGreater(min(film[frame][f"Fac_Eye_{eye}_Wink"] for eye in "LR"), 0.9, f"{outfit}, frame {frame}")
            for frame in range(553, 581):
                self.assertAlmostEqual(film[frame]["Fac_Eye_R_Wink"], lasts[len(lasts) // 2]["Fac_Eye_R_Wink"], delta=0.005, msg=f"{outfit}, frame {frame}")
            for frame in range(self.LEAVES, self.WIDE_AGAIN + 1):
                self.assertLess(apart(film[580 + frame - self.LEAVES], last[frame], lids)[0], 0.09, f"{outfit}, shut until 580: frame {frame} of the way back")

    def test_a_wink_is_still_a_wink_and_the_eye_that_stays_open_does_not_blink_with_it(self):
        """At 4.15 s Sunna winks with her left eye. At 9.2 s she keeps her right one shut while the left opens, and shuts again at 9.6 s. What her mood shuts and opens both eyes by is one
        shape for both, the blink it opens them through among it, and would shut the other eye as well. So one eye alone goes by its own wink shape, as fast as in her mood."""
        for outfit, data in self.outfits.items():
            first, last, film = (self.faces(data, self.clip(data, ends)) for ends in ("_Gal_Happy_Start", "_Gal_Happy_End", "_Dancing01_Loop"))
            for frame, shut, is_open in ((249, "L", "R"), (565, "R", "L"), (572, "R", "L")):
                self.assertGreater(film[frame][f"Fac_Eye_{shut}_Wink"], 0.9, f"{outfit}, frame {frame}")
                self.assertLess(film[frame][f"Fac_Eye_{is_open}_Wink"], 0.15, f"{outfit}, frame {frame}")
            for frame in (*range(236, 267), *range(553, 578)):  # from where the left eye sets out until both set out again; and while the right is shut and the left is not
                self.assertEqual(max(film[frame][f"Fac_Eye_{name}"] for name in ("Close", "Angry", "MidDown")), 0, f"{outfit}, frame {frame}")
            for frame in range(21, self.SHUT + 1):
                self.assertAlmostEqual(film[248 + frame - self.SHUT]["Fac_Eye_L_Wink"], first[frame]["Fac_Eye_L_Wink"], delta=0.005, msg=f"{outfit}: frame {frame} of the way there")
            for frame in range(self.LEAVES, self.WIDE_AGAIN + 1):  # shut for a moment only: what her mood had left to settle goes on top, as where both are shut
                self.assertAlmostEqual(film[252 + frame - self.LEAVES]["Fac_Eye_L_Wink"], last[frame]["Fac_Eye_L_Wink"], delta=0.09, msg=f"{outfit}: frame {frame} of the way back")

    def test_her_happy_face_with_eyes_shut_has_her_lids_as_her_happy_mood_has_them(self):
        """The face on J, which the owner chose (docs/adr/0002). What her eyes do in it is that of the middle of her Happy mood: no wink shape all the way, and her lower lids not lifted.
        Her brows and her mouth are her happy face's."""
        for outfit, data in self.outfits.items():
            happy, = self.faces(data, self.clip(data, "_Gal_Facial_Happy", use=4), [0])
            lasts, worn = self.faces(data, self.clip(data, "_Gal_Happy_Loop")), self.faces(data, self.clip(data, "_Gal_Facial_Happy_EyesShut"))
            self.assertEqual([round(lasts[len(lasts) // 2][name], 2) for name in ("Fac_Eye_L_Wink", "Fac_Eye_R_Wink", "Fac_Eye_MidUp")], [0.92, 0.92, 0])
            self.assertEqual((round(happy["Fac_Eye_MidUp"], 2), round(happy["Fac_Mth_L_Up"], 2)), (0.34, 1))
            for face in worn:
                for name in data.shapes:
                    as_in = lasts[len(lasts) // 2] if name.startswith("Fac_Eye_") else happy
                    self.assertAlmostEqual(face[name], as_in[name], delta=0.0005, msg=f"{outfit}: {name}")

    def lids(self, script, frames):
        """How much of each shape of her eyes is seen in the viewer, at each 60th of a second after a script, once she is Lindverne; and all of the last report."""
        report = self.after("press Form\nwait 5\n" + script + "".join(f"report {i}.txt\nwait 0.0166667\n" for i in range(frames)))
        film = [self.report(f"{i}.txt") for i in range(frames)]
        return [{name.split()[-1]: float(value) for name, value in one.items() if name.startswith("shape ") and "_Face Fac_" in name} for one in film], report

    def test_that_face_comes_as_her_happy_mood_shuts_her_eyes_and_goes_as_it_opens_them(self):
        """In the viewer, as she stands. With J her lids go as from where the clip by which her mood begins first moves them, frame 13: her eyes are still open after a tenth of a second,
        and shut after a fifth. Taken off again, or as Y has her idle face come, they go as from frame 12 of the clip by which her mood ends, where they begin to open: through a blink, in
        two fifths of a second. Before, a face came and went the straight way within a fifth, and her eyes sprang open."""
        data = self.outfits["Default"]
        first, last = (self.faces(data, self.clip(data, f"_Gal_Happy_{part}")) for part in ("Start", "End"))
        eyes = [name for name in data.shapes if name.startswith("Fac_Eye_")]
        film, _ = self.lids("press J\n", 30)
        self.assertLess(film[6]["Fac_Eye_L_Wink"], 0.05)
        self.assertEqual(max(face["Fac_Eye_L_Wink"] > 0.8 for face in film[:12]), False)
        for frame in range(12, 30):  # from a fifth of a second on all of the face is there
            as_in = first[min(13 + frame, self.RESTS)]
            self.assertLess(max(abs(film[frame][name] - as_in[name]) for name in eyes), 0.005, f"frame {frame} after J")
        for then, face_then in (("press Y\n", "Gal_Facial_Idle"), ("press J\n", "that of the clip")):
            with self.subTest(then=then):
                film, at_last = self.lids("press J\nwait 1\n" + then, 40)
                self.assertTrue(at_last["expression"].endswith(face_then))
                for frame in range(13):  # until what comes next begins to take her lids over
                    self.assertLess(max(abs(film[frame][name] - last[self.LEAVES + frame][name]) for name in eyes), 0.005, f"frame {frame} after {then}")
                self.assertGreater(max(face["Fac_Eye_Close"] for face in film), 0.9)
                if then == "press Y\n":
                    for frame in range(13, 40):
                        self.assertEqual([name for name in eyes if film[frame][name] > last[min(self.LEAVES + frame, self.OVER)][name] + 0.005], [], f"frame {frame} after Y")
                    self.assertLess(max(film[-1].values()), 0.001)

    def test_from_a_happy_face_to_her_idle_one_nothing_goes_faster_than_as_her_happy_mood_ends(self):
        """With Y, from the face on J, from her Happy mood on 4 and from a moment of the dance that has her eyes shut for long. Her eyes open through the blink of the clip by
        which her mood ends, and all of her face takes the two fifths of a second that they take there. No shape goes further in a 60th of a second than that same shape does
        in that clip. From J the corners of her mouth do, by up to 18 in a hundred: so much wider than her mood's is the smile of her happy face, which has as long to go."""
        data = self.outfits["Default"]
        last = self.faces(data, self.clip(data, "_Gal_Happy_End"))
        fastest = {name: max(abs(now_is[name] - was[name]) for was, now_is in zip(last, last[1:])) for name in data.shapes}
        self.assertEqual([round(fastest[name], 2) for name in ("Fac_Eye_Close", "Fac_Mth_L_Up", "Fac_Ebr_L_Down")], [0.25, 0.05, 0.09])
        for happy in ("press J\nwait 1\n", "press 4\nwait 1.5\n", "press 1\nwait 17.4\n"):
            with self.subTest(happy=happy):
                film, at_last = self.lids(happy + "press Y\n", 45)
                self.assertTrue(at_last["expression"].endswith("Gal_Facial_Idle"))
                self.assertGreater(min(film[0][f"Fac_Eye_{eye}_Wink"] for eye in "LR"), 0.9)
                for name in film[0]:
                    wider = max(film[0][name] / last[0][name], 1) if last[0][name] > 0.01 else 1
                    step = max(abs(now_is[name] - was[name]) for was, now_is in zip(film, film[1:]))
                    self.assertLess(step, fastest[name] * wider + 0.002, name)
                    self.assertLess(wider, 1.2, name)
                self.assertGreater(max(face["Fac_Eye_Close"] for face in film), 0.9)
                self.assertGreater(film[12]["Fac_Mth_L_Up"], 0.4)  # after a fifth of a second half of her smile is still there
                self.assertLess(max(film[-1].values()), 0.001)


if __name__ == "__main__":
    unittest.main()
