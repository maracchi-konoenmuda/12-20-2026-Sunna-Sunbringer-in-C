# A happy face with her eyes shut, which her data does not hold

The viewer stays with what the game's creators made. Sunna's seven faces in the game keep her eyes open; only her Happy mood, a clip that
moves her arms as well, shuts them in a smile. The owner decided on 2026-12-20 to add an eighth face for her: her own Happy face, with
both of her own wink shapes (`Fac_Eye_L_Wink`, `Fac_Eye_R_Wink`) shut. Sunbringer has one made in the same way, of her own Happy face and
wink shapes, which is not the game's either (#32).

## Considered options

- **The face of her Happy mood, without its movement**: her own data, but taken out of a clip that is more than a face.
- **Her own Happy face, with her wink shapes shut**: chosen. Her shapes and her face; only the eyes are ours.
- **Another character's happy face laid on hers**: their shape names are hers, so it would play, but it would be their face, timed for them.
- **No eighth face.**

## Lindverne's, since #53

She has a mood that shuts her eyes, her Happy one, and it does so otherwise than by the wink shapes all the way: it has them at nine tenths, and nothing else of her lids. The owner
saw on 2026-12-23 that her face on **J** did not shut her eyes with the movement of that mood, and sprang open as her idle face came. So hers is her happy face with her lids as in the
middle of her Happy mood. It comes by the frames by which that mood shuts her eyes, from where they first move to where they rest, and goes by those by which it opens them. Her
brows and her mouth are her happy face's, as for the others. The owner asked this of Lindverne. Sunna, Sunbringer and Campus Lead keep the face as above; of them Sunna has such a
mood too, and it shuts her eyes by the wink shapes all the way.

## Consequences

- The character extractor makes the face: it is listed after her own faces as "Happy face, eyes shut (chosen, not the game's)", with
  the button "Happy, eyes shut" on key J, and it is held until it is taken off. A character without a Happy face or those two shapes has none.
- She does not blink with it.
- A face can have three parts, as a mood has: a clip to come by and one to go by (`then` in `src/character.h`), which the extractor makes for Lindverne's. Her eyes then take two
  fifths of a second to open, as in her mood, and all of her face takes as long to go: a face else comes and goes within one fifth, as the game's controller has it. The smile of her
  happy face is up to 18 in a hundred wider than her mood's, so the corners of her mouth go by as much faster than there.
- Whatever face is put on while her eyes are seen shut as in that mood, in her Happy mood or in the dance, has them open by the same clip, in those two fifths. The game mixes a face
  in within one fifth there too; that her eyes open the mood's way under it is ours.
- Taken off before her eyes have shut, it goes as any face does, within a fifth of a second.
- The two clips are listed with her others, as "... as it comes" and "... as it goes", without a button.
