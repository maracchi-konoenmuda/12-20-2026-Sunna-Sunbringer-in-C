"""Finds where the camera of a video stood at each beat of the song, and saves the picture of each beat lined up on the wall.

    python tools/studio_camera.py VIDEO STUDIO.json ROOM.json OUT_FOLDER
    python tools/studio_camera.py build/rehearsal-video/rehearsal.mp4 "the studio's camera.json" "the room's points.json" build/rehearsal-video/beats

A camera that stands on something soft or is touched does not stay where it was. Where it only turned, a picture can be laid over the first one as a whole. Where it was pushed it cannot: what is near went another way
than the wall. So each picture is turned back until it looks the way the first one does, which lines up the wall, and what is left is kept as how far the camera was pushed (poses.Studio.moved).

ROOM names points of the room that are always there, in the picture at the moment "second", and how to know how far away each is: {"second": 1.96, "walls": {"back": [[x, y], [x, y]]}, "points": {"corner": {"at":
[x, y], "wall": "back"}}}. A wall is upright and stands on the floor where these two points are. A point is on a "wall", or so many metres "high" over the floor, or on a wall that is seen in the mirror ("mirrored": true).

OUT_FOLDER gets a picture for each beat, called by bar and beat ("065.2.jpg"), and "cameras.json": of each beat how far the camera was pushed (metres to the right, up and away), and by how many pixels the points
of the room are off. "studio.json" is a copy of STUDIO. Where too few of them are to be seen, the beat lies between those beside it, and is said to. All of it is made of the video and stays on this computer.
"""

import concurrent.futures
import json
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares

import poses
import trio_dance
from movement import Wrong

PATCH, FAR = 15, 40   # pixels: half as wide as what is looked for around a point, and how far from where it is expected
NEAR = 8              # and how far once it is known roughly where the camera is
ALIKE = 0.85          # so much a patch has to look like the first one
FEWEST = 5            # points of the room, for a camera of its own
PIXELS = 0.7          # by so much a point is thought to be off,
PUSHED = 0.15         # metres, and by so much a camera to have been pushed, before anything is known
UNSURE = 0.05         # of how far away it is, a point of the room is thought to be further away or nearer than the first picture says
ROUNDS, AROUND = 3, 4  # how often points and cameras are settled by turns; and over so many beats before and after a camera is held steady
CAMERAS = "cameras.json"


def turned(ways):
    """The matrix of a turn that is given as an axis times how far, in radians."""
    far = np.linalg.norm(ways)
    x, y, z = ways / far if far > 1e-12 else np.zeros(3)
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(far) * cross + (1 - np.cos(far)) * cross @ cross


class Room:
    """Points of a room of which it is known where they are."""

    def __init__(self, studio, said):
        self.studio, self.second = studio, said["second"]
        self.names, self.at = list(said["points"]), np.array([point["at"] for point in said["points"].values()], float)
        self.places = np.array([self._place(point, said.get("walls", {})) for point in said["points"].values()])

    def _place(self, point, walls):
        if "high" in point:
            return self.studio.on_the_floor(np.array(point["at"], float), point["high"])
        if point.get("wall") not in walls:
            raise Wrong(f"The point at {point['at']} is on no wall that is known, and nothing says how high it is.")
        one, other = self.studio.on_the_floor(np.array(walls[point["wall"]], float))
        level = np.cross(other - one, [0, 1, 0])
        eye, way = self.studio.eye, self.studio.ways(np.array(point["at"], float))
        if point.get("mirrored"):  # it is on the wall as that is seen behind the mirror
            turn = self.studio.mirror
            one, level = turn[:3, :3] @ one + turn[:3, 3], turn[:3, :3] @ level
        return eye + way * (level @ (one - eye)) / (level @ way)

    def seen(self, turn, pushed):
        """Where in the picture the points are, after the camera was turned and pushed so."""
        there = (self.places - self.studio.eye - pushed) @ (turned(turn) @ self.studio.turn).T @ self.studio.lens.T
        return there[:, :2] / there[:, 2:]

    def solved(self, marks, start=None):
        """How the camera was turned and pushed when the points were seen there (nan: not seen), and which points were believed."""
        there = np.flatnonzero(~np.isnan(marks[:, 0]))
        start = np.zeros(6) if start is None else start

        def off(x, those):
            return np.concatenate([((self.seen(x[:3], x[3:]) - marks)[those] / PIXELS).ravel(), x[3:] / PUSHED])
        found = least_squares(off, start, args=(there,), loss="soft_l1", x_scale=(0.01, 0.01, 0.01, 0.1, 0.1, 0.1))
        good = there[np.linalg.norm(self.seen(found.x[:3], found.x[3:])[there] - marks[there], axis=1) < 4]
        if len(good) < FEWEST:
            return None
        found = least_squares(off, found.x, args=(good,), x_scale=(0.01, 0.01, 0.01, 0.1, 0.1, 0.1))
        return found.x, good


    def turned_only(self, marks, start, pushed):
        """How the camera was turned, if it was pushed so far."""
        there = np.flatnonzero(~np.isnan(marks[:, 0]))
        return least_squares(lambda turn: ((self.seen(turn, pushed) - marks)[there] / PIXELS).ravel(), start, loss="soft_l1", x_scale=0.01).x

    def corrected(self, rows, marks):
        """The same points, each where it goes best with all beats at which it is seen. In the first picture they are seen where they are, and are about as far away as they were thought to be."""
        eye, first = self.studio.eye, self.places.copy()
        for k, place in enumerate(first):
            far = np.linalg.norm(place - eye)
            there = [i for i, row in enumerate(rows) if row is not None and not np.isnan(marks[i][k, 0])]
            if len(there) < FEWEST:
                continue
            cameras = np.array([turned(rows[i][:3]) @ self.studio.turn for i in there])
            pushed, seen = np.array([rows[i][3:] for i in there]), np.array([marks[i][k] for i in there])

            def off(x):
                now = place + x
                at = np.einsum("bij,bj->bi", cameras, now - eye - pushed) @ self.studio.lens.T
                return np.concatenate([((at[:, :2] / at[:, 2:] - seen) / PIXELS / np.sqrt(len(there) / 20)).ravel(), (self.studio.see(now) - self.at[k]) / PIXELS * 3, x / (UNSURE * far)])
            self.places[k] = place + least_squares(off, np.zeros(3), loss="soft_l1").x


def steady(pushed):
    """Without what jumps to and fro: each is the middle one of those around it. Where the camera was pushed and stays there, that is kept as it is."""
    wide = np.pad(pushed, ((AROUND, AROUND), (0, 0)), "edge")
    return np.median([wide[k:k + len(pushed)] for k in range(2 * AROUND + 1)], 0)


def settled(room, marks, rows):
    """All beats together: where the points of the room are, and then how the camera was turned and pushed at each beat."""
    for _ in range(ROUNDS):
        room.corrected(rows, marks)
        rows = [found[0] if row is not None and (found := room.solved(those, row)) is not None else None for row, those in zip(rows, marks)]
    known = [row is not None for row in rows]
    all_of_them = between(rows)
    all_of_them[:, 3:] = steady(all_of_them[:, 3:])
    for i, there in enumerate(known):
        if there:
            all_of_them[i, :3] = room.turned_only(marks[i], all_of_them[i, :3], all_of_them[i, 3:])
    return all_of_them


def back_to_the_first(studio, turn):
    """What a picture is to be laid through so that it looks the way the first one did."""
    lens = studio.lens
    return lens @ turned(turn).T @ np.linalg.inv(lens)


def between(rows):
    """Beats without a camera lie between those beside them."""
    known = [i for i, row in enumerate(rows) if row is not None]
    if not known:
        raise Wrong("At no beat enough of the room is seen.")
    return np.stack([np.interp(range(len(rows)), known, [rows[i][k] for i in known]) for k in range(6)], 1)


def look_for(patch, picture, expected, far):
    """Where in a picture a patch is found, to a part of a pixel, and how alike it is there."""
    import cv2
    wide = patch.shape[0] // 2
    x, y = np.round(expected).astype(int) - wide - far
    size = 2 * (wide + far) + 1
    if x < 0 or y < 0 or x + size > picture.shape[1] or y + size > picture.shape[0]:
        return np.full(2, np.nan), 0.0
    fits = cv2.matchTemplate(picture[y:y + size, x:x + size], patch, cv2.TM_CCOEFF_NORMED)
    j, i = np.unravel_index(fits.argmax(), fits.shape)
    if not (0 < i < fits.shape[1] - 1 and 0 < j < fits.shape[0] - 1):
        return np.full(2, np.nan), 0.0
    part = lambda a, b, c: 0.5 * (a - c) / (a - 2 * b + c)
    return np.array([x + wide + i + part(*fits[j, i - 1:i + 2]), y + wide + j + part(*fits[j - 1:j + 2, i])]), float(fits[j, i])


def patches_of(room, picture):
    out = []
    for x, y in np.round(room.at).astype(int):
        if min(x, y) < PATCH or x + PATCH >= picture.shape[1] or y + PATCH >= picture.shape[0]:
            raise Wrong(f"The point at {x}, {y} is too close to the edge of the picture.")
        out.append(picture[y - PATCH:y + PATCH + 1, x - PATCH:x + PATCH + 1].copy())
    return out


def camera_of(room, patches, picture, start):
    """How the camera was turned and pushed for this picture, and where the points are in it: looked for widely first, and then once more from there."""
    shift = room.at - np.round(room.at)
    for far in (FAR, NEAR):
        expected = room.seen(start[:3], start[3:])
        marks = np.array([at + off if alike > ALIKE else [np.nan, np.nan] for (at, alike), off in zip((look_for(patch, picture, where, far) for patch, where in zip(patches, expected)), shift)])
        found = room.solved(marks, start) if (~np.isnan(marks[:, 0])).sum() >= FEWEST else None
        if found is None:
            return None
        start = found[0]
    marks[[k for k in range(len(marks)) if k not in found[1]]] = np.nan
    return start, marks


def beats(bars=trio_dance.BARS):
    """Each beat of the song, by its name, with its second."""
    return {f"{bar:03}.{beat}": trio_dance.bar(bar, beat) for bar in range(1, bars + 1) for beat in range(1, 5)}


def frames_of(given):
    """Reads these moments out of a video, one after the other, and saves them as they are."""
    import cv2
    video, those, out = given
    film = cv2.VideoCapture(str(video))
    rate = film.get(cv2.CAP_PROP_FPS)
    if not rate:
        raise Wrong(f"{video} is no video that can be read.")
    at = [round(second * rate) for second in those.values()]
    film.set(cv2.CAP_PROP_POS_FRAMES, at[0])
    now, saved = at[0], []
    for name, frame in zip(those, at):
        while now <= frame:
            if not film.grab():
                return saved
            now += 1
        done, picture = film.retrieve()
        if done:
            cv2.imencode(".png", picture, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tofile(out / f"{name}.raw.png")
            saved.append(name)
    return saved


def picture_at(path, how=None):
    import cv2
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR if how is None else how)


def line_up(video, studio, said, out, those=None):
    """All of it: gives what cameras.json has."""
    import cv2
    out.mkdir(parents=True, exist_ok=True)
    room, those = Room(studio, said), those or beats()
    frames_of((video, {"first": room.second}, out))
    names = list(those)
    shares = [{name: those[name] for name in part} for part in np.array_split(names, min(4, len(names)))]
    with concurrent.futures.ProcessPoolExecutor(len(shares)) as pool:
        names = [name for part in pool.map(frames_of, [(video, share, out) for share in shares]) for name in part]
    patches = patches_of(room, picture_at(out / "first.raw.png", cv2.IMREAD_GRAYSCALE))
    rows, marks, start = [], [], np.zeros(6)
    for name in names:
        found = camera_of(room, patches, picture_at(out / f"{name}.raw.png", cv2.IMREAD_GRAYSCALE), start)
        start = start if found is None else found[0]
        rows.append(None if found is None else start)
        marks.append(np.full_like(room.at, np.nan) if found is None else found[1])
    cameras, those_rows = {}, settled(room, marks, rows)
    for name, row, seen, was in zip(names, those_rows, marks, rows):
        raw, off = out / f"{name}.raw.png", np.linalg.norm(room.seen(row[:3], row[3:]) - seen, axis=1)
        lined = cv2.warpPerspective(picture_at(raw), back_to_the_first(studio, row[:3]), tuple(studio.size), flags=cv2.INTER_CUBIC)
        cv2.imencode(".jpg", lined, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(out / f"{name}.jpg")
        raw.unlink()
        about = {"between": True} if was is None else {"off": round(float(np.sqrt(np.nanmean(off ** 2))), 2), "points": int((~np.isnan(off)).sum())}
        cameras[name] = {"second": round(those[name], 4), "pushed": np.round(row[3:], 4).tolist(), "turned": np.round(np.degrees(row[:3]), 3).tolist(), **about}
    (out / "first.raw.png").unlink()
    (out / "studio.json").write_text(json.dumps(studio.said), encoding="utf-8")
    (out / CAMERAS).write_text(json.dumps(cameras, indent=0), encoding="utf-8")
    return cameras


def studios(studio, cameras, names):
    """The studio at each of these beats."""
    missing = [name for name in names if name not in cameras]
    if missing:
        raise Wrong(f"There is no camera for {missing[0]}.")
    return [studio.moved(np.array(cameras[name]["pushed"])) for name in names]


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    video, studio, room, out = map(pathlib.Path, sys.argv[1:])
    try:
        cameras = line_up(video, poses.Studio.read(studio), json.loads(room.read_text(encoding="utf-8")), out)
    except (Wrong, OSError) as wrong:
        sys.exit(str(wrong))
    guessed = [name for name, one in cameras.items() if one.get("between")]
    off = [one["off"] for one in cameras.values() if "off" in one]
    print(f"{len(cameras)} beats; the points of the room are off by {np.median(off):.2f} pixels on the median and {max(off):.2f} at the most.")
    if guessed:
        print(f"Between those beside them, as too little of the room is seen: {', '.join(guessed)}")


if __name__ == "__main__":
    main()
