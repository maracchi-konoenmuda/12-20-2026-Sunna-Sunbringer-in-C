# Spec: A desktop viewer of Sunna and Sunbringer, in C

Agreed with the owner on 2026-12-20. Changed with them on 2026-12-21: the cat exists only with Sunna's combat, so it is built in step 3 (stories 53 to 55).
Words in `GLOSSARY.md` mean what they mean there.

## Problem Statement

The owner loves Sunna and wants to see her up close, bright and cute as in her trailer, and to play with everything the game's creators made
for her: her outfits, her dances, her expressions, her cat, her attacks and their effects. The game shows these only in passing, from its own
camera and in its own time. The two Robin projects do this for Robin, but each is built around her alone: one has no effects, the other is
not in C, and neither can show a second character. The owner also wants Sunbringer, in all her forms, to be there beside Sunna.

## Solution

A Windows application of its own, written in C, that opens on a bright stage with Sunna on it. The owner picks what she does: a dance, a mood,
an expression, an attack, or any clip from a list. They can drive her by keys, change her outfit, look from any side, slow time down, go back
over what she just did and inspect her closely. Sunbringer stands on the same stage with her own clip, outfit and form, and the owner
chooses which of the two they control. How both look, move and sound comes from the game's data; nothing is invented for them.

It is built in steps, and the first thing the owner sees is Sunna in her default outfit, dancing.

## User Stories

### Opening her

1. As the owner, I want to start the viewer by a double click, so that seeing Sunna takes no preparation.
2. As the owner, I want her to appear on a bright stage in her idle clip, so that the first sight of her is welcoming.
3. As the owner, I want to resize the window and go full screen, so that I can see her as large as my screen allows.
4. As the owner, I want a clear message when game data is missing or damaged, so that I know what to do instead of seeing a crash.
5. As the owner, I want the viewer to remember my last outfit, stage and sound choices, so that I need not set them each time.

### How she looks

6. As the owner, I want Sunna drawn with the game's own materials, so that she looks like herself.
7. As the owner, I want clean, soft shadow on her face from any side, so that her face is always cute.
8. As the owner, I want her eyes as bright and colourful as in the trailer, so that she looks lively.
9. As the owner, I want thin, coloured outlines, so that she has the game's drawn look.
10. As the owner, I want her bangs to let her brows and eyes show through as the game does, so that her expressions can be read.
11. As the owner, I want shine on metal and glossy parts, so that her megaphone, pins and backpack look like what they are.
12. As the owner, I want shadows that stay pale and never turn grey, so that the whole picture stays bright.
13. As the owner, I want to compare pictures of her beside the trailer, so that I can judge and approve her look.
14. As the owner, I want smooth edges without flicker while she moves, so that close views are pleasant.

### The stage

15. As the owner, I want to see Sunna's own ultimate background tried as a stage beside a plain bright one, so that I can choose.
16. As the owner, I want the stage in white, mint, pink and lilac, so that it belongs to her.
17. As the owner, I want her to stand firmly on the ground with a soft shadow, so that she does not seem to float.

### Her dance

18. As the owner, I want to start Sunna's dance with one key or button, so that her most loved movement is always at hand.
19. As the owner, I want both of her dances, so that I can enjoy each.
20. As the owner, I want each dance to play exactly as the game's data has it, at its own speed, so that the creators' work is honoured.
21. As the owner, I want a dance to loop without a jump, so that she can dance for as long as I like.
22. As the owner, I want her hair, skirt, tie and wings to move with the dance, so that it looks alive.
23. As the owner, I want her face to move with the dance as it was keyed, so that she looks happy doing it.
24. As the owner, I want to see in which outfits each dance exists, so that I understand why one is not offered.
25. As the owner, I want the dance built so that a song can be added later when I ask, so that nothing has to be redone.

### Her movement and expressions

26. As the owner, I want a list of every clip she has, grouped and searchable, so that I can find and play any of them.
27. As the owner, I want moods such as happy, shy, sad, surprised and thinking, so that I can see her feelings as the game shows them.
28. As the owner, I want start, loop and end clips of a gesture to follow one another, so that gestures look whole.
29. As the owner, I want one clip to pass into the next without a jump, so that her movement is smooth.
30. As the owner, I want to choose her expression apart from her gesture, so that I can combine them.
31. As the owner, I want her blush and special eyes to be available where the game uses them, so that her cutest faces are not lost.
32. As the owner, I want her to blink as her clips have it, so that she does not stare.
33. As the owner, I want a button that has her look at the camera, off until I press it, so that I see the plain clip unless I ask for more.
34. As the owner, I want hair, skirt, sleeves, tie and wings to swing by the game's own settings, so that they move as in the game.
35. As the owner, I want hair and clothes not to pass through her body, so that nothing breaks the spell.

### Driving her

36. As the owner, I want to walk, run and sprint her with W/A/S/D and the mouse, so that I can move her about as in the game.
37. As the owner, I want her to start, stop and turn by her own clips, so that driving her looks right.
38. As the owner, I want her feet to stay where she puts them, so that she does not slide.
39. As the owner, I want marks on the ground while I drive her, so that I can see her get somewhere.
40. As the owner, I want the camera to follow her, so that I never lose her.
41. As the owner, I want her to stand still and do nothing of her own choosing when I ask nothing, so that she stays a viewer's character.

### The camera and looking closely

42. As the owner, I want to orbit, raise and bring the camera closer, so that I can see her from anywhere.
43. As the owner, I want one-key views of her whole body, upper body, face and back, so that I get there at once.
44. As the owner, I want the camera to stay outside her, so that I never see her from within.
45. As the owner, I want to pause, slow down and step one picture at a time, so that I can study a movement.
46. As the owner, I want a replay bar for the last while, forwards and backwards, so that I can see a moment again from another side.
47. As the owner, I want to inspect her closely in any clip at any moment, so that I can find faults.
48. As the owner, I want to save a picture of what I see, so that I can keep or compare it.
49. As the owner, I want on-screen buttons beside the keys, so that I need not remember the keys.

### Outfits

50. As the owner, I want to switch between the default, Tea Break and Cuteness outfits while she moves, so that I can compare them.
51. As the owner, I want Tea Break to use its own clips where the game has them, so that its clothes move as intended.
52. As the owner, I want Cuteness to use whatever clips the game gives it, so that nothing is guessed.

### Attacks, the cat and effects

53. As the owner, I want Sunna's cat to come when she calls it by her special attacks, and after her chain attack and her ultimate, as in the game, so that it is there only when she fights.
54. As the owner, I want the cat to idle, walk and run by its own clips along with her for as long as she fights, so that it belongs with her.
55. As the owner, I want to hide the cat, so that I can see Sunna alone.
56. As the owner, I want Sunna's normal attacks to follow one another as I press the key, so that I can play her combination.
57. As the owner, I want her special attacks, evades and counter, so that her fighting set is complete.
58. As the owner, I want her ultimate with its own camera-filling effects, so that I can enjoy it whenever I like.
59. As the owner, I want her hammer and megaphone to appear and vanish as in the game, so that they are there only when used.
60. As the owner, I want the cat to take part in the attacks it belongs to, so that they are whole.
61. As the owner, I want each effect to begin at its moment and on its place, so that light and movement belong together.
62. As the owner, I want glow and bending of the picture as the game has them, so that the effects are as bright as they should be.
63. As the owner, I want to switch effects off, so that I can study the movement beneath.
64. As the owner, I want no enemies, so that she has the stage to herself.
65. As the owner, I want effects to slow, pause and go back with the replay, so that I can look at them closely too.

### Sunbringer

66. As the owner, I want Sunbringer on the same stage beside Sunna, so that I can see both at once.
67. As the owner, I want each of them to have her own clip, outfit and speed, so that they act independently.
68. As the owner, I want one key to choose whom I control, and to see clearly who it is, so that I never move the wrong one.
69. As the owner, I want to hide either of them, so that I can view one alone.
70. As the owner, I want Sunbringer's default and Moonlit outfits, so that I have all she wears.
71. As the owner, I want Lindverne and Campus Lead as forms I can choose, in both outfits, so that none of the three is missing.
72. As the owner, I want a change of form to use the game's own clips where they exist, so that it looks as the creators meant it.
73. As the owner, I want each form's weapon, hair and clothes to move and swing properly, so that each is as finished as Sunna.
74. As the owner, I want Sunbringer's attacks and effects, so that she is as complete as Sunna.
75. As the owner, I want the viewer to stay smooth with both on stage, so that adding Sunbringer costs no pleasure.

### Sound

76. As the owner, I want the game's sound effects with attacks and movement, so that they have weight.
77. As the owner, I want the characters' own voice lines with the clips the game plays them with, so that they are heard as in the game.
78. As the owner, I want to choose Chinese or English voices, so that I hear the one I prefer.
79. As the owner, I want to set the volume and mute, so that I can use the viewer at any time.

### Those who build it and those who read the code

80. As a reader of the public repository, I want the code and tools without any game files, so that what is shared is the project's own work.
81. As a reader, I want to be told that game data is needed and not included, so that I understand why she does not appear.
82. As a builder, I want what differs between characters to be data, so that a new character or form needs no new code.
83. As a builder, I want drawing kept behind one interface, so that another graphics interface can be added later.
84. As a builder, I want branches, worktrees, agents and documents named for their job, so that anyone can tell what each is for.
85. As the owner, I want every step to end with something I can open and approve, so that mistakes are found early.
86. As the owner, I want a list of every effect that is left out, with the reason, so that nothing goes missing silently.

## Implementation Decisions

- **Language.** All of the application's own code is C (C23); shaders are HLSL. No C++. Libraries are used only through a C interface. The offline extraction
  tools stay Python and C#.
- **Graphics.** Windows and Direct3D 11 first (ADR 0001). Drawing sits behind one interface that knows nothing of clips or keys.
- **A new code base.** The Robin projects are read for reference and never changed. Their design is followed where it has proven itself: the data file and pose core of the
  first one, the shading, swing, effects, replay and inspection of the second.
- **One engine, characters as data.** Skeleton, meshes, materials, clips, what swings, effects, sounds and the numbers of locomotion belong to a character's data file. No
  character's bone, clip or part name stands in the code. Robin's hand-set numbers are not carried over as if they were general.
- **Character, form, outfit.** A character has one or more forms; a form has one or more outfits. Sunna has one form and three outfits. Sunbringer has three forms with two outfits each.
- **Several characters at once.** Each character on the stage has her own state: clip, time, speed, outfit, form, swing and effects. Nothing about a character is global.
- **The modules.**
  - *Character data*: loads a character's file, checks it whole and refuses a damaged one with a reason.
  - *Pose*: gives the pose of a character at a moment of a clip, with the passage from one clip to another, expressions, blinking and gaze.
  - *Swing*: hair, clothes, wings and what hangs, by the game's settings, on the processor.
  - *Locomotion*: driving a character by her own clips.
  - *Effects*: what begins when, and where its particles and trails are.
  - *Viewer*: what the owner asked for, who is controlled, the camera, time, replay and inspection.
  - *Drawing*: draws the stage, the characters, their shadows, effects and controls.
  - *Sound*: effects and voice.
- **Drawn look.** The game's menu shading is rebuilt by hand from its formulas and material values, as was decided for Robin, so that it can be adjusted for brightness. Light is set
  beside the trailer.
- **Effects.** The game's own compiled effect programs run as they are; those packed for Robin are in the format Direct3D 11 takes.
- **Clips are sacred.** They play as keyed, at their own speed. Swing is laid over them and stays small; so is looking at the camera, which is off until the owner turns it on with its button. The dances are not retimed.
- **Bone names in clips.** A clip names a bone by the CRC32 of its path, which for Sunna begins with the skeleton's root node. This was tried: 322 of 328 animated parts of both dances find their bone, and
  all 46 face shapes theirs. The remaining 6, the same in both dances
  and the idle clip, are: the root node `Bone_Root` itself, which Blender does not hold as a bone and which never moves; `Root`, `Skn_L_Clavicle_B` and `Skn_R_Clavicle_B`, on which nothing hangs;
  and `Summer_Face` and `Summer_Eyebrow`, the parts themselves, which go by their bones and shapes alone.
- **Shapes in clips.** Many are keyed below 0 and some above the whole. They are held between the two, as the game's own player settings say (`legacyClampBlendShapeWeights` is on).
- **Left out on purpose.** Wandering, fidgets, moods of their own and reactions to clicks.
- **Extraction replaces files only when it has succeeded.** The tools write beside the old file and rename at the end, so a failed run leaves the last good data.
- **The repository.** Public, with code and tools only. A check refuses a commit that holds game data.

### Order of work

1. Sunna in her default outfit, looking right, moving and dancing. The owner approves her look before more is built on it.
2. Tea Break and Cuteness.
3. Sunna's attacks, ultimate, cat and effects.
4. Sunbringer in both outfits, then Lindverne and Campus Lead.
5. Sound effects and voice.
6. Other graphics interfaces and platforms, with a spec of their own.

## Testing Decisions

- **What a good test is.** It asks for what the owner would ask for and checks what comes of it. It does not look at how the code is arranged, and it fails when the fault it
  stands for is put in.
- **One seam: the viewer itself, run without showing its window.** It takes a script of what the owner does (pick, press, drag, wait) and gives back a picture and a report of where every
  character, bone and effect is at that moment. The same script always gives the same result. All modules are tested through it.
- **Independent references.** Poses are compared with the same clip played in Blender on the same model, which was tried and works for both dances; the look with the trailer and the game; never only with our own
  extracted data.
- **What is checked through the seam.**
  - A clip is played as keyed; a dance loops without a jump; one clip passes into another without one.
  - Feet do not slide more than in the clips themselves.
  - Everything that should swing does, settles, and looks the same at any frame rate.
  - Every outfit and form is drawn whole; no part is missing or untextured.
  - Effects begin at their moment and place, end, and go back with the replay.
  - What one character is asked to do changes nothing about the other.
  - Damaged and missing data is refused with a message and never crashes the viewer.
- **Speed** is measured with both characters on stage, at the size of the owner's screen, and pictures that come late are counted.
- **The look is the owner's to approve**, from pictures side by side. No number stands in for that.
- **Prior art.** The 12-10 Robin Rebuild runs its application hidden with a script of keys, drags and waits and checks the saved picture; the 12-05 one compares its poses with Blender's and feeds
  damaged files to its loader.

## Out of Scope

- The song "ReDreaming Angel". The owner will say when to add it; the dance is built so that it can be.
- Vulkan, OpenGL, the web, phones, Linux and macOS, until everything works on this machine.
- The characters acting on their own, and talking by way of an AI.
- The two characters reacting to each other.
- Enemies, damage and the game's rules.
- New motion, dialogue or personality that the game does not have.
- Other characters, such as the other two Angels.
- Putting game files in the repository.

## Further Notes

- **To find out during the work**, each with its own ticket: how Sunna's ultimate background looks standing still; where Sunna's voice lines are; whether Sunbringer's forms change into one
  another by the game's clips. Found on 2026-12-21: the game has Cuteness use the default outfit's clips, its dances among them (#18).
- **To ask the owner before the cat is built**: when a fight is over, as there are no enemies, for then the cat goes (#21); whether the cat is seen in the clips of the game's menus and of the signal
  search too, where the game shows it (#21); whether it floats about by itself while Sunna stands, as it does in the game (#22).
- **Sunbringer is the larger part.** Her model file holds three figures and 785 bones, against Sunna's 324, and has several times Sunna's effects.
- **For when the song is added.** It measures 156 beats a minute; 32 beats last 12.308 s and the first dance 12.300 s. The second lasts 13.5 s and does not fit the beat. The game's own copy appears to have no singing.
- The characters, models, textures, clips, sounds and music belong to HoYoverse.
