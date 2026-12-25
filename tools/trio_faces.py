"""The faces of the three in the dance they perform together (tools/trio_dance.py), written into their finished files in seconds: no bone is touched, so nothing else has to be worked out again.

    python tools/trio_faces.py DANCE_C.vmd DANCE_L.vmd DANCE_R.vmd FROM_FOLDER TO_FOLDER

FROM_FOLDER has what tools/extract_character.cmd made, and stays as it is; TO_FOLDER gets the files with the faces. An outfit has the face of its default outfit, and is only told that this is another file now.

Each face is one that the game made for that very character: brows, eyes and the corners of the mouth are of their own clips. How one passes into the next goes as their own happy mood comes. The words
they sing, and when they blink and when they smile with their eyes shut, are Kei's. Which face comes when is ours (FACES). From 38 s on the dance is the game's, and its face stays, with a little more smile.
"""

import pathlib
import struct
import sys
import zlib

import numpy as np

import measure_driving
import mmd_motion

NAME = "Together_ReDreamingAngel"
LETTERS = {"Campus-Lead": 0, "Lindverne": 1, "Sunbringer": 2}
FILES = {"Campus-Lead": ("Sunbringer.Campus-Lead.form", "Sunbringer.Campus-Lead.Moonlit.outfit"), "Lindverne": ("Sunbringer.Lindverne.form", "Sunbringer.Lindverne.Moonlit.outfit"),
         "Sunbringer": ("Sunbringer.character", "Sunbringer.Moonlit.outfit")}
SINGS = {"あ": "Fac_Mth_AaTalk", "い": "Fac_Mth_Ii", "う": "Fac_Mth_Uu", "え": "Fac_Mth_Ee", "お": "Fac_Mth_UuOo"}
CORNERS = tuple(f"Fac_Mth_{side}_{way}" for side in "LR" for way in ("Up", "Down", "In", "Out"))
GAME = 37.88, 38.38      # seconds: there the game's own dance comes into Kei's, as in tools/trio_dance.py
SINGING_LEAVES = 0.6     # of the corners of the mouth while a word has it wide open
MORE_SMILE = 0.2         # in the game's own part
COMES = 0.45             # seconds that one face takes to become the next

# From which second on who has which of their own faces, and how much of it. "shut" is the happy one with the eyes shut in a smile, and
# "laugh" the happy one with the laughing mouth of StreetChasePose, a scene of her story in which she laughs and winks.
FACES = {
    "Lindverne": [
        (0.0, "Facial_Happy", 1.0), (2.4, "laugh", 1.0), (3.8, "Facial_Happy", 1.0), (6.2, "laugh", 1.0), (7.5, "Facial_Happy", 1.0), (9.3, "laugh", 1.0), (10.6, "Facial_Happy", 1.0),
        (12.0, "laugh", 1.0), (13.5, "Special_Loop", 0.9), (14.7, "StreetChasePose", 1.0), (15.6, "Facial_Happy", 1.0), (18.5, "laugh", 1.0), (20.8, "Facial_Happy", 1.0),
        (25.1, "laugh", 0.9), (26.7, "Special_Loop", 1.0), (29.3, "laugh", 0.8), (30.4, "Facial_Happy", 1.0),
        (31.2, "laugh", 1.0), (31.75, "StreetChasePose", 1.0), (32.4, "Facial_Shy", 1.0), (32.95, "shut", 1.0), (33.6, "laugh", 0.9), (35.2, "Facial_Happy", 1.0), (36.6, "laugh", 0.8),
    ],
}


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
    dance = next(clip for name, clip in faces.clips.items() if name.endswith(NAME))
    frames, rate = dance["frames"], dance["rate"]
    seconds = np.arange(frames) / rate
    at = {name: i for i, name in enumerate(faces.shapes)}
    eyes = np.array([name.startswith("Fac_Eye") for name in faces.shapes])

    mouth = np.array([name.startswith("Fac_Mth") for name in faces.shapes])

    def face(name):
        whole = faces.called("Facial_Happy" if name in ("shut", "laugh") else name)
        whole = whole[len(whole) // 2].copy()
        if name == "laugh":
            whole[mouth] = faces.called("StreetChasePose")[0][mouth]
        return whole
    comes, goes = faces.called("Facial_Happy_EyesShut_Start"), faces.called("Facial_Happy_EyesShut_End")
    shut = faces.called("Facial_Happy_EyesShut")[0]
    blinks = faces.called("Facial_Blink_Happy")
    blinks = blinks[blinks[:, at["Fac_Eye_Close"]].argmax()]

    # The faces, one after the other.
    now = np.zeros((frames, len(faces.shapes)))
    smiles = np.clip(motion.shape("笑い", seconds), 0, 1)
    for i, (begins, name, much) in enumerate(FACES[called]):
        first = int(round(begins * rate))
        share = ways(frames - first, COMES, rate)[:, None] if i else np.ones((frames, 1))
        now[first:] += (face(name) * much - now[first:]) * share
        if name == "shut":
            until = int(round(FACES[called][i + 1][0] * rate))
            there = np.minimum(np.clip((np.arange(frames) - first) / 12, 0, 1), np.clip((until - np.arange(frames)) / 14, 0, 1))
            smiles = np.maximum(smiles, there)

    # The words, over the corners of the mouth.
    words = np.zeros(frames)
    for name, shape in SINGS.items():
        much = np.clip(motion.shape(name, seconds), 0, 1)
        now[:, at[shape]] += much
        words = np.maximum(words, much)
    for name in CORNERS:
        now[:, at[name]] *= 1 - (1 - SINGING_LEAVES) * words

    # Her eyes shut in a smile by the frames in which they do in the game, as fast as there, and open again by those. Lowered a little, they go straight.
    wink = at["Fac_Eye_L_Wink"]
    full = 0.9 * shut[wink]
    shut_at, leaves = int((comes[:, wink] >= full).argmax()), int((goes[:, wink] < full).argmax()) - 1
    whole = np.flatnonzero(np.diff(np.r_[0, (smiles >= 0.9).astype(int), 0]))
    lowered, closed = smiles.copy(), np.zeros(frames)
    for first, end in zip(whole[::2], whole[1::2]):
        last = end - 1
        a, b = first, last
        while a > 0 and 0 < smiles[a - 1] <= smiles[a]:
            a -= 1
        while b < frames - 1 and 0 < smiles[b + 1] <= smiles[b]:
            b += 1
        lowered[a:b + 1] = 0  # what leads there and back is the game's way, and not this one
    now[:, eyes] += (shut[eyes] - now[:, eyes]) * lowered[:, None]
    f = np.arange(frames)
    for first, end in zip(whole[::2], whole[1::2]):
        last = end - 1
        mood = comes[np.clip(shut_at + f - first, 0, len(comes) - 1)] + goes[np.clip(leaves + f - last, 0, len(goes) - 1)] - shut
        begins, over = first - shut_at, last + len(goes) - 1 - leaves
        share = np.minimum(np.clip((f - begins + 4) / 4, 0, 1), np.clip((over + 4 - f) / 4, 0, 1))
        now[:, eyes] += (mood[:, eyes] - now[:, eyes]) * share[:, None]
        closed = np.maximum(closed, share)

    # And they blink, and look from under their lids, where Kei's do.
    blink = np.clip(motion.shape("まばたき", seconds), 0, 1)[:, None] * (1 - closed)[:, None]
    now[:, eyes] += (blinks[eyes] - now[:, eyes]) * blink
    now[:, at["Fac_Eye_HalfClose"]] += np.clip(motion.shape("じと目", seconds), 0, 1) * (1 - blink[:, 0]) * (1 - closed)

    # The game's own part.
    own = faces.keys(dance)
    for side in "LR":
        smile = MORE_SMILE * (1 - np.abs(own[:, at[f"Fac_Mth_{side}_Up"]]))
        own[:, at[f"Fac_Mth_{side}_Up"]] += smile
        own[:, at[f"Fac_Mth_{side}_Down"]] -= smile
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


if __name__ == "__main__":
    main()
