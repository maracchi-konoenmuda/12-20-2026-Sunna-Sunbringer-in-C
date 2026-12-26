"""The faces of the three over the whole song, written into their finished files in seconds; no bone is touched but Lindverne's two eyes.

    python tools/dance_from_video/faces.py DANCE_C.vmd DANCE_L.vmd DANCE_R.vmd FROM_FOLDER TO_FOLDER

The choruses have the faces of tools/trio_faces.py. Build 1 has whole faces that the game made for each of the three, one after the other as in the choruses, and the game's own blink; nothing is mixed or made wider. The parts of the
rough cut have plain ones: a new face every two bars, and blinks. Nobody sings there yet. Which face comes when is ours; every face is one of their own.
"""

import pathlib
import sys

import numpy as np
from scipy.spatial.transform import Rotation as R

from whole_song import ALL, BAR_29, BEAT, CHARACTERS, FRONT, RATE, WAS  # first, for it says where the other tools are

import measure_driving
import movement
import trio_dance as T
import trio_faces as F

BEGAN = T.BEGINS  # the second at which the film began before there was something in front of it
FACES = {  # of build 1: from which beat on who has which face; beat 0 is the first of bar 29
    "Lindverne": [
        (-15.2, "Facial_Happy"),
        (-10.6, "bright"),
        (-7.9, "laugh"),
        (-5.2, "Facial_Happy"),
        (-3.0, "Facial_Happy"),
        (-1.5, "bright"),
        (-0.3, "laugh"),
        (1.8, "Facial_Happy"),
        (3.2, "bright"),
        (5.6, "laugh"),
        (7.6, "Facial_Happy"),
        (11.3, "bright"),
    ],
    "Sunbringer": [
        (-15.2, "Facial_Happy"),
        (-9.0, "Moonlit_Ani_MC_AFK"),
        (-7.4, "Facial_Happy"),
        (-3.0, "Moonlit_Ani_MC_AFK"),
        (-1.4, "Facial_Happy"),
        (3.0, "Gal_Shy_Loop"),
        (5.5, "Facial_Happy"),
        (7.4, "Moonlit_Ani_MC_AFK"),
        (11.2, "Facial_Happy"),
    ],
    "Campus-Lead": [
        (-15.2, "Facial_Happy"),
        (-8.4, "Gal_Happy_Loop"),
        (-6.0, "Facial_Happy"),
        (-3.0, "Gal_Happy_Loop"),
        (-1.3, "Facial_Happy"),
        (4.0, "UI_MainPage_01"),
        (5.5, "Gal_Happy_Loop"),
        (9.2, "Facial_Happy"),
    ],
}
WINKS = {"Lindverne": [(6.5, 7.0)]}  # one eye, with the second shake of the shoulders, as she winks in the chorus
SHUTS = {"Lindverne": [(1.0, 1.5)], "Campus-Lead": [(2.9, 3.3)]}  # a smile with the eyes shut, in the wide stance
BLINKS = {
    "Lindverne": [-15.0, -11.6, -8.3, -5.0, -2.1, 2.9, 5.0, 7.9, 11.5],
    "Sunbringer": [-14.6, -12.1, -9.2, -4.9, -2.0, 0.8, 4.9, 8.0, 11.4],
    "Campus-Lead": [-15.1, -12.4, -8.1, -4.8, -2.2, 0.6, 5.2, 7.3, 11.1],
}
PLAIN = {  # of the rough cut: one after the other, over and over
    "Lindverne": ["Facial_Happy", "bright", "laugh", "bright"],
    "Sunbringer": ["Gal_Shy_Loop", "Facial_Happy", "Moonlit_Ani_MC_AFK", "Facial_Happy"],
    "Campus-Lead": ["Facial_Happy", "Gal_Happy_Loop", "UI_MainPage_01", "Facial_Happy"],
}
FINISHED = (145, 3781), (6693, 7571), (8400, 8950)  # frames of the film as it was: hand in hand to drop 1, chorus 2, drop 2
COMES = 27  # frames that one face takes to become the next
LEAN = 4.35, 7.0  # beats of build 1 in which Lindverne leans, and her hair hides more of one eye
ASIDE = 5.0  # degrees that her eyes go further to her right there, so that the iris stands in the middle of what the hair leaves free


def eased(x):
    return np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))


class Shapes:
    """Which of a face's shapes are brows, eyes and mouth, and the faces that are put together of two (tools/trio_faces.py says how)."""

    def __init__(self, faces):
        self.faces = faces
        self.at = {name: i for i, name in enumerate(faces.shapes)}
        self.brow, self.eye, self.mouth = (np.array([name.startswith(begins) for name in faces.shapes]) for begins in ("Fac_Ebr", "Fac_Eye", "Fac_Mth"))
        self.left_eye = np.array([name.startswith("Fac_Eye_L") and "Lowlid" not in name for name in faces.shapes])
        self.not_angry = np.array([not name.endswith("Angry") for name in faces.shapes])

    def widest(self, name):
        """A clip's face where it has the corners of the mouth highest and widest."""
        whole = self.faces.called(name)
        return whole[(whole[:, self.at["Fac_Mth_L_Up"]] + whole[:, self.at["Fac_Mth_L_Out"]]).argmax()].copy()

    def face(self, name):
        if name == "laugh":
            made = self.widest("Facial_Happy")
            made[self.mouth] = self.widest("StreetChasePose")[self.mouth]
        elif name == "bright":
            made = self.widest("Facial_Happy")
            made[self.eye] = self.widest("Facial_Surprise")[self.eye]
            made[self.brow] = np.maximum(made[self.brow], 0) * self.not_angry[self.brow]
        else:
            made = self.widest(name)
        for shape in ("Fac_Eye_Close", "Fac_Eye_L_Wink", "Fac_Eye_R_Wink"):
            made[self.at[shape]] = min(made[self.at[shape]], 0.12)
        return made

    def blink(self, now, since):
        """Puts the game's blink on. Since: how many frames each row is behind the moment at which the eyes are furthest shut."""
        clip = self.faces.called("Facial_Blink_Happy")
        k = np.round(since).astype(int) + int(clip[:, self.at["Fac_Eye_Close"]].argmax())
        there = (k >= 0) & (k < len(clip))
        share = np.minimum(np.clip(k / 4, 0, 1), np.clip((len(clip) - 1 - k) / 4, 0, 1)) * there
        now[:, self.eye] += (clip[np.clip(k, 0, len(clip) - 1)][:, self.eye] - now[:, self.eye]) * share[:, None]


class AsItWas:
    """The faces of a file as tools/trio_faces.py knows them: with the dance as long as it was before there was something in front of it."""

    def __init__(self, faces):
        self.faces, self.shapes, self.data, self.called = faces, faces.shapes, faces.data, faces.called
        self.clips = {name: {**clip, "frames": WAS} if name.endswith(F.NAME) else clip for name, clip in faces.clips.items()}

    def keys(self, clip):
        return self.faces.keys({**clip, "frames": ALL})[FRONT : FRONT + WAS] if clip["name"].endswith(F.NAME) else self.faces.keys(clip)


finished = F.faces_of


def with_build_1(called, faces, motion):
    """Of the film as it was: the faces of the choruses, and in front of them those of build 1."""
    whole, shapes = finished(called, faces, motion), Shapes(faces)
    first, after = BAR_29 - FRONT - 370, T.EARLIER  # from hand in hand on, to the first frame of the chorus
    frames = np.arange(first, after)
    beat = (frames - (BAR_29 - FRONT)) / BEAT
    now = whole[first:after].copy()
    for begins, name in FACES[called]:
        now += (shapes.face(name) - now) * eased((beat - begins) * BEAT / COMES)[:, None]
    shut = faces.called("Facial_Happy_EyesShut")[0]
    for (begins, ends), eyes, early, comes, goes in [(when, shapes.eye, 0.25, 9, 12) for when in SHUTS.get(called, [])] + [(when, shapes.left_eye, 0.2, 8, 10) for when in WINKS.get(called, [])]:
        share = (eased((beat - begins + early) * BEAT / comes) * (1 - eased((beat - ends) * BEAT / goes)))[:, None]
        now[:, eyes] += (shut[eyes] - now[:, eyes]) * share
    for at in BLINKS[called]:
        shapes.blink(now, (beat - at) * BEAT)
    over = eased((frames - (after - 22)) / 22)[:, None]
    whole[first:after] = now * (1 - over) + whole[after] * over
    return whole


def of_the_whole_song(called, faces, motion):
    """Plain faces all along, and where the dance was finished before the rough cut the faces that it had."""
    T.BEGINS = BEGAN  # the older tools count from there
    as_it_was = with_build_1(called, AsItWas(faces), motion)
    T.BEGINS = BEGAN - FRONT / RATE
    shapes, which = Shapes(faces), list(PLAIN).index(called)
    frames = np.arange(ALL)
    bar = (frames / RATE + T.BEGINS - T.BAR_ONE) / T.BAR
    each = [shapes.face(name) for name in PLAIN[called]]
    now = np.tile(each[0], (ALL, 1))
    for k in range(1, 64):
        now += (each[k % 4] - now) * eased((bar - 2 * k - which * 0.6) * T.BAR * RATE / COMES)[:, None]
    chance, at = np.random.default_rng(which), 1.0
    while at < 190:
        shapes.blink(now, frames - at * RATE)
        at += chance.uniform(2.2, 4.4)
    for first, after in FINISHED:
        k = np.arange(after - first)
        share = (eased((k + 1) / 20) * eased((after - first - k) / 20))[:, None]
        rows = slice(first + FRONT, after + FRONT)
        now[rows] = now[rows] * (1 - share) + as_it_was[first:after] * share
    return now


def eyes_in_the_lean(folder):
    """Lindverne's eyes a little further to her right while she leans, in both of her files. Hair and cloth stay as they are."""
    her = movement.Figure(CHARACTERS / "Sunna.character")
    file, outfit = F.FILES["Lindverne"]
    data = measure_driving.Data(folder / file)
    whole = bytearray(data.data)
    clip = next(clip for clip in data.clips if clip["name"].endswith(F.NAME))
    beat = (np.arange(clip["frames"]) - BAR_29) / BEAT
    share = eased((beat - LEAN[0]) / 0.35) * (1 - eased((beat - LEAN[1]) / 0.3))
    rows, done = np.flatnonzero(share > 0), 0
    for (moves, bone), (at, keys) in clip["tracks"].items():
        name = data.bones[bone][0]
        if moves != 1 or name not in ("Skn_Wis_L_Eye", "Skn_Wis_R_Eye") or keys != clip["frames"]:
            continue
        turns = np.frombuffer(bytes(whole[at : at + keys * 16]), "<f4").reshape(-1, 4).astype(float)
        head = R.from_quat(her.built_turn[her.bones[her.at[name.replace("_Wis", "")]][1]])
        aside = head.inv() * R.from_rotvec(np.outer(np.radians(ASIDE) * share[rows], [0, 1, 0])) * head
        new = (aside * R.from_quat(turns[rows])).as_quat()
        turns[rows] = new * np.where(np.sum(new * turns[rows], 1) < 0, -1, 1)[:, None]
        whole[at : at + keys * 16] = turns.astype("<f4").tobytes()
        done += 1
    if done != 2:
        sys.exit("Lindverne's two eyes are not in her file as this has them.")
    made, worn, of = F.sealed(bytes(whole)), (folder / outfit).read_bytes(), 20 + 128  # behind the head and both names
    if worn[of : of + 4] != data.data[16:20]:
        sys.exit(f"{outfit} is not that of {file}.")
    worn = F.sealed(worn[:of] + made[16:20] + worn[of + 4 :])
    for name, what in ((file, made), (outfit, worn)):
        (folder / (name + ".new")).write_bytes(what)
    for name in (file, outfit):
        (folder / (name + ".new")).replace(folder / name)
    print(f"Lindverne: her eyes {ASIDE:.0f} degrees aside in {len(rows)} frames")


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    F.faces_of = of_the_whole_song
    F.main()
    eyes_in_the_lean(pathlib.Path(sys.argv[5]))


if __name__ == "__main__":
    main()
