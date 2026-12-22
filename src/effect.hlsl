// The passes over the whole picture that effects need, round the game's own programs, which draw the effects themselves (effects_d3d11.c).
// All of it is light, added up as such; what a screen cannot show is cut off at the end.

cbuffer Whole : register(b0)
{
    float2 pixel;  // one over the size of what is read
    float from;    // what of the light spreads: from this brightness on
    float much;    // how much of it
};

Texture2DMS<float4> points : register(t0);  // the picture so far, or how far away what is in it is, at each point of a pixel
Texture2D<float4> read : register(t0);      // what the pass before left
Texture2D<float4> bends : register(t1);     // how far what is behind is moved, in parts of the picture
Texture2D<float4> spread : register(t2);    // the light that has spread
SamplerState held : register(s0);           // between pixels, held at the edges

float4 effect_whole_vs(uint number : SV_VertexID) : SV_Position
{
    return float4(number == 1 ? 3 : -1, number == 2 ? -3 : 1, 0, 1);
}

float4 take_up_ps(float4 at : SV_Position, uint which : SV_SampleIndex) : SV_Target
{
    return float4(points.Load(int2(at.xy), which).rgb, 1);
}

// How far away the floor is, which lies under the whole stage without being a thing of its own. The depth of anything flat grows evenly over the
// picture: by the first number for each pixel to the right, by the second for each one down, and from the third on. Above the horizon it is past 1.
float floor_ps(float4 at : SV_Position) : SV_Depth
{
    return saturate(dot(pixel, at.xy) + from);
}

// The nearest at any point of a pixel. The game's programs look for it in the first number or in the second.
float2 take_depth_ps(float4 at : SV_Position) : SV_Target
{
    uint width, height, count;
    points.GetDimensions(width, height, count);
    float nearest = 1;
    for (uint i = 0; i < count; i++)
        nearest = min(nearest, points.Load(int2(at.xy), i).r);
    return nearest;
}

float3 around(float2 uv)  // the four pixels that meet there
{
    float3 sum = 0;
    [unroll] for (int i = 0; i < 4; i++)
        sum += read.SampleLevel(held, uv + (float2(i % 2, i / 2) * 2 - 1) * pixel, 0).rgb;
    return sum;
}

// What is brighter than that spreads, as in the game (its shader "Nap Bloom", pass "Bright Pass").
float4 take_bright_ps(float4 at : SV_Position) : SV_Target
{
    return float4(max(around(at.xy * pixel * 2) / 4 - from, 0), 1);
}

// To half the size, and back up, over and over: each a little blurred.
float4 shrink_ps(float4 at : SV_Position) : SV_Target
{
    float2 uv = at.xy * pixel * 2;
    return float4((read.SampleLevel(held, uv, 0).rgb * 4 + around(uv)) / 8, 1);
}

float4 grow_ps(float4 at : SV_Position) : SV_Target
{
    float2 uv = at.xy * pixel / 2;
    float3 sum = 0;
    [unroll] for (int y = -1; y <= 1; y++)
        [unroll] for (int x = -1; x <= 1; x++)
            sum += read.SampleLevel(held, uv + float2(x, y) * pixel, 0).rgb * (2 - abs(x)) * (2 - abs(y));
    return float4(sum / 16 * much, 1);
}

// What has spread is held back where there is much of it: the game's own curve ("Nap Bloom", "Compose").
float3 held_back(float3 light) { return light >= 0.3 ? 1.4938016 * pow(abs(light), 1 / 3.0) - 0.7 : light; }

// The picture from so far aside. What stands before the bend is not moved by it, and so must not be seen a second time beside where it stands:
// there is no bend where it is. Where the place looked at has none, or one the other way, the pixel keeps what it is.
float3 from_aside(float2 uv, float2 aside, float3 own)
{
    float2 here = bends.SampleLevel(held, uv, 0).xy;
    float least = 1e9;
    [unroll] for (int i = 0; i < 9; i++)  // round it, too: what stands before it has a soft edge
        least = min(least, dot(bends.SampleLevel(held, uv + aside + 2 * float2(i % 3 - 1, i / 3 - 1) * pixel, 0).xy, here));
    return least > 0.25 * dot(here, here) ? read.SampleLevel(held, uv + aside, 0).rgb : own;
}

// As the game's last pass ("UberPost"): what is behind a bend is taken from a tenth of it aside, red and blue a little more and a little less
// where it is to part them; and the light that has spread is added. The game's pictures begin at the lower edge and ours at the upper one: so
// what is further up there is further down here.
float4 lay_over_ps(float4 at : SV_Position) : SV_Target
{
    float2 uv = at.xy * pixel;
    float3 bend = bends.SampleLevel(held, uv, 0).xyz * float3(0.1, -0.1, 1);
    float3 light = read.Load(int3(at.xy, 0)).rgb;
    if (any(bend.xy)) {
        float3 own = light;
        light.r = from_aside(uv, bend.xy * (1 + bend.z), own).r;
        light.g = from_aside(uv, bend.xy, own).g;
        light.b = from_aside(uv, bend.xy * (1 - bend.z), own).b;
    }
    return float4(saturate(light + held_back(spread.SampleLevel(held, uv + bend.xy, 0).rgb) * much), 1);
}
