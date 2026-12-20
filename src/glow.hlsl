// The gentle glow about what is bright. The picture's alpha says how much of a pixel glows: 1 none of it, 0 all.
// That light is gathered into ever smaller pictures, and these are laid over one another and then over the picture itself.

#include "view.hlsl"

Texture2D<float4> larger_one : register(t0);
SamplerState bounded : register(s1);

static const float kWider = 0.75;       // how much light a smaller picture has beside the larger one
static const float kStrength = 0.45;    // set by eye, beside the trailer

struct Full
{
    float4 position : SV_Position;
    float2 at : AT;
};

// Where that is in any picture, and how large a pixel of the one that is read is there.
float2 place_in(Full input, out float2 pixel)
{
    uint width, height;
    larger_one.GetDimensions(width, height);
    pixel = 1 / float2(width, height);
    return input.at * float2(0.5, -0.5) + 0.5;
}

float4 gather_ps(Full input) : SV_Target
{
    float2 pixel, at = place_in(input, pixel);
    float3 all = 0;
    [unroll] for (uint i = 0; i < 4; i++)
    {
        float4 here = larger_one.SampleLevel(bounded, at + (float2(i & 1, i >> 1) - 0.5) * pixel, 0);
        all += here.rgb * saturate(1 - here.a);
    }
    return float4(all / 4, 1);
}

float4 smaller_ps(Full input) : SV_Target
{
    float2 pixel, at = place_in(input, pixel);
    float3 all = 0;
    [unroll] for (uint i = 0; i < 4; i++)
        all += larger_one.SampleLevel(bounded, at + (float2(i & 1, i >> 1) * 2 - 1) * pixel, 0).rgb;
    return float4(all / 4, 1);
}

float3 spread(Full input)
{
    float2 pixel, at = place_in(input, pixel);
    float3 all = 0;
    [unroll] for (int y = -1; y <= 1; y++)
        [unroll] for (int x = -1; x <= 1; x++)
            all += (2 - abs(x)) * (2 - abs(y)) * larger_one.SampleLevel(bounded, at + float2(x, y) * pixel, 0).rgb;
    return all / 16;
}

// Added to the picture it is drawn on.
float4 larger_ps(Full input) : SV_Target
{
    return float4(kWider * spread(input), 0);
}

// Laid over the picture so that it only ever comes nearer to white.
float4 glow_ps(Full input) : SV_Target
{
    return float4(saturate(kStrength * spread(input)), 0);
}
