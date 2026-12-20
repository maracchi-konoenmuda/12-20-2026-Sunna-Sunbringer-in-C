# Sunna in C

A desktop viewer of Sunna and Sunbringer from Zenless Zone Zero, for Windows, written in C (C23) with Direct3D 11. They do what
you pick, and nothing by their own choice: how they look, move and sound comes from the game's own data.

It is at its beginning: a window opens on a bright stage, and nobody stands on it yet. What it is to become is in
[the spec](docs/spec-sunna-and-sunbringer-viewer.md); the words used for it are in [the glossary](GLOSSARY.md).

## Build

You need 64-bit Windows 10 (1903 or later) or 11, and for the tests and the check of commits
[Python](https://www.python.org/) 3.12 or newer. Fetch the compiler once; it is Clang, goes into `tools\llvm-mingw` (740 MB)
and installs nothing. In PowerShell or a Command Prompt, in the project's folder:

```
powershell -ExecutionPolicy Bypass -File tools\get_compiler.ps1
```

Then this builds the viewer, and double-clicking `build\sunna_viewer.exe` opens it:

```
.\build.cmd
```

| In the window | |
|---|---|
| **F11** | full screen, and back |
| **Esc** | back from full screen |

## Game data

**Game data is needed and is not included.** The models, textures, clips, sounds and music belong to HoYoverse. This repository holds only
code and tools of our own, and they work on your own copy of the game.

The viewer looks for a data file for each character in `assets\characters`, with a name that ends in `.character`. The tool that makes
these files out of the game does not exist yet; it comes with the next step,
["Sunna: Show her on the stage with her own textures, from any side" (#3)](https://github.com/maracchi-konoenmuda/12-20-2026-Sunna-in-C/issues/3). Until then the viewer shows its stage and
says what is missing.

A check holds back commits, merges and pushes with game data in them, or files made from it: the hooks in `.githooks` run
`tools/check_commit.py`, which lets only small text files of our own kinds through, and none that look like data written out.
`build.cmd` turns it on in your clone (`git config core.hooksPath .githooks`), or says that nothing is checked, if git takes its hooks from elsewhere.
It cannot tell words or code copied out of the game from ours: that stays with whoever commits.

## Test

```
.\build.cmd test
.\build.cmd test NAME
```

The second runs only the tests with NAME in their names, and lists them. Every test of the viewer runs it as it is, hidden, with a
script of what the owner would do, and looks at the picture and the report it gives back. They draw on the processor alone, so no graphics
card is needed. GitHub runs them too, after each push
(`.github/workflows/tests.yml`). Those in `tests/test_window.py` open the viewer's real window, which is never shown: nothing appears on your screen while they run.
What only a shown window does they do not see. After a change to `window.c`, open the viewer and drag its edge, maximize it, go full screen
and back, and move it to a screen with other scaling, if you have one.

You can do the same by hand (`start /wait`, since a prompt does not wait for a program with a window):

```
cmd /c start /wait build\sunna_viewer.exe --script steps.txt
```

With `--window` after the script's name it goes through the real window, not shown. `src/script.h` lists what a script can say. Such a one saves the stage as it is after one second:

```
resize 1280 720
wait 1
picture stage.png
report stage.txt
```

## Where things are

| In `src/` | What |
|---|---|
| `main.c` | the command line |
| `viewer.c` | what the owner asked for, and what comes of it |
| `window.c`, `script.c` | the two that run the viewer: the window, and a script without one |
| `drawing.h` | the one interface to the graphics card; `drawing_d3d11.c` and `drawing.hlsl` are it for Direct3D 11 |
| `game_data.c` | whether the game data is there |
| `notice.c`, `picture.c`, `reason.c` | a card of words, a picture and its PNG, why something could not be done |

| In `tools/` | What |
|---|---|
| `get_compiler.ps1` | fetches the compiler |
| `compile_shader.c` | compiles the shaders while the viewer is built |
| `check_commit.py` | keeps game data out of commits |
