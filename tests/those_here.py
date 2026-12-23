"""Those who were taken out of the game, one by one. A form is laid out as a character is (docs/forms.md), so here each is one by herself, named as the game names her: what is tried on
everybody is tried on her too. Only who has them can run such tests."""

import os
import pathlib
import tempfile

from hidden_run import ROOT

OWN = ROOT / "assets" / "characters"

_folder = tempfile.TemporaryDirectory(prefix="those here ", dir=ROOT / "build")  # where links to the files can be: they are large
ASSETS = pathlib.Path(_folder.name)
FOLDER = ASSETS / "characters"
FOLDER.mkdir()
for _file in OWN.glob("*.*"):
    *_whose, _called, _kind = _file.name.split(".")
    if _kind in ("character", "form"):
        os.link(_file, FOLDER / f"{_called}.character")
    elif _kind == "outfit":
        os.link(_file, FOLDER / f"{_whose[-1]}.{_called}.outfit")
(ASSETS / "cats").mkdir()
for _file in (OWN.parent / "cats").glob("*.cat"):  # beside whoever calls it
    os.link(_file, ASSETS / "cats" / _file.name)
FILES = sorted(FOLDER.glob("*.character"))


def of_the_body(report, bone):
    """Where a bone is that everybody has: what the game calls it begins with the number of the skeleton, which is another one for a form."""
    return next([float(x) for x in report[name].split()] for name in (f"bone Bip00{number} {bone}" for number in (1, 2, 3)) if name in report)
