# The effects of her clips

Light, smoke, stars and bent pictures that the game plays with a clip. **N** or the button "Effects" switches them off and on.

## Where they come from

`tools\extract_character.cmd` writes them into a file of their own beside the character's, such as `Sunna.effects` (43 MB). `src\effects_file.h` says what is in it.

- **When and where one begins** is in the game's tables of events: by which clip, at which frame, how far from her, whether it goes with her, and in which clips it goes on.
  In any other clip it is let go before its time (`EventTables.cs`). Some name only clips in which they never begin, as they were first made for those: they are not cut short.
- **How long it lasts and how it goes** is in its prefab and in the game's settings for a fight.
- **What it is made of** are sources of particles with the game's own numbers, clips that move them, textures, and shapes (`Effects.cs`, `Layouts.cs`).
- **What draws it** are the game's own compiled programs, as they are, with the numbers of each material filled in (`EffectMaterials.cs`).

One more attack needs a line in `Fighting.cs`; its effects then come by themselves, as far as the viewer knows what they are made of. What it does not know is
left out with its reason, never silently.

## How one is worked out

`src/effects.c` is told what she is doing (`playing_doing`) as time passes. It keeps that alone: what began, when, and where she stood. An effect is worked out from its
beginning up to the moment that is looked at, in steps of 16 ms that lie at the same times whatever the rate of pictures. So it looks the same live and in the replay,
paused, slowed down, and backwards. What the game draws by lot goes by the effect's name and by how many began before it: no two blows are alike, and the same script always gives
the same picture.

`src/particles.c` moves the particles as Unity does; `src/particles_seen.c` makes sheets, ribbons and shapes of them.

## How they are drawn

`src/effects_d3d11.c`, only while something of an effect is to be seen; otherwise a picture is drawn as if there were none. Light adds up beyond white, what is brighter than white
spreads, and what is behind a bend is moved aside. The buttons are drawn afterwards, so nothing of that touches them.

The floor of our stages is only painted. For effects it is put into the depth as well, on both stages: it hides what is below it, and smoke fades out above it as the game's
programs have it. A sheet that bends and stands in the floor therefore ends in a straight line there, in the game too.

## What is wrong or left out

A file that is damaged or missing is told on a card as the viewer starts, and she is seen without effects. The report of a script (`src/script.h`) says what is seen of each effect,
and names each that is left out, with the reason: `effect 0: ...`, `left out 1: ...`.

Of the effects of her normal attacks, the rush and the evades, these fourteen things are left out:

| What | Why |
|---|---|
| The effects of her other clips in a fight | There is no key for those clips yet. The effects come with it |
| The camera shakes or comes closer in the third and fourth attack and in the rush | Our camera is the owner's: it does not yet do what the game's tables ask of it |
| Smoke that is darker or thinner in the shadow | Each of the game's scenes sets how much, and ours is none of them |
| The picture is blurred outwards in the fourth attack | How strongly was not found |
| A lamp in the blow of the fourth attack, and one in that of the rush | It would light her and the floor, which our light does not take in |
| A crack in the floor in the fourth attack, and two in the rush | The game's program for them needs its whole lit scene |
| The glow of the weapon made for her, with three small sparkles | It belongs to the weapon and to no clip; here that is lit as any other |
| Four of the game's scripts on some of the effects: `MonoEffectPluginHitWallScratch`, `MonoEffectPluginDither`, `MonoEffectPluginTransform`, `MonoEffectSelfAttachPoint` | What they do there is not known |

## What differs from the game

- How much light spreads, and from which brightness on, is set by eye beside footage (`kSpreadsFrom`, `kSpreadsMuch`, `kWider`). The curve that holds it back is the game's.
- The game draws some materials at half the size of the picture. Here all are as sharp as she is.
- Where a material has two programs, one of which fades near the camera, that one is taken if the material says how far. Which the game takes is not known.
- Smoke has its own colour. In the game it takes on some of the light's, and is different in the shadow; how much, each of its scenes sets.
- The lots are not the game's, so single particles are elsewhere.
- In the second EX special attack rings of light spread before the camera in the game, and a wind blows about her. No effect goes with the camera here yet, and what the wind moves is not known.
- A few sparks of the first EX special attack are pushed aside by less than 5 cm in the game. Here they are not.
- That an effect which ends early fades as it does at its usual end is concluded: it stands nowhere.
