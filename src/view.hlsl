// Where everything is seen from, and what all shaders need of light. Included by the others.
#ifndef VIEW_HLSL
#define VIEW_HLSL

cbuffer Constants : register(b0)
{
    float3 eye;         // where the camera is
    float bare;         // 1 if there is no ground, and nothing behind them but the background; else 0
    float3 forward;     // the way it looks
    float backdrop_seen;    // how much of the height of the background the view has, from its lower to its upper edge: 1 for all of it
    float3 to_right;    // from the middle of the view to its right edge, at a distance of 1
    float ground_hides; // 1 if what is under the ground is hidden by it, or 0
    float3 to_top;      // and to its upper edge
    float gap4;
    float3 to_light;    // towards the light, from anywhere
    float shadow_width; // metres, of either picture below, and as far as it looks
    float4 to_shadow[3];    // from the stage to what is seen from the light: across and up from -1 to 1, and how far from 0 to 1
    float4 to_below[3];     // and to what is seen from below the ground
    float3 middle;          // of the stage, on the ground: it goes with the figure on it
    float marks;            // how strong the marks on the ground are, from 0 to 1
};

float3 light_of(float3 colour)
{
    return colour <= 0.04045 ? colour / 12.92 : pow(max(colour + 0.055, 0) / 1.055, 2.4);
}

float3 seen_of(float3 light)
{
    return light <= 0.0031308 ? light * 12.92 : 1.055 * pow(max(light, 0.0031308), 1 / 2.4) - 0.055;
}

#endif
