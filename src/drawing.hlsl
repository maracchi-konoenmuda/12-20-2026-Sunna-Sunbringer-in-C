// The stage, and what is laid flat over the picture; who stands on it is in figure.hlsl. Colours are written down as they look (sRGB)
// and given out as light.

#include "shadow.hlsl"

struct Full
{
    float4 position : SV_Position;
    float2 at : AT;     // -1 to 1 from left to right and from bottom to top
};

// One triangle that covers everything there is to draw on.
Full full_vs(uint corner : SV_VertexID)
{
    Full result;
    result.at = float2(corner == 1 ? 3 : -1, corner == 2 ? 3 : -1);
    result.position = float4(result.at, 0, 1);
    return result;
}

static const float3 kWhite = float3(1.000, 0.990, 1.000);
static const float3 kMint = float3(0.840, 0.975, 0.940);
static const float3 kPink = float3(1.000, 0.915, 0.950);
static const float3 kDisc = float3(1.000, 0.962, 0.980);    // within the ring: white shoes are to be seen on it
static const float3 kRing = float3(1.000, 0.760, 0.860);
static const float3 kLilac = float3(0.900, 0.865, 0.990);

static const float kRingRadius = 1.1;       // metres, to the middle of the ring
static const float kRingHalfWidth = 0.035;
static const float kTile = 0.55;            // metres
static const float kFigure = 0.15;          // half as wide as the hearts and stars on some of the tiles
static const float kFigureLine = 0.028;

// How much of a pixel lies where something is below 0 that grows by so much from one pixel to the next.
float covered(float value, float pixel)
{
    return saturate(0.5 - value / pixel);
}

// How far outside a heart a place is, which fits between -1 and 1: two circles on two sides of a square that stands on its corner.
float outside_heart(float2 at)
{
    at = float2(at.y + at.x, at.y - at.x) * 0.62 + 0.28;
    float2 from_square = abs(at) - 0.5;
    float square = length(max(from_square, 0)) + min(max(from_square.x, from_square.y), 0);
    float circles = min(length(at - float2(0.5, 0)), length(at - float2(0, 0.5))) - 0.5;
    return min(square, circles) / 0.877;
}

// The same for a star with five points, one of them up.
float outside_star(float2 at)
{
    const float kPoint = 1.2566371;     // from one point to the next
    float turn = abs(frac(atan2(at.x, at.y) / kPoint + 0.5) - 0.5) * kPoint;
    float2 place = length(at) * float2(cos(turn), sin(turn));
    const float2 tip = float2(0.95, 0), notch = 0.52 * float2(cos(kPoint / 2), sin(kPoint / 2));
    float2 edge = normalize(notch - tip);
    return dot(place - tip, float2(-edge.y, edge.x)) * -1;
}

#include "marks.hlsl"

// Pale tiles in white and mint, on some of which lies the outline of a heart or a star. They are there about her, and further off there is
// but their hue, which fades into white.
float3 tiles(float2 place, float from_middle, float2 pixel)
{
    float2 tile = floor(place / kTile), within = (frac(place / kTile) - 0.5) * kTile;
    float2 wave = (abs(frac(place / kTile / 2) - 0.5) - 0.25) * 2 * kTile;
    float2 side = clamp(wave / max(pixel, 1e-4), -0.5, 0.5) * 2;
    float near = 1 - smoothstep(1.6, 3.0, from_middle);
    float3 colour = lerp(kWhite, kMint, 0.4 + 0.35 * side.x * side.y * near);

    float lot = frac(sin(dot(tile, float2(12.9898, 78.233))) * 43758.5453);
    if (lot < 0.16)
    {
        float2 way;
        sincos(lot * 157, way.y, way.x);
        float2 at = float2(dot(within, way), dot(within, float2(-way.y, way.x))) / kFigure;
        bool heart = frac(lot * 97) < 0.5;
        float outside = (heart ? outside_heart(at) : outside_star(at)) * kFigure;
        float wide = max(pixel.x, pixel.y);
        float there = covered(abs(outside) - kFigureLine / 2, wide) * saturate(1.5 - wide / kFigureLine);
        colour = lerp(colour, frac(lot * 53) < 0.6 ? kRing : float3(0.830, 0.760, 0.985), 0.8 * there * near);
    }
    return lerp(colour, kWhite, smoothstep(2.5, 11.0, from_middle));
}

// A plain bright stage: pale tiles that fade into white far off, and above them white, pink and lilac. The ring marks the middle.
float4 stage_ps(Full input) : SV_Target
{
    if (bare)
        return float4(0, 0, 0, 1);
    float3 ray = normalize(forward + input.at.x * to_right + input.at.y * to_top);

    float up = saturate(ray.y);
    float3 colour = lerp(lerp(kWhite, kPink, smoothstep(0.0, 0.22, up)), kLilac, smoothstep(0.15, 0.8, up));

    // The place on the ground is worked out for every pixel, so that the width of a pixel there is known everywhere.
    float3 place = eye + eye.y / max(-ray.y, 1e-4) * ray;
    float from_middle = length(place.xz - middle.xz);
    float pixel = max(fwidth(from_middle), 1e-5);
    float2 tile_pixel = fwidth(place.xz);
    if (ray.y < 0)
    {
        float inside = covered(from_middle - kRingRadius + kRingHalfWidth, pixel);
        float ring = covered(from_middle - kRingRadius - kRingHalfWidth, pixel) - inside;
        colour = tiles(place.xz, from_middle, tile_pixel) * (1 - inside - ring) + kDisc * inside + kRing * ring;
        Mark mark = mark_at(place.xz, from_middle, tile_pixel);
        colour = lerp(colour, mark.star ? kRing : float3(0.780, 0.690, 0.965), mark.there);
        colour = shadowed_ground(colour, place);
    }

    // Less than one step of colour, differing from pixel to pixel, so that the wide gradients show no bands.
    float noise = frac(52.9829189 * frac(dot(floor(input.position.xy), float2(0.06711056, 0.00583715))));
    return float4(light_of(saturate(colour + (noise - 0.5) / 255)), 1);
}

// ---- The background of an ultimate ----

Texture2D<float4> backdrop : register(t0);
SamplerState bounded : register(s1);
static const float kPool = 0.42;       // how much paler the ground is under her than its hue

// The game holds it before the camera wherever that looks, and so it is here: it covers the whole view. There is no ground in it, so there is
// one of ours under her, a pool of light in its own hue that fades out around her.
float4 backdrop_ps(Full input) : SV_Target
{
    uint width, height;
    backdrop.GetDimensions(width, height);
    float wide = length(to_right) / length(to_top) * height / width;    // how much of its width there is to see at its whole height
    float2 at = input.at * float2(wide, -1) * min(backdrop_seen, min(1, 1 / wide)) * 0.5 + 0.5;    // never beyond its edges
    float4 behind = backdrop.Sample(bounded, at);

    float3 ray = forward + input.at.x * to_right + input.at.y * to_top;
    float3 place = eye + eye.y / max(-ray.y, 1e-4) * ray;
    float from_middle = length(place.xz - middle.xz);
    float pixel = max(fwidth(from_middle), 1e-5);
    float2 place_pixel = fwidth(place.xz);
    if (ray.y >= 0 || bare)
        return behind;
    float there = 1 - smoothstep(0.9, 2.6, from_middle);
    float3 hue = backdrop.SampleLevel(bounded, 0.5, 16).rgb;    // of all of it: its smallest size is a single pixel
    float3 ground = 0.85 * lerp(hue / max(max(hue.r, max(hue.g, hue.b)), 0.01), 1, kPool * there);
    float ring = covered(abs(from_middle - kRingRadius) - kRingHalfWidth, pixel);
    ground = lerp(ground, 1, 0.75 * ring);
    Mark mark = mark_at(place.xz, from_middle, place_pixel);
    ground = lerp(ground, 1, mark.there);
    ground = light_of(shadowed_ground(seen_of(ground), place));
    float3 seen = lerp(lerp(behind.rgb, 1, 0.8 * mark.there), ground, there);
    return float4(seen, lerp(behind.a, 1, there));
}

// ---- What is laid over the picture ----

Texture2D<float4> overlay : register(t0);

cbuffer Place : register(b1)
{
    int2 overlay_corner;    // the pixel its upper left corner lies on
    int2 gap5;
};

float4 overlay_ps(Full input) : SV_Target
{
    return overlay.Load(int3(int2(input.position.xy) - overlay_corner, 0));
}
