"""Puts faults into copies of the project, one into each, and says which of them no test notices (CODING_STANDARDS.md, "A test is seen to fail").

    python tools/try_faults.py FAULTS.txt NAME...           runs the tests with any of these NAMEs in their names
    python tools/try_faults.py --of FOLDER FAULTS.txt NAME...    of the project in another folder

FAULTS.txt has one fault after the other: what it is, the file, the lines as they are, each behind a "-", and what they are to become, each behind a "+". Without a "+" they are left out.

    = The song goes on after she was stopped
    src/somebody.c
    -    them->worn->playing.to_song = false;

The lines have to be in the file just once. The same tests are run in a copy without a fault too, as they prove nothing if they fail there. It ends with 0 only if every fault is noticed.
Tests that need game data are skipped in the copies, as those have none.
"""

import concurrent.futures
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

AT_ONCE = 4
LEFT_OUT = shutil.ignore_patterns("llvm-mingw", "__pycache__")


def read(text):
    """Of each fault what it is, the file, and the lines before and after."""
    faults = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("="):
            faults.append((line[1:].strip(), [], [], []))
        elif faults and line[:1] in ("-", "+"):
            faults[-1][2 if line[0] == "-" else 3].append(line[1:])
        elif faults and line.strip() and not faults[-1][1]:
            faults[-1][1].append(line.strip())
        elif line.strip():
            sys.exit(f"Line {number} of the faults belongs to none: {line}")
    for what, file, before, _ in faults:
        if not file or not before:
            sys.exit(f"The fault says no file, or no line of it: {what}")
    return [(what, file[0], "".join(f"{one}\n" for one in before), "".join(f"{one}\n" for one in after)) for what, file, before, after in faults]


def with_fault(root, file, before, after):
    """The file with that fault in it, its line ends left as they are."""
    text = (root / file).read_bytes().decode("utf-8")
    ends = "\r\n" if "\r\n" in text else "\n"
    text = "\n" + text.replace("\r\n", "\n")  # so that only whole lines are found
    if text.count("\n" + before) != 1:
        sys.exit(f"These lines are in {file} {text.count(chr(10) + before)} times, not once:\n{before}")
    return text.replace("\n" + before, "\n" + after)[1:].replace("\n", ends).encode("utf-8")


def surroundings(root):
    """With the compiler, which build.cmd finds by itself only in a checkout."""
    around = dict(os.environ, PYTHONIOENCODING="utf-8")
    places = [around["LLVM_MINGW"]] if "LLVM_MINGW" in around else [root / "tools/llvm-mingw"]
    asked = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=root, capture_output=True, text=True)
    if not asked.returncode:
        places.append(pathlib.Path(asked.stdout.strip()).parent / "tools/llvm-mingw")
    for place in map(pathlib.Path, places):
        if (place / "bin").is_dir():
            around.update(LLVM_MINGW=str(place), PATH=f"{place / 'bin'};{around['PATH']}")
            break
    return around


def run(root, folder, around, names, fault):
    """How the tests went in a copy: "noticed" if one failed, "NOT NOTICED" if none did, or else why that is not known; and what there is to read."""
    for part in ("src", "tests", "tools"):
        if (root / part).is_dir():
            shutil.copytree(root / part, folder / part, ignore=LEFT_OUT)
    if (root / "build/objects").is_dir():
        shutil.copytree(root / "build/objects", folder / "build/objects")  # so that only what has the fault is compiled
    for file in ("Makefile", "build.cmd"):
        if (root / file).is_file():
            shutil.copy2(root / file, folder)
    if fault:
        (folder / fault[1]).write_bytes(with_fault(root, *fault[1:]))
    if (folder / "build.cmd").is_file():
        built = subprocess.run([folder / "build.cmd"], cwd=folder, env=around, capture_output=True, text=True, errors="replace")
        if built.returncode:
            return "CANNOT BE BUILT", built.stdout + built.stderr
    chosen = [word for name in names for word in ("-k", name)]
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-f", "-s", "tests", *chosen], cwd=folder, env=around, capture_output=True, text=True, errors="replace")
    if not re.search(r"^Ran [1-9]", done.stderr, re.MULTILINE):
        return "NO TEST RAN", done.stderr
    return ("noticed" if done.returncode else "NOT NOTICED"), done.stderr


def main():
    given = sys.argv[1:]
    root = pathlib.Path(__file__).resolve().parent.parent
    if given[:1] == ["--of"] and len(given) > 1:
        root, given = pathlib.Path(given[1]).resolve(), given[2:]
    if len(given) < 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(errors="replace")
    faults, names = read(pathlib.Path(given[0]).read_text(encoding="utf-8")), given[1:]
    if not faults:
        sys.exit(f"There is no fault in {given[0]}.")
    for _, *fault in faults:
        with_fault(root, *fault)
    around, unnoticed = surroundings(root), 0
    with tempfile.TemporaryDirectory(prefix="sunna faults ", ignore_cleanup_errors=True) as copies, concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        running = [pool.submit(run, root, pathlib.Path(copies) / str(i), around, names, fault) for i, fault in enumerate([None, *faults])]
        state, said = running[0].result()
        if state != "NOT NOTICED":
            pool.shutdown(cancel_futures=True)
            sys.exit(f"Without any fault these tests do not pass, so they prove nothing ({'one fails' if state == 'noticed' else state.lower()}):\n{said}")
        for (what, *_), done in zip(faults, running[1:]):
            state, said = done.result()
            by = re.search(r"^(?:FAIL|ERROR): (\w+)", said, re.MULTILINE)
            print(f"{state}  {what}" + (f"  ({by[1]})" if state == "noticed" and by else ""), flush=True)
            if state not in ("noticed", "NOT NOTICED"):
                print(said)
            unnoticed += state != "noticed"
    print(f"{len(faults) - unnoticed} of {len(faults)} faults are noticed.")
    return 1 if unnoticed else 0


if __name__ == "__main__":
    sys.exit(main())
