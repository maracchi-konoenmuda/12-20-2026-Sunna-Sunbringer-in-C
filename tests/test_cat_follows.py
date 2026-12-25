"""The cat goes along with her once she has called it: back to her side after an attack, beside her as she moves, and about her while she stands. Both are made up, as
in test_cat.py: in a fight she jogs at 2 m a second. The cat walks at 1 m a second and runs at 3, and its rules have the numbers that ticket #22 has from the game."""

import math
import random
import time
import unittest

import test_cat
from hidden_run import HiddenRun
from made_up import AT, OTHER, POSITION, RUNS, STANDS, TOO_FAR, WALKS, WAY, bends, call, cat, clip, track, way
from test_cat import WithACat, the_cat

IDLE, LEAP, POUNCE, COMING_IN, WALK, RUN, AFTER, BACK, AT_ONCE = range(9)
STATES = [("Idle", 0), ("Leap", 1), ("Pounce", 2), ("ComingIn", 3), ("Walk", 4), ("Run", 5), ("After", 0), ("Back", 3), ("AtOnce", 3)]
WAYS = [way(LEAP, AT, AFTER, at=1), way(POUNCE, AT, AFTER, at=1.5), way(AFTER, AT, BACK, at=1, beside=1), way(BACK, AT, IDLE, at=0.5, blend=0.2),
        *(way(here, TOO_FAR, AT_ONCE, beside=1) for here in (IDLE, WALK, RUN, AFTER)), way(AT_ONCE, AT, IDLE, at=0.5, blend=0.1),
        way(IDLE, RUNS, RUN, blend=0.25), way(IDLE, WALKS, WALK, blend=0.25), way(WALK, RUNS, RUN, in_step=1, blend=0.1), way(RUN, WALKS, WALK, in_step=1, blend=0.1),
        way(WALK, STANDS, IDLE, blend=0.25), way(RUN, STANDS, IDLE, blend=0.25)]
CALLS = [call("shoot", LEAP, at=2, unseen_from=1, ahead=0.8, into=0.2), call("throw", POUNCE, at=3, unseen_from=2, right=0.5, ahead=1.2, into=0.3)]
MOVES = ("Jog", "Evade_Front", "Evade_Back")
CALLED = "press Special\nwait 1.2\n"  # its leap is over: since then it idles 2.4 m ahead of her
WITH_HER = "press Special\nwait 3.2\n"  # and since 2.7 s it stands at her side, back in its idle clip


def one_that_follows(walks=1, runs=3):
    """It walks at 1.2 m above the ground and runs at 1.4 m."""
    def goes(name, speed, frames, height):
        ways = [speed * frame / 10 for frame in range(frames)]
        return clip(name, OTHER, [track(POSITION, 0, *((0, height, z) for z in ways)), track(WAY, 0, *((0, 0, z) for z in ways))], frames)

    return the_cat([goes("walk", walks, 11, 1.2), goes("run", runs, 6, 1.4)])


STAYS_BESIDE, STAYS_BEHIND = {"around_after": 1000}, {"around_after": 1000, "aside_after": 1000}  # it does not wander, and not even go beside her


class Follows(WithACat):
    def after(self, script="", *options, speeds=(1, 3), follows=None, **more):
        there = cat(one_that_follows(*speeds), CALLS, WAYS, states=STATES, moves=MOVES, **(follows or {}))
        return super().after(script, options, **{"cat": there, **more})

    def film(self, script, seconds, step=1 / 60, **more):
        """What is so after the script, and then every so many seconds."""
        count = round(seconds / step)
        self.after(script + "report 0.txt\n" + "".join(f"wait {step:.6f}\nreport {i + 1}.txt\n" for i in range(count)), **more)
        return [self.report(f"{i}.txt") for i in range(count + 1)]

    def seen_by_her(self, report):
        """How far it is to her right, and how far ahead of her, as she faces."""
        (x, z), turned = self.place(report), math.radians(float(report["facing"].split()[0]))
        its_x, its_z = (float(value) for value in report["cat's place"].split())
        right, ahead = its_x - x, its_z - z
        return right * math.cos(turned) - ahead * math.sin(turned), right * math.sin(turned) + ahead * math.cos(turned)

    def apart(self, report):
        return math.hypot(*self.seen_by_her(report))


class AfterAnAttack(Follows):
    def test_it_waits_a_second_and_then_comes_in_at_her_side(self):
        """The leap ends 0.8 s after it came, at 1.0 s. By its controller it idles there until 2.0 s, and then comes in 1 m to her left and 1 m behind her."""
        waits = self.after("press Special\nwait 1.89\n")
        self.assertEqual((waits["cat"], waits["cat's state"]), ("there", "After"))
        self.assert_near(self.seen_by_her(waits), (0, 2.4))
        self.assertEqual(self.after("press Special\nwait 1.95\n")["cat"], "fading, 0.50 of it is seen")
        there = self.after("press Special\nwait 2.01\n")
        self.assertEqual((there["cat"], there["cat's state"], there["cat's clip"]), ("there", "Back", "coming in"))
        self.assert_near(self.seen_by_her(there), (-1, -1))
        self.assertEqual(self.after("press Special\nwait 2.6\n")["cat's state"], "Idle")

    def test_that_is_her_side_wherever_she_has_got_to(self):
        report = self.after("press Special\nwait 1.1\nhold D\nwait 0.95\n")
        self.assertGreater(math.hypot(*self.place(report)), 0.5)
        x, z = self.seen_by_her(report)
        self.assert_near((x, z), (-1, -1.1), 0.12)

    def test_from_one_place_to_the_other_it_goes_at_once_also_in_slow_motion(self):
        self.after("press Special\nwait 1.8\n" + "wait 0.04\n" * 10 + "press Backspace\n" + "".join(f"wait 0.01\nreport {i}.txt\n" for i in range(38)))
        for i in range(38):
            place = self.seen_by_her(self.report(f"{i}.txt"))
            self.assertLess(min(math.dist(place, at) for at in ((0, 2.4), (-1, -1))), 0.001, (i, place))


    def test_once_her_fight_is_over_it_does_not_come_to_her_any_more(self):
        """At 2.0 s it would be at her side at once, and fades for the 0.1 s before. If the fight is over at 1.95 s, it goes on fading from there, where it is."""
        for ends, moments in ((1.8, (0.05, 0.15, 0.25, 0.45)), (1.95, (0.02, 0.06, 0.15, 0.24))):
            script = f"press Special\nwait {ends}\npress Town\n"
            whole = self.after(script)
            seen = 1 if whole["cat"] == "there" else float(whole["cat"].split()[1])
            self.assertAlmostEqual(seen, 1 if ends < 1.9 else 0.5, delta=0.01)
            for moment in moments:
                report = self.after(script + f"wait {moment}\n")
                self.assertRegex(report["cat"], "^fading, ", (ends, moment))
                self.assertAlmostEqual(float(report["cat"].split()[1]), seen - moment / 0.5, delta=0.011, msg=(ends, moment))
                self.assertEqual((report["cat's state"], report["cat's place"]), ("After", whole["cat's place"]))
            self.assertEqual(self.after(script + "wait 0.55\n")["cat"], "not there")

    def test_too_far_behind_her_it_does_not_come_either(self):
        """A tenth of a second before it would be at her side at once, the fight is over."""
        far = {"speeds": (1, 1.2), "follows": {"too_far": 4}}
        reports = self.film(WITH_HER + "hold W\n", 12, step=1 / 30, **far)
        comes = next(i for i, report in enumerate(reports) if report["cat's state"] == "AtOnce")
        over = self.film(WITH_HER + "hold W\n" + f"wait {1 / 30:.6f}\n" * (comes - 3) + "press Town\n", 0.35, step=0.05, **far)
        self.assertNotIn("AtOnce", {report["cat's state"] for report in over})
        self.assertEqual({report["cat"].split(",")[0] for report in over[1:]}, {"fading"})


class AsSheMoves(Follows):
    def test_a_quarter_of_a_second_later_it_goes_along(self):
        reports = self.film(WITH_HER + "hold W\n", 1, follows=STAYS_BESIDE)
        sets_off = next(i for i, report in enumerate(reports) if report["state"].startswith("Jog"))
        goes = next(i for i, report in enumerate(reports) if report["cat's state"] != "Idle")
        self.assertAlmostEqual((goes - sets_off) / 60, 0.25, delta=0.03)

    def test_it_runs_from_so_far_on_and_walks_nearer(self):
        for report in self.film(WITH_HER + "hold W\nwait 1\n", 9)[1:]:
            apart, state = self.apart(report), report["cat's state"]
            self.assertIn(state, ("Walk", "Run"))
            self.assertTrue(state == "Run" or apart < 3.8, (apart, state))
            self.assertTrue(state == "Walk" or apart > 3.2, (apart, state))

    def test_it_keeps_to_her_side(self):
        """By the game's two curves nothing draws it further to the side or back once it is 2 m to the side."""
        for keys in ("hold W\n", "hold S\n", "hold A\n"):
            report = self.after(WITH_HER + keys + "wait 9\n")
            side, ahead = self.seen_by_her(report)
            self.assertAlmostEqual(abs(side), 2, delta=0.1, msg=keys)
            self.assertLess(self.apart(report), 3.8)

    def test_she_turns_back_and_it_is_beside_her_again(self):
        report = self.after(WITH_HER + "hold W\nwait 5\nlet go W\nhold S\nwait 1\n")
        self.assertLess(self.apart(report), 5)
        side, ahead = self.seen_by_her(self.after(WITH_HER + "hold W\nwait 5\nlet go W\nhold S\nwait 9\n"))
        self.assertAlmostEqual(abs(side), 2, delta=0.1)
        self.assertLess(math.hypot(side, ahead), 3.8)

    def test_it_goes_the_way_that_the_two_curves_say(self):
        """Here they say: always as much to the side as on. So it goes at 45 degrees from the way she faces, away from her."""
        report = self.after(WITH_HER + "hold W\nwait 4\n", follows={**STAYS_BESIDE, "sidewards": bends((0, 1)), "onwards": bends((0, 1))})
        side, _ = self.seen_by_her(report)
        between = (float(report["cat's facing"].split()[0]) - float(report["facing"].split()[0]) + 180) % 360 - 180
        self.assertAlmostEqual(between, 45 if side > 0 else -45, delta=0.5)

    def test_it_comes_round_no_faster_than_it_may(self):
        faces = [float(report["cat's facing"].split()[0]) for report in self.film(WITH_HER + "hold W\nwait 3.2\nlet go W\nhold S\n", 4, 0.08, follows={"at_most": 2})]
        turns = [abs((b - a + 180) % 360 - 180) / 0.08 for a, b in zip(faces, faces[1:])]
        self.assertAlmostEqual(max(turns), math.degrees(2), delta=2)

    def test_an_attack_is_no_going_along(self):
        """In the game only some states of hers count as moving."""
        reports = self.film(WITH_HER + "press Attack\n", 1, follows=STAYS_BESIDE)
        self.assertEqual({report["cat's state"] for report in reports}, {"Idle"})


class ToHer(Follows):
    def test_how_far_away_it_stands_walks_and_runs(self):
        """She jogs away from it at 2 m a second. Standing it sets off at 3 m; walking it breaks into a run at 5.5 m; running it walks again at 4.5 m. Each mixing is over first."""
        reports = self.film(WITH_HER + "hold W\n", 12, follows=STAYS_BEHIND)
        changes = [(a["cat's state"], b["cat's state"], self.apart(b)) for a, b in zip(reports, reports[1:]) if a["cat's state"] != b["cat's state"]]
        self.assertGreater(len(changes), 4)
        wanted = {("Idle", "Walk"): 3, ("Walk", "Run"): 5.5, ("Run", "Walk"): 4.5}
        for before, after, apart in changes:
            self.assertAlmostEqual(apart, wanted[before, after], delta=0.06, msg=(before, after))
        self.assertEqual({change[:2] for change in changes}, set(wanted))

    def test_once_she_stands_it_comes_to_within_2_m(self):
        report = self.after(WITH_HER + "hold W\nwait 8\nlet go W\nwait 8\n", follows=STAYS_BEHIND)
        self.assertEqual(report["cat's state"], "Idle")
        self.assertAlmostEqual(self.apart(report), 2, delta=0.25)
        nearer = self.after(WITH_HER + "hold W\nwait 8\nlet go W\nwait 8\n", follows={**STAYS_BEHIND, "up_to": 2.6})
        self.assertAlmostEqual(self.apart(nearer), 2.6, delta=0.25)

    def test_left_too_far_behind_it_is_at_her_side_at_once(self):
        """It is slower than she is here. From 4 m on it goes on for a second, and is faded as that is over."""
        reports = self.film(WITH_HER + "hold W\n", 12, step=1 / 30, speeds=(1, 1.2), follows={"too_far": 4})
        far = next(i for i, report in enumerate(reports) if self.apart(report) >= 4)
        back = next(i for i, report in enumerate(reports) if report["cat's state"] == "AtOnce")
        self.assertAlmostEqual((back - far) / 30, 1, delta=0.05)
        self.assertRegex(reports[back - 1]["cat"], "^fading, 0")
        self.assertEqual({report["cat"] for report in reports[far:back - 4]}, {"there"})
        side, ahead = self.seen_by_her(reports[back])
        self.assert_near((side, ahead), (-1, -1), 0.1)
        self.assertEqual(sum(a["cat's state"] != "AtOnce" == b["cat's state"] for a, b in zip(reports, reports[1:])), 2)


class AboutHer(Follows):
    def wanders(self, seconds=100, script=WITH_HER, step=0.05, **more):
        """Each time it stands or goes: which, how long, and where it is at the end of that."""
        spells = []
        for report in self.film(script, seconds, step, **more):
            state, place = report["cat's state"], self.seen_by_her(report)
            if spells and spells[-1][0] == state:
                spells[-1][1:] = [spells[-1][1] + step, place]
            else:
                spells.append([state, step, place])
        return spells[2:-1]

    def test_by_turns_it_goes_to_a_place_near_her_and_waits_there(self):
        """It walks at 4 m a second here, so that it gets to each of them: 1 to 3 m from her, and no further round than 100 degrees from ahead of her."""
        spells = self.wanders(speeds=(4, 6))
        self.assertEqual({state for state, _, _ in spells}, {"Idle", "Walk"})
        waits, goes = ([spell for spell in spells if spell[0] == state] for state in ("Idle", "Walk"))
        self.assertGreater(len(waits), 30)
        for _, seconds, (side, ahead) in waits:
            self.assertTrue(0.7 < seconds < 1.6, seconds)  # a way that is short is over before its clip can be left again, and that comes off the waiting
            far, beyond = math.hypot(side, ahead), abs(math.atan2(side, ahead)) - math.radians(100)
            self.assertLess(max(1 - far, far - 3, beyond * far), 0.65, (side, ahead))  # it gets half a metre further as it stops
        self.assertLess(max(seconds for _, seconds, _ in goes), 1.6)
        places = [place for _, _, place in waits]
        self.assertGreater(len({(round(x), round(z)) for x, z in places}), 8)
        for beyond in (lambda x, z: x > 1, lambda x, z: x < -1, lambda x, z: z > 2, lambda x, z: math.hypot(x, z) < 1.6):
            self.assertTrue(any(beyond(*place) for place in places))

    def test_a_long_way_it_goes_for_no_longer_than_a_while(self):
        spells = self.wanders(speeds=(0.5, 3))
        goes = [seconds for state, seconds, _ in spells if state == "Walk"]
        self.assertLess(max(goes), 1.8)
        self.assertGreater(sum(seconds > 0.95 for seconds in goes), 0.8 * len(goes))

    def test_it_goes_round_her_where_she_is_in_its_way(self):
        """And does not have to be pushed out of her way: it goes no faster than it walks."""
        reports = self.film(WITH_HER, 200, 0.05)
        self.assertGreater(min(map(self.apart, reports)), 0.78)
        places = [[float(x) for x in report["cat's place"].split()] for report in reports]
        self.assertLess(max(math.dist(a, b) / 0.05 for a, b in zip(places, places[1:])), 1.05)
        behind = [self.seen_by_her(report)[0] for report in reports if self.seen_by_her(report)[1] < 0.2]
        self.assertTrue(min(behind) < -0.5 and max(behind) > 0.5)

    def test_it_begins_half_a_second_after_it_came_near(self):
        """It is with her at 2.0 s, and may leave that clip at 2.5 s. She stands: so it goes for a place as soon as it has been in its idle clip for as long as that is mixed."""
        reports = self.film("press Special\nwait 2\n", 2)
        idles, walks = (next(i for i, report in enumerate(reports) if report["cat's state"] == state) / 60 for state in ("Idle", "Walk"))
        self.assertAlmostEqual(idles, 0.5, delta=0.03)
        self.assertLess(walks - idles, 1.6)
        slow = self.film("press Special\nwait 2\n", 2, follows=STAYS_BEHIND)
        self.assertEqual({report["cat's state"] for report in slow}, {"Back", "Idle"})


class FromClipToClip(Follows):
    def test_as_its_controller_has_it(self):
        """Out of standing the next clip begins at its beginning, and is mixed over a quarter of a second: from 1 m above the ground to 1.2 m."""
        reports = self.film(WITH_HER + "hold W\n", 1, 1 / 240, follows=STAYS_BESIDE)
        begins = next(i for i, report in enumerate(reports) if report["cat's state"] == "Walk")
        self.assertLess(float(reports[begins]["cat's frame"]), 0.1)
        for after, height in ((1, 1), (15, 1.05), (30, 1.1), (45, 1.15), (61, 1.2)):
            self.assertAlmostEqual(self.at(reports[begins + after])[1], height, delta=0.008)

    def test_walking_and_running_go_over_into_each_other_in_step(self):
        """A round of its walk has 10 frames and one of its run 5: it is as far into the one as it was into the other, by share."""
        reports = self.film(WITH_HER + "hold W\n", 9, 1 / 120)
        rounds, found = {"Walk": 10, "Run": 5}, set()
        for a, b in zip(reports, reports[1:]):
            before, after = a["cat's state"], b["cat's state"]
            if before != after and before in rounds:
                was, now = float(a["cat's frame"]) / rounds[before], float(b["cat's frame"]) / rounds[after]
                self.assertLess(abs((now - was + 0.5) % 1 - 0.5), 0.03)
                found.add(before)
        self.assertEqual(found, {"Walk", "Run"})

    def test_it_speeds_up_while_its_clips_are_mixed(self):
        """From standing to its walk of 1 m a second within a quarter of a second, evenly: the way of each clip counts by its share."""
        reports = self.film(WITH_HER + "hold W\n", 1, 1 / 60, follows=STAYS_BESIDE)
        places = [[float(x) for x in report["cat's place"].split()] for report in reports]
        begins = next(i for i, report in enumerate(reports) if report["cat's state"] == "Walk")
        speeds = [math.dist(a, b) * 60 for a, b in zip(places[begins:], places[begins + 1:])]
        for i, wanted in ((1, 0.1), (6, 0.45), (11, 0.78), (18, 1)):
            self.assertAlmostEqual(speeds[i], wanted, delta=0.12)


KEYS = [*"WASD....", "Attack", "Evade", "Evade", "Counter", "Special", "ExSpecial"]  # to go one way or another, to stand, and to do something else


def pressed(number, count, waits=(0.03, 0.1, 0.2, 0.4, 0.8, 1.5)):
    """Keys pressed fast one after another, by lot: each with how long that lasts, in thousandths of a second."""
    lots, held, found = random.Random(number), "", []
    for _ in range(count):
        key, lasts = lots.choice(KEYS), round(1000 * lots.choice(waits)) + lots.randrange(8)
        if len(key) == 1:
            goes = "" if key == "." else held[-1:].replace(key, "") + key  # one or two of them at a time
            does = "".join(f"let go {other}\n" for other in held if other not in goes) + "".join(f"hold {other}\n" for other in goes if other not in held)
            held = goes
        else:
            does = f"press {key}\n"
        found.append((does, lasts))
    return found


class WithKeysPressedFast(Follows):
    def test_it_neither_jumps_nor_runs_into_her_nor_is_left_behind(self):
        for number in range(4):
            script, count, before = WITH_HER, 0, None
            for key, thousandths in pressed(number, 60):
                script += key
                for _ in range(max(1, round(thousandths * 60 / 1000))):
                    script += f"wait 0.016667\nreport {count}.txt\n"
                    count += 1
            self.after(script)
            for i in range(count):
                report = self.report(f"{i}.txt")
                state, its = report["cat's state"], [float(x) for x in report["cat's place"].split()]
                if state in ("Leap", "Pounce", "Back", "AtOnce"):  # there it is by an attack, or just comes in
                    before = None
                    continue
                if before:
                    self.assertLess(math.dist(before, its) * 60, 3 + 6 + 0.5, (number, i))
                self.assertGreater(self.apart(report), 0.3, (number, i, state))
                self.assertLess(self.apart(report), 12, (number, i, state))
                before = its


class InTime(Follows):
    def test_it_does_the_same_at_any_rate_of_pictures(self):
        """Also with a time that no step of hers and none of its own fits into."""
        keys = [("press Special\n", 3500), ("hold W\n", 2000), ("let go W\n", 700), ("hold A\n", 1300), ("press Evade\n", 900), ("let go A\n", 4000)]
        for count in (2, 4, 6):
            self.does_the_same(keys[:count])

    def does_the_same(self, keys):
        found = []
        for step in (7.004, 16.667, 33.1, 100, 5000):
            script = ""
            for key, thousandths in keys:
                script += key + f"wait {step / 1000}\n" * int(thousandths / step)
                left = thousandths - step * int(thousandths / step)
                script += f"wait {left / 1000:.6f}\n" if left > 0.0005 else ""
            report = self.after(script)
            found.append([report["cat's state"], report["cat's frame"], report["cat's facing"], *map(float, report["cat's place"].split())])
        for other in found[1:]:
            self.assertEqual(other[:3], found[0][:3])
            self.assert_near(other[3:], found[0][3:], 0.00005)

    def test_the_same_script_gives_the_same(self):
        script = WITH_HER + "".join(f"{key}wait {thousandths / 1000}\n" for key, thousandths in pressed(7, 30)) + "wait 7\n"
        first, second = (self.after(script) for _ in range(2))
        self.assertEqual({name: value for name, value in first.items() if name.startswith("cat")}, {name: value for name, value in second.items() if name.startswith("cat")})

    def test_looked_back_at_it_is_where_it_was(self):
        film = WITH_HER + "".join(({0: "hold W\n", 60: "let go W\nhold S\n", 120: "press Evade\n", 150: "let go\n"}.get(i, "")) + f"wait {0.017 + i % 3 / 100}\nreport was {i}.txt\n" for i in range(260))
        back = "press Pause\n" + "".join(f"press Comma\nreport back {i}.txt\n" for i in reversed(range(259)))
        self.after(film + back + "press End\nwait 0.1\n")
        states = set()
        for i in range(259):
            was, now = self.report(f"was {i}.txt"), self.report(f"back {i}.txt")
            states.add(was["cat's state"])
            self.assertEqual({name: value for name, value in now.items() if name.startswith("cat")}, {name: value for name, value in was.items() if name.startswith("cat")}, i)
        self.assertLessEqual({"Walk", "Run"}, states)
        live, last = self.report("now.txt"), self.report("was 259.txt")  # and live again it goes on from there
        self.assertLess(math.dist([float(x) for x in live["cat's place"].split()], [float(x) for x in last["cat's place"].split()]), 0.5)

    def test_a_long_gap_passes_at_once_and_it_wanders_on(self):
        """As after a day minimised, and ten times that, for the steps of a made-up cat are quick to take. Nobody has seen where it went meanwhile."""
        before = time.perf_counter()
        report = self.after(WITH_HER + "wait 86400\n" * 10 + "report back.txt\nwait 3\n")
        self.assertLess(time.perf_counter() - before, 5)
        for seen in (self.report("back.txt"), report):
            self.assertEqual(seen["cat"], "there")
            self.assertTrue(0.6 < self.apart(seen) < 3.6, self.apart(seen))
        self.assertNotEqual(report["cat's place"], self.report("back.txt")["cat's place"])

    def test_hidden_and_shown_again_it_is_with_her(self):
        script = "hold W\nwait 4\nlet go W\nwait 3\n"
        never, hidden = self.after(WITH_HER + script), self.after(WITH_HER + "press Cat\n" + script + "press Cat\n")
        self.assertEqual((hidden["cat"], hidden["cat's place"], hidden["cat's state"]), ("there", never["cat's place"], never["cat's state"]))
        self.assertLess(self.apart(hidden), 5)

    def test_called_again_on_its_way_it_is_there_at_once(self):
        report = self.after(WITH_HER + "hold W\nwait 2\npress Special\nwait 0.21\n")
        self.assertEqual((report["cat"], report["cat's state"]), ("there", "Leap"))
        self.assertAlmostEqual(self.apart(report), 0.8, delta=0.05)

    def test_as_the_fight_ends_it_fades_where_it_is(self):
        fading = self.after(WITH_HER + "hold W\nwait 3\npress Town\nwait 0.25\n")
        self.assertRegex(fading["cat"], "^fading, 0.5")
        self.assertEqual(self.after(WITH_HER + "hold W\nwait 3\npress Town\nwait 0.6\n")["cat"], "not there")


class WhatCannotBeUsed(Follows):
    def test_it_is_refused_with_what_is_wrong(self):
        good = {"states": STATES, "moves": MOVES}
        for wrong, why in (({**good, "too_far": math.nan}, "how it goes along"), ({**good, "sidewards": bends((2, 0), (1, 0))}, "how it goes along"), ({**good, "walks_least": -1}, "how it goes along"),
                           ({**good, "states": [*STATES, ("More", 77)]}, "what it does makes no sense"), ({**good, "states": STATES[:3]}, "makes no sense"), ({**good, "body": 9}, "no such bone"),
                           ({**good, "ways": [way(IDLE, 9, RUN)]}, "how its clips follow"), ({**good, "ways": [way(IDLE, RUNS, RUN, into=70)]}, "how its clips follow")):
            ways = wrong.pop("ways", WAYS)
            report = self.after("press Special\n", cat=cat(one_that_follows(), CALLS, ways, **wrong))
            self.assertRegex(report["cat"], "^refused: ")
            self.assertIn(why, report["cat"])


@unittest.skipUnless(test_cat.HERS.exists(), "there is no game data here")
class HerOwnCatFollows(HiddenRun):
    """The real one, which only those have who took it out of their own game."""

    after = test_cat.HerOwnCat.after
    seen_by_her, apart, place = Follows.seen_by_her, Follows.apart, staticmethod(Follows.place)

    def film(self, script, seconds, step=1 / 30):
        count = round(seconds / step)
        self.after(script + "".join(f"wait {step:.6f}\nreport {i}.txt\n" for i in range(count)))
        return [self.report(f"{i}.txt") for i in range(count)]

    def test_after_each_of_her_attacks_it_comes_back_to_her_side_and_stays_about_her(self):
        for key in ("Special", "ExSpecial", "SecondExSpecial"):
            reports = self.film(f"press {key}\n", 12, 1 / 60)
            back = next(i for i, report in enumerate(reports) if report.get("cat's state") == "SwitchIn")
            side, ahead = self.seen_by_her(reports[back])
            self.assertLess(math.dist((side, ahead), (-1, -1)), 0.2, key)
            self.assertLess(back / 60, 5, key)
            for i, report in enumerate(reports[back:]):
                self.assertEqual(report["cat"], "there")
                self.assertTrue(0.6 < self.apart(report) < 4, (key, i, self.apart(report)))
            self.assertEqual({"SwitchIn", "Idle", "Walk"}, {report["cat's state"] for report in reports[back:]}, key)

    def test_a_day_minimised_passes_at_once(self):
        before = time.perf_counter()
        report = self.after("press Special\nwait 5\nwait 86400\n")
        self.assertLess(time.perf_counter() - before, 10)
        self.assertEqual(report["cat"], "there")
        self.assertTrue(0.6 < self.apart(report) < 4, self.apart(report))

    def test_it_catches_up_once_she_stands_again(self):
        """In a fight she runs at 7.4 m a second, and the cat at 6: so it falls behind her a little as long as she runs."""
        reports = self.film("press Special\nwait 5\nhold W\nwait 4\nlet go W\n", 5)
        self.assertTrue(4 < self.apart(reports[0]) < 12, self.apart(reports[0]))
        self.assertIn("Run", {report["cat's state"] for report in reports})
        self.assertLess(self.apart(reports[-1]), 4)


if __name__ == "__main__":
    unittest.main()
