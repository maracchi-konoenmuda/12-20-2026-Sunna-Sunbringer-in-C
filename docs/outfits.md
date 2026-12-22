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
What is in one outfit and in another is found by `src/alike.c`. To change, the other outfit takes over all that is being played (`playing_dress`):

| | |
|---|---|
| Clip, moment, place, gesture that is held, gaze | as they are |
| Passage from one clip into another, expression, driving | the same share of the way, bone by bone; what the first outfit has not, such as the tie in Cuteness, is where it would be had the other been worn all along |
| What swings in both | hangs as it was seen, and goes on as fast as it did |
| What swings only in the other | has come to rest in the pose she is in, on the side to which the clips before had taken it, and goes along with her |

Before each frame no more is worked out than ever: only the outfit she wears is played.

**In the midst of a passage** what the first outfit has not is worked out anew from the clips that she left (`Playing.left`), and as she was driven, from those that were mixed (`DrivingState.mixed`).
If the other outfit was worn as the passage began, as when she is changed all the way round, it still knows. So all that is keyed is where it would be, to half a millimetre, in each of her
three outfits. That holds for as long as this is known:

- up to eight clips, each left while she was still passing into it. After more, one on the other within a third of a second each, it may jump: by up to 4 mm when twelve or twenty were picked 0.08 s
  apart, 12 mm at 0.04 s and 22 mm at 0.02 s;
- driving that began once. Picked, driven, picked and driven again, each within 0.3 s, it jumped by up to 22 mm.

Two things no clip can tell, as the other outfit was not played then: how what swings swung, and from where a bone sets out that swung in the clip she left and is keyed in the next.
Both begin from how they hang at rest. Where something is in the way, that may be on either side of it. So what a clip before had keyed comes to rest from where that clip left it: first in the pose
with which the next one began, and from there in the pose she is in (`hang_as_it_began` in `src/playing.c`). As she thinks, the strap at her chest is behind her right arm by that, as if she had worn
the outfit all along.

Right after a change what swings is not where it would have swung to, had she worn that outfit all along, and a second later nothing is left to be seen of that. Its loose ends are the furthest off.
Measured on 2026-12-21 at some 1,100 random moments for each outfit, in dances, moods, passages and mixings and as she was driven, in millimetres:

| Changed into | Half of the moments within, at once | All of them within, at once | 0.1 s later | 0.25 s | 0.5 s | 1 s |
|---|---|---|---|---|---|---|
| Tea Break: the hem of the skirt, and a bell | 17 | 112 | 75 | 37 | 11 | 1 |
| Cuteness: the bows | 9 | 61 | 44 | 26 | 5 | 2 |
| the default outfit: the tie at her leg | under 1 | 12 | 7 | 8 | 2 | under 1 |

**She may be a little earlier or later in a clip** than had she worn the outfit all along. A passage takes the longer, the further apart its two poses are in the outfit it begins in, and a change
leaves that as it is. So it may be longer or shorter than it would be in the other outfit, and she stays that much behind or ahead until another clip is picked. That was seen as a mood ends, and where a
dance is picked anew in the midst of itself: by up to 0.09 s between Tea Break and the default outfit, and by up to 0.33 s in Cuteness, which has not the strap, the thing that goes furthest as two of the
moods end. The table leaves such moments out, as nothing can be compared there: 147 of 3,456.

**Two things may stay where they are for longer**, each between two places where it can rest, and each only in a clip picked from the list by itself. In the middle of the thinking mood that is the strap, by
71 mm; it may hang on either side without a change too (`docs/what-swings.md`). In one still pose, `MainCity_Pose05_Loop`, it is a ribbon at her wrist, by 23 mm. Nothing else was more than
3 mm off 1.2 s after a change: looked at in 162 clips, at 2,295 moments.

### How long a change takes

From the key to the picture that shows it, with the graphics card done with it, at 1920 x 1080 on the owner's machine, on 2026-12-21. Each is the first change into that outfit since something was picked,
which takes the longest: 40 for every number here. Other programs were at work, so each was done four times and the fastest counts. Any other picture takes 2 to 3 ms, and one of 60 a second has 16.7 ms.

| Milliseconds: half are within, and the slowest | Into Cuteness | Into Tea Break | Into the default outfit |
|---|---|---|---|
| Standing | 14, 16 | 16, 18 | 13, 14 |
| In the first dance | 14, 19 | 22, 26 | 13, 17 |
| In the second dance | 14, 17 | 16, 20 | 13, 16 |
| In the midst of the thinking mood | 18, 22 | 28, 43 | 17, 21 |
| Driven | 17, 20 | 19, 24 | 16, 21 |
| In a passage from one dance into the other | 17, 20 | 29, 34 | 16, 21 |
| In a passage from that mood into a dance | 15, 19 | 33, 43 | 13, 16 |
| After eight clips, 0.03 s apart | 15, 23 | 54, 61 | 13, 16 |

With the buttons hidden it is 7 to 11 ms less: that is painting them anew. Most of the rest is that what is put on comes to rest, a second of swinging: in Tea Break once more where something swings that a
clip before had keyed, such as all of its skirt in the first dance, and in a passage once or twice for every clip she left. So of 60 pictures a second a change may hold up one, or two into Tea Break, and three
after so many clips.
In other runs a single change took 40 to 200 ms, each time another one: that was the machine, and not the change.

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
