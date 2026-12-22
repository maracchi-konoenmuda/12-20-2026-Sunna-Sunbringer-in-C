# Looking at the camera

Her figure in the game has a component for looking at something (`LookAtIK`, of the library Final IK), with settings of its own: which bones
turn, and how far. `tools/extract_character/Gaze.cs` reads it, and `src/gaze.c` does what it says. The figures of hers that were read (menus,
town, fights) all have the same settings.

Sunbringer's are the same numbers. Her figure in the menus names no bones for them, but her figure in town does, the same four as Sunna's: they are taken from there.
Her forms have the same settings with bones of their own. The game has more than one copy of Campus Lead's figure in town, and only some of them name the bones: the first that does is taken.

| Setting | Read as |
|---|---|
| the spine, the head, the eyes | `Bip001 Neck` alone, `Bip001 Head`, `Skn_L_Eye` and `Skn_R_Eye` |
| their weights | the share of the way to the camera that each takes, from where the one before it has come to |
| their clamps | from a quarter of a turn on they give way again, and leave it be right behind her |

**Her eyes turn by little, and that is right.** Their irises sit far before the bone that turns them, so a few degrees carry them a long way.
Turned all the way to the camera, they look past it; by the game's small share they meet it. This was seen in pictures of all three.

## What is ours, and not the game's

- **How fast it goes.** A second component (`LookController`) has numbers for this whose meaning is not told, so they are not used. Here her eyes are there in about a
  sixth of a second and her head in a good half, both with a soft beginning and end.
- **Eyes first.** While her head is on its way, her eyes are already where they will look in the end, as far as the settings ever turn them from her
  head. Once it has come, all is as the game's settings have it.
- **How it gives way behind her.** The game's way holds on until late and then lets go at once. Where she turns round in a dance and is seen from
  behind, she would throw her head from one shoulder to the other; here it fades evenly.
- **Both eyes alike**, as in her clips, instead of each for itself.

It is laid over the clip and the expression last, and felt by what swings. It moves nothing but these four bones, so her lids, blinks and mouth stay
as they were. Nothing is touched while it is off.
