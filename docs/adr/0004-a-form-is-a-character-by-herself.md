# A form is a character by herself, with outfits of her own

Sunbringer can be Lindverne and Campus Lead too (#35, #36). The glossary called the three figures in one model, and so they stand in a fight; in the menus Sunbringer and Lindverne do. But the game's data has each of them with
a skeleton of her own (`Bip001`, `Bip002`, `Bip003`), and Lindverne and Campus Lead with figures, controllers, clips, moods and ways of being driven of their own, in both outfits. Nearly all of
Lindverne's clips show her alone; it is those in which one comes for the other that show two.

So a form is held as a character is: a file of her own, laid out like a character's, with files for her outfits beside it. The viewer has each character's forms in a list, each form's outfits in
another, and gives time only to the form that is there. Where a clip shows two of them, each has her own part of it in her own file; the one who leaves is played on beside the other, at the
same moment, until that part has her gone.

## Considered options

- **A form as a kind of outfit.** Outfits are laid over one skeleton and go along with one another, clip by clip, so that nothing jumps when they are changed. The forms have no bone and hardly a clip in
  common: nothing could be laid over, and all of them would cost time with every picture.
- **All forms in one figure, with parts that are shown and hidden**, as the menus have it. One file, and clips with two of them would play as they are. But outside the menus the game has no such
  figure, each clip would have to say who is to be seen, and the swing, the camera, the feet and the moods would each have to ask which form is meant.
- **A form as a character by herself**: chosen. All that is there for a character works for a form as it is, and is tried on each by the same tests.

## Consequences

- `CHARACTER_VERSION` is 15: a clip says into whom somebody changes by it, and when they are gone.
- No name of a form is in the viewer. The next one is another file, and a clip for her change is played if her file has one.
- All forms are in memory from the start, 260 to 280 MB for one with two outfits. Summing the files eight bytes at a time made up for the longer start.
- Attacks and ultimates that show two forms (#38, #39) can use the same: a clip of each at the same moment, and whoever leaves, beside.
