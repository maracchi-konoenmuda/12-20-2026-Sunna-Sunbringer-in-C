# The drawn look

How body, clothes and hair are drawn (`src/figure.hlsl`), and faces and eyes (`src/face.hlsl`), by the formulas of the game's menus, which were read
from its own programs and written anew.

## What is painted

A material divides its texture into up to five stuffs, each with values of its own: `Stuff` in `src/character.h`. Three more textures lie as
the colours do:

| In the file | In the game | Red | Green | Blue |
|---|---|---|---|---|
| `normals` | `_LightTex` | which way it faces, along u | and along v | lighter or darker than its place would have it; half is neither |
| `made_of` | `_OtherDataTex` | which stuff: from 0.8 up the first, below 0.2 the fifth | metal | where a highlight may be |
| `finish` | `_OtherDataTex2` | in hair: how little shows through it | gloss | where the matcap is seen; for what glows, up to 0.2 the matcap and above it the glow |

And on each vertex, `marks`: red is how thick the outline is, green how far it is pushed back, the sixth bit of blue that it is hair, alpha how much
further round the light goes. Hair has no use for alpha here: in the game it says how shadows fade, by colours the running game has.

## What becomes of it

- **Steps.** The way a point faces, with what is painted, falls into shadow, half-shadow and light, which meet at a third either way. The two shadows
  multiply the colours by the stuff's own; `softness` is how soft the steps are. From closer than 2.3 m shadows lose some of their darkness.
- **Outline.** The mesh again, inside out, pushed along a smoothed way that the mesh has: from 1 mm close by to 5 mm and, from far, 3.5 mm. Its colour
  is the texture's, darker and richer, times the stuff's.
- **Shine.** A highlight, as a round spot or as a streak in the shape painted for it, and a matcap: a picture of a ball of the same stuff, mixed in, added
  or overlaid.
- **Light along the edges.** On what is seen from the side and has nothing within 3 cm behind it. A material may have a colour of its own for that (`edge` in `src/character.h`), as her cat has.
- **What shines by itself.** Where a material has a texture for it, the colour of that is added, whatever the light (`shines_where`): the eyes of her cat.
- **Shadows on herself.** Where she is in her own shadow, such as under her hair, the light counts as coming from the side: she is in
  half-shadow there, in the hue her material has for it, and so never grey.
- **Smooth.** Each pixel is drawn at four points.
- **Bangs.** Hair whose material has `_RenderType` 2 lets brows, lashes and the white of the eyes through, and nothing else: the game marks their material in its
  stencil (bit 16 of `_StencilRef`). How much is painted in `finish`, and it is less the more one looks from the side.

## Faces

A face has a map (`_LightTex`) instead of the three textures, the same for many of the game's characters, painted for light from the left of the face. For light from
its right it is taken the other way round, left for right.

| | Red | Green | Blue | Alpha |
|---|---|---|---|---|
| map | how far round the head the light may go before a point is in shadow | softness of that edge | the bright spot on the nose | where the map counts; elsewhere, as under the jaw, the way a point faces |
| colours | | | | a face: dark where the line of the nose is; eyes: how solid they are |

- **Shadow.** Only the way round the head from where it faces to the light counts, so it keeps its form however the mesh is bent by an expression, and from wherever one looks.
  A face has one step of shadow, no second one.
- **On each vertex**, `marks` blue says by its last two bits which of three stuffs it is (skin, teeth and tongue, a third), and by its fifth that the map is for it. What the map
  is not for, such as the eyes, has how far the light may go in `back_uv`, once for light from each side.
- **Nose.** Its line is seen only by who looks squarely at it; how squarely is in the material.
- **Eyes** are some ten pieces that lie one upon the other. Each is multiplied by one of 16 by 16 colours (`_EyeColorMap`), whose number is red in `marks`; half is as painted, so
  they may be twice as bright.
- **Shadow of the bangs.** The figure has a part of its own for it (its shader is the only one with `_XOffsetEnter`), with the form of the bangs. Vertex red says how far its shadow
  falls. Here it is drawn as seen from straight before the face and laid on it from there.

## What decides on her special eyes and her blush

- **Eyes pressed shut** (`> <`) are a part of their own, `Summer_Shy`, which is always there and always shown, but lies in her head. It has one bone, `Skn_Eye_Shy`. A clip that wants
  them moves that bone 5 cm forward, out of the face, for as long as they last, and shuts the usual eyes by the shape `Fac_Eye_Shy`. So the clip alone decides, and the viewer needs no rule.
  Of those of her clips that can be unpacked five do: `Gacha_Start`, `Attack_Normal_02`, `SwitchIn_Attack`, `SwitchIn_Attack_Ex_Start` and `CoAttack_WithNangongYu`; none of those in town, not even the shy ones.
- **Her pupils** grow and shrink by the scale of `Skn_L_Eye` and `Skn_R_Eye`, as in her first dance.
- **Blush.** What she has of it is painted on her cheeks and always there. The game's shader for faces can lay one on (`_EnableBlush`, `_BlushTexture`), but none of her materials has
  values for it, no texture or mesh of hers is one, and no clip of hers moves it: there is none to switch on or off.
- **The stars in her eyes** are there all the time, one small one in each. That they fill her eyes is made for the trailer alone: both hang on the same bone as the pupil, so no clip can do it.
- The parts `Summer_FX_Eye_1` to `_3` are eyes of her cat, of which its clips show one at a time.

Only what stands at the top of `src/figure.hlsl` and `src/face.hlsl` is set by eye, beside the trailer: in the game it comes from the running program. Two things there are
brighter or clearer than the game has them: shadow on a face keeps some pink, or it would turn grey, and bangs let brows through earlier than is painted, as in the trailer.

## On the ground, and about her

`src/shadow.hlsl`, `src/glow.hlsl` and `src/drawing.hlsl`. All of this is ours: the game's menus have their own scenes for it, which are not read.

- **Shadows** come from two pictures of how far away she is, one as seen from the light, one from below the ground. The first gives the shadow she casts,
  on herself and on the ground: there the softer and paler, the higher up what casts it. The second darkens the ground close under her,
  and so holds her to it. The ground's colour grows richer and leans to lilac in both.
- **The cat below the ground** is not seen, nor its outline: it dives through it in her ultimate. That holds from 5 cm on (`kSinksIn` in `src/figure.hlsl`), both for the cat that comes and for the one in her own
  model. Nothing of herself is hidden so, or her skirt and wings would be cut off in a straight line where she lies or kneels: the ground is painted, and has no depth for her.
  Only while one form leaves and the other comes out of the ground, and in the dance of three, is all of them hidden that is under it ([when](forms.md)). In a shot there is no ground.
- **Glow.** The picture's alpha says how much of a pixel glows; 1 is none. Only the light cloth and hair on her, what shines on them, and the letters in the
  ultimate's background do. Skin, her face and the plain stage do not, and it only ever adds what is left to white, so nothing is washed out.
  `--without-glow` leaves it out.
- **The light** comes from before her, above and to one side, as seen from the camera: it goes round her with the camera, so that whichever
  way she faces, what is seen of her is lit alike, and her shadow on the ground falls away from who looks. Over the top it comes
  straight from above for a moment, and then from the other side. `--light-on-stage` keeps it where it is
  on the stage instead, as when the camera looks from before the stage.
- **The plain stage** is the dream world in its simplest form: pale tiles in white and mint, a few with a heart or a star, under white, pink and lilac.

## The background of her ultimate

B changes to it and back. In the game it is an effect of eight flat pictures, one behind the other: a wall of pink dots of light, like a large screen, up
which run the comments of those who watch. It is drawn for three seconds as the ultimate begins, and rides on the camera.
`tools/extract_character/Backdrop.cs` lays the eight over one another as they are after one second, by the formula of the game's shader, and writes
the picture into `assets\stages`. Held beside the same effect drawn by the game's own programs it is the same.

It works standing still, with two things to know when choosing:

- **It has no ground and no depth.** The same picture is behind her from every side, since it goes with the camera, also from above. The ground under her, a pale
  pool in its hue, is ours.
- **It is less bright than the plain stage**: a deep pink. Cut off at the sides in narrow windows, the comments are seen only in part, as in the game.

The other effect of that name, `..._Start_02_BG`, is smoke and sparks in a dark red dome that make the scene around her dark. Key B leaves it out; in the ultimate itself it is there (docs/effects.md).

## Colours in a material

The game's shader marks some of its colours as ones that may be brighter than white. Those are light as they stand: highlight, glow, outline, the light along
the edges and its hue. The others are written down as they look (sRGB), and Unity makes light of them: both shadows, the matcap's tint, `_Color`.

## What is left out

`tools/extract_character/DrawnLook.cs` reads the values, and lists every other one a material has with the reason why it is left out. When a character is
taken out of the game, the tool names each value it does not know, and each it leaves out though it is switched on.

Of Sunbringer in her default outfit no such value is left: what her materials have beyond Sunna's (`_SpecialWeaponEmission`, `_EnableBlush`, `_MultiplyGI`,
`_TransmissionTexture`) is switched off, or a texture that is not there. Not drawn of her are:

- **Her lance.** It is a part of her figure in the menus, and the game shows it in nearly all of her clips there; her figure in town has none. Here it is seen in the clips of a fight alone.
- **Three shimmers about the lance** (`Sunbringer_Weapon_FX`), which are effects and go with it.
- **All of Lindverne**, who hangs on the same figure: she has files of her own (`docs/forms.md`). Her weapon is switched on in this figure and off in the one of her own; here it is seen in the clips of a fight alone.
  Campus Lead's weapon is drawn, in the clips of the menus in which the game shows it.

## What differs from the trailer

- Her face is in no shadow but her bangs': not in that of a hand or a sleeve.
- Her skirt is a dark grey, as it is painted; the trailer's is nearly black.
- The trailer colours each scene, for example violet in the dream world; here the light is the same warm white everywhere.
- Her brows are the grey green they are painted in. In the trailer's room they are nearly black, in its other scenes as here.
- In the trailer her cheeks are redder, and all of her face has more contrast: its scenes are coloured as a whole.
- Where her bangs swing far from her forehead their shadow stays on it, larger than light would have it.
- The light along her edges is weak before a stage as bright as this one.
