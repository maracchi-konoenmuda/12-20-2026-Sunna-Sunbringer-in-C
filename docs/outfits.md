# How an outfit is put on

Each outfit has a figure of its own in the game. She does the same in all of them, so an outfit is a change of body, and not of what is played.

## In the data

`tools/extract_character` writes the default outfit into the character's own file, and every other one beside it: `NAME.OUTFIT.outfit`. Such a file is laid out as the character's is
(`src/character.h`), and has all that is the outfit's own: bones, materials, parts, shapes, what swings and by which settings, how she is driven. Lists at its
beginning say which bone, texture, shape and clip each of its own is in the default outfit, or that it is none. What is there already is not stored again:

- a **texture** that both have is only in the character's file;
- a **clip** has only those tracks that the character's file lacks, and the rest is read from there. Such are the keys of a bone on which something of this outfit hangs, but nothing of the
  default one: her shoulders, `Skn_L_Clavicle_B` and `Skn_R_Clavicle_B`, which most clips move.

The two files belong together: the outfit's has the checksum of the other. So take a character out of the game whole.

An outfit is taken if the game has it use the default outfit's controllers in town. Cuteness does: the very same ones, with all clips. Tea Break has its own, with clips laid over the
default outfit's; it is not taken yet (#19).

## In the viewer

All outfits are loaded as the viewer starts, each with what it takes to be worn (`Outfit` in `src/somebody.h`), and lie on the graphics card from the first picture on. So a change loads nothing.
What is in one outfit and in another is found by `src/alike.c`. To change, the other outfit takes over all that is being played (`playing_dress`):

| | |
|---|---|
| Clip, moment, place, gesture that is held, gaze | as they are |
| Passage from one clip into another, expression, driving | the same share of the way, bone by bone; what the first outfit has not is where the clip has it |
| What swings in both | hangs as it was seen, and goes on as fast as it did |
| What swings only in the other | has come to rest in the pose she is in, and goes along with her |

Before each frame no more is worked out than ever: only the outfit she wears is played.

## Looking back

Each picture that is kept of the last two minutes is of the outfit she wore then, with its own bones and all that swung on it (`src/recording.h`). So she is looked back at in any number of outfits, and
the limit of memory is one for all of them together: an outfit with more bones takes more of it.

| | |
|---|---|
| Between two pictures, in slow motion | she is in between; but if they are in two outfits, as she was in the earlier until the later is reached |
| The buttons and the list | say what is seen: the outfit, clip and expression of then. What they do is asked of her now |
| **V** while she is paused or looked back at | she is live, in the outfit after the one she was left in, whichever is seen |
| Paused before another picture is seen after a change | she is seen in the new outfit; one picture back is the old one, at the same time |

`worn` in `src/somebody.h` is the outfit she wears now, and `shown` the one that is seen.
