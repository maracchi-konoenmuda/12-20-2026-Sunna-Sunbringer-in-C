# How Sunna attacks and evades

**F** attacks and **X** evades. It is driving (`docs/driving.md`) with more clips: the states of her controller in a fight stand in her data file behind
those of town, with every crossing between them, and `src/driving.c` goes from one to the next in the same way.

## Where it is written

`tools/extract_character/Fighting.cs` has two lists and reads the rest from the controller:

- `movesInFight` and `attacks`: which states there are, and what she does in each. One more attack is its states, one line each.
- `presses`: which trigger of the controller a key of the viewer is (`Press` in `src/character.h`; the keys are in `src/act_keys.c`).

What the controller asks and nothing in the viewer brings about, such as a hit or a comrade, is in `neverSo`: a crossing that needs it is left out.

## A key that is pressed too early

The game's data has no time for that, neither in its settings nor in hers. It has the triggers of the controller: one stays set until a crossing uses it.
So a press waits until the clip can be left for it. Of two the later counts.

## Her weapons

The game's files have them switched off in all her figures, and only the clips of a fight size them, down to nothing while she does not hold them.
So they are seen in clips of a fight alone, whenever such a clip gives them a size, also if it is picked from the list. Outside of one they are put away, though the clips
of town leave them at full size.

## What she is doing

`playing_doing` in `src/playing.h` says it in one place, now or at a moment that is looked back at: which state she is in and by which clip, since when, at which frame she came into it and
at which she is, which key it answers, and which one waits. Two attacks of the same name one after the other differ in since when. A script's report has it in the line `state`. Her effects go by it: `docs/effects.md`.

## What differs from the game

- Her controllers of town and of a fight know nothing of one another. In town a key does here what it does in the state of a fight that is most like the one
  she is in (`MostLike` in `Fighting.cs`): standing, setting off, walking, running or turning back. She is back in her everyday self once a clip, a dance or a mood is picked, or **0**.
- Where she attacks: in the game that is up to its code, and to the enemies. Here it is straight ahead, or the way the keys ask for in the first 0.3 s of each attack.
- In the game each trigger waits by itself, so that an attack and an evade can wait at once. Here only the last key pressed does.
- What she earns for more power in the game changes some crossings. Here she has none of it.
- That her weapons are switched on in a fight is concluded from her clips: it stands nowhere in the data.
- In a fight the camera goes up with her when she leaps, as soon as her head or her middle is a little higher than as she stands (in the third attack a
  few centimetres), and looks a moment ahead, so that her head stays in the picture. **F2** and **F3** stay close on her. How the game's camera does it is not known.
- The camera pays no heed to her weapons. Her hammer is as large as she is: where it swings past the camera, it fills the picture for a moment.

The controller has no sprint in a fight, and no way from the run back to the walk but by stopping. So **Shift** makes no difference there, and **Ctrl** only as she sets off.
