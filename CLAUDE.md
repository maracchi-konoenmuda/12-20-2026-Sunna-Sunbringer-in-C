# Sunna in C

Words are defined in `GLOSSARY.md`, decisions in `docs/adr/`.

## Names say what a thing is for

Branches, worktrees, agents, documents and folders get a plain title for their job, such as `sunna-hair-swing` or "Port the particle effects".
Never a generated name (`nice-mahavira-2b65f8`), and never a bare number, letter or code.

## Stay with what the game's creators made

How the characters look, move, sound and behave comes from the game's own data. Do not invent personality, motion or dialogue for them.
The dance of three is the exception: where neither Kei's motion nor the game's clip has it, we make our own moves, after the video and by the motion profiles (`docs/adr/0009-we-make-moves-of-our-own.md`).
How the game goes from clip to clip is in a controller: `tools\extract_character.cmd Summer --controller` prints it (README.md, "Game data").
If the game's data contradicts a ticket or the spec, tell the owner before building it.

## A pull request leaves draft after one review

Repair what breaks something or can be seen, and have those repairs checked once. List the rest for the owner, and ask before another round.
Tell the owner of each limit changed and each difference from the game in it.

## The Robin projects are read only

`12-05-2026 Robin Rebuild`, `12-10-2026 Robin Rebuild` and the public Robin in C are references. Read them; change nothing in them.

## Building and writing files on this machine

Build and test from Git Bash: `cmd //c ".\\build.cmd test"`; only what a change touches: `cmd //c ".\\build.cmd test NAME"`.
While the owner plays a game, start builds and tests through `python tools/gently.py build.cmd test NAME`, one heavy job at a time.
Create source files with the Write tool, one call per file: a long shell command is refused whole.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues in `maracchi-konoenmuda/12-20-2026-Sunna-Sunbringer-in-C`, which is public. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default roles, each label named after its role. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
