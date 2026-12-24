# What swings on her, and what is keyed

The owner's rule (#8): where the animators moved something by hand, it stays as they keyed it; where a clip leaves it still, it swings by
the game's own settings for it. Found on 2026-12-20, by reading every key of the three clips and every settings file her figures name.

| In the default outfit | Bones | Idle clip | First dance | Second dance |
|---|---|---|---|---|
| Hair: tail, back, sides | 40 | keyed | keyed | keyed |
| Bangs | 11 | keyed | keyed | keyed |
| Skirt | 20 | keyed | keyed | keyed |
| Tie, and the yellow strap at her chest | 6 | keyed | keyed | keyed |
| Wings on her backpack | 10 | keyed | keyed | keyed |
| Band on her backpack | 1 | keyed | keyed | keyed |
| Bows and the straps at her left leg | 4 | keyed | keyed | keyed |
| **Ring on her backpack** | 1 | **swings** | keyed | keyed |
| Her cat, the one in her own model ([when it is seen](the-cat.md)): body, ears, hands, wings | 11 | swings | swings | swings |

So the animators moved nearly all of it by hand, and only the ring is seen to swing. The viewer's report names the bones for whatever clip
plays (`keyed:` and `swings:`). In a clip that leaves more of them still, more swings; nothing needs to be done for it.

**In Cuteness** no clip has a key for 16 bones that only this outfit has: the bows on its top and at its back, and the hem at both sides of the shorts. So they swing by
their settings in every clip, both dances among them. The game took those settings from other characters' clothes, as their names say. Not used of them: a number
for enlarging and one for the drag of the air, whose use is not known.

**In Tea Break** its own clips key the upper half of the skirt and the shorts under it. The lower half of the skirt, the frills of sleeves and wrists, the scarf, bows, ears and bell have
settings and hardly a key that changes, so they swing in every clip; where the outfit has no clip of its own, such as in the first dance, all of the skirt does.

**Sunbringer** is keyed by hand nearly everywhere too: hair, cape, collar, straps and ears. In 71 of the 122 clips of her body nothing swings. In most of the others it is
an ear, a side of the collar, a corner of the cape or the stars at her leg. In six all of her hair and cape swings: `UI_Skill_02`, `S3CH04_SquareSpeechPose`,
and four of her special attacks (`Attack_ExSp_01_Sw_01_E`, and the ends of `_01`, `_01_E` and `_02`). Her settings come from her figures as Sunna's do.

**In Moonlit** her hair is keyed by the default outfit's clips, and skirt and belt mostly by Moonlit's own. As she stands the ends of the skirt, the links and what is on her boots swing. All of her hair does in seven clips,
among them `UI_Skill_02`, and in the pose that only this outfit has. For her long hair this outfit has settings of its own, by which the game turns it down by some ten degrees at its roots, all the time and on top of the keys (`AnimBoneSet`);
no cape is under it here. By the rule above that is left out where the hair is keyed: so seen from the side it stands off her back as it does over the cape, a little further than the game's settings say.

**The strap at her chest can rest in more than one place.** It swings wherever a clip leaves it still: in the middle of three of the moods (thinking, surprise and sadness), in the still poses, and in some clips
of the menus and of her attacks. In six of these it was seen to rest on either side of her right upper arm, by the way it came: in the middle of thinking and of surprise, and in `MainCity_Pose01`, `02`, `04` and `07`.
The middle of thinking has it inside that arm, by the game's own body for it (`CapsuleCollider`), so it is pressed out: played as a mood it hangs behind the arm, but before it if that clip is picked
from the list as she stands. Then a small yellow tag is seen on Tea Break's apron. It is the same in both outfits that have the strap, and a change of outfit leaves it on its side.

**In Sunna's dance as Sunbringer and her forms do it,** hair, skirt, cape and wristbands go by keys that are not the game's: how they go along was worked out here (`docs/adr/0005-campus-lead-dances-sunnas-dance.md`, `0006-sunbringer-and-lindverne-dance-it-too.md`).
So do the bones of her chest and Lindverne's, for which Sunna has none (`tools/extract_character/ChestGoesAlong.cs`).
Sunbringer's long hair is kept off her and her cape as they are drawn, and has keys of its own in Moonlit (`tools/extract_character/LongHair.cs`).
Sunbringer's skirt and belt in Moonlit go by the animators' keys for moments of other clips at which her thighs are much the same. What hangs on them, the strap at its side and the loose end of the belt, swings by the game's settings there as in her own clips.

**The game swings on top of what is keyed**: its settings say that they start from the clip's pose (`SupplyAnim: ByAnimPose`). Here that is left out, by the rule
above. How much it adds in the game is not known.

## Where the settings come from

Each of her figures in the game has a component (`MdbComponent`) that names text files: `*.cloth` for some lines of bones each, and one `*.human` for her as a
whole. The clips are those of the figure in town, and so are the settings: skirt, wings, band, tail of hair, tie. The figure in the menus adds
the ring, bows, leg straps, back hair, bangs and the spirit, which are taken from there. `tools/extract_character/Cloths.cs` reads them.

## How they are read

The game's own code is not known; this is our reading of the words in its files. How it looks has not been held against a film of the game.

| In the file | Read as |
|---|---|
| `Elastic`, `Rigid`, `Planar` | the share of the way, in one of the game's steps, into the direction the clip gives; into line with the piece before; into the plane that its flat side faces in |
| `Angle` | how far it may be from the clip's direction, and the share it is turned back of what is beyond |
| `Damping`, `InertRate` | the share it loses in a step of its speed over against her, and how much of how she moves it counts for that |
| `GravityRescale`, `DropRate` | shares of its weight |
| `TransferMotion` | how much of the movement, sideways and up, and of the turning of what it hangs on it goes along with, without swinging |
| `Mass` | which of two neighbours gives way more |
| `CapsuleCollider` | what its points keep out of |
| `MotionLimit` | how much of the movement of one bone is felt in a step; with the rest all goes along |
| `VarTimeStep`, `BaseFps` | one of the game's steps is a thirtieth of a second |

Steps here are 8 ms long, at any rate of pictures, and a share becomes a spring that would go as far in a step of the game's.

Two more, which only Tea Break and Moonlit have:

| In the file | Read as |
|---|---|
| `AnimBoneSet` | some bones sway by themselves, for ever: once to and fro in so many seconds, between two angles up and down and two from side to side (`RotDegree`). Up is the way the flat side faces: for the skirt that is outwards. `Wave_V` and `Wave_H` are where in the sway the two begin, `PhaseNoisy` how far apart the bones do: a single number for all of them, as a share of a round |
| `HSpring` | each piece of the skirt is held as far from its neighbours as the clip has them, by one share if they are too far apart and one if too near: so a knee that lifts one takes the next along |

Nothing public was found on what the words mean. They are read as in the owner's Robin project, where the same kind of file was held against a film of the game. What is keyed neither sways nor is moved by a spring.

**Where the sway is our own, and not the game's:**

- **Which bone begins when.** The files say only how far apart the bones may begin (`PhaseNoisy`: a tenth of a round for the skirt and three for the sleeves), and nothing of each bone; looked for once more on 2026-12-21. By the word, the game
  draws it by chance. Here each bone begins later than the one before by the golden ratio of that (`tools/extract_character/Cloths.cs`), so that no two are near one another and it is the same each time.
- **It is even.** The game makes it uneven (`WaveNoisy`), by which measure is not known.
- **It is as strong running as standing.** In the game it dies away as she gets faster (`DecayBeg`, `DecayEnd`), of which the measure is not known either.

Of Tea Break's not used, and why:

| In the file | Why not |
|---|---|
| `Tension` | stands where other files have `Stretch`, which keeps a line as long as it is: it lets the line give. Tried as a share of the way back to its length, the lines were longer by 3 mm at most in 99 of 100 steps of both dances. Here bones are turned and not moved, so a line stays as long as it is |
| `AntiFlip` | by its name and its numbers (a point, the two beside it, 60 degrees) it keeps a piece from folding inwards between its neighbours. In both dances, three moods, running, sprinting and turning back no piece folded by more than 49 degrees from how it is as she stands, so it would do nothing. In attacks and falls some fold further, by the keys or by swinging: to be looked at when those are built |
| `DecayBeg`, `DecayEnd`, `WaveNoisy` | the sway dies away as she gets faster, and is uneven; by which measure is not known. So here she sways as much running as standing |
| `DragLift` | how the air bears it; the unit is not known |
| `TopoMesh` | the faces between the pieces, for collisions that the file does not ask for |

Of Sunbringer's not used, and why. The tool says which of her clothes has which as it takes her out:

| In the file | Why not |
|---|---|
| `ColPrevCloth` | one cloth lies on another: straps and hair on her cape, one half of the cape on the other, and in Moonlit her hair and belt on another. Here each keeps out of her body only, so in the six clips above they may pass through one another. In Sunna's dance her long hair does lie on her cape: that is worked out as her file is made (`tools/extract_character/LongHair.cs`), and not by these numbers |
| `ColWithScene`, `PlaneCollider` | the ground and walls of the game's scenes, and a plane to keep out of. Her cape may dip into the ground where it swings |
| `Lift`, `Drag`, `Enlarge` | how the air bears it, and a number for enlarging: units not known |
| `CurvLimit`, `VSmooth`, `Resample` | how far a line may bend, a smoothing, and points between the bones: by which measure is not known |
| `Tension`, `TopoMesh`, and in Moonlit `DecayBeg`, `DecayEnd`, `WaveNoisy` | as for Tea Break above |

The tool also leaves out lines whose bones lie side by side instead of hanging from one another: the spirit's tail, for Sunbringer three bones for effects and, by the settings for her chest,
those that begin at `Skn_L_Chest_Cj_01` and `Skn_R_Chest_Cj_01`. Those would have to be moved, not only turned; they stay as the clip has them. What is Lindverne's is left out with her, and is in her own files.
Friction and the width of ribbons are not used either.
