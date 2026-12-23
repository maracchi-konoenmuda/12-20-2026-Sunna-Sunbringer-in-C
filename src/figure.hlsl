// Who stands on the stage, in the drawn look of the game's menus. The formulas are the game's, written anew; docs/look.md says
// what is painted where, and what of the game's look is left out.

#include "view.hlsl"
#include "shadow.hlsl"

// ---- Set by eye, beside the trailer. In the game these come from the running program, not from a character's files. ----

static const float3 kToLight = to_light;
static const float3 kLight = float3(1.23, 1.21, 1.23);
static const float kAmbient = 0.04;

// What each step from lit to shadowed makes of the light, beside what the materials themselves say.
struct Tints
{
    float3 lit;
    float3 turning;         // lit, but turning away from the light
    float3 edge;            // where the light ends
    float3 half_shadow;
    float3 shadow;
};
static const Tints kUsual = {{1, 1, 1}, {0.975, 0.965, 0.985}, {0.95, 0.93, 0.965}, {0.97, 0.96, 1.05}, {0.965, 0.94, 1.07}};
static const Tints kSkin = {{1, 1, 1}, {1.00, 0.96, 0.95}, {1.00, 0.91, 0.89}, {1.00, 0.97, 0.97}, {1.00, 0.97, 0.98}};

static const Tints kHair = {{0.955, 1, 0.975}, {0.93, 0.99, 0.96}, {0.89, 0.96, 0.935}, {0.91, 0.985, 0.965}, {0.89, 0.985, 0.97}};

static const float kInShadow = 0.0;             // how far round from the light she seems where she casts a shadow on herself
static const float3 kLineTint = float3(1.00, 0.92, 1.05);
static const float kLineWidth = 1.0;            // of the game's
static const float kEdgeLight = 1.6;            // how strong the light along her edges is
static const float kEdgeLightWidth = 0.004;     // metres
static const float kEdgeLightOwnHue = 0.35;     // how far it leans from the light's hue to the material's own
static const float kThroughSooner = 3.5;        // where hair begins to let brows and eyes through it lets through so many times as much as is
static const float kThroughEvenly = 0.33;       // painted, up to this: or the brows, which lie higher than the lashes, could not be read
static const float kGapBehindEdge = 0.03;       // metres: less than that behind a silhouette, and it is none

// What is bright on her glows (glow.hlsl), but for her skin: from what light on, and how quickly more.
static const float kGlowsFrom = 0.65;
static const float kGlowsMore = 0.8;

// ---- Where everything is ----

static const uint kStuffs = 5;

struct Stuff    // as in character.h
{
    float3 half_shadow;
    float softness;
    float3 shadow;
    uint streaks;
    float3 highlight;
    float range;
    float3 glow;
    float streak_softness;
    float3 line_colour;
    float spot;
    float3 rim;
    float matcap_opacity;
    float3 sun;
    float matcap_strength;
    float3 matcap_tint;
    uint matcap_blend;
};

cbuffer Material : register(b2)
{
    float4 colour_of_material;  // multiplies the texture
    float4 piece;           // the piece of the texture that is used: width and height, left and first row
    uint first_joint;       // of the part, among all joints
    uint skin;              // which stuff is
    uint glows;
    uint matcaps_painted;
    float bumps;
    float metallic;
    float glossiness;
    float highlights;
    float line_width;
    float line_back;
    uint shows_through;     // 1 where brows and eyes are behind it: then its alpha is how solid it is, and not how much glows
    float faded;            // so much of the whole figure is left out: from 0 to 1
    Stuff stuffs[kStuffs];
    float2 nose_line;       // how squarely a face has to be looked at for its nose line to be seen: from below, and level
    uint of_cat;            // 1: the ground hides it
    float gap10;
    float3 shines;          // so much of its colours shines by itself, where shines_where says; 0 for nothing
    float gap11;
    float3 edge_colour;     // the light along its edges,
    uint edge_is_own;       // if it is the material's own and not what light and stuff make of it
};

// The head that a part belongs to; all 0 if it belongs to none.
cbuffer Head : register(b4)
{
    float3 head_place;
    float gap6;
    float3 head_faces;      // the way the face looks
    float gap7;
    float3 head_top;
    float gap8;
    float3 head_left;       // its own left
    float gap9;
};

// Which of the two pictures is being drawn: to_shadow or to_below.
cbuffer Shadow : register(b3)
{
    float4 to_picture[3];
};

struct Joint
{
    float4 row[3];          // each times (x, y, z, 1) gives one of the new x, y and z
};

Texture2D<float4> texture_of_material : register(t0);
StructuredBuffer<Joint> joints : register(t1);  // from the mesh to the stage
Texture2D<float4> normals : register(t2);
Texture2D<float4> made_of : register(t3);
Texture2D<float4> finish : register(t4);
Texture2D<float4> matcaps[kStuffs] : register(t5);
Texture2DMS<float> depths : register(t10);      // of all that hides what is behind it, without the outlines
Texture2D<float4> shines_where : register(t16);
SamplerState smooth : register(s0);
SamplerState bounded : register(s1);

static const float kSinksIn = 0.05;     // metres that something may be below the floor and still be seen: soles do, and here nothing gives way
static const float kNearest = 0.02, kFarthest = 100;    // metres before the camera; nothing else is seen. outside.c keeps it further off

struct Corner
{
    float3 position : POSITION;
    float2 uv : UV;
    float2 back_uv : BACK_UV;
    uint4 joint : JOINTS;
    float4 weight : WEIGHTS;
    float3 normal : NORMAL;
    float4 tangent : TANGENT;
    float4 marks : MARKS;
    float2 line_normal : LINE_NORMAL;
};

// Each pixel is drawn at several points, or the steps of the light would have ragged edges.
struct Seen
{
    float4 position : SV_Position;
    sample float2 uv : UV;
    sample float2 back_uv : BACK_UV;
    sample float3 place : PLACE;
    sample float3 normal : NORMAL;
    sample float3 tangent : TANGENT;
    sample float3 across : ACROSS;      // the way v grows
    sample float wraps : WRAPS;         // how much the light is taken round here
    nointerpolation uint4 marks : MARKS;
    float above : SV_ClipDistance;      // only that much above what hides her is she seen
};

struct Posed
{
    float3 position, normal, tangent, across;
};

Posed pose(Corner corner)
{
    float3x4 to_stage = 0;
    [unroll] for (uint i = 0; i < 4; i++)
    {
        Joint by = joints[first_joint + corner.joint[i]];
        to_stage += corner.weight[i] * float3x4(by.row[0], by.row[1], by.row[2]);
    }
    Posed result;
    result.position = mul(to_stage, float4(corner.position, 1));
    result.normal = normalize(mul((float3x3)to_stage, corner.normal));
    result.tangent = normalize(mul((float3x3)to_stage, corner.tangent.xyz));
    result.across = cross(result.normal, result.tangent) * corner.tangent.w;
    return result;
}

float4 on_screen(float3 place)
{
    float3 from_eye = place - eye;
    float depth = dot(from_eye, forward);
    return float4(dot(from_eye, to_right) / dot(to_right, to_right), dot(from_eye, to_top) / dot(to_top, to_top),
        (depth - kNearest) * kFarthest / (kFarthest - kNearest), depth);
}

// How far before the camera something of that depth in the picture is.
float metres_before(float depth)
{
    return kNearest / max(1 - depth * (kFarthest - kNearest) / kFarthest, kNearest / kFarthest);
}

// Below 0 for what the ground hides, which is no thing of its own in the depth of the figures. Of who comes out of it that is all that is under it. Else it is the cat alone,
// which dives through it: what else gets below it, such as a skirt as somebody lies there, is seen.
float above_ground(float3 place)
{
    if (bare)
        return 1;
    return ground_hides > 0 ? place.y : of_cat ? place.y + kSinksIn : 1;
}

Seen figure_vs(Corner corner)
{
    Posed posed = pose(corner);
    Seen result;
    result.position = on_screen(posed.position);
    result.uv = corner.uv * piece.xy + piece.zw;
    result.back_uv = corner.back_uv * piece.xy + piece.zw;
    result.place = posed.position;
    result.normal = posed.normal;
    result.tangent = posed.tangent;
    result.across = posed.across;
    result.marks = uint4(corner.marks * 255 + 0.5);
    result.wraps = result.marks.b & 32 ? 0 : corner.marks.a;
    result.above = above_ground(posed.position);
    return result;
}

// What fades as a whole does so as in the game: more and more of its pixels are left out, in a pattern of 4 by 4.
void leave_out(float4 position)
{
    static const float kFirst[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    uint2 at = uint2(position.xy) & 3;
    if ((kFirst[4 * at.y + at.x] + 0.5) / 16 < faded)
        discard;
}

// Where only how far away it is counts, and for its shadow.
void depth_ps(float4 position : SV_Position) { leave_out(position); }

// What has no drawn look: its colours as they are.
float4 painted_ps(Seen input, bool from_the_front : SV_IsFrontFace) : SV_Target
{
    leave_out(input.position);
    return texture_of_material.Sample(smooth, from_the_front ? input.uv : input.back_uv) * colour_of_material;
}

// As seen from the light, or from below: how far away she is there, for her shadows. What is below the ground throws none on it, as the light comes from above.
float4 shadow_vs(Corner corner) : SV_Position
{
    float4 place = float4(pose(corner).position, 1);
    return float4(dot(to_picture[0], place), dot(to_picture[1], place), dot(to_picture[2], place), 1);
}

// ---- From lit to shadowed ----

// Takes the light a little further round, less so where it faces down.
float wrapped(float facing, float3 normal)
{
    return (1 + facing) * saturate(1.5 + normal.y - 0.5 * min(1, 3 * kToLight.y)) - 1;
}

// How much of a point lies in each step; together 1.
struct Steps
{
    float lit, turning, edge, half_shadow, shadow;
};

// light: -1 turned away from it, 1 straight at it. The steps meet at a third either way.
Steps steps_of(float light, float softness)
{
    float s = max(softness, 1e-5);
    float3 slow = float3(3 * light + 3, 3 * light + 1 - 1.5 * s, 3 * light - 1 - 4.5 * s) / (2 - 3 * s);
    float out_of_shadow = (light + 1.0 / 3) / s + 0.5;
    float out_of_half = (light - 1.0 / 3) / s + 0.5;
    Steps steps;
    steps.shadow = saturate(1 - slow.x) + saturate(min(1 - out_of_shadow, slow.x));
    steps.half_shadow = saturate(min(out_of_shadow, 1 - slow.y)) + saturate(min(1 - out_of_half, slow.y));
    steps.edge = saturate(min(2 - out_of_half, out_of_half));
    steps.turning = saturate(min(out_of_half - 1, 1 - slow.z));
    steps.lit = saturate(slow.z);
    return steps;
}

// From close by, the shadows keep their hue but not all of their darkness.
float3 from_close(float3 shade, float metres)
{
    float3 hue = saturate(shade / max(dot(shade, 1.0 / 3), 1e-4));
    return lerp(hue, shade, saturate(0.43725 * metres));
}

float3 light_by(Steps steps, Stuff stuff, bool is_skin, bool is_hair, float metres)
{
    Tints tints = kUsual;
    if (is_hair)
        tints = kHair;
    if (is_skin)
        tints = kSkin;
    // Shadows take no more than full light, however much brighter it is where it falls.
    float3 full = kLight / max(1, max(kLight.r, max(kLight.g, kLight.b)));
    return kLight * (tints.lit * steps.lit + tints.turning * steps.turning + tints.edge * steps.edge) +
        full * (from_close(stuff.half_shadow, metres) * tints.half_shadow * steps.half_shadow +
            from_close(stuff.shadow, metres) * tints.shadow * steps.shadow);
}

// Colours grow richer where the light leaves them.
float3 enriched(float3 colour, float facing, float facing_smooth)
{
    float richest = 1.4375 + 0.2875 * dot(colour, float3(0.29, 0.6, 0.11));
    float even = saturate(1 - 3 * (facing_smooth - facing));
    even = min(1, 2 * even * sqrt(even));
    float lit = saturate(facing);
    float share = lerp(lit, (facing * 0.5 + 0.5) * even, 0.5);
    float3 rich = pow(max(saturate(colour), 1e-5), lerp(richest, 1, share));
    return lerp(lerp(colour, rich, 0.5), rich, saturate(facing_smooth));
}

float3 enriched_hair(float3 colour)
{
    float brightness = dot(colour, float3(0.29, 0.6, 0.11));
    return pow(max(colour, 1e-5), 1 + 0.4 * brightness) * (1.05 - 0.05 * brightness);
}

// ---- What shines ----

// A picture of a ball of the same stuff, taken where the ball faces the same way.
float4 matcap_of(uint number, float3 normal)
{
    float2 at = float2(dot(normal, normalize(to_right)), dot(normal, normalize(to_top))) * 0.5 + 0.5;
    float2 along_x = ddx(at), along_y = ddy(at);
    [call] switch (number)
    {
    case 0: return matcaps[0].SampleGrad(bounded, at, along_x, along_y);
    case 1: return matcaps[1].SampleGrad(bounded, at, along_x, along_y);
    case 2: return matcaps[2].SampleGrad(bounded, at, along_x, along_y);
    case 3: return matcaps[3].SampleGrad(bounded, at, along_x, along_y);
    default: return matcaps[4].SampleGrad(bounded, at, along_x, along_y);
    }
}

float3 with_matcap(float3 colour, float4 matcap, float painted, Stuff stuff)
{
    float3 tinted = matcap.rgb * stuff.matcap_tint;
    float share = saturate(stuff.matcap_opacity * matcap.a * painted);
    if (stuff.matcap_blend == 0)
        return lerp(colour, tinted * stuff.matcap_strength, share);
    if (stuff.matcap_blend == 1)
        return colour + tinted * share * stuff.matcap_strength;
    float3 over = lerp(0.5, saturate((tinted - 0.5) * stuff.matcap_strength + tinted), share);
    return colour >= 0.5 ? 1 - 2 * (1 - colour) * (1 - over) : 2 * colour * over;
}

// How bright the highlight is at a point.
float highlight_at(float3 normal, float3 to_eye, float light, float painted, float gloss, Stuff stuff)
{
    float3 halfway = normalize(kToLight + to_eye);
    float facing = saturate(0.25 + 0.75 * stuff.range * dot(normal, kToLight));
    float across = max(0.1, pow(saturate(0.25 + 0.75 * stuff.range * dot(kToLight, halfway)), 2));
    if (stuff.streaks)
    {
        float bright = saturate(dot(normal, halfway) * 0.5 + 0.5) * saturate(light * 1.5 + 0.5);
        float there = saturate((painted - 1 + bright) / max(stuff.streak_softness, 1e-5));
        return 100 * there * min(1, 0.16666 / across) * facing;
    }
    float rough = (1 - gloss) * (1 - gloss);
    float tight = pow(saturate(0.25 + 0.75 * stuff.range * dot(normal, halfway)), 2) * (rough * rough - 1) + 1.00001;
    float spot = saturate(rough * rough / (tight * tight * across * (4 * rough + 2)) - gloss);
    return 100 * painted * saturate(10 * stuff.spot * spot * facing / max(rough, 1e-5));
}

// How surely this is where she ends, before something further away or before nothing.
float before_a_gap(int2 pixel, uint point_in_pixel, float metres, float width)
{
    uint across, down, points;
    depths.GetDimensions(across, down, points);
    float furthest = 0;
    [unroll] for (uint i = 0; i < 8; i++)
    {
        float2 way;
        sincos(i * 0.785398, way.y, way.x);
        // Of what fades, the pixel that is so many whole patterns away is there too: so no edge runs round those that are left out.
        int2 there = clamp(faded > 0 ? pixel + 4 * int2(round(way * width / 4)) : int2(round(pixel + way * width)), 0, int2(across, down) - 1);
        furthest = max(furthest, metres_before(depths.Load(there, point_in_pixel)));
    }
    return smoothstep(kGapBehindEdge, 3 * kGapBehindEdge, furthest - metres);
}

// The light that runs along her edges, strongest where the light comes from behind.
float3 light_along_edges(float3 normal, float3 to_eye, float metres, float3 matt, float3 colour, float metal, Stuff stuff, bool is_skin)
{
    float behind = saturate(0.5 - 0.5 * dot(to_eye, kToLight));
    behind *= behind;
    float above = normal.y * 0.5 + 0.5;
    above = smoothstep(0, 1, is_skin ? above : above * above);
    above *= is_skin ? lerp(1, 0.5, pow(above, 5)) : lerp(0.7, 1, pow(above, 5));
    float lit = 0.05 + 0.95 * saturate(dot(normal, kToLight));
    float from = (is_skin ? 0.75 : 0.65) - 0.45 * min(1, metres / 12);
    float aside = smoothstep(from, from + (is_skin ? 0.2 : 0.3), 1 - dot(to_eye, normal));
    float3 hue = normalize(pow(max(saturate(matt), 1e-4), 0.2));
    float3 reflected = lerp(0.1 * hue, lerp(0.04, colour, metal), metal);

    // The material's own hue for it: much stronger than it is written down, and as bright as before.
    float3 sun = is_skin ? stuff.sun : dot(stuff.sun, float3(0.3, 0.6, 0.1)).xxx;
    float3 strong = pow(max(sun, 0), 8);
    float3 own = dot(sun, 0.33) / max(dot(strong, 0.7), 0.01) * strong;
    own = lerp(own, kLight, pow(behind, 20));
    float3 light = lerp(kLight, own, kEdgeLightOwnHue);

    float far = 1 - 0.7 * saturate(0.2 * metres - 1);
    return kEdgeLight * 48 * stuff.rim * light * reflected * (behind * 0.5 + 0.5) * above * lit * aside * far;
}

// ---- Her body, clothes and hair ----

// Which part of its texture a point is in: from 1 down to 0 what is painted stands for the first to the last.
uint stuff_number(float painted)
{
    return uint(max(0, 4 - floor(5 * saturate(painted))));
}

float4 drawn_ps(Seen input, bool from_the_front : SV_IsFrontFace, uint point_in_pixel : SV_SampleIndex) : SV_Target
{
    leave_out(input.position);
    float2 uv = from_the_front ? input.uv : input.back_uv;
    float3 colour = texture_of_material.Sample(smooth, uv).rgb * colour_of_material.rgb, colour_painted = colour;
    float3 bump = normals.Sample(smooth, uv).rgb;
    float3 of = saturate(made_of.Sample(smooth, uv).rgb);
    float3 finished = saturate(finish.Sample(smooth, uv).rgb);
    uint number = stuff_number(of.r);
    Stuff stuff = stuffs[number];
    bool is_skin = number == skin;
    bool is_hair = input.marks.b & 32;

    float2 aside = bumps * (bump.xy * 2 - 1.004);
    float3 smooth_normal = normalize(input.normal);
    float3 normal = normalize(aside.x * input.tangent + aside.y * input.across +
        sqrt(1 - min(1, dot(aside, aside))) * (from_the_front ? 1 : -1) * input.normal);
    float metres = length(eye - input.place);
    float3 to_eye = (eye - input.place) / metres;

    float facing = dot(normal, kToLight);
    float light = lerp(facing, wrapped(facing, normal), input.wraps) + bump.b * 2 - 1;
    float reached = light_on_her(input.place, from_the_front ? smooth_normal : -smooth_normal);
    light = lerp(min(light, kInShadow), light, reached);
    float3 lit = light_by(steps_of(light, stuff.softness), stuff, is_skin, is_hair, metres);

    // Where something shines by itself, finish has that above a fifth, and the matcap below.
    float shown = glows ? (finished.b <= 0.2 ? min(1, 5.1 * finished.b) : 0.0) : finished.b;
    colour = with_matcap(colour, matcap_of(number, normal), matcaps_painted ? shown : 1, stuff);
    if (!is_skin)
        colour = is_hair ? enriched_hair(colour) : enriched(colour, facing, dot(smooth_normal, kToLight));

    float metal = metallic * of.g;
    float3 matt = colour * 0.96 * (1 - metal);
    float3 shine = highlights * stuff.highlight * lerp(0.04, colour, metal) * lit *
        reached * highlight_at(normal, to_eye, light, of.b, glossiness * finished.g, stuff);
    float3 result = matt * lit + shine + max(0, shine - 1) + kAmbient * colour;
    if (glows)
        result += stuff.glow * max(0, 1.25 * (finished.b - 0.2)) * colour;
    if (any(shines))
        result += shines * shines_where.Sample(smooth, uv).r * colour_painted;

    float3 edge = light_along_edges(normal, to_eye, metres, matt, colour, metal, stuff, is_skin) * (is_hair ? 0.2 : 1);
    if (edge_is_own)
        edge = edge_colour;
    float depth = dot(input.place - eye, forward);
    uint across, down, points;
    depths.GetDimensions(across, down, points);
    float pixels_a_metre = down / (2 * length(to_top) * depth);
    result += edge * before_a_gap(int2(input.position.xy), point_in_pixel, depth, clamp(kEdgeLightWidth * pixels_a_metre, 1, 24));
    if (shows_through)
    {
        // From the front, brows and eyes show through bangs, by what finish says.
        float through = 1 - finished.r;
        through = min(through * kThroughSooner, max(through, kThroughEvenly));
        return float4(result, 1 - through * saturate((dot(head_faces, to_eye) - 0.3) / 0.7));
    }
    float glowing = is_skin ? 0 : saturate(kGlowsMore * (max(result.r, max(result.g, result.b)) - kGlowsFrom));
    return float4(result, 1 - glowing);
}

// ---- The outline: the mesh again, inside out and a little larger ----

struct Line
{
    float4 position : SV_Position;
    sample float2 uv : UV;
    sample float3 normal : NORMAL;
    nointerpolation uint4 marks : MARKS;
    float above : SV_ClipDistance;
};

Line line_vs(Corner corner)
{
    Posed posed = pose(corner);
    float2 aside = corner.line_normal;
    float3 normal = normalize(aside.x * posed.tangent + aside.y * posed.across + sqrt(1 - min(1, dot(aside, aside))) * posed.normal);

    // Thin from close by, or it would be a bar; further off it grows less than what is seen shrinks, or it would be gone.
    float height = dot(posed.position - eye, forward) * length(to_top);     // half of what is seen there, in metres
    float width = lerp(0.00105 * saturate(10 * height), 0.005, saturate(height - 0.1));
    width = lerp(width, 0.0035, saturate(0.5 * height - 1.05)) * corner.marks.r * line_width * kLineWidth;

    float3 right = normalize(to_right), up = normalize(to_top);
    float2 way = float2(dot(normal, right), dot(normal, up));
    way /= sqrt(dot(way, way) + 1e-10);
    float3 back = normalize(posed.position - eye) * (corner.marks.g - 0.502) * line_back;
    Line result;
    result.position = on_screen(posed.position + (way.x * right + way.y * up) * width + back);
    result.uv = corner.uv * piece.xy + piece.zw;
    result.normal = normal;
    result.marks = uint4(corner.marks * 255 + 0.5);
    result.above = above_ground(posed.position);
    return result;
}

// The colour a line has where it is drawn on this one.
float3 line_on(float3 colour, float lit)
{
    float high = max(colour.r, max(colour.g, colour.b)), low = min(colour.r, min(colour.g, colour.b));
    float richness = (high - low) / max(high, 1e-4);
    return colour * (0.8 - 0.2 * (1 + high - richness)) * (0.5 + 0.5 * lit);
}

// The same, on a line that is drawn round something: tint is its stuff's.
float3 line_colour(Line input, float3 colour, float3 tint)
{
    // The line is her far side: turned to the camera, it is lit as what it goes round.
    float3 normal = normalize(input.normal - 2 * dot(input.normal, forward) * forward);
    float lit = saturate(10 * (dot(normal, kToLight) - 0.28));
    return kLineTint * tint * colour_of_material.rgb * line_on(colour, lit) * (min(kLight, 1) + kAmbient);
}

float4 line_ps(Line input) : SV_Target
{
    leave_out(input.position);
    float2 of = made_of.Sample(smooth, input.uv).rg;
    float3 colour = texture_of_material.Sample(smooth, input.uv).rgb * (1 - saturate(metallic * of.g));
    return float4(line_colour(input, colour, stuffs[stuff_number(of.r)].line_colour), 1);
}
