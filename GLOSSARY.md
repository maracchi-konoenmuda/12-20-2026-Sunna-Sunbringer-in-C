# Sunna in C

The language for a desktop viewer of Sunna and Sunbringer, in which the owner plays what the game's creators made for them.

## Language

### Who is here

**Sunna**:
The character this project is about. The game's files call her `Summer`; that name is used only for a file or asset that carries it.
_Avoid_: Summer

**Sunbringer**:
The second character, independent of Sunna.
_Avoid_: Side character, NPC

**Form**:
One of the three characters Sunbringer can be: Sunbringer, Lindverne and Campus Lead, each with a model, face, hair and weapon of her own.
_Avoid_: Phase, transformation, variant

**Eldreda**:
What the owner calls Sunbringer's own form, to tell it from the character. Code and files have Sunbringer.

**Dracaene**:
What the owner calls the form Campus Lead. Code and files have Campus Lead.

**The dance of three**:
ReDreaming Angel as the three forms perform it together, to the whole song: they dance where there is a movement for it, and stand before and after.
_Avoid_: Trio, group dance

**Part of the song**:
A stretch of the song with a name, such as Build 1, that begins on a bar. The performance can be begun at each.
_Avoid_: Section, chapter

**Cat**:
The pink winged spirit that Sunna calls when she fights. The game names it Bubblegum; here it is the cat.
_Avoid_: Bubblegum, pet, familiar

**Owner**:
The person who uses the viewer and has the final word on taste.
_Avoid_: User, player

**Viewer**:
What this project is: the characters do what the owner picks, and nothing by their own choice.
_Avoid_: Companion, game, alive

### What she wears

**Outfit**:
One complete set of a character's clothes, chosen by the owner.
_Avoid_: Skin, costume

**Default outfit**:
The one a character has from the start: Sunna's white shirt, red tie and pink striped sleeves, the one in the trailer; Sunbringer's dark blue suit and long black cape.
_Avoid_: Base skin

**Tea Break outfit**:
Sunna's navy and white maid outfit with cat ears.
_Avoid_: Maid skin

**Cuteness outfit**:
Sunna's pink top and denim shorts, named after the game's own files.
_Avoid_: Casual, summer outfit

**Moonlit outfit**:
Sunbringer's short dark top, blue and white skirt and brown boots, without the cape.
_Avoid_: Moonlit skin, casual

### How she is drawn

**Drawn look**:
How the game draws its characters: steps from lit to shadowed, outlines, shine and light along the edges.
_Avoid_: Cel shading, toon shading

**Stuff**:
One of up to five parts a texture is divided into, each taking the light in its own way, such as skin or cloth.
_Avoid_: Material slot, material ID

**Matcap**:
A picture of a ball, from which metal and gloss take what they mirror.

### Where she is seen

**Stage**:
The space around the characters.
_Avoid_: Scene, background, level

**View**:
What one key brings the camera to: the whole body, the upper body, the face or the back. Another key resets the camera: it brings it back to where it was at the start.
_Avoid_: Camera preset

**Shot**:
A clip seen through the game's own camera, such as the beginning of an ultimate. The owner cannot move the camera in it.
_Avoid_: Cutscene, cinematic, view

**Dream world**:
Sunna's first stage: white, mint, pink and lilac, with gentle hearts, stars and notes, after the trailer's.
_Avoid_: Pastel scene, theme space

**Ultimate background**:
The picture the game shows behind a character as her ultimate begins; standing still, the second stage.
_Avoid_: Ultimate stage, BG

**Trailer**:
The official character demo "Sampling Dreams", the reference for how bright and cute she looks.
_Avoid_: PV, teaser

### Where she comes from

**The game**:
Zenless Zone Zero.
_Avoid_: ZZZ, the original

**Clip**:
One recorded motion from the game's data.
_Avoid_: Animation, anim, take

**Idle clip**:
The everyday clip a character stands in while nothing is asked of them, the one the game plays in town.
_Avoid_: Default pose, rest pose

**Moment**:
Where in their clip a character is: which clip, how many seconds into it, and which time round.
_Avoid_: Frame, playhead, animation time

**Passage**:
What brings a character from how they are into the beginning of the next clip. It lies between the two, and belongs to neither.
_Avoid_: Blend, crossfade, transition

**Gesture**:
Clips that belong together: one to begin, one that goes round, one to end. It goes on while it is held, and ends when it is let go.
_Avoid_: Emote

**Driving**:
Moving a character over the stage by keys; they do it by their own clips.
_Avoid_: Locomotion, steering, controlling

**Pace**:
How fast a driven character is asked to go: to walk, to run or to sprint.
_Avoid_: Gait, speed

**Crossing**:
Where one clip can be left for another while a character is driven, as the game's controller has it: from which poses, for what, into
which pose of the other, and for how long the two are mixed.
_Avoid_: Transition, meeting

**Way out**:
A crossing's aim in another form: the form and the state she is in at once, as an evade that is held becomes Sunbringer's dash.
_Avoid_: Switch, hand-over

**Partner**:
Another of Sunbringer's forms who is seen beside the one that is there, in an attack that the game shows with both: by a clip of her own, and only for as long as the attack has her there.
_Avoid_: Helper, assist, ally

**State**:
What the game's controller calls a clip together with where it can be left for what. A driven character is always in one.
_Avoid_: Node, mode

**In a fight**:
How a character stands, goes, attacks and evades by the clips of the controller the game has for that, once combat begins, until it is left or something else is picked. There
are no enemies.
_Avoid_: Battle mode

**Town keys**, **combat keys**:
The two sets of keys, of which one is on: with those of town a character is driven, dances and shows moods, and with those of combat, which are the game's own, they are in a fight.
_Avoid_: Battle keys, fight mode

**Attack**:
What a character does once, by a key, with a weapon. Several that follow one another by the same key are normal attacks.
_Avoid_: Combo, hit, skill

**Evade**:
A leap out of the way, by a key: forwards, or backwards.
_Avoid_: Dodge

**Dash**:
What Sunbringer alone goes on with out of an evade forwards whose key is held: faster than a sprint, for as long as she is driven.
_Avoid_: Sprint, evade

**Held attack**:
The attack of Sunbringer's that comes out of an attack of any of her forms while the key to attack is kept down.
_Avoid_: Charged attack, enhanced attack, Gathering Blades

**Parry**:
How Campus Lead meets a blow, a light or a heavy one. There are no enemies, so a key stands for the blow.
_Avoid_: Block, guard, counter

**Energy**:
What the first EX special attack costs. Time brings it back in combat, and so do attacks that land. Sunbringer's is called Sharpness, and her forms share it.
_Avoid_: SP, EP, mana, charge

**Assist follow-up**:
The attack with which Lindverne or Sunbringer comes in after a parry, in Campus Lead's place.
_Avoid_: Assault aid, partner, tag

**Flag**:
The cloth of light on Sunbringer's lance, there as she rests, in the dash and as her attacks settle.
_Avoid_: Banner, weapon effect, cape

**Marks**:
Dots, stars and hearts that lie still on the ground while a character is driven, so that they are seen to get somewhere.
_Avoid_: Grid, markers

**Mood**:
A gesture by which the game shows what a character feels, such as happy, sad or shy.
_Avoid_: Emotion

**Expression**:
A clip of the face alone, laid over whatever the body does.
_Avoid_: Facial, face preset

**Keyed**:
Moved by a clip, as the animators set it. What is keyed is never altered. In a dance that somebody borrows, the keys of what hangs on her
are worked out here, and the viewer leaves those as they are too.
_Avoid_: Animated, baked

**Swing**:
How hair, clothes, wings and what dangles move by themselves, by the game's settings, where a clip leaves them still.
_Avoid_: Physics, cloth simulation, secondary motion

**Sway**:
How some clothes, such as the skirt and sleeves of Tea Break, move to and fro all the time, also while she stands quite still, by the game's settings. What is
keyed does not sway. It needs nothing that moves them; what swings answers to how she moves.
_Avoid_: Idle motion, wind, wave

**Shape**:
Something a part can do in itself without a bone, such as a face shutting its eyes or lifting a brow.
_Avoid_: Blend shape, morph, shape key

**Effect**:
Light, particles or shapes the game plays with a clip.
_Avoid_: VFX, FX, particle effect

**After-image**:
How a character was a moment ago, left behind where they were, and fading, again and again in some attacks.
_Avoid_: Ghost, afterimage, shadow

**Source**:
What bears the particles of an effect, and says how they move and look. An effect has one or more.
_Avoid_: Emitter, particle system

**Trail**:
A band that an effect leaves on the stage where a bone or a part of the effect has just been, as behind the cat's tail.
_Avoid_: Streak, tail

**Bend**:
Where an effect moves the picture behind it aside, as hot air does.
_Avoid_: Distortion, refraction
