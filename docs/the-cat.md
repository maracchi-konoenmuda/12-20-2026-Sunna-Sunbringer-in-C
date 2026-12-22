# Sunna's cat

It comes when she calls it by one of her special attacks (**E**, **Z**, **K**), takes its part in that by clips of its own, and stays until her fight is over: when **9** is pressed, or a clip,
a dance or a mood is picked, or **0**. Then it fades. **C** hides and shows it.

## Two of them, and never both

| | Where it is | When it is seen |
|---|---|---|
| The one that comes | a figure of its own, in a file of its own beside hers (`src/cat_file.h`) | once she has called it, until her fight is over |
| The one in her own model | some of her own parts (`PART_CAT` in `src/character.h`), moved by her clips | in the clips that show it: some of the menus and of the signal search, and her chain attack, her ultimate and what she comes in with |

As a clip begins that shows the one in her model, the other is taken away at once. A second after such a clip of a fight one comes to her side, if she fights on.
Within such a clip the one in her model may be put away for a while: its bones have no size then, or lie beneath the ground. It is not drawn then, or it would be seen through the ground of the second stage.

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

## What it looks like

As the rest in the drawn look (`docs/look.md`), with two things that only its material has: its eyes shine by themselves, and it has a light along its edges in a colour of its own.
As it fades, more and more of its pixels are left out, evenly, and so is its shadow.

## What differs from the game

- It idles where its attack has left it, which can be some 7 m ahead of her: that it comes back to her, floats about her and goes along with her is the next step (#22).
- The camera is in another place in the game. Here the cat flies wherever its clip leads it, and that may be straight through the camera. So more and more of it is left out from half a metre
  on, and nothing is left at 5 cm. The camera stays where it is, or it would be thrown about at each attack; the one-key views have Sunna in them, as without the cat.
- The wind about her in her second EX special attack, which moves what swings on her, is not built.
- The tail of the one in her own model does not swing, as before (`docs/what-swings.md`).
- In the game the first EX special attack has two frames for its coming, one for a cat that is there and one for a new one. Here it is one.
