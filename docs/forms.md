# How somebody changes into another form

Sunbringer can be Lindverne too. In the menus the two stand in one figure, but Lindverne has a figure of her own there and in town, with a skeleton (`Bip002`), clips, controllers, moods and outfits of her
own. So here **a form is a character by herself**; why, is in [the decision](adr/0004-a-form-is-a-character-by-herself.md).

## In the data

| File | What |
|---|---|
| `NAME.character` | the character in their own form, in the default outfit |
| `NAME.OUTFIT.outfit` | that form in another outfit (`docs/outfits.md`) |
| `NAME.FORM.form` | another form in her default outfit, laid out just as a `.character` is |
| `NAME.FORM.OUTFIT.outfit` | that form in another outfit |

A form shares nothing with the character's file, so each can be read, and refused, without the other. The names of files have a dash for a blank and never a dot within a name: so the outfits of
`NAME` are those with one word between it and `.outfit`, and `NAME.FORM.OUTFIT.outfit` is none of them (`find_beside` in `src/game_data.c`).

`tools/extract_character` takes them all at once. It finds the forms by the figure: whoever else has parts in the character's, and a figure of her own in the menus, is one (`Forms.cs`).

## In the viewer

All forms are loaded as the viewer starts, with their outfits (`Form` and `Outfit` in `src/somebody.h`). The outfits of the form that is there go along together, as ever. **The others stand still and cost no
time**: with Lindverne beside her a picture took 0.84 ms instead of 0.83. They cost memory, some 260 MB for her in both outfits.

**F5** changes into the next form. The outfit of the same name stays on, if she has it; the expression and the gaze stay too, if she has them. Which form was there is remembered, with the outfit.
Looked back at, everything is as it was then: the form, whoever was leaving, the camera's view of them, the buttons and the list.

### By the game's own clip

The menus have two clips in which one leaves while the other comes, on the spot: `UI_EtoS2` brings Lindverne, `UI_S2toD` brings Sunbringer. Both figures have both clips. Whoever is not there is under the
ground in them, and so she comes: out of the ground, whirling. The other goes to the side, and is put under the ground from one frame to the next. She is gone then, after 0.92 s and 0.65 s, some
2 m away: that can be seen to happen. What the game's camera does meanwhile is not known here.

In the file the clip by which she leaves says into whom, and when she is gone (`becomes` and `gone_at` in `src/character.h`). Both parts are at the same moment always; whoever leaves passes into it from what she
did, for some 0.3 s, and the other waits under the ground for it. While somebody is leaving, the ground hides what is under it, which it does not otherwise.

| F5 is pressed | What happens |
|---|---|
| as she stands, comes to rest, dances or is in a mood or any other clip | they change by the clip; what she did ends |
| while she is driven | the other is there at once and goes on, at a pace of her own: the clip stands still |
| again while the other is still leaving | the next form is there at once |
| in a form without such a clip, or into one | she is there at once, and does the same clip if she has it; else she stands |
| paused or looked back at | she is live again, and changes |

The viewer never begins with the clip. A view of her body or face (**F1** to **F4**) waits until the other is gone, and then goes over to her.

The fights have clips for it as well, `P1SwitchToP2` and `P2SwitchToP1`. In them whoever leaves runs 9 m away, and they belong to attacks (#38).

## What is Lindverne's own

- **Moods**: angry, happy, sad, two that are called special, and thinking, on **3** to **7** and **1**: she has no dance. No mood gets a key that does something else.
- **Moonlit** has no clips of its own for her. What only that outfit has swings by its settings.
- **Driven**, she has numbers of her own (`docs/driving.md`), and is slower than Sunbringer at a run and a sprint, as her clips are.

## What is not there

- **Her weapon.** It is seen in fights alone, as Sunbringer's lance is, and goes with her attacks (#38).
- **A background of her ultimate**: the game has no flat picture for it.
- `Gal_Facial_Angry` with her body and `SL_Attack_Execute_02` cannot be unpacked; the list says so.
- Some pieces for her chest that would have to be moved, and not only turned; two strings there swing in Moonlit alone.
- In `SL_Attack_Execute_03` the game's clip has her under the ground, with her head metres away, as it begins and ends. It is played as it is.
