// What she keeps the light from: the ground, and herself. Two pictures of how far away she is are drawn for it, one as seen from the light
// and one as seen from below. Each is as wide as she is; nothing beyond it is in her shadow.

#include "view.hlsl"

Texture2D<float> from_light : register(t11);
Texture2D<float> from_below : register(t12);
SamplerComparisonState nearer : register(s2);
SamplerState between : register(s3);    // not round at its edge, and without smaller sizes

// Set by eye. Lengths are metres.
static const float kSoftOnHer = 0.005;          // how far the edge of a shadow on herself spreads to either side
static const float kSoftOnGround = 0.012;       // and on the ground, right where she touches it,
static const float kSofterByHeight = 0.11;      // and how much further for each metre that what casts it is away
static const float kSoftest = 0.16;
static const float kFadesByHeight = 0.42;       // how quickly it fades with that
static const uint kPlacesAbove = 96;            // looked at above a point of the ground
static const float kAwayFromSurface = 0.005;    // so that nothing shadows itself

// Points spread evenly over a disc.
float2 on_disc(uint number, uint count)
{
    float2 way;
    sincos(number * 2.3999632, way.y, way.x);
    return way * sqrt((number + 0.5) / count);
}

// Across the picture and down it from 0 to 1, and how far away from 0 to 1; what lies further off than the picture goes is at its end.
float3 in_picture(float4 to_picture[3], float3 place)
{
    float4 p = float4(place, 1);
    float3 at = float3(dot(to_picture[0], p), dot(to_picture[1], p), dot(to_picture[2], p));
    return float3(at.xy * float2(0.5, -0.5) + 0.5, min(at.z, 0.9999));
}

bool is_outside(float3 at)
{
    return any(abs(at.xy - 0.5) > 0.5);
}

// How much of the light reaches a point on herself.
float light_on_her(float3 place, float3 normal)
{
    float3 at = in_picture(to_shadow, place + (normal + to_light) * kAwayFromSurface);
    if (is_outside(at))
        return 1;
    float reaches = 0;
    [unroll] for (uint i = 0; i < 12; i++)
        reaches += from_light.SampleCmpLevelZero(nearer, at.xy + on_disc(i, 12) * kSoftOnHer / shadow_width, at.z);
    return reaches / 12;
}

// How much of the light she keeps from a point on the ground: less, and less sharply, the higher up what keeps it off is.
float shadow_on_ground(float3 place)
{
    float3 at = in_picture(to_shadow, place);
    if (is_outside(at))
        return 0;
    uint width, height;
    from_light.GetDimensions(width, height);
    float blockers = 0, away = 0;
    [loop] for (uint i = 0; i < 32; i++)
    {
        float2 there = saturate(at.xy + on_disc(i, 32) * kSoftest / shadow_width);
        float blocker = from_light.Load(int3(min(there * width, width - 1), 0));
        if (blocker < at.z - 0.002)
        {
            blockers++;
            away += at.z - blocker;
        }
    }
    if (!blockers)
        return 0;
    away *= shadow_width / blockers;
    float soft = min(kSoftOnGround + kSofterByHeight * away, kSoftest) / shadow_width;
    float reaches = 0;
    [loop] for (uint k = 0; k < 48; k++)
        reaches += from_light.SampleCmpLevelZero(nearer, at.xy + on_disc(k, 48) * soft, at.z - 0.002);
    return (1 - reaches / 48) * exp(-kFadesByHeight * away);
}

// How closed in a point on the ground is by what is just above it, as under her soles and between her feet.
float closed_in(float3 place)
{
    float3 at = in_picture(to_below, place);
    if (is_outside(at))
        return 0;
    float wide = 0, close = 0;
    [loop] for (uint i = 0; i < kPlacesAbove; i++)
    {
        float2 way = on_disc(i, kPlacesAbove);
        float above = from_below.SampleLevel(between, at.xy + way * 0.20 / shadow_width, 0) * shadow_width;
        wide += pow(saturate(1 - above / 0.30), 2);
        above = from_below.SampleLevel(between, at.xy + way * 0.045 / shadow_width, 0) * shadow_width;
        close += saturate(1 - above / 0.08);
    }
    return saturate((1.1 * wide + 0.9 * close) / kPlacesAbove);
}

// What becomes of a colour of the ground there, as it looks: never grey.
float3 shadowed_ground(float3 colour, float3 place)
{
    colour = lerp(colour, pow(saturate(colour), 1.8) * float3(0.925, 0.850, 0.960), shadow_on_ground(place));
    return colour * lerp(1, float3(0.710, 0.530, 0.730), closed_in(place));
}
