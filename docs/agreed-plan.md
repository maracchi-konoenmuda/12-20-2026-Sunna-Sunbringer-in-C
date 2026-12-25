# What the owner has agreed (2026-12-20)

The source for the spec. Words are defined in `GLOSSARY.md`.

## What it is

- A desktop viewer of Sunna and Sunbringer. They do what the owner picks; nothing is invented beyond what the game's creators made.
- Both stand on one stage, each with her own clip, outfit and controls. One key chooses who is controlled, others hide either one.
- Controls from the 12-10 Robin Rebuild: driving by W/A/S/D and the mouse, attack keys, the replay bar, slow motion, close inspection, on-screen
  buttons and the orbiting camera. From the 12-05 one: moods, gestures and expressions. New: a list of every clip.
- A button has her look at the camera. It is off until the owner presses it.
- Left out: wandering, fidgets, moods of her own and reactions to clicks.
- All the app's own code is C (C23), with HLSL shaders. No C++ in the app. The offline extraction tools stay Python and C#.
- Windows with Direct3D 11 first (`docs/adr/0001-direct3d-11-first.md`), other graphics interfaces after everything works here.
- A new code base. The Robin projects are read for reference only. What differs between characters is data, not code.

## Who and what

- Sunna in the default, Tea Break and Cuteness outfits.
- Her cat, which is there only when she fights. Corrected by the owner on 2026-12-21: until then it was to be beside her in everyday clips as well. The game's data bears
  the owner out. In battle she calls it by her special attacks; one second after her chain attack or her ultimate one comes too, if she has none; and it fades as the battle ends.
  In town none goes along with her. Outside battle the game shows it only in some clips of its menus and of the signal search, and once in town, in a story of hers and without her.
- Sunbringer in all three forms (Sunbringer, Lindverne, Campus Lead), in the default and Moonlit outfits.
- Attacks and ultimates with the game's effects, and no enemies.
- The game's sound effects and voice lines, Chinese and English. No AI conversation.
- The stage: the background of Sunna's own ultimate if it works standing still, otherwise a plain bright one in the trailer's white, mint,
  pink and lilac. The owner chooses from pictures of both.

## Her dance: very high priority

- It is part of step 1: the first version the owner sees has her dancing.
- Both dances play exactly as the game's data has them, at their own speed. Nothing is retimed.
- The song "ReDreaming Angel" is **not** part of the work yet: the owner will say when to add it. Until then she dances without it. The facts below are for then.
- The clips: `Avatar_Female_Size01_Summer_Ani_MainCity_Stand_Dancing01_Loop` (12.3 s) and `..._Dancing02_Loop` (13.5 s). She can do both in every outfit.
  Corrected on 2026-12-21 from the game's data: that "Tea Break has the second only" is so of the clips made for its clothes. Its controllers have her do the first
  dance as well, by the default outfit's clip, and nothing then moves its clothes but their swinging. Cuteness has no clips of its own, and dances both by the default outfit's.
- The song measures 156 beats a minute, so 32 beats last 12.308 s: the first dance is 32 beats long to within 8 ms. The second does not fit the beat as it is.
- The game's own copy of the song, `audio_wav/streaming/Full/Streamed_SFX_0/53974436.wav` (184.6 s), appears to have no singing.
- Reference: the music video, https://www.youtube.com/watch?v=7wMz8mDyHgM, dancing from about 0:52. The sung release: https://www.youtube.com/watch?v=zeDsSQir8CM.

## Order of work

1. Sunna in her default outfit, looking right, moving and dancing; the owner approves her look
2. Her Tea Break and Cuteness outfits
3. Her attacks, ultimate, cat and effects
4. Sunbringer in both outfits, then Lindverne and Campus Lead
5. Sound effects and voice
6. Other graphics interfaces and platforms

## The public repository

`maracchi-konoenmuda/12-20-2026-Sunna-Sunbringer-in-C` stays public and holds our code and tools only. Models, textures, clips, sounds and the song stay on this machine.

## How it is tested

Every test goes through the viewer itself, run hidden with a script, which gives back a picture and a report. The owner alone judges how she looks.

## To find out during the work

- Whether the game has the Cuteness outfit use the default outfit's clips, its dances among them. If it does, so do we. Found on 2026-12-21: it does.
- How Sunna's ultimate background looks standing still.
- Where Sunna's voice lines are.
- Whether a form of Sunbringer changes into another by the game's own clips (`P1SwitchToP2`).
- To ask the owner before the cat is built: when a fight is over, as there are no enemies; whether the cat is seen in those clips of the menus and the signal search too; whether it floats
  about by itself while Sunna stands, as it does in the game.
