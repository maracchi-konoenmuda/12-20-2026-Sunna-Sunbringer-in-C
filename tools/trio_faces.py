"""The faces of the three in the dance they perform together (tools/trio_dance.py), written into their finished files in seconds: no bone is touched, so nothing else has to be worked out again.

    python tools/trio_faces.py DANCE_C.vmd DANCE_L.vmd DANCE_R.vmd FROM_FOLDER TO_FOLDER

FROM_FOLDER has what tools/extract_character.cmd made, and stays as it is; TO_FOLDER gets the files with the faces, and one that says who stands where. An outfit has the face of its default outfit, and is only told that this is another file now.

Each face is one that the game made for that very character: brows, eyes and the corners of the mouth are of their own clips. How one passes into the next goes as their own happy mood comes. The words
they sing are Kei's. Which face comes when is ours (FACES), and when they blink or smile with their eyes shut (SHUTS). From 38 s on the dance is the game's, and so is its face.
What is danced again has the same face again, and while they stand they have the one with which each stands in the game.
"""

import pathlib
import struct
import sys
import zlib

import numpy as np

import measure_driving
import mmd_motion
import trio_dance

NAME = "Together_ReDreamingAngel"
LETTERS = {"Campus-Lead": 0, "Lindverne": 1, "Sunbringer": 2}
FILES = {"Campus-Lead": ("Sunbringer.Campus-Lead.form", "Sunbringer.Campus-Lead.Moonlit.outfit"), "Lindverne": ("Sunbringer.Lindverne.form", "Sunbringer.Lindverne.Moonlit.outfit"),
         "Sunbringer": ("Sunbringer.character", "Sunbringer.Moonlit.outfit")}
SINGS = {"あ": "Fac_Mth_AaTalk", "い": "Fac_Mth_Ii", "う": "Fac_Mth_Uu", "え": "Fac_Mth_Ee", "お": "Fac_Mth_UuOo"}
CORNERS = tuple(f"Fac_Mth_{side}_{way}" for side in "LR" for way in ("Up", "Down", "In", "Out"))
GAME = 37.88, 38.38      # seconds: there the game's own dance comes into Kei's, as in tools/trio_dance.py
SINGING_LEAVES = 0.6     # of the corners of the mouth while a word has it wide open
COMES = 0.45             # seconds that one face takes to become the next
STANDS = "MC_Idle_Loop"

# From which second on who has which of their own faces, and how much of it. These are put together of two that they have:
#     laugh   the happy one with the laughing mouth of StreetChasePose, a scene of the story in which Lindverne laughs and winks
#     bright  the happy one with eyes as wide as in the surprised one, and with the brows of that scene
#     wink    that scene itself, but for the eyes: one of them shuts by SHUTS, all the way
FACES = {
    "Lindverne": [
        (0.0, "Facial_Happy", 1.0), (0.85, "bright", 1.0), (2.45, "laugh", 1.0), (3.7, "bright", 1.0), (4.9, "Special_Loop", 1.0), (5.9, "bright", 1.0), (6.7, "laugh", 1.0), (7.55, "Facial_Happy", 1.0),
        (8.2, "bright", 1.0), (9.05, "laugh", 1.0), (10.3, "Special_Loop", 1.0), (11.4, "bright", 1.0), (12.0, "laugh", 1.0), (13.3, "Special_Loop", 1.0), (14.5, "wink", 1.0), (15.45, "bright", 1.0),
        (16.2, "laugh", 1.0), (17.1, "bright", 1.0), (17.7, "laugh", 1.0), (18.3, "bright", 1.0), (19.7, "laugh", 1.0), (20.7, "bright", 1.0), (21.8, "Special_Loop", 1.0), (22.9, "laugh", 1.0),
        (23.9, "bright", 1.0), (25.1, "laugh", 1.0), (26.7, "Special_Loop", 1.0), (28.6, "bright", 1.0), (29.5, "laugh", 1.0), (30.5, "Facial_Happy", 1.0),
        (31.25, "bright", 1.0), (31.65, "wink", 1.0), (32.5, "Facial_Shy", 1.0), (33.3, "laugh", 1.0), (34.3, "Special_Loop", 1.0), (35.5, "bright", 1.0), (36.6, "laugh", 1.0),
    ],
    # Composed: lowered brows and a small, sure smile, now and then a wide one. In front from 28 to 31 s.
    "Sunbringer": [
        (0.0, "Gal_Shy_Loop", 1.0), (2.1, "Moonlit_Ani_MC_AFK", 1.0), (4.6, "Idle_AFK", 1.0), (6.9, "Facial_Happy", 1.0), (8.7, "Gal_Shy_Loop", 1.0), (10.9, "Moonlit_Ani_MC_AFK", 1.0),
        (13.0, "Idle_AFK", 1.0), (15.0, "Facial_Happy", 1.0), (17.2, "Gal_Shy_Loop", 1.0), (20.2, "UI_MainPage_01", 1.0), (22.4, "Idle_AFK", 1.0), (25.6, "Facial_Happy", 1.0),
        (27.8, "Gal_Shy_Loop", 1.0), (29.2, "UI_MainPage_01", 1.0), (30.3, "Moonlit_Ani_MC_AFK", 1.0), (32.0, "Idle_AFK", 1.0), (34.6, "Gal_Shy_Loop", 1.0), (36.2, "Facial_Happy", 1.0),
    ],
    # Soft: relaxed brows and a warm smile, now and then shy.
    "Campus-Lead": [
        (0.0, "Facial_Happy", 1.0), (1.6, "Gal_Happy_Loop", 1.0), (3.3, "UI_MainPage_01", 1.0), (5.3, "Facial_Shy", 1.0), (6.3, "Facial_Happy", 1.0), (8.4, "Gal_Special_Loop", 1.0), (9.7, "Gal_Happy_Loop", 1.0),
        (11.7, "UI_MainPage_01", 1.0), (13.9, "Facial_Happy", 1.0), (15.8, "Facial_Shy", 1.0), (16.8, "Gal_Happy_Loop", 1.0), (19.2, "Gal_Special_Loop", 1.0), (21.3, "Facial_Happy", 1.0), (23.4, "UI_MainPage_01", 1.0),
        (25.8, "Gal_Happy_Loop", 1.0), (28.0, "Facial_Shy", 1.0), (29.9, "Facial_Happy", 1.0), (32.8, "UI_MainPage_01", 1.0), (34.0, "Gal_Happy_Loop", 1.0), (36.0, "Facial_Happy", 1.0),
    ],
}

# When Lindverne's eyes are shut: a blink, at the second at which it is furthest down; a smile with the eyes shut, from then until then; or a wink. They smile where Kei's do, on the accents of the dance.
# Kei's shut them more often still, which the owner found too much; with a third of it they did not seem to dance. The eyes of the other two stay Kei's: the owner liked them.
SHUTS = {
    "Lindverne": [(0.05,), (2.6, 3.45), (4.45,), (5.75,), (7.7,), (9.15, 9.95), (12.1, 12.5), (14.7, 15.3, "wink"), (16.35, 16.85), (17.8, 18.0), (19.85, 20.5), (24.0,), (26.9,), (28.5,), (30.85, 31.2),
                  (31.8, 32.4, "wink"), (33.95,), (35.4,), (37.05,)],
}
COMES_TO = {"Lindverne": 0.2, "Campus-Lead": 0.35}  # seconds that one face takes to become the next, for who is quicker at it

def ways(length, seconds, rate):
    """From 0 to 1 and as slow at both ends."""
    x = np.clip(np.arange(length) / rate / seconds, 0, 1)
    return x * x * (3 - 2 * x)


class Faces:
    def __init__(self, data):
        self.data, self.shapes = data, data.shapes
        self.clips = {}
        for clip in data.clips:
            if clip["frames"] and not clip["default"]:
                self.clips.setdefault(clip["name"], clip)

    def keys(self, clip):
        """Of each shape its keys in that clip."""
        all_of_it = np.zeros((max(clip["frames"], 1), len(self.shapes)))
        for (moves, shape), (at, keys) in clip["tracks"].items():
            if moves == 3:
                all_of_it[:, shape] = np.frombuffer(self.data.data, "<f4", keys, at)
        return all_of_it

    def called(self, ending):
        return self.keys(next((clip for name, clip in self.clips.items() if name.endswith(ending)), None) or sys.exit(f"There is no {ending} in the file."))


def faces_of(called, faces, motion):
    """Of the whole dance: of the first 50 seconds, what comes again of them, and how she stands in between."""
    dance = next(clip for name, clip in faces.clips.items() if name.endswith(NAME))
    own, stand = faces.keys(dance), faces.called(STANDS)[:-1]
    score = trio_dance.score()
    if sum(count for _, _, count, _ in score) != dance["frames"]:
        sys.exit("The dance in the file is not of the stretches that tools/trio_dance.py joins now.")
    kei, frames = next((at, count) for _, at, count, begins in score if begins == 0)
    first = first_faces(called, faces, motion, own[kei:kei + frames], dance["rate"])
    whole = np.concatenate([stand[np.arange(count) % len(stand)] if begins in (None, trio_dance.OURS) else first[begins:begins + count] for _, _, count, begins in score])
    for (_, at, count, begins) in score:
        if begins is None:  # from the face before into that one, and into the next one's
            goes = ways(count, COMES, dance["rate"])[:, None]
            rows = slice(at, at + count)
            whole[rows] = whole[at - 1] * (1 - goes) + whole[rows] * goes
            if at + count < len(whole):
                whole[rows] = whole[at + count] * (1 - goes[::-1]) + whole[rows] * goes[::-1]
    return whole


def first_faces(called, faces, motion, own, rate):
    """Of the first 50 seconds. Own: the face that the dance has in the file so far."""
    frames = len(own)
    seconds = np.arange(frames) / rate
    at = {name: i for i, name in enumerate(faces.shapes)}
    eyes = np.array([name.startswith("Fac_Eye") for name in faces.shapes])

    mouth = np.array([name.startswith("Fac_Mth") for name in faces.shapes])

    brows = np.array([name.startswith("Fac_Ebr") for name in faces.shapes])

    def one(name):
        """Where that clip has the corners of the mouth highest, and widest."""
        whole = faces.called(name)
        return whole[(whole[:, at["Fac_Mth_L_Up"]] + whole[:, at["Fac_Mth_L_Out"]]).argmax()].copy()

    def face(name):
        if name not in ("laugh", "bright", "wink"):
            return one(name)
        whole, scene = one("Facial_Happy"), one("StreetChasePose")
        if name != "bright":
            whole[mouth] = scene[mouth]
        if name != "laugh":
            whole[brows] = scene[brows]
        if name == "bright":
            whole[eyes] = one("Facial_Surprise")[eyes]
            whole[brows] = np.maximum(whole[brows], 0) * np.array([not shape.endswith("Angry") for shape in faces.shapes])[brows]
        return whole
    # The faces, one after the other.
    now = np.zeros((frames, len(faces.shapes)))
    for i, (begins, name, much) in enumerate(FACES[called]):
        first = int(round(begins * rate))
        share = ways(frames - first, COMES_TO.get(called, COMES), rate)[:, None] if i else np.ones((frames, 1))
        now[first:] += (face(name) * much - now[first:]) * share

    # The words, over the corners of the mouth.
    words = np.zeros(frames)
    for name, shape in SINGS.items():
        much = np.clip(motion.shape(name, seconds), 0, 1)
        now[:, at[shape]] += much
        words = np.maximum(words, much)
    for name in CORNERS:
        now[:, at[name]] *= 1 - (1 - SINGING_LEAVES) * words

    # What is asked of the eyes, by the frames of the game: a smile that shuts them, as fast as there, and opens them again; and a blink.
    if called in SHUTS:
        comes, goes = faces.called("Facial_Happy_EyesShut_Start"), faces.called("Facial_Happy_EyesShut_End")
        shut = faces.called("Facial_Happy_EyesShut")[0]
        blinks = faces.called("Facial_Blink_Happy")
        down = int(blinks[:, at["Fac_Eye_Close"]].argmax())
        wink = at["Fac_Eye_L_Wink"]
        full = 0.9 * shut[wink]
        shut_at, leaves = int((comes[:, wink] >= full).argmax()), int((goes[:, wink] < full).argmax()) - 1
        f = np.arange(frames)
        for first, *last in SHUTS[called]:
            first = int(round(first * rate))
            winks = last[1:] == ["wink"]
            if last:
                last = int(round(last[0] * rate))
                keys = comes[np.clip(shut_at + f - first, 0, len(comes) - 1)] + goes[np.clip(leaves + f - last, 0, len(goes) - 1)] - shut
                begins, over = first - shut_at, last + len(goes) - 1 - leaves
            else:
                keys = blinks[np.clip(down + f - first, 0, len(blinks) - 1)]
                begins, over = first - down, first + len(blinks) - 1 - down
            share = np.minimum(np.clip((f - begins + 4) / 4, 0, 1), np.clip((over + 4 - f) / 4, 0, 1))
            those = np.array([name.startswith("Fac_Eye_L") and "Lowlid" not in name for name in faces.shapes]) if winks else eyes
            now[:, those] += (keys[:, those] - now[:, those]) * share[:, None]

    # The game's own part, as it is. And whose eyes stay as they are.
    if called not in SHUTS:
        now[:, eyes] = own[:, eyes]
    x = np.clip((seconds - GAME[0]) / (GAME[1] - GAME[0]), 0, 1)
    games = (x * x * (3 - 2 * x))[:, None]
    return np.clip(now * (1 - games) + own * games, -1, 1)


def with_face(data, keys):
    """The file with these keys of the dance's face, and none that it had."""
    whole, clip = data.data, next(clip for clip in data.clips if clip["name"].endswith(NAME))
    tracks = sorted((at - 12, at + keys_ * 4 * measure_driving_sizes[moves], moves) for (moves, _), (at, keys_) in clip["tracks"].items())
    begins, ends = tracks[0][0], tracks[-1][1]
    kept = [whole[a:b] for a, b, moves in tracks if moves != 3]
    new = [struct.pack("<3I", 3, shape, len(keys)) + keys[:, shape].astype("<f4").tobytes() for shape in range(keys.shape[1]) if np.abs(keys[:, shape]).max() > 1e-3]
    count = begins - measure_driving.CLIP_HEAD + 448 + 16  # where its head says how many tracks there are
    if struct.unpack_from("<i", whole, count)[0] != len(tracks):
        sys.exit("The clip's head is not where it is to be.")
    return sealed(whole[:count] + struct.pack("<i", len(kept) + len(new)) + whole[count + 4:begins] + b"".join(kept + new) + whole[ends:])


measure_driving_sizes = 3, 4, 3, 1, 3, 4, 1, 1, 9  # numbers in a key, by what a track moves (src/character.h)


def sealed(file):
    body = file[20:]
    return file[:12] + struct.pack("<2I", len(file), zlib.crc32(body)) + body


def main():
    *dances, source, goal = sys.argv[1:]
    source, goal = pathlib.Path(source), pathlib.Path(goal)
    for called in FACES:
        file, outfit = FILES[called]
        data = measure_driving.Data(source / file)
        if sealed(data.data) != data.data:
            sys.exit(f"{file} is not sealed as this has it.")
        made = with_face(data, faces_of(called, Faces(data), mmd_motion.Motion(dances[LETTERS[called]])))
        worn = (source / outfit).read_bytes()
        of = 20 + 128  # behind the head and both names
        if worn[of:of + 4] != data.data[16:20]:
            sys.exit(f"{outfit} is not that of {file}.")
        worn = sealed(worn[:of] + made[16:20] + worn[of + 4:])
        for name, what in ((file, made), (outfit, worn)):
            (goal / (name + ".new")).write_bytes(what)
        for name in (file, outfit):
            (goal / (name + ".new")).replace(goal / name)
        print(f"{called}: {len(FACES[called])} faces written")
    # To the viewer's right is +x for them as well.
    (goal / "Sunbringer.together").write_text(trio_dance.together([called.replace("-", " ") for called in LETTERS]), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
