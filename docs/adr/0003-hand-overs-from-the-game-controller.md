# Driving hands over from clip to clip as the game's controller does

Sunna is driven by her own clips in town (#12). Where she leaves one for another was a table written by hand, and from where into where
was measured: the two poses most alike. Between them the next clip began at once, and what had been seen and it did not have was left over
and faded. The owner decided on 2026-12-20 that all of it is to come from the game's own data, and nothing invented.

Her figure in town has a controller, `Avatar_Female_Size01_Summer_Controller_MainCity`, which the character extractor now reads. Of each of
the 18 states she is driven by it takes every transition to another of them, in the order the game tries them:

- from which frames of the clip, by its `FrameCount` conditions, or at which frame alone if it has an exit time;
- after how many frames played, by `Int_PlayedFrameCount`;
- for which wish of the player, by its other conditions; through the way into and out of the group of moving states (the selectors);
- into which frame of the next, or, where the game's automatic offset is on, so far into it as she is into the one she leaves, by its value
  and ratio;
- and over how many seconds the two are mixed.

The frames the game counts are what it goes by. Where it gives an exit time as a share as well, that share is older: the controller's copy
for a figure that the game moves itself has 0.945 for frame 104 of 110, where the owner's has 0.9 and 104. So a stop is played to its last
frame, 188 of `Run_End_L`, and mixed into standing over a tenth of a second.

The viewer mixes as Unity does: the clip she leaves plays on, and more of the next each moment, at an even pace, until there is nothing
else. Cut short by another crossing, the game mixes how she was then, held, into the next one; what is held carries her nowhere.

## Considered options

- **The poses most alike, and what is left over fading**: what was there. Smooth, but its own; the game enters a stop where its stride is.
- **The controller's crossings, with what is left over fading in place of the mixing**: the game's when and where, but not its how.
- **The controller's crossings, mixed as the game mixes them**: chosen.

## What the controller does not say, and how the viewer has it

- **Which conditions the keys meet.** Keys push all the way, as a stick pushed to its end. The sprint key is held, which is the game's way
  unless it is set to keep on sprinting once pressed (`Bool_MainCityKeepRunning`). Turning back and turning round are asked by triggers that
  the game's code sets; the viewer asks them as it did (#12): turning back at a run past 135 degrees, turning round on the spot from standing,
  at a walk, past 60. Transitions only for a figure the game moves itself are left out.
- **When the game's code lets her go on after turning round.** The controller lets her go as soon as she is asked to move, which would cut
  the turn short at once. She goes on once her clip has turned her. Sunbringer's controller does say it, at one frame alone for each way
  she may turn: 39 of 210 for a quarter turn, and 210, the last, for right round. The viewer differs from it twice (#33, `docs/driving.md`): it
  takes 39 for right round too, or she would stand there for 3.5 s with the key held down; and it lets her go from that frame on, not only
  at it, so that a key pressed later is answered at once.
- **Whether a held pose carries her anywhere.** Unity mixes the movement of the clips it plays; the viewer takes a held pose to carry none.
  The owner decided so on 2026-12-20, knowing that a sprint cut short can then jerk, rather than have it carry her on as the two clips did,
  which would be the viewer's own choice and not the game's data.
- **Her feet.** The controller has no IK on feet, so the game holds none: while two clips are mixed her feet go where the mixed clips have
  them. Otherwise the viewer holds them where they came down as it did (#12), as she turns by the keys.

## Consequences

- `CHARACTER_VERSION` is 10: a crossing holds a range of frames, the frames played, whether it exits, its entry and its blend. A driven clip
  no longer names what follows its end; an exit at its last frame does.
- Where the game cuts one mixing short by another, as keys pressed quickly one after another have it, her hips change speed at once: up to
  6.4 cm off an even way from one 60th of a second to the next in 300 rows of random keys, where it was up to 2.4; most of all a sprint cut
  short. The owner accepted that.
- Asked to stop, turn back or sprint, she does it on the next frame the controller allows, without waiting for a pose more like the next.
