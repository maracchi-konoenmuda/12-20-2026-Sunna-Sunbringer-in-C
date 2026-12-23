# How a character is driven

W, A, S and D have her go that way as the owner sees her, by the town clips the game has for it. The design follows the 12-10 Robin Rebuild.
How she attacks and evades goes the same way, by the clips of a fight: `docs/fighting.md`.

**Whose the numbers are.** What goes by her body or her clips is each character's own and stands in her data file (`DrivingHead` in `src/character.h`);
nothing of Sunna's is taken over for Sunbringer. `tools/extract_character/Driving.cs` puts it there:

- read from her controller in town: which clip can be left where, into which pose of which, and over how long the two are mixed;
- measured in her clips: which feet are down when, how near the ground her feet come, how fast she goes;
- searched for her (`found`): how quickly she turns, and when a foot steps;
- set for her by hand (`built`): how far a foot and her hips may give way, how high a step goes, how long she counts as setting off, and from
  which angle on she turns by a clip of its own.

What belongs to the method and to nobody's body stays in `src/driving.c` and `src/feet.c`: for how long what was seen as she is first driven
fades, how soon a key let go counts, the times in which something gets most of the way, and shares such as how straight a leg may be.

## Which clip follows which

The controller of her figure in town says it all, and `Driving.cs` reads it out of the game: of each of the 18 states she is driven by, every
way into another of them, in the order the game tries them. Each is a *crossing*: from which frames of the clip, or at which frame alone; after
how many frames played; for which wish of the player; into which frame of the next, or as far into it as she is into her stride; and for how
long the two are mixed. Stopping from a run, for one, she goes into `Run_End_L` from frames 0 to 21 of `Run_Loop` and into `Run_End_R` from 22
on, at its beginning, over a fifth of a second; stopping from a walk, into one of four ends by her stride, and so far into it as she is
through hers. Sunbringer's lets her stop from a run only as frame 18 or 40 of the 44 is passed, or 14 or 32 of the 36 of a sprint, so she takes up to
0.37 s until she begins to stop. While she is driven the viewer takes the first crossing that may be taken, at the first moment that it may.

The controller also has her turn round where she stands by a clip of its own, when the game's code asks for it. Here that is for setting off
at a walk more than 60 degrees to the side. Sunna goes on once that clip has turned her, since her controller lets her go at any frame. Sunbringer's
names the frame, 39 for a turn to the side (35 in her form Lindverne, 43 in Campus Lead), and she goes on from then on: her clip has turned her nearly as far by then, and the rest she comes
round as she walks. Asked another way meanwhile, she comes round to it no faster than she turns otherwise, on top of what the clip turns her; at a run she turns as she sets off, as in the game.
How the keys meet the controller's conditions is in `docs/adr/0003-hand-overs-from-the-game-controller.md`.

## From one clip to the next

As in the game, the clip she leaves plays on, and is mixed into the next over the time the crossing says, a tenth to a quarter of a second, more
of the next at an even pace. If another crossing comes before that is over, how she was then is held and mixed into the next one. Only as she is
first driven, in the midst of something else, what was seen and her idle clip does not have is left over, and goes away in 0.3 s.
Half a second after she has come to stand she is no longer driven, and goes on in her idle clip from where she is in it.

**The way she goes and turns** stands in each clip by itself. It is taken off the bones and added up in her place on the stage. So clips can follow one
another in any order, and the dance or mood that is picked next is played where she has got to.

## Her feet

As she turns over a foot that stands, her leg reaches for it where it came down, and her hips give way by up to 5 cm, Sunbringer's by up to 6. If it would be too far
from where the clip has it, she takes a quick step with it. While two clips are mixed her feet go where the mixed clips have them, as in the
game, which holds no foot. Standing again, her body comes over her feet, not her feet under her.
Turning round where she stands she turns on her feet: on those that the clip itself turns while they are down. With Sunna that is one, with
Sunbringer both. A leg reaches no further than all but straight, unless the clip has it straighter: Sunbringer's do at times, Sunna's never.
Once she stands, a foot that is off by up to 1.5 cm, Sunbringer's by up to 3, or turned by up to 20 degrees, stays on the ground and glides to its place in half a second.
Her clips keep her legs all but straight then: a foot that is lifted for so little bends her knee by 14 degrees and straightens it again within a
quarter of a second, and that is seen. One that is further off, as after she has turned round where she stood, is lifted no higher than it has to
be, and takes longer over it than on her way. Every step is set down softly, and one at rest follows where the clip has the foot until it lands,
so it never comes down a little off and has to be lifted again.

`python tools/measure_driving.py Sunna` measures how far the ball of a foot shifts while it stands, 60 times a second: in her clips alone, and driven by rows
of random keys. In the clips a foot shifts by up to 2.7 cm, as it rolls off or is turned on, and on average by 0.75. Driven by 300 such rows, close to
70 000 times on a foot, it shifts by 0.05 cm on average, and by 2.6 at most: that is as she stops when she has only just set off, by a clip in which her
left foot slides as far by itself. A foot that glides counts as standing; one that takes a quick step, or goes where two mixed clips have it,
does not. Sunbringer's clips shift a foot by up to 3.95 cm, and by 0.79 on average; driven by 300 rows, 72 000 times on a foot, it is 3.96 and 0.06.
`tests/test_her_driving.py` holds each of them to the furthest shift in her clips on rows that the search has not seen, and her knees, as she comes to
stand from any pace, to how the clip alone bends them: they are off by 1.4 degrees at most, and by 2.4 if she stops while she turns round to the side.
As she sets off and goes on straight ahead, once the clip before is mixed out, a knee is off by up to 6.6 degrees, for a moment as its foot leaves the ground.
With Sunbringer it is 2.1 as she stops, and 7.2 on her way: her clip of running draws her right foot forward by 2 to 3 cm while it stands, and here it stays.

Her form Lindverne is driven by clips, a controller and numbers of her own as well. Her clips alone shift a foot by up to 6.7 cm, and by 0.86 on average; driven by 100 rows, it is 3.7 and 0.09.
They draw a foot along the ground as she comes to rest, so one that is off by up to 7 cm glides to its place: lifted, it bent her knee by 22 degrees too much. Now a knee is off by 7.6 at most
as she stops, and by 1.4 on her way.

So is her form Campus Lead. Her clips alone shift a foot by up to 5.2 cm, and by 0.58 on average; driven by 100 rows, 24 000 times on a foot, it is 3.0 and 0.05. Up to 3 cm off, a foot glides to its place, as Sunbringer's
does. A knee is off by 1.7 at most as she stops, and by 3.4 if she stops while she turns round to the side. On her way it is 13 once, as she sets off at a walk: that clip draws her right foot along the ground by 2.5 cm
before it leaves it, and here it stays. Beside the clip that is hardly seen.

## How quickly she turns, and when a foot steps

No clip says that, nor does the game's data. `python tools/search_driving.py Sunna` tries some hundred settings through the viewer itself: it counts against
them how far her feet shift, how rough the way of her hips is, and how long known turns take her. Quicker turns cost the others next to nothing, so most of those
numbers end at the bounds it is given; she never comes round faster than she does in the fastest of her clips, the one that turns her back. The best is proved on rows that the search has not seen. What
it found for each of them, and for each form, is in `found` in `Driving.cs`; a character who is not in it is driven by the numbers that the search began with, and the tool says so.

## Sunbringer's cape and hair, and those of her forms

In every clip that she is driven by the animators keyed each bone of them, 150 in all, so nothing swings by itself: they move as in the game, and
from one clip to the next they are mixed as the rest of her. `tests/test_her_driving.py` holds them to how far and how low they get in those clips.
Lindverne's are keyed in all of them as well, 129 bones as she runs. Only what Moonlit alone has swings on her: ears, collar, strings, knots and what hangs on her shoes, 30 bones.
Campus Lead's hair and skirt are keyed in all of them too. Only what Moonlit alone has swings on her: shawl, ribbons, antlers, cap, and what hangs on her ears and shoes.

## What differs from the game

- Asked to walk back the way she came, Sunbringer in the game turns round by a state that is left only at its last frame, 210 of 210, which is
  3.5 s: she would stand there with the key held down, long after she is turned. The same clip as the state for a turn to the side is left at frame 39.
  Here she leaves it as that one, however far she turns, and also later than at that frame, so that a key pressed then is answered at once.
- How quickly she turns in the game is in its code, which is not known.
- When its code asks her to turn back or round is not known; how the viewer asks is in the decision above.
- Asked to turn back at a run, she braces on both feet before the clip turns her on one. At a sprint she does not turn back by a clip: the
  game has no crossing for it, and she comes round as she sprints.
- Within a clip her hips are up to 7 mm off an even way from one 60th of a second to the next, as a foot comes down; where one clip is
  mixed into another, up to 1.6 cm. Where the game cuts one mixing short by another, as keys pressed quickly one after another have
  it, up to 6.4 cm in 300 rows of random keys: most of all as a sprint is cut short at once, since the held pose carries her nowhere.
  Sunbringer, who is taller and faster, has 2 cm where two clips are mixed, and 8.1 where one mixing is cut short.
