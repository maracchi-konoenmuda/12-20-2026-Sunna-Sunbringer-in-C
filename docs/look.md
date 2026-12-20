# The drawn look

How body, clothes and hair are drawn (`src/figure.hlsl`), by the formulas of the game's menus, which were read from its own programs and written anew.
Faces and eyes are still drawn as they are painted (#6).

## What is painted

A material divides its texture into up to five stuffs, each with values of its own: `Stuff` in `src/character.h`. Three more textures lie as
the colours do:

| In the file | In the game | Red | Green | Blue |
|---|---|---|---|---|
| `normals` | `_LightTex` | which way it faces, along u | and along v | lighter or darker than its place would have it; half is neither |
| `made_of` | `_OtherDataTex` | which stuff: from 0.8 up the first, below 0.2 the fifth | metal | where a highlight may be |
| `finish` | `_OtherDataTex2` | not used | gloss | where the matcap is seen; for what glows, up to 0.2 the matcap and above it the glow |

And on each vertex, `marks`: red is how thick the outline is, green how far it is pushed back, the sixth bit of blue that it is hair, alpha how much
further round the light goes. Hair has no use for alpha here: in the game it says how shadows fade, by colours the running game has.

## What becomes of it

- **Steps.** The way a point faces, with what is painted, falls into shadow, half-shadow and light, which meet at a third either way. The two shadows
  multiply the colours by the stuff's own; `softness` is how soft the steps are. From closer than 2.3 m shadows lose some of their darkness.
- **Outline.** The mesh again, inside out, pushed along a smoothed way that the mesh has: from 1 mm close by to 5 mm and, from far, 3.5 mm. Its colour
  is the texture's, darker and richer, times the stuff's.
- **Shine.** A highlight, as a round spot or as a streak in the shape painted for it, and a matcap: a picture of a ball of the same stuff, mixed in, added
  or overlaid.
- **Light along the edges.** On what is seen from the side and has nothing within 3 cm behind it.
- **Shadows on herself.** Where she is in her own shadow, such as under her hair, the light counts as coming from the side: she is in
  half-shadow there, in the hue her material has for it, and so never grey.
- **Smooth.** Each pixel is drawn at four points.

Only what stands at the top of `src/figure.hlsl` and is called so there is set by eye, beside the trailer: in the game it comes from the running program.

## On the ground, and about her

`src/shadow.hlsl`, `src/glow.hlsl` and `src/drawing.hlsl`. All of this is ours: the game's menus have their own scenes for it, which are not read.

- **Shadows** come from two pictures of how far away she is, one as seen from the light, one from below the ground. The first gives the shadow she casts,
  on herself and on the ground: there the softer and paler, the higher up what casts it. The second darkens the ground close under her,
  and so holds her to it. The ground's colour grows richer and leans to lilac in both.
- **Glow.** The picture's alpha says how much of a pixel glows; 1 is none. Only the light cloth and hair on her, what shines on them, and the letters in the
  ultimate's background do. Skin, her face and the plain stage do not, and it only ever adds what is left to white, so nothing is washed out.
  `--without-glow` leaves it out.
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

The other effect of that name, `..._Start_02_BG`, is smoke and sparks in a dark red dome that make the scene around her dark. It is not used.

## Colours in a material

The game's shader marks some of its colours as ones that may be brighter than white. Those are light as they stand: highlight, glow, outline, the light along
the edges and its hue. The others are written down as they look (sRGB), and Unity makes light of them: both shadows, the matcap's tint, `_Color`.

## What is left out

`tools/extract_character/DrawnLook.cs` reads the values, and lists every other one a material has with the reason why it is left out. When a character is
taken out of the game, the tool names each value it does not know, and each it leaves out though it is switched on.

## What differs from the trailer

- Her face is in no shadow, not even her hair's.
- Her skirt is a dark grey, as it is painted; the trailer's is nearly black.
- The trailer colours each scene, for example violet in the dream world; here the light is the same warm white everywhere.
- Her face does not turn dark with the rest of her, and has no outline yet.
- The light along her edges is weak before a stage as bright as this one.
