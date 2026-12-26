# Sunna in C

A desktop viewer of Sunna and Sunbringer from Zenless Zone Zero, for Windows, written in C (C23) with Direct3D 11. They do what
you pick, and nothing by their own choice: how they look, move and sound comes from the game's own data.

It is at its beginning: Sunna stands on a bright stage, in her default outfit, in Cuteness or in Tea Break, and does what you pick from all the clips the game has for her,
both her dances and her moods among them, without a song yet. She attacks and evades by keys, with the game's effects. You can look at her from any side. Sunbringer has a room of her own, in her default outfit or in Moonlit: her clips, moods and expressions are the game's too, and it has no
dances for her. There she can change into her forms Lindverne and Campus Lead, who each have both outfits, and clips, moods and expressions of their own. Two things are not the game's: "Happy, eyes shut" (**J**) is made here for each of them, out of their own happy face, and Lindverne's shuts and opens her eyes as her Happy mood does ([why](docs/adr/0002-a-happy-face-with-eyes-shut.md)); and she and her forms dance Sunna's first dance (why: [Campus Lead](docs/adr/0005-campus-lead-dances-sunnas-dance.md), [the others](docs/adr/0006-sunbringer-and-lindverne-dance-it-too.md)). What it is to become is in
[the spec](docs/spec-sunna-and-sunbringer-viewer.md); the words used for it are in [the glossary](GLOSSARY.md).

## Build

You need 64-bit Windows 10 (1903 or later) or 11, and for the tests and the check of commits
[Python](https://www.python.org/) 3.12 or newer. Fetch the compiler once (a git worktree uses that of the main checkout); it is Clang, goes into `tools\llvm-mingw` (740 MB)
and installs nothing. In PowerShell or a Command Prompt, in the project's folder:

```
powershell -ExecutionPolicy Bypass -File tools\get_compiler.ps1
```

Then this builds the viewer:

```
.\build.cmd
```

Double-click `Open Sunna.cmd` or `Open Sunbringer.cmd` in the project's folder for the room of one of them. `build\sunna_viewer.exe` by itself opens Sunna's.

She has two sets of keys, as in the game: one of **town**, and one of **combat**. **Tab** goes from the one to the other, and the buttons at the left edge show the set that is on.

| In town | |
|---|---|
| **1**, **2** | her first and her second dance, from the beginning; she goes on until you pick something else. The game has none for Sunbringer and her forms: here all three have Sunna's first dance on **1** |
| **3** to **7** | a mood: happy, sad, shy, surprised, thinking. It is played whole; hold the key and it goes on until you let go of it, whatever else you press meanwhile. Sunbringer has four: happy, shy, special, thinking. Lindverne and Campus Lead have six, the last of them on **2** |
| **R T Y U I O P J** | an expression, laid over whatever she does: angry, happy, idle, sad, shy, surprised, thinking, and happy with her eyes shut. Again, and it is off |
| **W A S D** | drive her over the stage, as you see her: she runs. **Shift** to sprint, **Ctrl** to walk. Let go, and she comes to stand |
| **0** | she stands again where she is, facing the front; a mood ends by its own clip first |
| **F5** | her next form: from Sunbringer to Lindverne, to Campus Lead, and to Sunbringer again. With **Shift**, also with a click on its button, it goes the other way round; but not while **Shift** has her sprint. Between Sunbringer and Lindverne the game has clips for it, in which one leaves while the other comes. Into Campus Lead and out of her it has none: she is there at once, as anybody is who is driven, or if you press again meanwhile. Its button says who is there; Sunna has one form only ([how](docs/forms.md)) |
| **C** | Sunna's cat: hidden, and shown again |
| **Space** | pause, and go on |
| **Tab** | combat begins: she stands as in a fight, and the mouse is caught |
| **Drag** with the left button | go round her, and look from above or below; also over the top and down on her other side, upside down |
| **Drag** with the right button | move the camera sideways, up and down without turning it: what is under the mouse comes along |
| **Wheel** with the right button held | move the camera itself ahead, the way it looks, or back: past her too, but never through her |
| **Wheel** with the left button held | lean the camera over to its right, or back and to its left |

The left button turns the camera and the right one moves it. Where you have moved it to, it goes along with her, so far beside; it stays above the ground and within some 40 m of her.

| In combat | |
|---|---|
| **The mouse** | looks round |
| **Left button** | she attacks; again and again, and she goes through her four attacks. Pressed a little too early it waits. Out of an evade or a run it is another attack. Sunbringer and Lindverne have a set of their own each, Campus Lead has one attack; with all three, hold it and Sunbringer's held attack comes. Pressed again and again, it has Lindverne's fourth attack last longer ([how](docs/fighting.md)) |
| **Shift** or the **right button** | she evades: backwards, or forwards while she is driven. Sunbringer's forms: hold it in an evade forwards and go on with **W A S D**, and Sunbringer dashes for as long as you go, whichever form began it; the left button then attacks out of the dash |
| **E** | the special attack, or the EX special attack once she has the energy for it, or the second EX special attack while that is open to her: after Sunna's first, and after Sunbringer's held attack. The button says which it is now, and over it stands her energy, which time and her attacks bring ([how much](docs/fighting.md)). Sunbringer and Lindverne change into each other by all three, with both in view |
| **8** | the counter. For Campus Lead it stands for an enemy's blow, which she parries; Sunbringer then strikes back, or the left button or **E** brings the assist follow-up of whoever was there before Campus Lead |
| **9** | for Campus Lead alone: a heavy blow, which she parries as well |
| **W A S D** | drive her, as in town; **Ctrl** to walk |
| **Q** | the ultimate. Sunbringer and Lindverne have one each, and Campus Lead becomes Lindverne for it. Its beginning, or nearly all of it with those two, is seen through the game's own camera, which cannot be moved; then you look at her from behind |
| **M** | the chain attack; Campus Lead has none |
| **Space**, **C** | her next form, and the one before ([how](docs/forms.md)) |
| **P** | pause, and go on |
| **T** | Sunna's cat, which her special attacks call: hidden, and shown again |
| **Tab** or **Esc** | the fight is over: she stands as every day, Sunna's cat goes, and the cursor is yours again |

In the game an enemy's blow brings the counter and the parry, and a comrade the chain attack. There is neither here, so **8**, **9** and **M** stand for them. Look at another window, and the
mouse is free while combat goes on; a click on the stage catches it again.

| In both | |
|---|---|
| **G** | she looks at the camera, whatever she does; again, and she no longer does. Off whenever the viewer starts |
| **N** | the effects of her attacks and evades, and of Sunna's cat: off, and on again |
| **F1** to **F4** | the camera glides to her whole body, her upper body, her face or her back, and stays with that while she moves. Driven, she keeps her way until you press anew or turn the camera |
| **Home** | the camera glides back to where it was at the start, from wherever it is and however it is turned: before the stage, or while all three dance to where it sees all of them |
| **F12** | saves a picture of what you see, without the buttons, in the folder `pictures`, and says where it is |
| **V** | her next outfit; she goes on with what she does, from the same moment. Its button says which one she wears |
| **F6** | Sunbringer, Lindverne and Campus Lead dance ReDreaming Angel together, to the whole song ([what is whose](docs/adr/0007-three-forms-dance-together-by-keis-motion.md)). Without the files for that, which are not in this repository, there is no button for it and the key does nothing. The song is 191 seconds long; so far they stand hand in hand at 35 and dance from 48 to 98, 144 to 159 and 172 to 184, and stand in between. In combat the mouse stays caught meanwhile, and the other two are gone once she fights |
| **F7** | the same from the next part of the song on, such as its first chorus; with **Shift** from the beginning of this part, or in its first two seconds of the one before; after the last comes the first, and the other way round. In combat **Shift** evades, and **F7** goes on to the next part only. If they do not perform, it begins with the part you tried last. Its button says which part it is |
| **B** | the other stage: the plain one, or the background of her ultimate. Sunbringer has the plain one only ([why](#game-data)), and a card says so |
| **L** | the list of all her clips, with the reason why one cannot be played, and in which outfits a dance is. Type to search it; **Up**, **Down** and **Enter** or a click pick one. In combat the mouse is free as long as the list is open, until you click beside it |
| **H** | hides the buttons and the list, and shows them again |
| **Backspace** | play what she did backwards; the key to pause then stops it, and plays it forwards |
| **,** and **.** | pause, and one picture back or on; on from the last picture is a sixtieth of a second |
| **-** and **=** | slower and faster: 1, 1/2, 1/4 and 1/10 of her speed |
| **End** | she is live again, and goes on from where she was left |
| **F11** | full screen, and back |
| **Esc** | empties the search, shuts the list, or goes back from full screen; in combat it leaves that once the list is shut |
| **Wheel** | come closer, as near as 5 cm and never into her, or go back; over the list it moves that |

Each key has its button at the left edge. The viewer remembers the stage, the form, the outfit, the expression, the last clip and whether the cat, the effects, the buttons and the list are to
be seen, in `%LOCALAPPDATA%\Sunna in C\choices.txt`, for each character by themselves: what you choose in one room changes nothing in the other. A clip that goes somewhere, such as a run, is played where she stands; to have her get
somewhere, drive her.

The same is on the bar along the lower edge, where you can drag the knob to any moment of her last two minutes; meanwhile the camera moves as
ever. What you see there is what you saw, swing and expression included: standing still always a picture as it was, and in slow motion
also in between, though never between two outfits. If you ask her for anything while she is paused or looked back at, such as a clip or an expression, she is live again
and does it from where she was left. She is seen in the outfit she wore then, and live again in the one she was left in. Go on picture by picture, and she does what the keys that drive her ask by then. What is kept takes some 120 MB at 60 pictures a second, a little more while her cat is there, and never more than 256 MB: at 144 pictures a second
that is a little less than two minutes.

## Game data

**Game data is needed and is not included.** The models, textures, clips, sounds and music belong to HoYoverse. This repository holds only
code and tools of our own, and they work on your own copy of the game.

The viewer looks for a data file for each character in `assets\characters`, with a name that ends in `.character`, and shows
the one you name with `--character NAME`. Without that it is the one the program is called after, Sunna for `sunna_viewer.exe`, or the first if she is not there.
Without any it shows its stage and says what is missing, and a file that is damaged it refuses with the reason.

`tools\extract_character.cmd` makes these files out of the game. It needs the
[.NET 9 SDK](https://dotnet.microsoft.com/download/dotnet/9.0), and a build of [AnimeStudio](https://github.com/Escartem/AnimeStudio) that reads
your version of the game. Have AnimeStudio list what is in the game's bundles, once; that takes up to an hour:

```
AnimeStudio.CLI.exe "PATH\ZenlessZoneZero_Data" "FOLDER" --game ZZZ --map_op Both --map_type JSON --map_name zzz --types Animator Mesh AnimationClip
```

It writes `zzz.json` into that folder, and `zzz.bin` into a folder `Maps` where you are. Say where everything is, and name the character as the
game's files do, then as the viewer is to:

```
set GAME_DATA=PATH\ZenlessZoneZero_Data
set ANIME_STUDIO=the folder with AnimeStudio.dll
set GAME_INDEX=FOLDER\zzz.json
set GAME_MAP=Maps\zzz.bin
tools\extract_character.cmd Summer Sunna
```

This writes `assets\characters\Sunna.character` (287 MB) and takes a few seconds. An earlier file is replaced only when all has gone well.
For Sunbringer it is `tools\extract_character.cmd Sunbringer Sunbringer`, which writes `Sunbringer.character` (276 MB): herself in her default outfit, without Lindverne, who hangs on the same figure in the menus of the game.
Beside it goes a file for each other outfit: `Sunna.Cuteness.outfit` (29 MB), `Sunna.Tea-Break.outfit` (127 MB) and `Sunbringer.Moonlit.outfit` (70 MB); it holds only what the outfit does not share with the default one, so the two are
always made together. If one is missing or damaged, the others can be worn all the same.
Her forms are taken along: Lindverne into `Sunbringer.Lindverne.form` (235 MB) and `Sunbringer.Lindverne.Moonlit.outfit` (52 MB), Campus Lead into `Sunbringer.Campus-Lead.form` (147 MB) and
`Sunbringer.Campus-Lead.Moonlit.outfit` (142 MB), all laid out as the others are. If one of them is missing or damaged, the others can be chosen all the same; without any there is no button for it, and **F5** does nothing.
For the dance of three, `tools\trio_dance.py` makes a file for each dancer from Kei's motion, Sunna's dance and our key poses, which are in `key poses.json` in the folder that it writes to (`tools\hand_in_hand.py` says how). With the folder of those in the variable `TOGETHER`, `extract_character` gives each form her part;
`tools\trio_faces.py` then writes their faces, and `Sunbringer.together`, which says who stands where, and where in the song they dance. The song, all of it, is `assets\songs\Together_ReDreamingAngel.wav`; without it they dance to nothing.
`stretches.txt` beside those files says of what stretches the dance is joined. With `EXTRACT_KEEPS`, `EXTRACT_ONLY` and `EXTRACT_STRETCH` one of these is worked out for one form alone, and kept for when the files are written (`KeptWork.cs`).
What is in such files is written down in `src\character.h`, and how an outfit is put on in `docs\outfits.md`.
Beside it, it writes `assets\stages\Sunna.stage` (26 MB), the background of her ultimate (`src\backdrop.h`). Without that file there is only the plain stage, and **B** says so on a card;
if it is damaged, a card says that for a while, with the reason. Only a character whose ultimate has a flat picture behind it in the game can have one, as Sunna's
has. Sunbringer's plays in a space of its own, built of things and effects, with no such picture: so there is none for her.
Another file is `assets\cats\Sunna.cat` (12 MB), the cat that comes when she calls it ([how](docs/the-cat.md), `src\cat_file.h`). If it is missing or damaged, a card says so,
and she is seen without any.
The last file is `assets\characters\Sunna.effects` (214 MB; `Sunbringer.effects`, 432 MB, for all her forms), the effects of her attacks and evades and of her cat ([what is in it](docs/effects.md)). If it is missing or damaged, a card says so,
and she is seen without them. The tool names each effect that is left out, with the reason; a script's report does too.
All clips that bear the character's name are in it, and Lindverne's third normal attack and its end, whose names are broken in the game (`mistyped` in `Clips.cs`); of those that cannot be played, such as those laid over another in one outfit, only the name and the
reason. One that is made for one outfit alone can be picked in that. The tool also names what the clips move that is left out, as nothing hangs on it, and what of a material is. Of the tool only this goes
by who it is: the numbers by which each is driven (`Driving.cs`), which two clips have Sunbringer and Lindverne change into one another, and who of them attack together (`Forms.cs`), who dances another's dance (`Borrowed.cs`),
those two names that are broken (`Clips.cs`), and who fights by keys, with which attacks, effects and cat, what the special attacks cost (`Energy.cs`), and where the game says who is seen in them (`Fighting.cs`, `Zones.cs`, `Fades.cs`, `Effects.cs`, `EventTables.cs`, `Cat.cs`).

`tools\extract_character.cmd Summer --controller` prints how the game goes from clip to clip: of each state of a controller its clip, and each way
into another, from which frame, for what, into which frame and over how long. It takes the figure in town; name another after it, such as one of
the cat or of a form, and one that is not there has it list which are. It writes no file.

A check holds back commits, merges and pushes with game data in them, or files made from it: the hooks in `.githooks` run
`tools/check_commit.py`, which lets only small text files of our own kinds through, and none that look like data written out.
`build.cmd` turns it on in your clone (`git config core.hooksPath .githooks`), or says that nothing is checked, if git takes its hooks from elsewhere.
It cannot tell words or code copied out of the game from ours: that stays with whoever commits.
The same check holds back a commit that changes the number of a limit in a test (`assertLess` and its like), until its message has a line such as
`Limit: 0.03 -> 0.05, and why`. A limit that is worded anew or taken out it does not see: that is for whoever reviews.

## Test

```
.\build.cmd test
.\build.cmd test NAME
```

The second runs only the tests with NAME in their names, and lists them. Several run at once, and it ends with 1 if any fails (`tools/run_tests.py`). Every test of the viewer runs it as it is, hidden, with a
script of what the owner would do, and looks at the picture and the report it gives back. They draw on the processor alone, so no graphics
card is needed, and use characters made up of a few boxes (`tests/made_up.py`), so no game data is either. GitHub runs them too, for each pull request and on `main`
(`.github/workflows/tests.yml`). Those in `tests/test_window.py` open the viewer's real window, which is never shown: nothing appears on your screen while they run.
What only a shown window does they do not see. If a picture comes later than the screen could have shown it, the window's title says how many did; to measure that at any size, a script
has `play` (`src/script.h`). After a change to `window.c`, open the viewer and drag its edge, maximize it, go full screen
and back, and move it to a screen with other scaling, if you have one.

You can do the same by hand (`start /wait`, since a prompt does not wait for a program with a window):

```
cmd /c start /wait build\sunna_viewer.exe --script steps.txt
```

With `--window` after the script's name it goes through the real window, not shown. `src/script.h` lists what a script can say. A script neither reads nor changes
what you chose last; `--choices FILE` has it keep that in a file of its own. What **F12** saves goes only where `--pictures FOLDER` says. Such a one saves the stage as it is after one second:

```
resize 1280 720
wait 1
picture stage.png
report stage.txt
```

If you have the same figure as an FBX file and some of her clips as `.anim` files, as AnimeStudio exports them, this compares how a character
moves here with how [Blender](https://www.blender.org/) plays the same clips, at moments throughout each:

```
python tools\compare_with_blender.py Sunna MODEL.fbx "PATH\blender.exe" CLIP.anim ...
```

An export can hang a part on the wrong bones, as Sunbringer's cape is; it is put right by the model itself, and named. `Sunna.cat` instead of `Sunna` does it for her cat, and `Sunna.Cuteness` for that outfit, with its own FBX file. For `Sunna.Tea-Break` and `Sunbringer.Moonlit` give the outfit's own clip after the default outfit's: `CLIP.anim+OVER.anim`.

## Where things are

`Open Sunna.cmd` and `Open Sunbringer.cmd` open their rooms.

| In `src/` | What |
|---|---|
| `main.c` | the command line |
| `viewer.c` | what the owner asked for, and what comes of it; `viewer_report.c` writes it down for a script |
| `somebody.c` | all that belongs to one character who is on the stage, in each of their [forms](docs/forms.md) and [outfits](docs/outfits.md) |
| `song.c` | the song of the dance of three, kept in time with it |
| `alike.c` | which clip of one outfit is which of another |
| `window.c`, `script.c` | the two that run the viewer: the window, and a script without one |
| `drawing.h` | the one interface to the graphics card; `drawing_d3d11.c` and the `.hlsl` files are it for Direct3D 11 |
| `drawing.hlsl`, `view.hlsl` | the two stages, and what all shaders need |
| `marks.hlsl` | the marks on the ground while somebody is driven |
| `shadow.hlsl`, `glow.hlsl` | the shadows she casts, and the glow about what is bright |
| `figure.hlsl`, `face.hlsl` | who stands on it, in the game's drawn look: `docs/look.md` |
| `game_data.c` | whether the game data is there |
| `character.c` | a character's data file: what is in it, and whether it is whole |
| `cat.c` | the cat a character calls: when it comes, what it plays and how it goes ([how](docs/the-cat.md)); `cat_file.c` is the file it is in |
| `following.c` | how the cat goes along with them: whether it is to run, walk or stand, and which way |
| `backdrop.c` | the background of a character's ultimate, in a file of its own |
| `clip.c` | which clip is which, and where in one a moment lies: what a song would be kept in time by |
| `pose.c` | how a character is at that moment: the bones, what hangs on them, and the face |
| `playing.c` | what a character plays: what follows what, and what is held and let go |
| `passage.c`, `expression.c` | what passes them from one clip into the next, and the expression laid over it |
| `gaze.c` | how they look at the camera ([by what](docs/looking-at-the-camera.md)) |
| `controls.c`, `clip_list.c` | the buttons, and the list of clips with its search |
| `replay.c`, `recording.c` | how fast her time passes and what is looked back at; the last while, picture by picture |
| `replay_bar.c` | the bar along the lower edge |
| `paper.c`, `key.c` | what those are painted on, and the keys |
| `choices.c` | what you chose last |
| `driving.c` | drives a character over the stage by their own clips ([how](docs/driving.md)) |
| `feet.c` | keeps a foot where it came down meanwhile |
| `drive_keys.c` | the keys for that |
| `energy.c` | what their special attacks cost, and which of them there is enough for |
| `act_keys.c` | the keys that ask for something once: to attack in one way or another, or to evade ([how she does it](docs/fighting.md)) |
| `shot.c` | the game's own camera, for as long as they are in a clip that has one ([when](docs/fighting.md)) |
| `effects.c` | the effects of a clip: what began when and where, and how it is at any moment ([how](docs/effects.md)) |
| `effects_file.c` | the file they are in: what is in it, and whether it is whole; `reader.c` takes any such file apart |
| `particles.c`, `particles_seen.c` | what the particles of an effect do, and the sheets, ribbons and shapes they are seen as |
| `effects_seen.c` | what is to be seen of all effects in one picture: which triangles, and what each is drawn with |
| `after_images.c` | how she was a moment ago, which stays behind for a while in some attacks |
| `changing.c`, `swirl.c` | numbers and colours that change with time, and the noise that carries particles about |
| `effects_d3d11.c`, `effect.hlsl` | draws them by the game's own programs, and has light spread and the picture bend |
| `swing.c` | how what hangs on them swings where the clip leaves it still ([what does](docs/what-swings.md)) |
| `camera.c`, `sight.h`, `vector.h` | the camera that goes round, glides and follows; where a picture is seen from; and places and turns in space |
| `framing.c` | where she, her upper body and her face are for the one-key views, and which way they face |
| `outside.c` | how far the camera has to stay away so as not to be inside her |
| `saved_picture.c` | the pictures you save, and their names |
| `notice.c`, `picture.c`, `reason.c` | a card of words, a picture and its PNG, why something could not be done |

| In `tools/` | What |
|---|---|
| `get_compiler.ps1` | fetches the compiler |
| `compile_shader.c` | compiles the shaders while the viewer is built |
| `run_tests.py` | runs the tests, several at once |
| `gently.py` | runs a command at low priority on six processors, for while you play |
| `try_faults.py` | puts faults into copies of the project, and says which of them no test notices |
| `compare_dance.py` | holds the dance of three of one checkout against that of another, bone by bone |
| `movement.py` | knows for all tools of the dance what a movement is: the bones by one name for every form, where they are, legs that reach a place, and movement files |
| `motion_faults.py` | looks for faults in how somebody moves in a clip or a movement file, such as crossed legs, a snapping knee or eyes that never turn, and says at which second |
| `motion_profiles.py` | learns from the game's clips how each form moves in each situation, and holds a movement of our own against that: too fast, too still, a shoulder alone, off balance; the learnt file stays in `assets` |
| `poses.py` | reads poses in space from joints that are marked in the picture of one camera, by the lengths of the limbs, the floor, the mirror and how she can bend, and names the limbs of which it is not sure |
| `try_poses.py` | tries that on Kei's motion, where the answer is known: a table, and a page with pictures of what went in and what came out |
| `studio_camera.py` | takes the picture of each beat out of the video and lines them all up on the wall behind the dancers, and says for each beat where the camera was |
| `mark_joints.py`, `marks.py` | a page on which joints are set by hand on these pictures: which dancer, which joint, on which beat, and whether it is hidden; and the file they are kept in, from which `poses.py` reads |
| `dancer_lengths.py` | measures from joints that are marked in the picture and in the mirror how long each limb of the dancers is, and how sure that is |
| `joint_ranges.py` | learns from the clips of each form how far each joint goes about each axis, and warns where a movement goes further |
| `blocks_over_video.py` | lays blocks in the poses that were read over the dancers in the video, to be looked at |
| `over_the_skirt.py` | finds in finished files of the dance of three where a forearm or hand is in a skirt, and how far that arm is to go outwards; `trio_dance.py` takes it in, and the files are made once more |
| `check_commit.py` | keeps game data out of commits, and has changed limits of tests told |
| `extract_character.cmd`, `extract_character/` | take a character out of the game, into a data file; print a controller |
| `compare_with_blender.py` | holds how a character moves against Blender |
| `measure_driving.py` | holds the feet of a character who is driven against their own clips; `Sunbringer.Lindverne` names a form |
| `search_driving.py` | finds the numbers of driving that no clip gives |
| `trio_dance.py` | makes the parts of three dancers from Kei's motion, and says how many faults are in each stretch; `mmd_motion.py` reads such a motion, `stretches.py` joins what is danced again and has them stand in between |
| `hand_in_hand.py` | has them stand in a key pose in which they hold hands: finds where the hands meet for all of them at once, by the arms of each form |
| `footwork.py`, `steps.py` | have their feet stand still where they are down, and Lindverne go across the stage in steps with a rhythm |
| `trio_faces.py` | writes their faces into the finished files, and who stands where |
| `dance_from_video/` | makes the dance of three from the rehearsal video, step by step ([in which order](docs/dance-from-video.md)) |
| `dance_from_video/check.py` | looks over a piece of that dance before anybody is shown it: arms in clothes, feet that slide or sink, swaying, shoulders, room, hair that jumps |
