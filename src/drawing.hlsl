// The stage, who stands on it, and what is laid flat over the picture. Colours are written down as they look (sRGB) and given out as light.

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

float3 light_of(float3 colour)
{
    return colour <= 0.04045 ? colour / 12.92 : pow(max(colour + 0.055, 0) / 1.055, 2.4);
}

static const float3 kWhite = float3(1.000, 0.990, 1.000);
static const float3 kMint = float3(0.860, 0.975, 0.935);
static const float3 kPink = float3(1.000, 0.925, 0.955);
static const float3 kRing = float3(1.000, 0.760, 0.860);
static const float3 kLilac = float3(0.905, 0.870, 0.990);

static const float kRingRadius = 1.1;       // metres, to the middle of the ring
static const float kRingHalfWidth = 0.035;

// A plain bright stage: mint ground that fades into white far off, and above it white, pink and lilac. The ring marks the middle.
float4 stage_ps(Full input) : SV_Target
{
    float3 ray = normalize(forward + input.at.x * to_right + input.at.y * to_top);

    float up = saturate(ray.y);
    float3 sky = lerp(lerp(kWhite, kPink, smoothstep(0.0, 0.22, up)), kLilac, smoothstep(0.15, 0.8, up));

    // The place on the ground is worked out for every pixel, so that the width of a pixel there is known everywhere.
    float distance_to_ground = eye.y / max(-ray.y, 1e-4);
    float from_middle = length(eye.xz + distance_to_ground * ray.xz);
    float pixel = max(fwidth(from_middle), 1e-5);
    float inside = saturate((kRingRadius - kRingHalfWidth - from_middle) / pixel + 0.5);
    float ring = saturate((kRingRadius + kRingHalfWidth - from_middle) / pixel + 0.5) - inside;
    float3 ground = lerp(kMint, kWhite, smoothstep(1.5, 9.0, from_middle));
    ground = ground * (1 - inside - ring) + kWhite * inside + kRing * ring;

    float3 colour = ray.y < 0 ? ground : sky;

    // Less than one step of colour, differing from pixel to pixel, so that the wide gradients show no bands.
    float noise = frac(52.9829189 * frac(dot(floor(input.position.xy), float2(0.06711056, 0.00583715))));
    return float4(light_of(saturate(colour + (noise - 0.5) / 255)), 1);
}

// ---- Who stands on the stage ----

cbuffer Material : register(b2)
{
    float4 colour_of_material; // multiplies the texture
    float4 piece;           // the piece of the texture that is used: width and height, left and first row
    uint first_joint;       // of the part, among all joints
    uint3 gap6;
};

struct Joint
{
    float4 row[3];          // each times (x, y, z, 1) gives one of the new x, y and z
};

Texture2D<float4> texture_of_material : register(t0);
StructuredBuffer<Joint> joints : register(t1);  // from the mesh to the stage
SamplerState smooth : register(s0);

static const float kNearest = 0.05, kFarthest = 100;    // metres before the camera; nothing else is seen

struct Corner
{
    float3 position : POSITION;
    float2 uv : UV;
    float2 back_uv : BACK_UV;
    uint4 joint : JOINTS;
    float4 weight : WEIGHTS;
};

struct Seen
{
    float4 position : SV_Position;
    float2 uv : UV;
    float2 back_uv : BACK_UV;
};

Seen figure_vs(Corner corner)
{
    float3 place = 0;
    float4 position = float4(corner.position, 1);
    [unroll] for (uint i = 0; i < 4; i++)
    {
        Joint by = joints[first_joint + corner.joint[i]];
        place += corner.weight[i] * float3(dot(by.row[0], position), dot(by.row[1], position), dot(by.row[2], position));
    }

    float3 from_eye = place - eye;
    float depth = dot(from_eye, forward);
    Seen result;
    result.position = float4(dot(from_eye, to_right) / dot(to_right, to_right), dot(from_eye, to_top) / dot(to_top, to_top),
        (depth - kNearest) * kFarthest / (kFarthest - kNearest), depth);
    result.uv = corner.uv * piece.xy + piece.zw;
    result.back_uv = corner.back_uv * piece.xy + piece.zw;
    return result;
}

// The texture as it is: the game's light and shadow are still to come.
float4 figure_ps(Seen input, bool from_the_front : SV_IsFrontFace) : SV_Target
{
    return texture_of_material.Sample(smooth, from_the_front ? input.uv : input.back_uv) * colour_of_material;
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
