"""Runs the viewer with nothing to be seen on the screen, by a script of what the owner would do, and reads what it gives back."""

import pathlib
import struct
import subprocess
import tempfile
import unittest
import zlib

import made_up

ROOT = pathlib.Path(__file__).resolve().parent.parent
VIEWER = ROOT / "build" / "sunna_viewer.exe"


class Picture:
    """A PNG as the viewer saves it: 8 bits each of red, green and blue."""

    def __init__(self, path):
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"{path} is not a PNG")
        packed, at = b"", 8
        while at < len(data):
            length, kind = struct.unpack(">I4s", data[at : at + 8])
            body = data[at + 8 : at + 8 + length]
            if kind == b"IHDR":
                self.width, self.height, *form = struct.unpack(">IIBBBBB", body)
                if form != [8, 2, 0, 0, 0]:
                    raise ValueError(f"{path} is not plain 8-bit RGB: {form}")
            elif kind == b"IDAT":
                packed += body
            at += 12 + length
        self._undo_filters(zlib.decompress(packed))

    def _undo_filters(self, raw):
        step, stride = 3, self.width * 3
        self.rows, above = [], bytearray(stride)
        for y in range(self.height):
            start = y * (stride + 1)
            kind, row = raw[start], bytearray(raw[start + 1 : start + 1 + stride])
            for i in range(stride if kind else 0):
                left = row[i - step] if i >= step else 0
                up = above[i]
                if kind == 1:
                    guess = left
                elif kind == 2:
                    guess = up
                elif kind == 3:
                    guess = (left + up) // 2
                else:
                    corner = above[i - step] if i >= step else 0
                    _, _, guess = min(
                        (abs(up - corner), 0, left),
                        (abs(left - corner), 1, up),
                        (abs(left + up - 2 * corner), 2, corner),
                    )
                row[i] = (row[i] + guess) & 255
            self.rows.append(row)
            above = row

    def pixel(self, x, y):
        return tuple(self.rows[y][x * 3 : x * 3 + 3])

    def box_of(self, wanted):
        """Left, top, right and bottom of the pixels for which wanted(red, green, blue) holds; right and bottom are past the last."""
        xs, ys = set(), set()
        for y, row in enumerate(self.rows):
            for x in range(self.width):
                if wanted(*row[x * 3 : x * 3 + 3]):
                    xs.add(x)
                    ys.add(y)
        return (min(xs), min(ys), max(xs) + 1, max(ys) + 1) if xs else None


class HiddenRun(unittest.TestCase):
    """A test with a folder of its own, gone afterwards. The viewer runs in it, and draws on the processor alone."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sunna viewer ")
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def run_viewer(self, script, *options, game_data=True, character=None, stage=None, outfits=None, forms=None, cat=None, effects=None, together=None, buttons=False):
        """What the viewer said, after doing the script. Its game data is a made-up folder, with or without a character in it: that of
        these bytes, or one too small to be seen; with these bytes as the background of their ultimate, if any, as their cat, as their effects, with
        that text as who of them dances where, and as their other outfits and forms, by their names ("Night.Blue" is an outfit of the form Night). The buttons are out of the picture, unless they are
        asked for; nothing of what the owner of this machine has chosen is read or changed."""
        assets = self.folder / ("with data" if game_data else "without data")
        (assets / "characters").mkdir(parents=True, exist_ok=True)
        if game_data:
            (assets / "characters" / "somebody.character").write_bytes(made_up.speck() if character is None else character)
        for old in [*(assets / "characters").glob("*.outfit"), *(assets / "characters").glob("*.form")]:
            old.unlink()
        for name, outfit in (outfits or {}).items():
            (assets / "characters" / f"somebody.{name}.outfit").write_bytes(outfit)
        for name, form in (forms or {}).items():
            (assets / "characters" / f"somebody.{name}.form").write_bytes(form)
        (assets / "stages" / "somebody.stage").unlink(missing_ok=True)
        if stage is not None:
            (assets / "stages").mkdir(exist_ok=True)
            (assets / "stages" / "somebody.stage").write_bytes(stage)
        (assets / "cats" / "somebody.cat").unlink(missing_ok=True)
        if cat is not None:
            (assets / "cats").mkdir(exist_ok=True)
            (assets / "cats" / "somebody.cat").write_bytes(cat)
        (assets / "characters" / "somebody.effects").unlink(missing_ok=True)
        if effects is not None:
            (assets / "characters" / "somebody.effects").write_bytes(effects)
        (assets / "characters" / "somebody.together").unlink(missing_ok=True)
        if together is not None:
            (assets / "characters" / "somebody.together").write_text(together, encoding="utf-8")
        (self.folder / "script.txt").write_text(script, encoding="utf-8")
        if not buttons:
            (self.folder / "choices.txt").write_text("buttons: hidden\n", encoding="utf-8")
            options = ("--choices", "choices.txt", *options)
        return subprocess.run(
            [VIEWER, "--script", "script.txt", "--processor", "--assets", assets, *options],
            cwd=self.folder, capture_output=True, text=True, encoding="utf-8", timeout=60,
        )

    def do(self, script, **more):
        """The same, for a script that is to succeed."""
        done = self.run_viewer(script, **more)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def picture(self, name):
        return Picture(self.folder / name)

    def report(self, name):
        """What stands in a report: "name: value" on each line."""
        lines = (self.folder / name).read_text(encoding="utf-8").splitlines()
        return dict(line.split(": ", 1) for line in lines)
