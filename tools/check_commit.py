"""Refuses game data, and anything made from it, in a commit. This repository is public, and game data belongs to HoYoverse.

It does not try to know the game's files. It knows ours: text, of a few kinds, written by hand. All else is refused, and so is text
that looks like data written out. A new kind of file of our own is added to KINDS or NAMES, on purpose. It guards against
mistakes: words copied from the game into a document, or a shader of the game's as source, look like ours to it.

    python tools/check_commit.py           what is about to be committed (.githooks/pre-commit and pre-merge-commit)
    python tools/check_commit.py --push    what is about to be pushed, as git tells .githooks/pre-push: each commit of it, since
                                           what came in by a cherry-pick or was taken out again would be public all the same
    python tools/check_commit.py --all     everything that is staged or committed now

It also refuses a commit that changes a limit in a test, unless its message has a line for each that gives both numbers and why:

    Limit: 0.03 -> 0.05, as the game mixes two clips so

    python tools/check_commit.py --message FILE    the message of what is about to be committed (.githooks/commit-msg)

A looser limit is the owner's to accept (CODING_STANDARDS.md), so nobody is to come upon one by chance. It knows a limit by the line of
the assertion it stands in. One that is worded anew, taken out, on a line below its assertion or in a name of its own is left to whoever
reviews; so is every limit in a merge: what comes in by it was told where it was made, but what is
decided in it by hand was not.
"""

import re
import subprocess
import sys

KINDS = (".c", ".h", ".hlsl", ".py", ".cs", ".ps1", ".cmd", ".md")
NAMES = ("Makefile", "LICENSE", ".gitignore", ".gitattributes", "src/viewer.manifest", "src/viewer_manifest.rc",
         "tools/extract_character/extract_character.csproj",
         ".githooks/pre-commit", ".githooks/commit-msg", ".githooks/pre-merge-commit", ".githooks/pre-push", ".github/workflows/tests.yml")
DATA_FOLDERS = {"assets", "pictures", "build"}  # wherever they lie

LARGEST = 200_000       # bytes
LONGEST_LINE = 2_000    # letters
MANY_NUMBERS = 300      # in one file, when they are also more than half of what is in it
MUCH_PACKED = 2_000     # letters in all

NUMBER = re.compile(r"""(?<![\w.])(?:
    0x[0-9a-fA-F]+[uUlL]* |
    (?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?[fFuUlL]* |
    [0-9a-fA-F]{2} | [0-9a-fA-F]{4} | [0-9a-fA-F]{8}    # bytes, two, or four of them, as a dump has them
)(?!\w)""", re.VERBOSE)
PACKED = re.compile(r"[A-Za-z0-9+/=]{40,}")  # base64 or hex: no word of ours is as long
WRITTEN = re.compile(r"[\w.]")

LIMITS = re.compile(r"\bassert(?:Less|Greater|LessEqual|GreaterEqual|AlmostEqual)\(|\bassertTrue\(.*[<>]")
A_NUMBER = re.compile(r"(?<![\w.])-?(?:\d(?:_?\d)*\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def git(*arguments):
    return subprocess.run(["git", *arguments], check=True, capture_output=True).stdout


def changed(*command):
    """Mode, content's id and name of each file that a git command of the diff family names as new or different."""
    parts = git(*command, "--raw", "--no-abbrev", "--no-renames", "--diff-filter=d", "-z").decode().split("\0")[:-1]
    for about, name in zip(parts[::2], parts[1::2]):
        _, mode, _, blob, _ = about.split()
        yield mode, blob, name


def staged():
    for entry in git("ls-files", "--stage", "-z").decode().split("\0")[:-1]:
        about, name = entry.split("\t", 1)
        mode, blob, _ = about.split()
        yield mode, blob, name


def pushed():
    """Git gives a line for each branch: its name and commit here, its name and commit there. No commit, all zeros, deletes it."""
    commits = [line.split()[1] for line in sys.stdin if line.strip()]
    commits = [commit for commit in commits if commit.strip("0")]
    if commits:
        for commit in git("rev-list", *commits, "--not", "--remotes").decode().split():
            yield from changed("diff-tree", "-r", "-m", "--root", "--no-commit-id", commit)


def why_not(mode, blob, name):
    """Why the file may not be committed, or None."""
    if mode not in ("100644", "100755"):
        return "is a link or another repository, not a file"
    for folder in name.split("/")[:-1]:
        if folder.lower() in DATA_FOLDERS:
            return f"lies in a folder {folder}, which stays on this machine"
    if name not in NAMES and not name.endswith(KINDS):
        return "is not of a kind this repository holds (KINDS and NAMES in tools/check_commit.py)"
    if int(git("cat-file", "-s", blob)) > LARGEST:
        return f"is too large to be written by hand: over {LARGEST} bytes"
    content = git("cat-file", "blob", blob)
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return "is not text"
    if "\0" in text:
        return "is not text"
    if max(map(len, text.splitlines()), default=0) > LONGEST_LINE:
        return f"has a line of over {LONGEST_LINE} letters, as data written out has"
    if sum(map(len, PACKED.findall(text))) > MUCH_PACKED:
        return "has data packed into letters (base64 or hex)"
    numbers = NUMBER.findall(text)
    if len(numbers) > MANY_NUMBERS and sum(map(len, numbers)) * 2 > len(WRITTEN.findall(text)):
        return "is mostly numbers, as data written out is"
    return None


def shape_of(limit):
    """The assertion without its numbers, and whether what is just at the limit passes."""
    return A_NUMBER.sub("#", limit).replace("Equal(", "(").replace("<=", "<").replace(">=", ">")


def limits_changed():
    """What is staged of the tests: each limit that was taken out and put in again with other numbers, as those that differ."""
    out, into = [], []
    for line in [*git("diff", "--cached", "--unified=0", "--no-color", "--no-ext-diff", "--", "tests").decode("utf-8", "replace").splitlines(), "@@"]:
        if line.startswith(("@@", "diff ")):
            for was in out:
                now = next((now for now in into if shape_of(now) == shape_of(was)), None)
                if now is not None:
                    into.remove(now)
                    pairs = [pair for pair in zip(A_NUMBER.findall(was), A_NUMBER.findall(now)) if pair[0] != pair[1]]
                    if pairs:
                        yield now, pairs
            out, into = [], []
        elif line[:1] in "+-" and not line.startswith(("+++", "---")) and LIMITS.search(line):
            (out if line[0] == "-" else into).append(line[1:].split("  #")[0].strip())


def limits_untold(message):
    """The old number and then the new one stand in a line of the message, however they are written."""
    if subprocess.run(["git", "rev-parse", "--quiet", "--verify", "MERGE_HEAD"], capture_output=True).returncode == 0:
        return
    told = [[float(number) for number in A_NUMBER.findall(line.replace("->", " "))] for line in message.splitlines() if line.lstrip().startswith("Limit:")]
    for now, pairs in limits_changed():
        if not all(any(float(was) in line and float(is_now) in line[line.index(float(was)) + 1:] for line in told) for was, is_now in pairs):
            yield f"A limit of a test is changed and the message does not say so: {now}\n" + "".join(
                f"    Limit: {was} -> {is_now}, and why\n" for was, is_now in pairs)


def main():
    sys.stderr.reconfigure(encoding="utf-8")
    which = sys.argv[1:]
    if len(which) == 2 and which[0] == "--message":
        with open(which[1], encoding="utf-8", errors="replace") as file:
            untold = list(limits_untold(file.read()))
        print("".join(untold), end="", file=sys.stderr)
        return 1 if untold else 0
    if which == ["--all"]:
        files = staged()
    elif which == ["--push"]:
        files = pushed()
    elif not which:
        files = changed("diff", "--cached")
    else:
        sys.exit(f"There is no such option: {' '.join(which)}")
    refused = False
    for mode, blob, name in sorted(set(files)):
        reason = why_not(mode, blob, name)
        if reason:
            print(f"{name} {reason}", file=sys.stderr)
            refused = True
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
