// Where everything is seen from, and what all shaders need of light. Included by the others.

cbuffer Constants : register(b0)
{
    float3 eye;         // where the camera is
    float gap1;
    float3 forward;     // the way it looks
    float gap2;
    float3 to_right;    // from the middle of the view to its right edge, at a distance of 1
    float gap3;
    float3 to_top;      // and to its upper edge
    float gap4;
};

float3 light_of(float3 colour)
{
    return colour <= 0.04045 ? colour / 12.92 : pow(max(colour + 0.055, 0) / 1.055, 2.4);
}
