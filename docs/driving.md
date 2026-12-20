# How a character is driven

W, A, S and D have her go that way as the owner sees her, by the town clips the game has for it. The design follows the 12-10 Robin Rebuild.

**Whose the numbers are.** What goes by her body or her clips is Sunna's own and stands in her data file (`DrivingHead` in `src/character.h`);
`tools/extract_character/Driving.cs` puts it there:

- measured in her clips: which clip can be left where, which feet are down when, how near the ground her feet come, how fast she goes;
- searched for her (`found`): how quickly she turns, and when a foot steps;
- set for her by hand (`built`): how far a foot and her hips may give way, how high a step goes, how long she counts as setting off, and from
  which angle on she turns by a clip of its own.

What belongs to the method and to nobody's body stays in `src/driving.c` and `src/feet.c`: for how long what is left over fades, how soon a key
let go counts, what a pose of waiting costs, the times in which something gets most of the way, and shares such as how straight a leg may be.

## Which clip follows which

The controller of her figure in town says it: from which clip, from which pose of it on, and for which wish of the player. That table is in `Driving.cs`
(`choices`). It also has her turn round where she stands by a clip of its own, which the game plays when she is to face somebody. Here that is for
setting off at a walk more than 60 degrees to the side; at a run she turns as she sets off, as in the game.

**From which pose to which** is measured. For each pose at which a clip can be left, the pose of the next that is most like it is written into her
file: by where her feet, knees, hands and head are about her hips, and how fast they go. Such a pair is a *crossing*. While she is driven the viewer
looks at all within the next moments, and takes the best; a pose of waiting counts as half a centimetre. Who is to go faster is never
taken to a pose that goes slower.

## From one clip to the next

The game mixes two clips for a tenth to a fifth of a second. Here the next clip begins at once, and what was seen and it does not have is left over,
bone by bone, and goes away in 0.15 to 0.2 s, as fast at first as it was changing. The next clip is set down so that the foot she stands on stays where it
is; or if she stands on none, her hips.

**The way she goes and turns** stands in each clip by itself. It is taken off the bones and added up in her place on the stage. So clips can follow one
another in any order, and the dance or mood that is picked next is played where she has got to.

## Her feet

As she turns over a foot that stands, or passes into another clip, her leg reaches for it where it came down, and her hips give way by up to 5 cm. If
it would be too far from where the clip has it, she takes a quick step with it. Standing again, her body comes over her feet, not her feet under her.
Once she stands, a foot that is put right goes no higher than it has to and takes longer over it. Every step is set down softly, and one at rest
follows where the clip has the foot until it lands, so it never comes down a little off and has to be lifted again.

`python tools/measure_driving.py Sunna` measures how far the ball of a foot shifts while it stands, 60 times a second: in her clips alone, and driven by rows
of random keys. In the clips a foot shifts by up to 2.7 cm, as it rolls off or is turned on, and on average by 0.75. Driven by 300 such rows, close to
70 000 times on a foot, it shifts by 0.02 cm on average; a single time it was more than 2.7, namely 3.2. A foot that takes a quick step does not count
as standing. `tests/test_her_driving.py` holds her to the furthest shift in her clips on rows that the search has not seen.

## How quickly she turns, and when a foot steps

No clip says that, nor does the game's data. `python tools/search_driving.py Sunna` tries some hundred settings through the viewer itself: it counts against
them how far her feet shift, how rough the way of her hips is, and how long known turns take her. Quicker turns cost the others next to nothing, so most of those
numbers end at the bounds it is given; she never comes round faster than she does in the fastest of her clips, the one that turns her back. The best is proved on rows that the search has not seen. What
it found is in `found` in `Driving.cs`; a character who is not in it is driven by the numbers that the search began with, and the tool says so.

## What differs from the game

- How quickly she turns in the game is in its code, which is not known.
- The game enters a clip by how far through its stride the last one was; here it is by how alike the poses are.
- Asked to turn back at a run or a sprint from the wrong foot, she goes on for up to a third of a second until the other comes down. The clip turns on one foot only.
- Within a clip her hips are up to 7 mm off an even way from one 60th of a second to the next, as a foot comes down; driven, up to 24 mm where a quick turn
  goes over from one foot to the other.
- A sprint that turns back plays that clip faster, by as much as her sprint is faster than her run, so that she is at full speed again as soon.
