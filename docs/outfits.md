# How an outfit is put on

Each outfit has a figure of its own in the game. She does the same in all of them, so an outfit is a change of body, and not of what is played. Only Tea Break has clips of its own, below.

## In the data

`tools/extract_character` writes the default outfit into the character's own file, and every other one beside it: `NAME.OUTFIT.outfit`. Such a file is laid out as the character's is
(`src/character.h`), and has all that is the outfit's own: bones, materials, parts, shapes, what swings and by which settings, how she is driven. Lists at its
beginning say which bone, texture, shape and clip each of its own is in the default outfit, or that it is none. What is there already is not stored again:

- a **texture** that both have is only in the character's file;
- a **clip** has only those tracks that the character's file lacks, and the rest is read from there. Such are the keys of a bone on which something of this outfit hangs, but nothing of the
  default one: her shoulders, `Skn_L_Clavicle_B` and `Skn_R_Clavicle_B`, which most clips move.

The two files belong together: the outfit's has the checksum of the other. So take a character out of the game whole.

## Clips of its own

Cuteness has the default outfit's controllers, and with them all its clips. Tea Break has controllers of its own and 98 clips, each named after one of the default outfit's and as long. Its
controllers have the same states, and a second layer that goes along with the first (Unity's synced layer), always on, with a mask for the bones that only this outfit has:

| Tea Break's own clip | How the game plays it, and so do we |
|---|---|
| moves only what this outfit alone has: 91, among them the second dance, standing, walking and running | the default outfit's clip for her body, and this one over it at the same time |
| moves her body as well: 7, all of them waiting or in the menus | this one instead of the default outfit's |
| is not there: 46 clips, among them the first dance, the moods and the faces | the default outfit's clip alone; what only this outfit has swings by its settings, and the rest of it is as it was built |

In the file such a clip has the default outfit's name, and what is laid over it is among the tracks that the character's file lacks. The extractor goes by the names, and holds what comes of it against
every state of the outfit's controllers: where one plays otherwise it says so and stops, and leaves the files as they are. None does. Driven, she goes by the outfit's own controller in town, whose ways from clip to clip are the default outfit's.

The list says of a dance in which outfits it is, and of a clip where nothing moves what only the outfit has (`leaves_outfit` in `src/character.h`)
what becomes of that instead: whether it swings, or some of it, or all of it, stays as it was built (`swing_own_in` in `src/swing.h`).

**In the first dance** ten bones of Tea Break's have neither keys nor settings to swing by: they carry the shorts under the petticoat, and stay as they were built to her hips. The skirt and the petticoat
swing, and are kept out of her thighs by the game's settings. Twice in it she lifts her right knee high in front, at 1.3 to 1.6 s and at
12.1 s until the beginning of the next round: then her thigh comes through the lowest frills of the petticoat there. Nowhere else was it seen to, nor in the second dance, where the animators
turned all of it along. Nothing was done about it: the game's data has no more to say of it, and whether the game ever shows her so is not known.

## In the viewer

All outfits are loaded as the viewer starts, each with what it takes to be worn (`Outfit` in `src/somebody.h`), and lie on the graphics card from the first picture on. So a change loads nothing.

**All of them go along all the time, and one is seen.** How something hangs on her comes of all that she did before. So each outfit is played from the first, by its own clips and settings, whether she wears it
or not (`src/playing.h`). A change only shows another one: nothing of its past has to be guessed, and nothing is taken over from the one before. The outfit she wears decides what comes when, and the others do it
at the same time:

| | In all outfits |
|---|---|
| Clip, moment, place, gesture that is held, gaze | the same |
| Passage from one clip into another | takes as long as it does in the one she wears |
| Driven | she goes over into the same clip at the same time |
| Each bone, her face, and all that hangs on her | as it would be had she worn that one all along |

**Nothing that two of them have is seen to jump**, but in the seven clips in which Tea Break moves her body in its own way, and while she passes into or out of them: there a hand or a foot can be 34 cm elsewhere at
once, as the game's two clips have it. In all else both went through the same, so what they have is in the same place in both. In 448 random changes it was 6.5 mm apart at most, which was the strap at her chest in an
attack, and in 9 of 10 less than 0.01 mm. That strap can rest on either side of her arm (`docs/what-swings.md`): it was on the same side in both outfits that have it, all 900 times that this was looked at.

**She may be a little earlier or later in a clip** than had she worn the outfit all along. A passage takes the longer, the further apart its two poses are in the outfit she wears as it begins, and that stays so
after a change. So she may be that much behind or ahead until another clip is picked. It was seen as a mood ends, and where a dance is picked anew in the midst of itself: by up to 0.09 s between Tea Break and the
default outfit, and by up to 0.33 s in Cuteness. That has not the strap at her chest, the thing that goes furthest as two of the moods end.

### What it costs

Measured on the owner's machine on 2026-12-21 and 22, with other programs at work.

**With each picture** it takes 0.2 ms to work out all three outfits, and 0.05 to 0.11 ms for one of them alone. Driven it is 0.3 ms, and 0.9 at most. One of 60 pictures a second has 16.7 ms.

**A change** takes 12 to 14 ms, from the key to the picture that shows it with the graphics card done with it, at 1920 x 1080; and 19 at most. It made no difference whether she stood, danced, thought, was
driven, passed from one clip into another or had just been given eight clips one after the other: 15 changes into each outfit were timed in each of these, three times each, and the fastest counts. Any other
picture takes 2 to 3 ms. Most of the rest is painting the buttons anew: with them hidden a change takes 4 to 5 ms, and 7 at most. In other runs a single change took 40 to 200 ms, each time another one: that
was the machine, and not the change.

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
