# Sunna's cat

It comes when she calls it by one of her special attacks (**E**), takes its part in that by clips of its own, and stays until her fight is over: when combat is left, or a clip,
a dance or a mood of every day is picked. Then it fades. **C** hides and shows it, and **T** in combat.

A clip from the list that the game plays in a fight ends none, and the cat stays. These are all that stand in the list from her attacks on, and some of them look like every day: she has a stand, a walk, a run
and a turn of her own there, and two in which she waits when nobody plays (`Idle_AFK`): the game's controller of a fight goes into those from her stand in a fight.

## Two of them, and never both

| | Where it is | When it is seen |
|---|---|---|
| The one that comes | a figure of its own, in a file of its own beside hers (`src/cat_file.h`) | once she has called it, until her fight is over |
| The one in her own model | some of her own parts (`PART_CAT` in `src/character.h`), moved by her clips | in the clips that show it: some of the menus and of the signal search, and her chain attack, her ultimate and what she comes in with |

As a clip begins that shows the one in her model, the other is taken away at once. A second after such a clip of a fight one comes to her side, if she fights on.
Within such a clip the one in her model may be put away for a while: its bones have no size then, or lie beneath the ground. Then it is not drawn: the viewer sees to that, as a painted ground hides nothing by itself (docs/look.md).

## Where it is written

`tools/extract_character/Cat.cs` has one list, `catRules`: which attack has it come, at which frame and where, which clips of hers show the one in her model, and how long it takes to fade. That is what the
abilities of the game say, which are programs of its own; the extractor cannot read them. Everything else it takes from the cat's controller: at which frame it comes into its clip, and which
clip follows when, and over how long.

`src/cat.c` goes by that. What it does depends on when something of hers came about, not on how often it is looked at, so it is the same at any number of pictures a second. How it is at one moment
is a `CatNow` with the places of its bones, and that is recorded with hers (`src/recording.h`).

- **Where it is** is a `CatRun`: which clip, since when, and where it stood as that began. The way the clip leads from there is in the clip, and as
  in the game only that part of it counts that comes after the frame at which it goes into the clip: its second EX special attack begins 7 m on in its clip.
- **What else goes with it** needs `CatNow.doing` and the places of its bones, as for her. So do its effects ([how](effects.md)): what it leaves behind its tail, where it
  lands, as it comes in, and the hearts on its eyes.

## How it goes along with her

`src/following.c` says what it is to do, 125 times a second in her time: to run, walk or stand, and which way. `src/cat.c` has it do that by its own clips, at their speed.
The numbers are in its file (`CatFollows` in `src/cat_file.h` says what each is), and `Cat.cs` puts them there, those of the game apart from ours. Only what belongs to the method is in the code,
such as how soon it counts as being at a place.

**From the game's behaviour tree for it**, in the part for when there is no enemy:

- **It goes to her** if she stands and it is 5 m away or more: at a run until it is nearer than 4.5 m, then at a walk up to 2 m.
- **It goes along beside her** once she has moved for a quarter of a second, at a run from 3.5 m on. Two curves say which way: how much of it goes to the side, and how much goes on. So it ends up
  2 m to her side, on the side it is on already. She moves in those states of her controller that the game marks so: walking, running, turning back and evading, but not attacking.
- **It floats about her** once she has stood for half a second and it is nearer than 5 m: by turns it goes to a place 1 to 3 m from her, for 1 to 1.5 s at most, and waits for 1 to 1.5 s. No place is further
  round than 100 degrees from the way she faces.
- **It is at her side at once** after a second in which it was 25 m away or more: it fades, and comes in 1 m to her left and 1 m behind her.

**From its controller**: which clip follows which, at which frame or for which of these, over how long the two are mixed, and that walking and running go over into each other in step. After an attack it
idles for a second where that has left it, and then goes into the clip it comes in by.

**Concluded, and not written in the game's data:**

- that it is at her side as it comes in after an attack. That clip has it grow from nothing, and it is the one the controller also has for being at her side at once;
- that the two curves go by how far it is to her side, and how far ahead of her. The curves for whoever walks beside one in town have a version for where there is little room, and that makes sense only so;
- that the angle of the places it floats to counts from the way she faces.

**Ours, as the game's data says nothing. The owner has yet to say whether it is to stay so:**

- how quickly it turns: most of the way in a fifth of a second, and by 360 degrees a second at most;
- how it keeps clear of her: the middle of its body is to stay 0.8 m from the middle of her. It looks half a second ahead and gives way to the side, by 9 m/s at most; floating to a place behind her it goes round her;
  and near her it does not turn by way of facing her. If she runs or strikes right at it, it can still be nearer for a moment.

The owner chose on 2026-12-22 that it may float about by itself while she stands in a fight, as in the game. Where to is drawn by lot, but from a row of numbers that is always the same:
the same keys at the same times always give the same.

After the viewer was held up for long, as after an hour minimised, most of that passes at once: the cat is where it was, and goes on from there.

## What it looks like

As the rest in the drawn look (`docs/look.md`), with two things that only its material has: its eyes shine by themselves, and it has a light along its edges in a colour of its own.
As it fades, more and more of its pixels are left out, evenly, and so is its shadow.

## What differs from the game

- In a fight she runs at 7.4 m/s and the cat at 6, and nothing in its data has it catch up. So on a long run it falls behind, by some 1.4 m each second, until she stands or it is 25 m away. These are the
  game's own clips and distances, but here is more room to run on and on. When she runs away from the camera, it is then behind the camera, and not seen.
- In the game it finds its way round walls. There are none here.
- The camera is in another place in the game. Here the cat flies wherever its clip leads it, and that may be straight through the camera. So more and more of it is left out from half a metre
  on, and nothing is left at 5 cm, but for the shot of her ultimate, whose camera is the game's own. Of her after-images it is left out in the same way. The camera stays where it is, or it would be thrown about at each attack; the one-key views have Sunna in them, as without the cat.
- The wind about her in her second EX special attack, which moves what swings on her, is not built.
- The tail of the one in her own model does not swing, as before (`docs/what-swings.md`).
- In the game the first EX special attack has two frames for its coming, one for a cat that is there and one for a new one. Here it is one.
