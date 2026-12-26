"""One gap of the film from the reading to the movement that the extractor takes: carried over, laid in, and every shoe on its own sole.

    python tools/dance_from_video/lay_in.py GAP [FOLDER_WITH_CHARACTERS]          intro, verse-2, post-chorus-2 or ending

WORK/before has the film with room for the gaps, WORK/gaps what carry_over.py makes for them, WORK/read both together, and WORK/trio is what comes out. All frames outside the gap stay the very same bytes, so that what was
worked out of them is taken again. The characters are any finished files of the three: only their shoes are looked at.
"""

import pathlib
import shutil
import struct
import subprocess
import sys

from whole_song import GAPS, WORK

HERE = pathlib.Path(__file__).resolve().parent
HEAD, NAME = 24, 64  # bytes, as tools/movement.py writes them: of the file, and of a bone's or a shape's name
BONE, SHAPE = 28, 4  # bytes of each in one frame


def tracks(data):
    """Of each bone and shape of a movement file where its frames begin, and how many bytes it has in one."""
    frames, _, bones, shapes = struct.unpack_from("<IfII", data, 8)
    at = HEAD
    for k in range(bones + shapes):
        size = BONE if k < bones else SHAPE
        yield at + NAME, size
        at += NAME + size * frames


def with_frames(into, source, first, after, begins=0):
    """A movement file in which these frames are those of another, byte by byte. Begins: which frame of the film the other one has first."""
    out, count = bytearray(into), struct.unpack_from("<I", source, 8)[0]
    if into[12:HEAD] != source[12:HEAD] or not 0 <= first - begins <= after - begins <= count:
        raise ValueError("The two movements do not have the same bones, or not these frames.")
    for (a, size), (b, _) in zip(tracks(into), tracks(source)):
        if into[a - NAME : a] != source[b - NAME : b]:
            raise ValueError("The two movements do not have the same bones.")
        out[a + size * first : a + size * after] = source[b + size * (first - begins) : b + size * (after - begins)]
    return bytes(out)


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in GAPS:
        sys.exit(__doc__)
    gap, characters = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else WORK / "assets" / "characters"
    first, after, _ = GAPS[gap]
    subprocess.run([sys.executable, HERE / "carry_over.py", gap], check=True)
    (WORK / "read").mkdir(exist_ok=True)
    if not (WORK / "trio").exists():
        shutil.copytree(WORK / "before", WORK / "trio")
    for who in "CLR":
        film, piece = ((WORK / folder / name).read_bytes() for folder, name in (("before", f"{who}.motion"), ("gaps", f"{gap}-{who}.motion")))
        (WORK / "read" / f"{who}.motion").write_bytes(with_frames(film, piece, first, after, first))
    soled = WORK / f"soled-{gap}"
    soled.mkdir(exist_ok=True)
    free = {"intro": ["in"], "ending": ["out"]}.get(gap, [])
    subprocess.run([sys.executable, HERE / "shoes_on_floor.py", WORK / "read", soled, characters, str(first), str(after), *free], check=True)
    for who in "CLR":
        film = WORK / "trio" / f"{who}.motion"
        film.write_bytes(with_frames(film.read_bytes(), (soled / f"{who}.motion").read_bytes(), first, after))
    shutil.rmtree(soled)
    print(gap, "is laid into", WORK / "trio")


if __name__ == "__main__":
    main()
