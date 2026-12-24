// The programs of made-up effects (made_up_effects.py), in place of the game's: what they are given is laid out as the game's are.
cbuffer Moving : register(b0)
{
    float4x4 to_picture;
    float shows;
    float seconds;
    float way_up;
    float gone;
    float4 depth_numbers;
    float4 size;
    float4x4 to_view;
};
Texture2D<float> depths : register(t0);
Texture2D painting : register(t1);
SamplerState nearest : register(s0);
SamplerState smooth : register(s1);

struct Corner
{
    float3 place : POSITION;
    float4 colour : COLOR;
    float4 uv : TEXCOORD0;
};

struct Pixel
{
    float4 place : SV_Position;
    float4 colour : COLOR;
    float4 uv : TEXCOORD0;
    float3 on_stage : TEXCOORD1;
};

Pixel flat_vs(Corner corner)
{
    Pixel pixel;
    pixel.place = mul(to_picture, float4(corner.place, 1));
    pixel.colour = corner.colour;
    pixel.uv = corner.uv;
    pixel.on_stage = corner.place;
    return pixel;
}

// The same, but 0.5 m nearer to who looks on, as some of the game's have it for what is to lie before a face.
Pixel nearer_vs(Corner corner)
{
    float3 eye = -mul(float3(to_view._m03, to_view._m13, to_view._m23), (float3x3)to_view);
    corner.place += normalize(eye - corner.place) * 0.5;
    return flat_vs(corner);
}

// Of one colour, as far as it shows.
float4 flat_ps(Pixel pixel) : SV_Target
{
    return float4(pixel.colour.rgb, pixel.colour.a * shows);
}

// The same, as far as it is not gone.
float4 worn_ps(Pixel pixel) : SV_Target
{
    return float4(pixel.colour.rgb, pixel.colour.a * shows * (1 - gone));
}

// The same, but only from two metres before who looks on. As the game's do, it goes by a view in which what is ahead lies below 0.
float4 near_not_ps(Pixel pixel) : SV_Target
{
    return float4(pixel.colour.rgb, mul(to_view, float4(pixel.on_stage, 1)).z < -2 ? pixel.colour.a * shows : 0);
}

// How many metres behind the pixel something is, by where in the picture that is.
float behind(Pixel pixel, float2 at)
{
    return 1 / (depth_numbers.z * depths.Sample(nearest, at) + depth_numbers.w) - pixel.place.w;
}

float behind(Pixel pixel)
{
    return behind(pixel, pixel.place.xy * size.zw);
}

// The same, but only where nothing is within a metre behind it.
float4 far_from_all_ps(Pixel pixel) : SV_Target
{
    return float4(pixel.colour.rgb, behind(pixel) > 1 ? pixel.colour.a * shows : 0);
}

// The same again, but some of the game's work out where in the picture they are, and are told for it which way up that lies.
float4 far_by_its_place_ps(Pixel pixel) : SV_Target
{
    float4 seen = mul(to_picture, float4(pixel.on_stage, 1));
    float2 at = 0.5 + 0.5 * float2(seen.x, seen.y * way_up) / seen.w;
    return float4(pixel.colour.rgb, behind(pixel, at) > 1 ? pixel.colour.a * shows : 0);
}

float4 painted_ps(Pixel pixel) : SV_Target
{
    return painting.Sample(smooth, pixel.uv.xy) * pixel.colour * shows;
}

// Moves what is behind it to the right by a tenth of the colour's red, and up by a tenth of its green. The game counts upwards. As the game's do, it finds out by itself what is before it.
float4 bends_ps(Pixel pixel) : SV_Target
{
    return float4(-pixel.colour.r, -pixel.colour.g, 0, 1) * (behind(pixel) > 0 ? shows : 0);
}
