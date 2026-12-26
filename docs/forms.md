# How somebody changes into another form

Sunbringer can be Lindverne and Campus Lead too. In a fight all three stand in one figure, and in the menus she and Lindverne do; but each has a figure of her own in the menus and in town, with a skeleton
(`Bip002`, `Bip003`), clips, controllers, moods and outfits of her own. So here **a form is a character by herself**; why, is in [the decision](adr/0004-a-form-is-a-character-by-herself.md).

## In the data

| File | What |
|---|---|
| `NAME.character` | the character in their own form, in the default outfit |
| `NAME.OUTFIT.outfit` | that form in another outfit (`docs/outfits.md`) |
| `NAME.FORM.form` | another form in her default outfit, laid out just as a `.character` is |
| `NAME.FORM.OUTFIT.outfit` | that form in another outfit |

A form shares nothing with the character's file, so each can be read, and refused, without the other. The names of files have a dash for a blank and never a dot within a name: so the outfits of
`NAME` are those with one word between it and `.outfit`, and `NAME.FORM.OUTFIT.outfit` is none of them (`find_beside` in `src/game_data.c`).

`tools/extract_character` takes them all at once. It finds the forms by the figure: whoever else has parts in the character's, in the menus or in a fight, and a figure of her own in the menus, is one (`Forms.cs`). Campus Lead
is in that of the fight alone.

## In the viewer

**F6** has three forms dance together: whoever is there turns into the one in the middle, and the other two are beside her until something else is asked for. `NAME.together` says who they are and where they stand, a line
each: metres to the right, metres forwards, her name, the one in the middle first.
After them comes the song, in seconds from its beginning: `song 32.411 190.878731` is where their dance begins in it and how long it is, and `part 43.186423 Build 1` each part from which **F7** can begin it, in their order.
Before the dance and after it they stand, and go over into it within the last third of a second before it begins. Without a line for the song it is as long as the dance. The dance is in the file of each as a clip whose name ends in `_Together_ReDreamingAngel`
Where it has gaps they stand in it, too: for the viewer it is one clip from its first movement to its last
([why, and whose it is](adr/0007-three-forms-dance-together-by-keis-motion.md); [the whole song](adr/0008-they-dance-the-whole-song-after-a-video.md)).

All forms are loaded as the viewer starts, with their outfits (`Form` and `Outfit` in `src/somebody.h`). The outfits of the form that is there go along together, as ever. **The others stand still and cost no
time** with a picture: it took 1.08 ms with one form there and with all three. They cost memory, 260 to 280 MB for each in both outfits, and a quarter of a second each as the viewer starts: with all three it
was there after 1.03 s and had 953 MB, with Sunbringer alone after 0.50 s with 413.

In town **F5** changes into the next form, and in combat **Space**, with **C** for the one before: from Sunbringer to Lindverne, to Campus Lead, and to Sunbringer again. That is from the tallest to the smallest as they are built (1.89, 1.68 and 1.40 m), whoever the character is by themselves
first. It is the order of the game too, which numbers the sizes of their figures 03, 02 and 01. **Shift** with F5, or with a click on the button, goes the other way round. While she is driven at a sprint Shift is for that
alone, and F5 goes on as without it. A form that cannot be used is passed over.

The outfit of the same name stays on, if she has it; the expression and the gaze stay too, if she has them. Which form was there is remembered, with the outfit.
Looked back at, everything is as it was then: the form, whoever was leaving, the camera's view of them, the buttons and the list.

In a fight an attack or a held evade can bring another form too, and then both can be seen at once: `docs/fighting.md`.

### By the game's own clip

The menus have two clips in which one leaves while the other comes, on the spot: `UI_EtoS2` brings Lindverne, `UI_S2toD` brings Sunbringer. Both figures have both clips. Whoever is not there is under the
ground in them, and so she comes: out of the ground, whirling. The other goes to the side, and is put under the ground from one frame to the next. She is gone then, after 0.92 s and 0.65 s, some
2 m away: that can be seen to happen. What the game's camera does meanwhile is not known here.

In the file the clip by which she leaves says into whom, and when she is gone (`becomes` and `gone_at` in `src/character.h`). Both parts are at the same moment always; whoever leaves passes into it from what she
did, for some 0.3 s, and the other waits under the ground for it. While somebody is leaving, and in the dance of three, the ground hides all that is under it, so that it cuts off the ends of Sunbringer's cape; at other times it hides the cat alone (`docs/look.md`).

| The next form is asked for | What happens |
|---|---|
| as she stands, comes to rest, dances or is in a mood or any other clip | they change by the clip; what she did ends |
| while she is driven | the other is there at once and goes on, at a pace of her own: the clip stands still |
| again while the other is still leaving | the next form is there at once |
| in a form without such a clip, or into one | the other is there at once and stands, whatever was done before; driven, she goes on |
| paused or looked back at | she is live again, and changes |

The viewer never begins with the clip. A view of her body or face (**F1** to **F4**) waits until the other is gone, and then goes over to her, also if it is picked meanwhile.

**Into Campus Lead and out of her there is no such clip**: none of the game's turns another form into her alone, or her into another. So she is there at once, where the other stood, and stands.

The fights have clips for it as well, `P1SwitchToP2` and `P2SwitchToP1`. In them whoever leaves runs 9 m away, and they belong to special attacks (#39). An evade that is held changes the form at once: `docs/fighting.md`.

## What is Lindverne's own

- **A dance** on **1**, Sunna's first, as Sunbringer herself has it. The game has none for them: the owner chose it. How their steps and what hangs on them are worked out is in `docs/adr/0006-sunbringer-and-lindverne-dance-it-too.md`.
- **Moods**: angry, happy, sad, two that are called special, and thinking, on **3** to **7** and **2**. No mood gets a key that does something else.
- **Moonlit** has nothing that is laid over her clips. What only that outfit has swings by its settings. It has four clips more: waiting and its beginning, which can be played in both outfits, and two poses.
- **Driven**, she has numbers of her own (`docs/driving.md`), and is slower than Sunbringer at a run and a sprint, as her clips are.

## What is Campus Lead's own

- **A dance** on **1**, which is Sunna's first. The game has none for her: the owner chose it. How it comes onto her, how her hair, skirt and wristbands go along, and why her hands turn less far than Sunna's, is in `docs/adr/0005-campus-lead-dances-sunnas-dance.md`.
- **Moods**: angry, happy, sad, shy, special and thinking, on **3** to **7** and **2**, and seven expressions.
- **Her weapon**, a shield that folds out into four leaves, is seen where the game shows it in the menus: in the three clips of a signal search, sitting on it in the second and third of "Chosen", and in the default
  outfit on the main page. In the other clips of the menus the game has it under the floor, though it is switched on; and her figure in town has none, so she walks and stands without it, also in her moods. So it is in the
  file without size, and those six clips give it one. As she passes into such a clip or out of it, it grows and shrinks for up to 0.35 s; the game would have it come up through the floor. In the clips of a
  fight it is seen.
- **Moonlit** has a main page of its own, which is played instead of the default outfit's, without the weapon. Waiting (`MC_AFK`) has Moonlit's name and can be played in both outfits; two poses can be in Moonlit alone.
- On the main page she stands 7 to 9 m above the floor, much as Sunbringer does, and so out of the picture: the game has a camera of its own there.
- **Driven**, she has numbers of her own, and is the slowest of the three at a run and a sprint, as her clips are.
- Some of her clips are in the game twice, one of the two with next to nothing of hers. Such a one is left out.

## What is not there

- **Sunbringer's lance and Lindverne's weapon outside of a fight.** Both are seen in the clips of a fight alone, and that differs from the game: it shows the lance in nearly all of Sunbringer's clips of the menus as well.
  Lindverne's weapon is switched on in the figure of the menus that she shares with Sunbringer, and off in the one of her own, which is taken here. In town neither has one.
- **A background of their ultimates**: the game has no flat picture for one.
- `Gal_Facial_Angry` with the body cannot be unpacked for either of them, nor Lindverne's `SL_Attack_Execute_02`; the list says so.
- Some pieces for Lindverne's chest that would have to be moved, and not only turned; two strings there swing in Moonlit alone.
- In `SL_Attack_Execute_03` the game's clip has Lindverne under the ground, with her head metres away, as it begins and ends. It is played as it is.
