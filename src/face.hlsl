// Her face and eyes, in the drawn look of the game's menus. The formulas are the game's, written anew; docs/look.md says what is
// painted where.

#include "figure.hlsl"

// ---- Set by eye, beside the trailer ----

static const float kHairShadowFalls = 0.44;     // metres, for what is marked most: what is, is marked a fiftieth of that or less
static const float kHairShadowSoftness = 0.0007;        // metres, from its edge to either side
static const float kHairShadowDarkness = 1;     // of the first step of shadow
static const float3 kShadeIsPink = float3(0.13, 0.075, 0.08);     // of the light, that a face has in shadow too: or it would turn grey
static const float kSpotOnNose = 0.5;           // of the game's: our light is brighter than white already

// ---- Where everything is ----

static const float kShadeSide = 0.5;    // metres of the face's surroundings that hair_shade holds, from side to side

Texture2D<float4> face_map : register(t14);
Texture2D<float4> eye_colours : register(t15);
Texture2D<float> hair_shade : register(t13);    // where hair shades the face, as seen from straight before it

// Where a place is in hair_shade: -1 to 1 from its left to its right and from its lower edge to its upper one.
float2 before_the_face(float3 place)
{
    float3 from_head = place - head_place;
    return float2(dot(from_head, head_left), dot(from_head, head_top)) * 2 / kShadeSide;
}

// What hair_shade is drawn with: the hair's own form, moved the way its shadow falls.
float4 hair_shade_vs(Corner corner) : SV_Position
{
    float3 falls = -kToLight * saturate(dot(kToLight, head_faces)) * kHairShadowFalls * corner.marks.r;
    return float4(before_the_face(pose(corner).position + falls), 0.5, 1);
}

float hair_shade_ps() : SV_Target { return 1; }

// ---- The light on a face ----

// turned: how far round the head the light is, 0 before it and 1 behind it; may: how far round it may go before a point is in shadow.
Steps steps_on_face(float turned, float may, float softness)
{
    float s = max(softness, 1e-5);
    float from = 0.6 + (may * 1.2 - 0.6) / (4 * s + 1);
    Steps steps;
    steps.shadow = 0;   // a menu's light leaves none
    steps.half_shadow = saturate((turned - from + s) / s);
    steps.edge = saturate(min((from - turned) / s, (turned - from + 2 * s) / s));
    steps.turning = saturate(min(8 * (turned - from + 2 * s + 0.125), (from - s - turned) / s));
    steps.lit = saturate(1 - steps.half_shadow - steps.edge - steps.turning);
    return steps;
}

Steps mixed(Steps a, Steps b, float share)
{
    Steps steps;
    steps.lit = lerp(a.lit, b.lit, share);
    steps.turning = lerp(a.turning, b.turning, share);
    steps.edge = lerp(a.edge, b.edge, share);
    steps.half_shadow = lerp(a.half_shadow, b.half_shadow, share);
    steps.shadow = lerp(a.shadow, b.shadow, share);
    return steps;
}

// shaded: how much of it hair keeps from a point.
float3 light_on_face(Seen input, Stuff stuff, bool is_skin, float metres, float shaded)
{
    // The map is painted for light from the left of the face; for light from its right it is taken the other way round.
    float from_left = dot(kToLight, head_left);
    float turned = abs(atan2(from_left, dot(kToLight, head_faces))) / 3.14159265;
    float4 here = saturate(face_map.Sample(smooth, input.uv));
    float4 map = from_left > 0 ? here : saturate(face_map.Sample(smooth, float2(1 - input.uv.x, input.uv.y)));
    bool by_map = input.marks.b & 16;
    float may = by_map ? map.r : from_left > 0 ? input.back_uv.x : input.back_uv.y;

    float painted = map.g > 0.4 && map.g < 0.95 ? map.g : here.g;
    float softness = painted < 0.4 || painted > 0.95 ? 0 : lerp(stuff.softness, 0.025, saturate(2.5 * (painted - 0.5)));
    Steps steps = mixed(steps_on_face(turned, may, softness), steps_on_face(1, 0, softness), shaded);

    // Under the jaw the map hands over to the way a point faces.
    float3 normal = normalize(input.normal);
    Steps by_normal = steps_of(wrapped(dot(normal, kToLight), normal), stuff.softness);
    by_normal.half_shadow += by_normal.shadow;
    by_normal.shadow = 0;
    Steps all = mixed(by_normal, steps, by_map ? map.a : 1);
    return light_by(all, stuff, is_skin, false, metres) + (is_skin ? all.half_shadow * kShadeIsPink * kLight : 0);
}

// As for the body, but what is brighter than white stays so where the light leaves it.
float3 enriched_bright(float3 colour, float facing)
{
    float3 within = colour / max(1, max(colour.r, max(colour.g, colour.b)));
    return enriched(within, facing, facing) + (colour - within) * 0.5 * (1 - saturate(facing));
}

// ---- The face, its brows and what is in its mouth ----

// How much hair shades a place: the mean over a small disc, so that the cells of hair_shade are not seen.
float shade_of_hair(float3 place)
{
    float2 at = before_the_face(place) * float2(0.5, -0.5) + 0.5;
    float all = 0;
    for (uint i = 0; i < 16; i++)
    {
        float2 way;
        sincos(i * 2.39996, way.y, way.x);      // the golden angle: they lie evenly
        all += hair_shade.SampleLevel(bounded, at + way * sqrt((i + 0.5) / 16) * kHairShadowSoftness / kShadeSide, 0);
    }
    return all / 16;
}

float4 face_ps(Seen input) : SV_Target
{
    leave_out(input.position);
    uint number = min(input.marks.b & 3, 2);
    Stuff stuff = stuffs[number];
    bool is_skin = number == 0 && input.marks.a < 128;
    float4 texel = texture_of_material.Sample(smooth, input.uv);
    float3 colour = texel.rgb * colour_of_material.rgb;
    float metres = length(eye - input.place);
    float3 to_eye = (eye - input.place) / metres;

    // The line of the nose is seen only by who looks squarely at it.
    float squarely = lerp(nose_line.x, nose_line.y, saturate((dot(head_top, to_eye) + 0.85) * 4 / 3));
    bool is_line = saturate(50 * (dot(head_faces, to_eye) - squarely)) > texel.a;
    if (is_line)
        colour *= lerp(stuff.line_colour * line_on(colour, 1), 1, texel.a);

    float before = smoothstep(0.35, 0.7, dot(head_faces, kToLight));
    float shaded = is_skin ? before * kHairShadowDarkness * shade_of_hair(input.place) : 0;
    float3 light = light_on_face(input, stuff, is_skin, metres, shaded);

    // The bright spot on the nose: while the light is before the face, and the less the more one looks from its side.
    float forward_light = dot(head_faces, kToLight), from_left = dot(head_left, kToLight);
    float aside = from_left / max(length(float2(forward_light, from_left)), 1e-4);
    float there = forward_light > 0 ? min(saturate((aside + 0.8) / 0.3), saturate((0.8 - aside) / 0.2)) : 0;
    there *= saturate((1.2 - abs(dot(head_left, to_eye))) / 1.1);
    light += kSpotOnNose * kLight * stuff.half_shadow * saturate(face_map.Sample(smooth, input.uv).b) * there;

    if (!is_skin)
        colour = enriched_bright(colour, dot(normalize(input.normal), kToLight));
    return float4(colour * (0.96 * light + kAmbient), 1);
}

// ---- What lies in the eyes ----

// Each piece is marked with the number of the colour it is multiplied by, 16 to a row, the first in the last row. Half is as painted.
float4 eyes_ps(Seen input) : SV_Target
{
    leave_out(input.position);
    float4 texel = texture_of_material.Sample(smooth, input.uv) * colour_of_material;
    float4 tint = eye_colours.Load(int3(input.marks.r & 15, 15 - (input.marks.r >> 4), 0));
    float3 colour = enriched_bright(texel.rgb * 2 * tint.rgb, dot(normalize(input.normal), kToLight));
    float3 light = light_on_face(input, stuffs[0], false, length(eye - input.place), 0);
    return float4(colour * (0.96 * light + kAmbient), texel.a * tint.a);
}

// ---- The outline ----

float4 face_line_ps(Line input) : SV_Target
{
    leave_out(input.position);
    float3 colour = texture_of_material.Sample(smooth, input.uv).rgb;
    return float4(line_colour(input, colour, stuffs[min(input.marks.b & 3, 2)].line_colour), 1);
}
