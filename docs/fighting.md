# How Sunna attacks and evades

**F** attacks and **X** evades; **E**, **Z**, **K** and **8** are her special attack, her two EX special attacks and her counter. It is driving (`docs/driving.md`) with more clips: the states of her controller in a fight stand in her data file behind
those of town, with every crossing between them, and `src/driving.c` goes from one to the next in the same way.

## Where it is written

`tools/extract_character/Fighting.cs` has two lists and reads the rest from the controller:

- `movesInFight` and `attacks`: which states there are, and what she does in each. One more attack is its states, one line each.
- `keys`: which trigger of the controller a key of the viewer is, and what else is so while it is asked for (`Press` in `src/character.h`; the keys are in `src/act_keys.c`).

What the controller asks and nothing in the viewer brings about, such as a hit or a comrade, is in `neverSo`: a crossing that needs it is left out.

## Which special attack, and when the counter

In the game one button does all three special attacks, and what she has at the time decides:

| In the game | Here |
|---|---|
| The special attack, while she has too little energy for more | **E** |
| The first EX special attack, once she has enough; it uses the energy up | **Z** |
| The second one, for 30 s after the first, once | **K**, at any time and as often as you like |
| The counter: the button of the normal attack, right after an enemy's blow was evaded at the last moment | **8**, wherever a normal attack can begin |

The viewer has neither energy nor enemies, so each has a key of its own. **K** in the first 0.6 s of the first EX special leads straight into the second, as holding the button does in the game.
If an enemy is close, the game plays another clip in place of the first EX special, in which she leaps back and not forwards. It never comes here, and is in the list of all clips.

## A key that is pressed too early

The game's data has no time for that, neither in its settings nor in hers. It has the triggers of the controller: one stays set until a crossing uses it.
So a press waits until the clip can be left for it. Of two the later counts.

## Her weapons

The game's files have them switched off in all her figures. Two things say when one is seen in a fight, and both have to:

- a table of the game's, `AnimatorZone`, with the frames of each state in which her hammer, her gun and her phone are drawn (`tools/extract_character/Zones.cs`);
- the size that the clip gives them, down to nothing while she does not hold them.

The same table takes something off her: the small hammer that hangs on her bag is gone for as long as she holds the big one. All that is the same in her three outfits, and holds
for a clip that is picked from the list too. A few clips are played by no state of the controller, such as an attack together with a comrade: there the size alone says it.
Outside of a fight her weapons are put away, though the clips of town leave them at full size.

Those clips also have them lying metres away from her. So where one clip goes over into another, a weapon that only one of the two shows is in her hand as that one has it, from the
first to the last, and only its size is mixed (`pose_weapon` in `src/pose.h`). One that both show goes over as she does.

Her phone is drawn in none of these attacks. The clips of her EX specials have it at full size, but under the ground.

## What she is doing

`playing_doing` in `src/playing.h` says it in one place, now or at a moment that is looked back at: which state she is in and by which clip, since when, at which frame she came into it and
at which she is, which key it answers, and which one waits. Two attacks of the same name one after the other differ in since when. A script's report has it in the line `state`. Her effects go by it: `docs/effects.md`.

## What differs from the game

- Her controllers of town and of a fight know nothing of one another. In town a key does here what it does in the state of a fight that is most like the one
  she is in (`MostLike` in `Fighting.cs`): standing, setting off, walking, running or turning back. She is back in her everyday self once a clip, a dance or a mood is picked, or **0**.
- Where she attacks: in the game that is up to its code, and to the enemies. Here it is straight ahead, or the way the keys ask for in the first 0.3 s of each attack.
- In the game each trigger waits by itself, so that an attack and an evade can wait at once. Here only the last key pressed does.
- After her first EX special attack the game gives only the second for a while. Here **E** and **Z** work then too.
- The second EX special attack has a camera of its own in the game, and time slows down after an evade at the last moment. Neither is built.
- What she earns for more power in the game changes some crossings. Here she has none of it.
- In a fight the camera goes up with her when she leaps, as soon as her head or her middle is a little higher than as she stands (in the third attack a
  few centimetres), and looks a moment ahead, so that her head stays in the picture. **F2** and **F3** stay close on her. How the game's camera does it is not known.
- The camera pays no heed to her weapons. Her hammer is as large as she is: where it swings past the camera, it fills the picture for a moment.

The controller has no sprint in a fight, and no way from the run back to the walk but by stopping. So **Shift** makes no difference there, and **Ctrl** only as she sets off.
