# The effects of her clips

Light, smoke, stars and bent pictures that the game plays with a clip. **N** or the button "Effects" switches them off and on.

## Where they come from

`tools\extract_character.cmd` writes them into a file of their own beside the character's, such as `Sunna.effects` (214 MB, most of it the writing about her as her ultimate begins). `src\effects_file.h` says what is in it.

- **When and where one begins** is in the game's tables of events: by which clip, at which frame, how far from her, whether it goes with her, and in which clips it goes on.
  In any other clip it is let go before its time (`EventTables.cs`). Some name only clips in which they never begin, as they were first made for those: they are not cut short.
- **How long it lasts and how it goes** is in its prefab and in the game's settings for a fight.
- **What it is made of** are sources of particles with the game's own numbers, clips that move them, textures, and shapes (`Effects.cs`, `Layouts.cs`).
- **What draws it** are the game's own compiled programs, as they are, with the numbers of each material filled in (`EffectMaterials.cs`).

**Some hang on a bone**: the light of her phone, the tears at her eyes and the sparks of the hammer in her ultimate, the trail behind the giant cat's tail in her chain attack, and most of those that the
cat's own clips begin (`CatEffects.cs`). The game's table names the bone, or a point that the prefab of the figure puts on one. Such an effect is where the bone is, in each of her outfits. Some are also
turned as it is and as large, as the hearts on the cat's eyes, which grow with it; the others stay upright and keep their size.

**Some go with the camera** that looks: the writing about her and the moving background as her ultimate begins, and the rings that spread as the second EX special opens a space for
her team. Their particles fly as they do anywhere, and only as a picture is made is all of it brought before the camera, so where that was before does not matter.

**What belongs to the shot** (docs/fighting.md): all that goes with the game's camera is there only while that looks, and so also into the next clip if the shot goes on there, as in Sunbringer's ultimate,
and no longer if it is over before the clip is. What begins about her in such a clip comes with it. Left early as combat is left, by another clip or by a change of form, both are
gone at once, and out of the list, where the owner's camera looks, neither begins. What hangs on her, such as her tears, goes on as long as the game has it, but only in the fight that the game always has
follow. It cannot be left early in the game, so that part is ours (`can_be_there` in `src/effects.c`).

**The rings** of the second EX special are not in the table of events: one of the game's settings says after which frames the space opens, and another what begins then (`AsSpaceOpens`).

**After-images** are no effects of particles, but in the same file and off with the others. In the ultimate and the chain attack she leaves behind, again and again,
how she was just then; that stays where it was and fades through a grid, as the cat does. The clip alone says which there are, and when each is left (`src/after_images.c`). At just that time she is
kept as she is (`left` in `src/somebody.h`), whether there is a picture then or not: so they are the same at any rate of pictures, and looked back at. Each is drawn after all figures and has no shadow; the
graphics card has room for one of her, which each takes in its turn (`draw_figures` in `src/drawing_d3d11.c`).

**What lies behind her in the shot** is the background of docs/look.md, still. The moving one covers it, and with the effects off the still one is seen. The game's sheets for the moving one reach to the edges
of a window of 21 to 9 (`kWidest` in `src/shot.c`). In a wider one they are drawn as much larger as it is wider, from the middle on, and what is cut off is above and below: that is ours, and changes nothing up
to that width.

The tables call some states otherwise than her controller: `calledInTables` has them. For which states of hers a table has nothing, the extractor says.

One more attack needs a line in `Fighting.cs`; its effects then come by themselves, as far as the viewer knows what they are made of. What it does not know is
left out with its reason, never silently.

**Sunbringer's** are in one file with those of her forms, `Sunbringer.effects`: each beginning names the figure that has the clip. Each form has a set of what she let go, and as one goes over into another, what the first let
go stays.

**The flag on Sunbringer's lance** is a part of her figure and moves with its bones, but the game draws it as an effect: by three materials of the kind that effects have, one over the other. So her file only has its
shape, and how much of it is there in each frame of a fight (`PART_AS_EFFECT` in `src/character.h`); what draws it is in the file of effects, for each outfit (`Worn` in `src/effects_file.h`). It takes no light from the
stage and throws no shadow, and goes with the button for effects.
- When: the game's table has it as she rests, in the dash, and from some frame of each attack's end on (`Zones.cs`).
- How it comes: one of the game's settings (`P2NormalAttackEffect`) lays a curve over it as it begins. It is unseen for 0.04 s, and 0.3 s after the beginning it is there but for a fifth, which stays dissolved at the edge
  by the lance (`WornLight.cs`). In the dash and in the chain attack there is no such curve, and it is as its material has it.

## How one is worked out

`src/effects.c` is told what she is doing (`playing_doing`) as time passes. It keeps that alone: what began, when, and where she stood. An effect is worked out from its
beginning up to the moment that is looked at, in steps of 16 ms that lie at the same times whatever the rate of pictures. So it looks the same live and in the replay,
paused, slowed down, and backwards. What the game draws by lot goes by the effect's name and by how many began before it: no two blows are alike, and the same script always gives
the same picture.

There are two such sets, hers and the cat's (`src/somebody.h`), and one file. The cat's is told what the cat does and where its bones are, in the same steps. Where hers are is worked out only while an
effect hangs on one, as that is much work for each step. As the cat
comes anew elsewhere, or goes, what it had let go in the room stays where it was, such as smoke. What hangs on one of its bones, such as the hearts on its eyes, fades and goes
with it. **C**, or in combat **T**, hides all its effects with it.

`src/particles.c` moves the particles as Unity does. Some sources bear them for each metre their node goes, and some leave a trail: a band on the stage where
the node has been in the last while, such as the one behind the cat's tail.

`src/particles_seen.c` makes sheets, ribbons and shapes of them. Where a band bends more tightly than it is wide, its inner edge waits until the band has come round, so that no
place is covered twice. Some materials have a thing half a metre nearer to the camera than it is, so that it lies before a face. The cat flies past the camera here, and
such a thing would come out before it: so what is wholly behind the camera is left out.

## How they are drawn

`src/effects_d3d11.c`, only while something of an effect is to be seen; otherwise a picture is drawn as if there were none. Light adds up beyond white, what is brighter than white
spreads, and what is behind a bend is moved aside. The buttons are drawn afterwards, so nothing of that touches them.

The floor of our stages is only painted. For effects it is put into the depth as well, on both stages: it hides what is below it, and smoke fades out above it as the game's
programs have it. A sheet that bends and stands in the floor therefore ends in a straight line there, in the game too.

## What is wrong or left out

A file that is damaged or missing is told on a card as the viewer starts, and she is seen without effects. The report of a script (`src/script.h`) says what is seen of each effect,
and names each that is left out, with the reason: `effect 0: ...`, `left out 1: ...`.

Of the effects of her attacks and evades and of the cat's, this is left out:

| What | Why |
|---|---|
| The effects of her other clips in a fight, and of what the cat does in those | There is no key for those clips yet. The effects come with it |
| A glow over the whole of her as the ultimate begins | It is a picture of herself that the game draws elsewhere |
| What else the game does to the picture as the ultimate begins: lamps, other colours, dark edges, blur, a pink glow on the hammer as it grows, a pattern on her face | The shot has only the camera, the background and the effects |
| The camera shakes or comes closer in some attacks, by her clips and by the cat's | Our camera is the owner's: it does not yet do what the game's tables ask of it |
| Smoke that is darker or thinner in the shadow | Each of the game's scenes sets how much, and ours is none of them |
| The picture is blurred outwards in the fourth attack, the second EX special and the counter | How strongly was not found |
| A lamp in some of the blows, hers and the cat's | It would light her and the floor, which our light does not take in |
| A crack in the floor, or two, in the same blows | The game's program for them needs its whole lit scene |
| The glow of the weapon made for her, with three small sparkles | It belongs to the weapon and to no clip; here that is lit as any other |
| The cat's plain eyes fade while the hearts lie on them, in the second EX special attack | How much and how fast was not found. So both are seen, and as the eyes are squashed the hearts show beside them |
| Specks of one or two centimetres where the cat lands, in the special and the second EX special attack, and in the last blow of her ultimate and her chain attack | Other particles bear them as they fly, or carry each along by a share of its own. Nothing here does |
| Five of the game's scripts on some of the effects: `MonoEffectPluginHitWallScratch`, `MonoEffectPluginDither`, `MonoEffectPluginTransform`, `MonoEffectSelfAttachPoint`, `MonoEffectExtensionData` | What they do there is not known |

Of Sunbringer's and her forms' effects this is left out too. The tool and a script's report name every one with its reason, 958 in all, of 380 effects with 4247 parts:

| What | Why |
|---|---|
| 18 effects of which nothing can be shown, among them the bright copies of the lance that swing with it (`X-Weapon`) | Each part of them is of a kind that stands below, or a trail of which nothing says how long it stays |
| 36 more, most of them of the two ultimates | They are empty in the game's files too: nothing in them is switched on |
| The flash of colour on the two others who land beside her in the second EX special attack. They themselves are there, in full: in the game they are in effects, and here they are taken for partners (docs/fighting.md) | A partner is drawn as any figure, and those have no such material here. Were there another figure in an effect, the tool would name it as left out; there is none now |
| Lamps, in 84 effects | They would light her and the floor, which our light does not take in |
| 46 cracks in the floor, in most of the blows | The game's program for them needs its whole lit scene |
| 36 parts such as splinters of stone, 60 blocks and walls of the space that opens in the ultimates (54 of them in Lindverne's), and 3 others | They are drawn by programs for things of the scene (`Lit_PropFXSimplify`, `Particles_SunbringerBoxPBR`, `Lit_PropFX`, `VFX_StencilMask`, `Particles_FxMaskForScreenLight`) |
| 16 parts as Lindverne's ultimate begins | They mirror a picture of all that is around them, and there is none |
| 92 parts of particles that are born on a ring or in one of four other shapes | These shapes (10, 17, 15, 6 and 16) are not known here |
| 56 parts that are slowed or pushed in another way, 18 that a force pushes further than a few centimetres, and 14 that are blown about in another way | Not known here |
| 31 that other particles bear as they fly, or that bear others | Not known here |
| 29 parts that are flipped, drawn in another order, trails of another kind, a ribbon of another kind, or turn both ways | Not known here |
| 10 parts that bend the picture by themselves | Not known here |
| 6 parts in Lindverne's ultimate | Their mesh is not in the game's files |
| What 39 clips change of a material, and not of a node | Not known here |
| 3 beginnings, such as one of Campus Lead's trails as she helps | They are at a place, of a size or on a condition that is not known here |
| A blur of the picture outwards, in 18 effects | Its values were not found |
| Effects in clips that no key plays | They come with a key |
| After-images in a colour of their own as she evades and lunges | They are drawn by a material that is not known here |
| A glowing rim or outline on her and the weapon | A figure has no such material here |
| Other colours of the picture in her fourth attack and in both ultimates | The shot has only the camera, the dark behind her and the effects |
| Smoke that a trail leaves as it is taken away early | Here it only ends |

Three clips of the game, `Attack_ExSp_02_Sw_CY_01` to `_03`, cannot be read by the tool. No state of hers plays them: they are in three small controllers of effects, so nothing of her is missing for it.

## What differs from the game

- Eight parts of Sunbringer's dust are there in full at once in the game. Here they come little by little.
- Four parts of the two ultimates go with the camera, and their particles stay behind where that was. Here they go with it.
- 49 parts of her effects are pushed aside a little by a force in the game, by less than 5 cm. Here they are not.

- How much light spreads, and from which brightness on, is set by eye beside footage (`kSpreadsFrom`, `kSpreadsMuch`, `kWider`). The curve that holds it back is the game's.
- The game draws some materials at half the size of the picture. Here all are as sharp as she is.
- Where a material has two programs, one of which fades near the camera, that one is taken if the material says how far. Which the game takes is not known.
- Smoke has its own colour. In the game it takes on some of the light's, and is different in the shadow; how much, each of its scenes sets.
- The lots are not the game's, so single particles are elsewhere.
- In the second EX special attack a wind blows about her in the game. What it moves is not known.
- The rings of that attack begin at the same frame each time. In the game they also begin earlier if she is made to leave the attack from frame 25 on, and are smaller if the space of the attack before is still open.
- Twelve large pictures that the game has unpacked are written at half their size, or the file would have 609 MB. At 3840 x 2160 the edges of the largest writing are a little softer for it, if one looks for it.
- Some of the smoke behind her as the ultimate begins, and 239 parts of Sunbringer's effects, are mirrored by lot in the game. Here none is.
- A few sparks of the first EX special attack are pushed aside by less than 5 cm in the game. Here they are not.
- The grid through which after-images and the cat fade is seen as such in a picture that stands still. How far the game smooths it is not known.
- Her after-images lie over her where they are nearer to the camera than she is. Whether the game keeps them behind her there is not known.
- In a window wider than 21 to 9 the moving background of the ultimate is larger than the game has it, so that it fills that too.
- That an effect is upright or turned and sized as its bone goes by a number that only says 0 or 2 in the game. Which is which is concluded: so the hearts lie on the cat's eyes.
- That an effect which ends early fades as it does at its usual end is concluded: it stands nowhere.
