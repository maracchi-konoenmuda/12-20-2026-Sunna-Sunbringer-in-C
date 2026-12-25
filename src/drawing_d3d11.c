// Drawing with Direct3D 11. Everything is drawn into a picture of our own, which is then shown in the window or read back:
// so what is saved is what is seen.
#define COBJMACROS
#include "drawing.h"

#include "effects_d3d11.h"

#include <windows.h>

#include <d3d11.h>
#include <dxgi1_4.h>
#include <math.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

static const BYTE kFullVs[] = {
#embed "full_vs.cso"
};
static const BYTE kStagePs[] = {
#embed "stage_ps.cso"
};
static const BYTE kBackdropPs[] = {
#embed "backdrop_ps.cso"
};
static const BYTE kFigureVs[] = {
#embed "figure_vs.cso"
};
static const BYTE kPaintedPs[] = {
#embed "painted_ps.cso"
};
static const BYTE kDrawnPs[] = {
#embed "drawn_ps.cso"
};
static const BYTE kLineVs[] = {
#embed "line_vs.cso"
};
static const BYTE kDepthPs[] = {
#embed "depth_ps.cso"
};
static const BYTE kLinePs[] = {
#embed "line_ps.cso"
};
static const BYTE kFacePs[] = {
#embed "face_ps.cso"
};
static const BYTE kEyesPs[] = {
#embed "eyes_ps.cso"
};
static const BYTE kFaceLinePs[] = {
#embed "face_line_ps.cso"
};
static const BYTE kHairShadeVs[] = {
#embed "hair_shade_vs.cso"
};
static const BYTE kHairShadePs[] = {
#embed "hair_shade_ps.cso"
};
static const BYTE kShadowVs[] = {
#embed "shadow_vs.cso"
};
static const BYTE kGatherPs[] = {
#embed "gather_ps.cso"
};
static const BYTE kSmallerPs[] = {
#embed "smaller_ps.cso"
};
static const BYTE kLargerPs[] = {
#embed "larger_ps.cso"
};
static const BYTE kGlowPs[] = {
#embed "glow_ps.cso"
};
static const BYTE kOverlayPs[] = {
#embed "overlay_ps.cso"
};

// As the shaders have them, in view.hlsl: each vector begins a row of four.
typedef struct Constants {
    Vector eye;
    float bare;
    Vector forward;
    float backdrop_seen;
    Vector to_right;
    float ground_hides;
    Vector to_top;
    float gap4;
    Vector to_light;
    float shadow_width;
    Matrix to_shadow, to_below;
    Vector middle;
    float marks;
} Constants;
static_assert(sizeof(Constants) % 16 == 0);

typedef struct Place {
    int left, top, gap[2];
} Place;

// In figure.hlsl.
typedef struct MaterialConstants {
    float colour[4], piece[4];
    uint32_t first_joint;  // of the part, among all joints
    uint32_t skin, glows, matcaps_painted;
    float bumps, metallic, glossiness, highlights, line_width, line_back;
    uint32_t shows_through;
    float faded;
    Stuff stuffs[STUFFS];
    float nose_line[2];
    uint32_t of_cat;
    float gap1;
    float shines[3], gap2;
    float edge[3];
    uint32_t edge_is_own;
} MaterialConstants;
static_assert(sizeof(MaterialConstants) % 16 == 0 && offsetof(MaterialConstants, stuffs) % 16 == 0 && sizeof(Stuff) % 16 == 0);

// In figure.hlsl: the head a part belongs to.
typedef struct Head {
    Vector place;
    float gap1;
    Vector faces;
    float gap2;
    Vector top;
    float gap3;
    Vector left;
    float gap4;
} Head;

// What the graphics card has of a character.
typedef struct OnCard {
    const Character *character;
    const Figure *figure;  // how they are in the picture that is being drawn; null while they are not seen in it
    UINT mark;             // what stands there for whoever lies behind what fades of theirs: another for each figure
    ID3D11Buffer *vertices, *indices, *joints;  // of all parts, one after the other
    ID3D11ShaderResourceView *joints_view;
    ID3D11ShaderResourceView **textures;
    Matrix *from_mesh;  // what goes into joints
    Vertex *shifted;    // room for the vertices of any one part, on their way into vertices
    float *reach;       // of each joint that is to be seen: how far from its bone the furthest vertex is that goes with it; else below 0
    uint32_t joint_count;
} OnCard;

static const DXGI_FORMAT kColourFormat = DXGI_FORMAT_B8G8R8A8_UNORM_SRGB;
static const UINT kDepthSlot = 10;  // where figure.hlsl has depths
static const UINT kShadowSlot = 11; // and shadow.hlsl its two pictures
static const UINT kShinesSlot = 16; // where figure.hlsl has shines_where
static const UINT kHeadSlot = 4;    // where figure.hlsl has the head a part belongs to
static const UINT kHairShadeSlot = 13, kFaceSlot = 14;  // where face.hlsl has hair_shade, and the textures of a face
static const DXGI_FORMAT kDepthFormat = DXGI_FORMAT_D32_FLOAT_S8X24_UINT;
enum { HAIR_SHADE_CELLS = 1024 };  // of hair_shade from side to side: each is half a millimetre
enum { POINTS_IN_PIXEL = 4 };  // at which each pixel is drawn, so that edges are smooth

// Before her, above, on her right, as seen from the camera; set by eye, beside the trailer. It goes round her with the camera, so that
// whichever way she faces, what is seen of her is lit alike. As the camera goes over the top, from kSteep on, it comes straight from above meanwhile:
// so it does not leap to the other side.
static const Vector kToLight = {0.470f, 0.470f, 0.747f};
static const float kSteep = 0.08f;  // how far over the ground it is from there, for each metre: that is at some 85 degrees

// Where the light comes from on the stage, for who looks from there; or where it is, if it stays on the stage.
static Vector light_seen_from(const Sight *sight, bool on_stage)
{
    if (on_stage)
        return kToLight;
    Vector from = normalized(from_to(sight->target, sight->position));
    float round = atan2f(from.x, from.z), aside = fminf(hypotf(from.x, from.z) / kSteep, 1);
    float c = cosf(round) * aside, s = sinf(round) * aside;
    Vector light = {kToLight.x * c + kToLight.z * s, kToLight.y, kToLight.z * c - kToLight.x * s};
    return aside < 1 ? normalized(light) : light;
}

// A picture of how far away she is, for her shadows.
typedef struct Shadow {
    int size;  // pixels either way
    ID3D11DepthStencilView *target;
    ID3D11ShaderResourceView *view;
} Shadow;

// The light that glows, gathered into a picture half as wide and high as the one before it.
typedef struct Glow {
    int width, height;
    ID3D11Texture2D *texture;
    ID3D11RenderTargetView *target;
    ID3D11ShaderResourceView *view;
} Glow;

enum { MOST_GLOWS = 12, SMALLEST_GLOW = 8 };  // pixels

struct Drawing {
    bool on_processor;
    ID3D11Device *device;
    ID3D11DeviceContext *context;
    ID3D11VertexShader *full_vs, *figure_vs, *line_vs, *shadow_vs, *hair_shade_vs;
    ID3D11PixelShader *stage_ps, *backdrop_ps, *painted_ps, *drawn_ps, *depth_ps, *line_ps, *overlay_ps;
    ID3D11PixelShader *face_ps, *eyes_ps, *face_line_ps, *hair_shade_ps;
    ID3D11InputLayout *vertex_layout;
    ID3D11Buffer *constants, *place, *material, *to_picture, *head;
    ID3D11SamplerState *smooth, *bounded;  // the second does not go round at a texture's edge
    ID3D11ShaderResourceView *white;         // for what has no texture
    ID3D11RasterizerState *from_both_sides;  // also what is seen from behind
    ID3D11RasterizerState *from_behind;      // only that
    ID3D11DepthStencilState *behind_nothing; // hidden by what is before it, and hides nothing itself
    ID3D11DepthStencilState *marking;        // the same, and marks whether it is seen through what fades
    ID3D11DepthStencilState *where_marked;   // the same, and is only where that is so,
    ID3D11DepthStencilState *where_unmarked; // or only where it is not
    ID3D11RasterizerState *within_bounds;  // draws only within the scissor rectangle
    ID3D11BlendState *laid_over;

    Shadow from_light, from_below;
    ID3D11SamplerState *nearer, *between;  // the first tells what of a place's surroundings is further from the light than it is
    ID3D11RasterizerState *for_shadows;

    ID3D11PixelShader *gather_ps, *smaller_ps, *larger_ps, *glow_ps;
    ID3D11BlendState *added, *brightened;  // the second never goes beyond white
    ID3D11ShaderResourceView *picture_view;
    Glow glows[MOST_GLOWS];
    int glow_count;

    int width, height;  // of the picture that was drawn last
    ID3D11Texture2D *picture;
    ID3D11RenderTargetView *picture_target;
    ID3D11Texture2D *points;  // the picture before the points of each pixel are made one
    ID3D11RenderTargetView *points_target;
    ID3D11ShaderResourceView *points_view;
    ID3D11DepthStencilView *depth, *depth_to_read;  // both of the points; the second lets it be read while it hides things
    ID3D11ShaderResourceView *depth_view;

    ID3D11RenderTargetView *hair_shade_target;
    ID3D11ShaderResourceView *hair_shade;

    OnCard *on_card;  // everybody who has been in a frame yet
    size_t on_card_count;
    OnCard **seen;    // those of them who are seen in the picture that is being drawn
    size_t seen_count;

    EffectsCard *effects;

    const Texture *backdrop_of;  // what is on the card of it
    ID3D11ShaderResourceView *backdrop;

    unsigned overlay_versions[MOST_OVERLAYS];
    ID3D11ShaderResourceView *overlays[MOST_OVERLAYS];

    IDXGISwapChain1 *swap_chain;  // what the window shows; null without a window
    int shown_width, shown_height;
};

// Lets go of something of Direct3D's, if there is any, and forgets it.
#define RELEASE(thing)                           \
    do {                                         \
        if (thing)                               \
            IUnknown_Release((IUnknown *)thing); \
        thing = nullptr;                         \
    } while (0)

// Whether it went wrong; if so, why says what could not be done.
static bool failed(HRESULT result, const char *what, Reason *why)
{
    if (SUCCEEDED(result))
        return false;
    refuse(why, "Direct3D 11 could not %s (0x%08lx).", what, (unsigned long)result);
    return true;
}

// Asks Direct3D itself what it draws on: the processor is known by the numbers Microsoft gave its renderer there (WARP).
static bool draws_on_processor(ID3D11Device *device)
{
    IDXGIDevice *same = nullptr;
    IDXGIAdapter *adapter = nullptr;
    DXGI_ADAPTER_DESC about = {};
    if (SUCCEEDED(ID3D11Device_QueryInterface(device, &IID_IDXGIDevice, (void **)&same)) &&
        SUCCEEDED(IDXGIDevice_GetAdapter(same, &adapter)))
        IDXGIAdapter_GetDesc(adapter, &about);
    RELEASE(adapter);
    RELEASE(same);
    return about.VendorId == 0x1414 && about.DeviceId == 0x8c;
}

static bool create_device(Drawing *drawing, bool on_processor, Reason *why)
{
    const D3D_FEATURE_LEVEL wanted[] = {D3D_FEATURE_LEVEL_11_0};
    HRESULT result = E_FAIL;
    if (!on_processor)
        result = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, wanted, 1, D3D11_SDK_VERSION,
            &drawing->device, nullptr, &drawing->context);
    if (FAILED(result))
        result = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, wanted, 1, D3D11_SDK_VERSION,
            &drawing->device, nullptr, &drawing->context);
    if (failed(result, "be started", why))
        return false;
    drawing->on_processor = draws_on_processor(drawing->device);
    return true;
}

static bool create_swap_chain(Drawing *drawing, HWND window, Reason *why)
{
    IDXGIDevice *device = nullptr;
    IDXGIAdapter *adapter = nullptr;
    IDXGIFactory2 *factory = nullptr;
    HRESULT result = ID3D11Device_QueryInterface(drawing->device, &IID_IDXGIDevice, (void **)&device);
    if (SUCCEEDED(result))
        result = IDXGIDevice_GetAdapter(device, &adapter);
    if (SUCCEEDED(result))
        result = IDXGIAdapter_GetParent(adapter, &IID_IDXGIFactory2, (void **)&factory);
    if (SUCCEEDED(result)) {
        DXGI_SWAP_CHAIN_DESC1 wanted = {
            .Format = DXGI_FORMAT_B8G8R8A8_UNORM,
            .SampleDesc.Count = 1,
            .BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT,
            .BufferCount = 2,
            .Scaling = DXGI_SCALING_NONE,  // never stretched, not even for a moment while the window is dragged larger
            .SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD,
        };
        result = IDXGIFactory2_CreateSwapChainForHwnd(
            factory, (IUnknown *)drawing->device, window, &wanted, nullptr, nullptr, &drawing->swap_chain);
    }
    if (SUCCEEDED(result))
        result = IDXGIFactory2_MakeWindowAssociation(factory, window, DXGI_MWA_NO_ALT_ENTER);
    RELEASE(factory);
    RELEASE(adapter);
    RELEASE(device);
    return !failed(result, "draw into the window", why);
}

static HRESULT create_constants(ID3D11Device *device, UINT size, ID3D11Buffer **buffer)
{
    D3D11_BUFFER_DESC wanted = {.ByteWidth = size, .BindFlags = D3D11_BIND_CONSTANT_BUFFER};
    return ID3D11Device_CreateBuffer(device, &wanted, nullptr, buffer);
}

static HRESULT create_texture(ID3D11Device *device, const Texture *texture, ID3D11ShaderResourceView **view)
{
    const TextureHead *head = texture->head;
    bool blocks = is_packed(head->format);
    D3D11_SUBRESOURCE_DATA mips[32] = {};
    const uint8_t *next = texture->bytes;
    for (uint32_t i = 0; i < head->mips; i++) {
        UINT width = max(head->width >> i, 1), height = max(head->height >> i, 1);
        UINT row = blocks ? (width + 3) / 4 * 16 : width * 4;
        mips[i] = (D3D11_SUBRESOURCE_DATA){.pSysMem = next, .SysMemPitch = row};
        next += (size_t)row * (blocks ? (height + 3) / 4 : height);
    }
    D3D11_TEXTURE2D_DESC wanted = {
        .Width = head->width,
        .Height = head->height,
        .MipLevels = head->mips,
        .ArraySize = 1,
        .Format = (DXGI_FORMAT)head->format,
        .SampleDesc.Count = 1,
        .Usage = D3D11_USAGE_IMMUTABLE,
        .BindFlags = D3D11_BIND_SHADER_RESOURCE,
    };
    ID3D11Texture2D *made = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, mips, &made);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)made, nullptr, view);
    RELEASE(made);
    return result;
}

static HRESULT create_hair_shade(Drawing *drawing)
{
    D3D11_TEXTURE2D_DESC wanted = {
        .Width = HAIR_SHADE_CELLS,
        .Height = HAIR_SHADE_CELLS,
        .MipLevels = 1,
        .ArraySize = 1,
        .Format = DXGI_FORMAT_R8_UNORM,
        .SampleDesc.Count = 1,
        .BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE,
    };
    ID3D11Texture2D *made = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(drawing->device, &wanted, nullptr, &made);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRenderTargetView(drawing->device, (ID3D11Resource *)made, nullptr, &drawing->hair_shade_target);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(drawing->device, (ID3D11Resource *)made, nullptr, &drawing->hair_shade);
    RELEASE(made);
    return result;
}

static HRESULT create_shadow(ID3D11Device *device, int size, Shadow *shadow)
{
    D3D11_TEXTURE2D_DESC wanted = {
        .Width = (UINT)size,
        .Height = (UINT)size,
        .MipLevels = 1,
        .ArraySize = 1,
        .Format = DXGI_FORMAT_R32_TYPELESS,
        .SampleDesc.Count = 1,
        .BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE,
    };
    D3D11_DEPTH_STENCIL_VIEW_DESC is_drawn = {.Format = DXGI_FORMAT_D32_FLOAT, .ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D};
    D3D11_SHADER_RESOURCE_VIEW_DESC is_read = {
        .Format = DXGI_FORMAT_R32_FLOAT, .ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D, .Texture2D.MipLevels = 1};
    ID3D11Texture2D *depth = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, nullptr, &depth);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateDepthStencilView(device, (ID3D11Resource *)depth, &is_drawn, &shadow->target);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)depth, &is_read, &shadow->view);
    RELEASE(depth);
    shadow->size = size;
    return result;
}

static HRESULT create_shadows(Drawing *drawing)
{
    ID3D11Device *device = drawing->device;
    HRESULT result = ID3D11Device_CreateVertexShader(device, kShadowVs, sizeof kShadowVs, nullptr, &drawing->shadow_vs);
    if (SUCCEEDED(result))
        result = create_shadow(device, 2048, &drawing->from_light);
    if (SUCCEEDED(result))
        result = create_shadow(device, 512, &drawing->from_below);
    if (SUCCEEDED(result))
        result = create_constants(device, sizeof(Matrix), &drawing->to_picture);
    D3D11_SAMPLER_DESC compares = {
        .Filter = D3D11_FILTER_COMPARISON_MIN_MAG_LINEAR_MIP_POINT,
        .AddressU = D3D11_TEXTURE_ADDRESS_CLAMP,
        .AddressV = D3D11_TEXTURE_ADDRESS_CLAMP,
        .AddressW = D3D11_TEXTURE_ADDRESS_CLAMP,
        .ComparisonFunc = D3D11_COMPARISON_LESS_EQUAL,
    };
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateSamplerState(device, &compares, &drawing->nearer);
    D3D11_SAMPLER_DESC mixes = compares;
    mixes.Filter = D3D11_FILTER_MIN_MAG_LINEAR_MIP_POINT;
    mixes.ComparisonFunc = D3D11_COMPARISON_NEVER;
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateSamplerState(device, &mixes, &drawing->between);
    D3D11_RASTERIZER_DESC both_sides = {
        .FillMode = D3D11_FILL_SOLID, .CullMode = D3D11_CULL_NONE, .SlopeScaledDepthBias = 1.5f, .DepthClipEnable = TRUE};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRasterizerState(device, &both_sides, &drawing->for_shadows);
    return result;
}

static HRESULT create_glow(Drawing *drawing)
{
    ID3D11Device *device = drawing->device;
    HRESULT result = ID3D11Device_CreatePixelShader(device, kGatherPs, sizeof kGatherPs, nullptr, &drawing->gather_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kSmallerPs, sizeof kSmallerPs, nullptr, &drawing->smaller_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kLargerPs, sizeof kLargerPs, nullptr, &drawing->larger_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kGlowPs, sizeof kGlowPs, nullptr, &drawing->glow_ps);
    D3D11_BLEND_DESC wanted = {.RenderTarget[0] = {
        .BlendEnable = TRUE,
        .SrcBlend = D3D11_BLEND_ONE,
        .DestBlend = D3D11_BLEND_ONE,
        .BlendOp = D3D11_BLEND_OP_ADD,
        .SrcBlendAlpha = D3D11_BLEND_ZERO,
        .DestBlendAlpha = D3D11_BLEND_ONE,
        .BlendOpAlpha = D3D11_BLEND_OP_ADD,
        .RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL,
    }};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateBlendState(device, &wanted, &drawing->added);
    wanted.RenderTarget[0].SrcBlend = D3D11_BLEND_INV_DEST_COLOR;
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateBlendState(device, &wanted, &drawing->brightened);
    return result;
}

static bool create_what_draws(Drawing *drawing, Reason *why)
{
    ID3D11Device *device = drawing->device;
    HRESULT result = ID3D11Device_CreateVertexShader(device, kFullVs, sizeof kFullVs, nullptr, &drawing->full_vs);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kStagePs, sizeof kStagePs, nullptr, &drawing->stage_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kBackdropPs, sizeof kBackdropPs, nullptr, &drawing->backdrop_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kOverlayPs, sizeof kOverlayPs, nullptr, &drawing->overlay_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateVertexShader(device, kFigureVs, sizeof kFigureVs, nullptr, &drawing->figure_vs);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateVertexShader(device, kLineVs, sizeof kLineVs, nullptr, &drawing->line_vs);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kPaintedPs, sizeof kPaintedPs, nullptr, &drawing->painted_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kDrawnPs, sizeof kDrawnPs, nullptr, &drawing->drawn_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kLinePs, sizeof kLinePs, nullptr, &drawing->line_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kDepthPs, sizeof kDepthPs, nullptr, &drawing->depth_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kFacePs, sizeof kFacePs, nullptr, &drawing->face_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kEyesPs, sizeof kEyesPs, nullptr, &drawing->eyes_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kFaceLinePs, sizeof kFaceLinePs, nullptr, &drawing->face_line_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateVertexShader(device, kHairShadeVs, sizeof kHairShadeVs, nullptr, &drawing->hair_shade_vs);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kHairShadePs, sizeof kHairShadePs, nullptr, &drawing->hair_shade_ps);
    if (SUCCEEDED(result))
        result = create_hair_shade(drawing);
    if (SUCCEEDED(result)) {
        const D3D11_INPUT_ELEMENT_DESC vertex[] = {
            {.SemanticName = "POSITION", .Format = DXGI_FORMAT_R32G32B32_FLOAT, .AlignedByteOffset = offsetof(Vertex, position)},
            {.SemanticName = "UV", .Format = DXGI_FORMAT_R32G32_FLOAT, .AlignedByteOffset = offsetof(Vertex, uv)},
            {.SemanticName = "BACK_UV", .Format = DXGI_FORMAT_R32G32_FLOAT, .AlignedByteOffset = offsetof(Vertex, back_uv)},
            {.SemanticName = "JOINTS", .Format = DXGI_FORMAT_R16G16B16A16_UINT, .AlignedByteOffset = offsetof(Vertex, joints)},
            {.SemanticName = "WEIGHTS", .Format = DXGI_FORMAT_R32G32B32A32_FLOAT, .AlignedByteOffset = offsetof(Vertex, weights)},
            {.SemanticName = "NORMAL", .Format = DXGI_FORMAT_R32G32B32_FLOAT, .AlignedByteOffset = offsetof(Vertex, normal)},
            {.SemanticName = "TANGENT", .Format = DXGI_FORMAT_R32G32B32A32_FLOAT, .AlignedByteOffset = offsetof(Vertex, tangent)},
            {.SemanticName = "MARKS", .Format = DXGI_FORMAT_R8G8B8A8_UNORM, .AlignedByteOffset = offsetof(Vertex, marks)},
            {.SemanticName = "LINE_NORMAL", .Format = DXGI_FORMAT_R32G32_FLOAT, .AlignedByteOffset = offsetof(Vertex, line_normal)},
        };
        result = ID3D11Device_CreateInputLayout(
            device, vertex, ARRAYSIZE(vertex), kFigureVs, sizeof kFigureVs, &drawing->vertex_layout);
    }
    if (SUCCEEDED(result))
        result = create_constants(device, sizeof(Constants), &drawing->constants);
    if (SUCCEEDED(result))
        result = create_constants(device, sizeof(MaterialConstants), &drawing->material);
    if (SUCCEEDED(result))
        result = create_constants(device, sizeof(Head), &drawing->head);
    if (SUCCEEDED(result)) {
        D3D11_SAMPLER_DESC wanted = {
            .Filter = D3D11_FILTER_ANISOTROPIC,
            .AddressU = D3D11_TEXTURE_ADDRESS_WRAP,
            .AddressV = D3D11_TEXTURE_ADDRESS_WRAP,
            .AddressW = D3D11_TEXTURE_ADDRESS_WRAP,
            .MaxAnisotropy = 8,
            .ComparisonFunc = D3D11_COMPARISON_NEVER,
            .MaxLOD = D3D11_FLOAT32_MAX,
        };
        result = ID3D11Device_CreateSamplerState(device, &wanted, &drawing->smooth);
        wanted.AddressU = wanted.AddressV = wanted.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateSamplerState(device, &wanted, &drawing->bounded);
    }
    if (SUCCEEDED(result)) {
        static const uint8_t white[4] = {255, 255, 255, 255};
        static const TextureHead head = {.format = TEXTURE_RGBA, .width = 1, .height = 1, .mips = 1, .size = 4};
        result = create_texture(device, &(Texture){&head, white}, &drawing->white);
    }
    if (SUCCEEDED(result)) {
        D3D11_RASTERIZER_DESC wanted = {.FillMode = D3D11_FILL_SOLID, .CullMode = D3D11_CULL_NONE, .DepthClipEnable = TRUE};
        result = ID3D11Device_CreateRasterizerState(device, &wanted, &drawing->from_both_sides);
        wanted.CullMode = D3D11_CULL_FRONT;
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateRasterizerState(device, &wanted, &drawing->from_behind);
    }
    if (SUCCEEDED(result)) {
        D3D11_DEPTH_STENCIL_DESC wanted = {
            .DepthEnable = TRUE, .DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO, .DepthFunc = D3D11_COMPARISON_LESS_EQUAL};
        result = ID3D11Device_CreateDepthStencilState(device, &wanted, &drawing->behind_nothing);
        const D3D11_DEPTH_STENCILOP_DESC mark = {
            D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_REPLACE, D3D11_COMPARISON_ALWAYS};
        const D3D11_DEPTH_STENCILOP_DESC ask = {
            D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_COMPARISON_EQUAL};
        wanted.StencilEnable = TRUE;
        wanted.StencilReadMask = wanted.StencilWriteMask = 0xff;
        wanted.FrontFace = wanted.BackFace = mark;
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateDepthStencilState(device, &wanted, &drawing->marking);
        wanted.FrontFace = wanted.BackFace = ask;
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateDepthStencilState(device, &wanted, &drawing->where_marked);
        wanted.FrontFace.StencilFunc = wanted.BackFace.StencilFunc = D3D11_COMPARISON_NOT_EQUAL;
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateDepthStencilState(device, &wanted, &drawing->where_unmarked);
    }
    if (SUCCEEDED(result))
        result = create_constants(device, sizeof(Place), &drawing->place);
    if (SUCCEEDED(result)) {
        D3D11_RASTERIZER_DESC wanted = {
            .FillMode = D3D11_FILL_SOLID, .CullMode = D3D11_CULL_NONE, .DepthClipEnable = TRUE, .ScissorEnable = TRUE};
        result = ID3D11Device_CreateRasterizerState(device, &wanted, &drawing->within_bounds);
    }
    if (SUCCEEDED(result)) {
        D3D11_BLEND_DESC wanted = {.RenderTarget[0] = {
            .BlendEnable = TRUE,
            .SrcBlend = D3D11_BLEND_SRC_ALPHA,
            .DestBlend = D3D11_BLEND_INV_SRC_ALPHA,
            .BlendOp = D3D11_BLEND_OP_ADD,
            .SrcBlendAlpha = D3D11_BLEND_ZERO,
            .DestBlendAlpha = D3D11_BLEND_ONE,
            .BlendOpAlpha = D3D11_BLEND_OP_ADD,
            .RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL,
        }};
        result = ID3D11Device_CreateBlendState(device, &wanted, &drawing->laid_over);
    }
    if (SUCCEEDED(result))
        result = create_shadows(drawing);
    if (SUCCEEDED(result))
        result = create_glow(drawing);
    return !failed(result, "make its shaders", why);
}

Drawing *drawing_create(void *window, bool on_processor, Reason *why)
{
    Drawing *drawing = calloc(1, sizeof *drawing);
    if (!drawing) {
        refuse(why, "There is no memory to draw with.");
        return nullptr;
    }
    if (!create_device(drawing, on_processor, why) || (window && !create_swap_chain(drawing, window, why)) ||
        !create_what_draws(drawing, why)) {
        drawing_free(drawing);
        return nullptr;
    }
    return drawing;
}

static void let_go(OnCard *on_card)
{
    for (uint32_t i = 0; on_card->textures && i < on_card->character->texture_count; i++)
        RELEASE(on_card->textures[i]);
    free(on_card->textures);
    free(on_card->from_mesh);
    free(on_card->shifted);
    free(on_card->reach);
    RELEASE(on_card->joints_view);
    RELEASE(on_card->joints);
    RELEASE(on_card->indices);
    RELEASE(on_card->vertices);
    *on_card = (OnCard){};
}

static void let_go_of_picture(Drawing *drawing)
{
    for (int i = 0; i < drawing->glow_count; i++) {
        RELEASE(drawing->glows[i].view);
        RELEASE(drawing->glows[i].target);
        RELEASE(drawing->glows[i].texture);
    }
    drawing->glow_count = 0;
    effects_let_go_of_picture(drawing->effects);
    RELEASE(drawing->picture_view);
    RELEASE(drawing->depth_view);
    RELEASE(drawing->depth_to_read);
    RELEASE(drawing->depth);
    RELEASE(drawing->points_view);
    RELEASE(drawing->points_target);
    RELEASE(drawing->points);
    RELEASE(drawing->picture_target);
    RELEASE(drawing->picture);
}

void drawing_free(Drawing *drawing)
{
    if (!drawing)
        return;
    RELEASE(drawing->swap_chain);
    for (size_t i = 0; i < MOST_OVERLAYS; i++)
        RELEASE(drawing->overlays[i]);
    RELEASE(drawing->backdrop);
    for (size_t i = 0; i < drawing->on_card_count; i++)
        let_go(&drawing->on_card[i]);
    free(drawing->on_card);
    free(drawing->seen);
    let_go_of_picture(drawing);
    effects_let_go(drawing->effects);
    RELEASE(drawing->hair_shade);
    RELEASE(drawing->hair_shade_target);
    RELEASE(drawing->where_unmarked);
    RELEASE(drawing->where_marked);
    RELEASE(drawing->marking);
    RELEASE(drawing->brightened);
    RELEASE(drawing->added);
    RELEASE(drawing->glow_ps);
    RELEASE(drawing->larger_ps);
    RELEASE(drawing->smaller_ps);
    RELEASE(drawing->gather_ps);
    RELEASE(drawing->for_shadows);
    RELEASE(drawing->between);
    RELEASE(drawing->nearer);
    RELEASE(drawing->to_picture);
    RELEASE(drawing->from_below.view);
    RELEASE(drawing->from_below.target);
    RELEASE(drawing->from_light.view);
    RELEASE(drawing->from_light.target);
    RELEASE(drawing->shadow_vs);
    RELEASE(drawing->behind_nothing);
    RELEASE(drawing->from_behind);
    RELEASE(drawing->from_both_sides);
    RELEASE(drawing->white);
    RELEASE(drawing->bounded);
    RELEASE(drawing->smooth);
    RELEASE(drawing->head);
    RELEASE(drawing->material);
    RELEASE(drawing->vertex_layout);
    RELEASE(drawing->hair_shade_ps);
    RELEASE(drawing->hair_shade_vs);
    RELEASE(drawing->face_line_ps);
    RELEASE(drawing->eyes_ps);
    RELEASE(drawing->face_ps);
    RELEASE(drawing->line_ps);
    RELEASE(drawing->depth_ps);
    RELEASE(drawing->drawn_ps);
    RELEASE(drawing->painted_ps);
    RELEASE(drawing->line_vs);
    RELEASE(drawing->figure_vs);
    RELEASE(drawing->laid_over);
    RELEASE(drawing->within_bounds);
    RELEASE(drawing->place);
    RELEASE(drawing->constants);
    RELEASE(drawing->overlay_ps);
    RELEASE(drawing->backdrop_ps);
    RELEASE(drawing->stage_ps);
    RELEASE(drawing->full_vs);
    RELEASE(drawing->context);
    RELEASE(drawing->device);
    free(drawing);
}

static HRESULT create_target(
    ID3D11Device *device, D3D11_TEXTURE2D_DESC wanted, UINT points, ID3D11Texture2D **texture, ID3D11RenderTargetView **target)
{
    wanted.SampleDesc.Count = points;
    wanted.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, nullptr, texture);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)*texture, nullptr, target);
    return result;
}

static HRESULT create_depth(Drawing *drawing, D3D11_TEXTURE2D_DESC wanted)
{
    ID3D11Device *device = drawing->device;
    wanted.Format = DXGI_FORMAT_R32G8X24_TYPELESS;
    wanted.SampleDesc.Count = POINTS_IN_PIXEL;
    wanted.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE;
    D3D11_DEPTH_STENCIL_VIEW_DESC hides = {.Format = kDepthFormat, .ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2DMS};
    D3D11_SHADER_RESOURCE_VIEW_DESC is_read = {.Format = DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS, .ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2DMS};
    ID3D11Texture2D *depth = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, nullptr, &depth);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateDepthStencilView(device, (ID3D11Resource *)depth, &hides, &drawing->depth);
    hides.Flags = D3D11_DSV_READ_ONLY_DEPTH;
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateDepthStencilView(device, (ID3D11Resource *)depth, &hides, &drawing->depth_to_read);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)depth, &is_read, &drawing->depth_view);
    RELEASE(depth);
    return result;
}

static HRESULT create_glows(Drawing *drawing, D3D11_TEXTURE2D_DESC wanted)
{
    HRESULT result = ID3D11Device_CreateShaderResourceView(
        drawing->device, (ID3D11Resource *)drawing->picture, nullptr, &drawing->picture_view);
    wanted.Format = DXGI_FORMAT_R11G11B10_FLOAT;
    while (SUCCEEDED(result) && drawing->glow_count < MOST_GLOWS && min(wanted.Width, wanted.Height) >= 2 * SMALLEST_GLOW) {
        Glow *glow = &drawing->glows[drawing->glow_count++];
        wanted.Width /= 2;
        wanted.Height /= 2;
        glow->width = (int)wanted.Width;
        glow->height = (int)wanted.Height;
        result = create_target(drawing->device, wanted, 1, &glow->texture, &glow->target);
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateShaderResourceView(drawing->device, (ID3D11Resource *)glow->texture, nullptr, &glow->view);
    }
    return result;
}

static bool fit_picture(Drawing *drawing, int width, int height, Reason *why)
{
    if (drawing->depth_view && drawing->width == width && drawing->height == height)
        return true;
    let_go_of_picture(drawing);
    D3D11_TEXTURE2D_DESC wanted = {.Width = (UINT)width, .Height = (UINT)height, .MipLevels = 1, .ArraySize = 1, .Format = kColourFormat};
    HRESULT result = create_target(drawing->device, wanted, 1, &drawing->picture, &drawing->picture_target);
    if (SUCCEEDED(result))
        result = create_target(drawing->device, wanted, POINTS_IN_PIXEL, &drawing->points, &drawing->points_target);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(drawing->device, (ID3D11Resource *)drawing->points, nullptr, &drawing->points_view);
    if (SUCCEEDED(result))
        result = create_depth(drawing, wanted);
    if (SUCCEEDED(result))
        result = create_glows(drawing, wanted);
    if (failed(result, "make a picture of this size", why))
        return false;
    drawing->width = width;
    drawing->height = height;
    return true;
}

static bool take_overlay(Drawing *drawing, const Overlay *overlay, size_t number, Reason *why)
{
    if (!overlay->picture || (drawing->overlays[number] && drawing->overlay_versions[number] == overlay->version))
        return true;
    RELEASE(drawing->overlays[number]);
    const Picture *picture = overlay->picture;
    D3D11_TEXTURE2D_DESC wanted = {
        .Width = (UINT)picture->width,
        .Height = (UINT)picture->height,
        .MipLevels = 1,
        .ArraySize = 1,
        .Format = DXGI_FORMAT_B8G8R8A8_UNORM_SRGB,
        .SampleDesc.Count = 1,
        .Usage = D3D11_USAGE_IMMUTABLE,
        .BindFlags = D3D11_BIND_SHADER_RESOURCE,
    };
    D3D11_SUBRESOURCE_DATA pixels = {.pSysMem = picture->pixels, .SysMemPitch = (UINT)picture->width * 4};
    ID3D11Texture2D *texture = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(drawing->device, &wanted, &pixels, &texture);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(
            drawing->device, (ID3D11Resource *)texture, nullptr, &drawing->overlays[number]);
    RELEASE(texture);
    drawing->overlay_versions[number] = overlay->version;
    return !failed(result, "take what is laid over the picture", why);
}

static bool take_backdrop(Drawing *drawing, const Texture *backdrop, Reason *why)
{
    if (drawing->backdrop_of == backdrop)
        return true;
    RELEASE(drawing->backdrop);
    drawing->backdrop_of = nullptr;
    if (failed(create_texture(drawing->device, backdrop, &drawing->backdrop), "take the stage", why))
        return false;
    drawing->backdrop_of = backdrop;
    return true;
}

// Puts the same list of every part one after the other into one buffer: Part has the list, and PartHead by the same name its length.
#define JOIN(drawing, character, list, total, bind, buffer) \
    join_lists(drawing, character, offsetof(Part, list), offsetof(PartHead, list), sizeof *((Part *)0)->list, total, bind, buffer)

static HRESULT join_lists(Drawing *drawing, const Character *character, size_t list, size_t count, size_t size, size_t total,
    UINT bind, ID3D11Buffer **buffer)
{
    if (total * size > UINT32_MAX)
        return E_OUTOFMEMORY;
    uint8_t *all = malloc(total * size), *next = all;
    if (!all)
        return E_OUTOFMEMORY;
    for (uint32_t i = 0; i < character->part_count; i++) {
        const uint8_t *part = (const uint8_t *)&character->parts[i];
        const void *from = *(const void *const *)(part + list);
        size_t bytes = *(const uint32_t *)((const uint8_t *)character->parts[i].head + count) * size;
        memcpy(next, from, bytes);
        next += bytes;
    }
    D3D11_BUFFER_DESC wanted = {.ByteWidth = (UINT)(total * size), .BindFlags = bind};
    D3D11_SUBRESOURCE_DATA content = {.pSysMem = all};
    HRESULT result = ID3D11Device_CreateBuffer(drawing->device, &wanted, &content, buffer);
    free(all);
    return result;
}

static HRESULT create_joints(ID3D11Device *device, OnCard *on_card)
{
    on_card->from_mesh = malloc(on_card->joint_count * sizeof *on_card->from_mesh);
    if (!on_card->from_mesh)
        return E_OUTOFMEMORY;
    D3D11_BUFFER_DESC wanted = {
        .ByteWidth = (UINT)(on_card->joint_count * sizeof(Matrix)),
        .BindFlags = D3D11_BIND_SHADER_RESOURCE,
        .MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED,
        .StructureByteStride = sizeof(Matrix),
    };
    HRESULT result = ID3D11Device_CreateBuffer(device, &wanted, nullptr, &on_card->joints);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)on_card->joints, nullptr, &on_card->joints_view);
    return result;
}

// How far each joint reaches, so that what surrounds them is known in any pose without moving every vertex.
static bool measure_reach(OnCard *on_card)
{
    float *next = on_card->reach = malloc((on_card->joint_count + 1) * sizeof *on_card->reach);
    for (uint32_t i = 0; next && i < on_card->character->part_count; i++) {
        const Part *part = &on_card->character->parts[i];
        for (uint32_t k = 0; k < part->head->joints; k++)
            next[k] = -1;
        for (uint32_t k = 0; part_is_seen(part, SEEN_IN_FIGHT | SEEN_CAT) && k < part->head->vertices; k++) {
            const Vertex *vertex = &part->vertices[k];
            for (int j = 0; j < 4; j++) {
                if (!vertex->weights[j])
                    continue;
                uint32_t joint = vertex->joints[j];
                Vector from_bone = moved(&part->joints[joint].from_mesh, vertex->position);
                next[joint] = fmaxf(next[joint], length_of(from_bone));
            }
        }
        next += part->head->joints;
    }
    return on_card->reach;
}

static OnCard *on_card_of(const Drawing *drawing, const Character *character)
{
    for (size_t i = 0; i < drawing->on_card_count; i++)
        if (drawing->on_card[i].character == character)
            return &drawing->on_card[i];
    return nullptr;
}

// Room for one more on the card, and among those seen. Null if there is none.
static OnCard *add_on_card(Drawing *drawing)
{
    size_t count = drawing->on_card_count + 1;
    OnCard *on_card = realloc(drawing->on_card, count * sizeof *on_card);
    if (on_card)
        drawing->on_card = on_card;
    OnCard **seen = on_card ? realloc(drawing->seen, count * sizeof *seen) : nullptr;
    if (!seen)
        return nullptr;
    drawing->seen = seen;
    on_card[count - 1] = (OnCard){};
    return &on_card[count - 1];  // counted once all of it is there
}

// The outfits of a character share most of their textures: the same bytes are on the card once.
static HRESULT take_texture(const Drawing *drawing, const Texture *texture, ID3D11ShaderResourceView **view)
{
    for (size_t i = 0; i < drawing->on_card_count; i++) {
        const OnCard *other = &drawing->on_card[i];
        for (uint32_t k = 0; k < other->character->texture_count; k++)
            if (other->character->textures[k].bytes == texture->bytes) {
                *view = other->textures[k];
                ID3D11ShaderResourceView_AddRef(*view);
                return S_OK;
            }
    }
    return create_texture(drawing->device, texture, view);
}

// Gives the graphics card what it needs of a character, once. It keeps that whether they are seen or not.
static bool take_character(Drawing *drawing, const Character *character, Reason *why)
{
    if (on_card_of(drawing, character))
        return true;
    OnCard *on_card = add_on_card(drawing);
    if (!on_card)
        return !failed(E_OUTOFMEMORY, "take the character", why);
    size_t vertices = 0, indices = 0, joints = 0, most = 0;
    for (uint32_t i = 0; i < character->part_count; i++) {
        vertices += character->parts[i].head->vertices;
        most = max(most, character->parts[i].head->vertices);
        indices += character->parts[i].head->indices;
        joints += character->parts[i].head->joints;
    }
    on_card->character = character;
    on_card->joint_count = (uint32_t)joints;
    on_card->textures = calloc((size_t)character->texture_count + 1, sizeof *on_card->textures);
    on_card->shifted = malloc(most * sizeof *on_card->shifted);
    HRESULT result = on_card->textures && on_card->shifted && measure_reach(on_card) ? S_OK : E_OUTOFMEMORY;
    for (uint32_t i = 0; SUCCEEDED(result) && i < character->texture_count; i++)
        result = take_texture(drawing, &character->textures[i], &on_card->textures[i]);
    if (SUCCEEDED(result))
        result = JOIN(drawing, character, vertices, vertices, D3D11_BIND_VERTEX_BUFFER, &on_card->vertices);
    if (SUCCEEDED(result))
        result = JOIN(drawing, character, indices, indices, D3D11_BIND_INDEX_BUFFER, &on_card->indices);
    if (SUCCEEDED(result))
        result = create_joints(drawing->device, on_card);
    if (failed(result, "take the character", why)) {
        let_go(on_card);
        return false;
    }
    drawing->on_card_count++;
    return true;
}

// Takes everybody in a frame, and finds who of them is seen.
static bool take_figures(Drawing *drawing, const Frame *frame, Reason *why)
{
    for (size_t i = 0; i < frame->figure_count; i++)
        if (!take_character(drawing, frame->figures[i].character, why))
            return false;
    drawing->seen_count = 0;
    for (size_t i = 0; i < frame->figure_count; i++) {
        const Figure *figure = &frame->figures[i];
        if (figure->hidden)
            continue;
        OnCard *on_card = on_card_of(drawing, figure->character);
        on_card->figure = figure;
        on_card->mark = 1 + (UINT)(drawing->seen_count % 255);  // that is as high as they go
        drawing->seen[drawing->seen_count++] = on_card;
    }
    return true;
}

// Takes the stage to a picture seen along forward, of so many metres either way and in depth, with the middle in its middle.
static Matrix to_picture(Vector middle, Vector forward, Vector up, float width)
{
    Vector right = normalized(cross(up, forward));
    up = cross(forward, right);
    float most = 2 / width;
    return (Matrix){{
        {right.x * most, right.y * most, right.z * most, -along(right, middle) * most},
        {up.x * most, up.y * most, up.z * most, -along(up, middle) * most},
        {forward.x / width, forward.y / width, forward.z / width, 0.5f - along(forward, middle) / width},
    }};
}

// Makes the box as large as it has to be for all of that figure to be in it too.
static void take_in(Vector *low, Vector *high, const OnCard *on_card)
{
    const Character *character = on_card->character;
    const float *reach = on_card->reach;
    for (uint32_t i = 0; i < character->part_count; i++) {
        const Part *part = &character->parts[i];
        bool there = part_is_there(part, on_card->figure->seen[i] > 0, on_card->figure->places, on_card->figure->too);
        for (uint32_t k = 0; k < part->head->joints; k++, reach++) {
            if (*reach < 0 || !there)
                continue;
            const Matrix *bone = &on_card->figure->places[part->joints[k].bone];
            float largest = 0;  // that the bone makes a length
            for (int axis = 0; axis < 3; axis++)
                largest = fmaxf(largest, hypotf(hypotf(bone->row[0][axis], bone->row[1][axis]), bone->row[2][axis]));
            Vector place = {bone->row[0][3], bone->row[1][3], bone->row[2][3]};
            if (!largest)  // it is not there now
                continue;
            float most = *reach * largest;
            *low = (Vector){fminf(low->x, place.x - most), fminf(low->y, place.y - most), fminf(low->z, place.z - most)};
            *high = (Vector){fmaxf(high->x, place.x + most), fmaxf(high->y, place.y + most), fmaxf(high->z, place.z + most)};
        }
    }
}

// Sets the two pictures for the shadows about all who are seen, where they are now.
static void surround(Constants *constants, const Drawing *drawing)
{
    Vector low = {INFINITY, INFINITY, INFINITY}, high = {-INFINITY, -INFINITY, -INFINITY};
    for (size_t i = 0; i < drawing->seen_count; i++)
        take_in(&low, &high, drawing->seen[i]);
    Vector size = from_to(low, high), middle = scaled(sum(low, high), 0.5f);
    // In steps, or the edges of the shadows would crawl as they move; and with room for how far they spread.
    float width = ceilf((length_of(size) + 0.4f) * 4) / 4;
    constants->shadow_width = width;
    constants->to_shadow = to_picture(middle, scaled(constants->to_light, -1), (Vector){0, 1, 0}, width);
    constants->to_below = to_picture((Vector){middle.x, width / 2, middle.z}, (Vector){0, 1, 0}, (Vector){0, 0, 1}, width);
}

static Constants constants_of(const Frame *frame)
{
    const Sight *sight = &frame->sight;
    Eye eye = eye_of(sight);
    float half_height = tanf(sight->height_of_view / 2);
    return (Constants){
        .eye = sight->position,
        .bare = frame->bare,
        .backdrop_seen = frame->backdrop_seen,
        .ground_hides = frame->ground_hides,
        .forward = eye.ahead,
        .to_right = scaled(eye.right, half_height * (float)frame->width / (float)frame->height),
        .to_top = scaled(eye.up, half_height),
        .to_light = light_seen_from(sight, frame->light_on_stage),
        .shadow_width = 1,
        .middle = frame->middle,
        .marks = frame->marks,
    };
}

static void fill(Drawing *drawing, ID3D11Buffer *buffer, const void *values)
{
    ID3D11DeviceContext_UpdateSubresource(drawing->context, (ID3D11Resource *)buffer, 0, nullptr, values, 0, 0);
}

// In what order figures are drawn: all of them in each pass, before the next begins.
typedef enum Pass {
    PASS_SHADOW,        // how far it is, as the light sees it or from below
    PASS_DEPTH,         // what hides what is behind it
    PASS_FACE,          // the face, with a mark where bangs let it through,
    PASS_EYES,          // and what lies in its eyes
    PASS_FADING_DEPTH,  // only then bangs and all that fades, so that all of the depth is known
    PASS_COLOURS,         // when the rest is drawn,
    PASS_FADING,          // and what fades: where nothing shows through it,
    PASS_FADING_THROUGH,  // and where something does
    PASS_LINES,      // the outlines of all that has the game's look
    PASS_LAID_OVER,  // what else hides nothing
} Pass;

static bool belongs_to(const Material *material, Pass pass)
{
    bool face = material->look == LOOK_FACE || material->look == LOOK_EYES;
    switch (pass) {
    case PASS_SHADOW:
        return !material->laid_over;
    case PASS_DEPTH:
        return !material->laid_over && !material->fades;
    case PASS_FACE:
        return !material->laid_over && face;
    case PASS_COLOURS:
        return !material->laid_over && !face && !material->fades;
    case PASS_EYES:
        return material->laid_over && face;
    case PASS_LAID_OVER:
        return material->laid_over && !face;
    case PASS_LINES:
        return !material->laid_over && material->look != LOOK_AS_PAINTED && material->line_width > 0;
    default:
        return material->fades;
    }
}

// Be it the one that comes or that in their own model.
static bool is_of_cat(const Figure *figure, const Part *part) { return figure->is_cat || part->head->shown == PART_CAT; }

// How much of a part is not drawn in that pass, from 0 to 1.
static float left_out(const Figure *figure, const Part *part, Pass pass)
{
    float seen = figure->seen[part - figure->character->parts];
    bool close = pass != PASS_SHADOW && is_of_cat(figure, part);
    return 1 - seen * (1 - figure->faded) * (1 - (close ? figure->cat_left_out : 0));
}

static void give_material(Drawing *drawing, const OnCard *on_card, const Material *material, uint32_t first_joint, bool shows_through, float faded, bool of_cat)
{
    MaterialConstants values = {
        .first_joint = first_joint,
        .skin = material->skin,
        .glows = material->glows,
        .matcaps_painted = material->matcaps_painted,
        .bumps = material->bumps,
        .metallic = material->metallic,
        .glossiness = material->glossiness,
        .highlights = material->highlights,
        .line_width = material->line_width,
        .line_back = material->line_back,
        .shows_through = shows_through,
        .faded = faded,
        .of_cat = of_cat,
    };
    memcpy(values.colour, material->colour, sizeof values.colour);
    memcpy(values.piece, material->piece, sizeof values.piece);
    memcpy(values.nose_line, material->nose_line, sizeof values.nose_line);
    if (material->look != LOOK_AS_PAINTED)
        memcpy(values.stuffs, material->stuffs, sizeof values.stuffs);

    // As figure.hlsl has them: t0, t2 to t4, and t5 to t9.
    ID3D11ShaderResourceView *const *textures = on_card->textures;
    ID3D11DeviceContext_PSSetShaderResources(
        drawing->context, 0, 1, material->texture < 0 ? &drawing->white : &textures[material->texture]);
    if (material->look == LOOK_DRAWN) {
        ID3D11ShaderResourceView *more[3 + STUFFS] = {
            textures[material->normals], textures[material->made_of], textures[material->finish]};
        for (int i = 0; i < STUFFS; i++) {
            more[3 + i] = material->matcaps[i] < 0 ? drawing->white : textures[material->matcaps[i]];
            if (material->matcaps[i] < 0)
                values.stuffs[i].matcap_opacity = 0;
        }
        ID3D11DeviceContext_PSSetShaderResources(drawing->context, 2, ARRAYSIZE(more), more);
        if (material->shines_where >= 0) {
            memcpy(values.shines, material->shines, sizeof values.shines);
            ID3D11DeviceContext_PSSetShaderResources(drawing->context, kShinesSlot, 1, &textures[material->shines_where]);
        }
        values.edge_is_own = material->edge_is_own;
        memcpy(values.edge, material->edge, sizeof values.edge);
    } else if (material->look != LOOK_AS_PAINTED) {
        ID3D11ShaderResourceView *more[] = {
            textures[material->face_map], material->look == LOOK_EYES ? textures[material->eye_colours] : drawing->white};
        ID3D11DeviceContext_PSSetShaderResources(drawing->context, kFaceSlot, ARRAYSIZE(more), more);
    }
    fill(drawing, drawing->material, &values);
}

static ID3D11PixelShader *shader_of(const Drawing *drawing, const Material *material, bool line)
{
    switch (material->look) {
    case LOOK_DRAWN:
        return line ? drawing->line_ps : drawing->drawn_ps;
    case LOOK_FACE:
        return line ? drawing->face_line_ps : drawing->face_ps;
    case LOOK_EYES:
        return line ? drawing->face_line_ps : drawing->eyes_ps;
    default:
        return drawing->painted_ps;
    }
}

static void draw_section(Drawing *drawing, const OnCard *on_card, Pass pass, const Part *part, const Section *section, uint32_t first_vertex,
    uint32_t first_index, uint32_t first_joint)
{
    ID3D11DeviceContext *context = drawing->context;
    const Material *material = &on_card->character->materials[section->material];
    bool lines = pass == PASS_LINES;
    float faded = left_out(on_card->figure, part, pass);
    give_material(drawing, on_card, material, first_joint, pass == PASS_FADING_THROUGH, faded, is_of_cat(on_card->figure, part));
    ID3D11DeviceContext_RSSetState(
        context, pass == PASS_SHADOW ? drawing->for_shadows : lines ? drawing->from_behind : material->both_sides ? drawing->from_both_sides : nullptr);
    bool depth_alone = pass == PASS_SHADOW || pass == PASS_DEPTH || pass == PASS_FADING_DEPTH;
    ID3D11PixelShader *of_depth = faded > 0 ? drawing->depth_ps : nullptr;
    ID3D11DeviceContext_PSSetShader(context, depth_alone ? of_depth : shader_of(drawing, material, lines), nullptr, 0);
    if (pass == PASS_FACE)
        ID3D11DeviceContext_OMSetDepthStencilState(context, drawing->marking, material->shows_through ? on_card->mark : 0);
    ID3D11DeviceContext_DrawIndexed(context, section->count, first_index + section->first, (INT)first_vertex);
}

// Tells the shaders of the head that a part belongs to.
static void give_head(Drawing *drawing, const Figure *figure, const PartHead *part)
{
    Head head = {};
    if (part->head != NO_BONE) {
        const Matrix *bone = &figure->places[part->head];
        Vector place = head.place = moved(bone, (Vector){});
        head.faces = normalized(from_to(place, moved(bone, part->faces)));
        head.left = normalized(cross(head.faces, from_to(place, moved(bone, part->top))));
        head.top = cross(head.left, head.faces);
    }
    fill(drawing, drawing->head, &head);
}

// What is drawn from here on is of that figure.
static void turn_to(Drawing *drawing, const OnCard *on_card)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_IASetVertexBuffers(context, 0, 1, &on_card->vertices, &(UINT){sizeof(Vertex)}, &(UINT){0});
    ID3D11DeviceContext_IASetIndexBuffer(context, on_card->indices, DXGI_FORMAT_R32_UINT, 0);
    ID3D11DeviceContext_VSSetShaderResources(context, 1, 1, &on_card->joints_view);
}

static void draw_sections(Drawing *drawing, const OnCard *on_card, Pass pass)
{
    const Character *character = on_card->character;
    turn_to(drawing, on_card);
    uint32_t first_vertex = 0, first_index = 0, first_joint = 0;
    for (uint32_t i = 0; i < character->part_count; i++) {
        const Part *part = &character->parts[i];
        uint32_t too = on_card->figure->too;
        bool there = part_is_there(part, on_card->figure->seen[i] > 0, on_card->figure->places, too);
        if (there)
            give_head(drawing, on_card->figure, part->head);
        for (uint32_t k = 0; k < part->head->sections; k++) {
            const Section *section = &part->sections[k];
            if (there && section_is_seen(part, section, too) && belongs_to(&character->materials[section->material], pass))
                draw_section(drawing, on_card, pass, part, section, first_vertex, first_index, first_joint);
        }
        first_vertex += part->head->vertices;
        first_index += part->head->indices;
        first_joint += part->head->joints;
    }
}

// Those parts that have shapes are given to the graphics card anew for each picture. They are few and small: faces.
static void shift_vertices(Drawing *drawing, const OnCard *on_card)
{
    const Figure *figure = on_card->figure;
    UINT first = 0;  // byte of the part
    for (uint32_t i = 0; i < figure->character->part_count; i++) {
        UINT size = figure->character->parts[i].head->vertices * (UINT)sizeof(Vertex);
        if (size && part_has_shapes(figure->character, i)) {
            shifted_vertices(figure->character, i, figure->shapes, on_card->shifted);
            D3D11_BOX where = {.left = first, .right = first + size, .bottom = 1, .back = 1};
            ID3D11DeviceContext_UpdateSubresource(
                drawing->context, (ID3D11Resource *)on_card->vertices, 0, &where, on_card->shifted, 0, 0);
        }
        first += size;
    }
}

// Where hair shades the face, as seen from straight before it: drawn once, it is the same from wherever she is looked at. All heads of
// a figure that are seen share it, each with its own hair in the middle; and the next figure has it anew.
static void draw_hair_shade(Drawing *drawing, const OnCard *on_card)
{
    const Figure *figure = on_card->figure;
    const D3D11_VIEWPORT of_shade = {0, 0, HAIR_SHADE_CELLS, HAIR_SHADE_CELLS, 0, 1};
    const D3D11_VIEWPORT of_picture = {0, 0, (float)drawing->width, (float)drawing->height, 0, 1};
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_ClearRenderTargetView(context, drawing->hair_shade_target, (float[4]){});
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->hair_shade_target, nullptr);
    ID3D11DeviceContext_RSSetViewports(context, 1, &of_shade);
    ID3D11DeviceContext_RSSetState(context, drawing->from_both_sides);
    ID3D11DeviceContext_VSSetShader(context, drawing->hair_shade_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetShader(context, drawing->hair_shade_ps, nullptr, 0);
    turn_to(drawing, on_card);
    uint32_t first_vertex = 0, first_index = 0, first_joint = 0;
    for (uint32_t i = 0; i < figure->character->part_count; i++) {
        const Part *part = &figure->character->parts[i];
        for (uint32_t k = 0; k < part->head->sections; k++) {
            const Section *section = &part->sections[k];
            if (section->material != SHADES_FACE || part->head->shown != PART_SHOWN || part->head->head == NO_BONE)
                continue;
            give_head(drawing, figure, part->head);
            fill(drawing, drawing->material, &(MaterialConstants){.first_joint = first_joint});
            ID3D11DeviceContext_DrawIndexed(context, section->count, first_index + section->first, (INT)first_vertex);
        }
        first_vertex += part->head->vertices;
        first_index += part->head->indices;
        first_joint += part->head->joints;
    }
    ID3D11DeviceContext_RSSetViewports(context, 1, &of_picture);
    ID3D11DeviceContext_OMSetRenderTargets(context, 0, nullptr, nullptr);
    ID3D11DeviceContext_PSSetShaderResources(context, kHairShadeSlot, 1, &drawing->hair_shade);
}

static void draw_depth(Drawing *drawing, OnCard *const *seen, size_t count, Pass pass)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_PSSetShaderResources(context, kDepthSlot, 1, &(ID3D11ShaderResourceView *){nullptr});
    ID3D11DeviceContext_OMSetRenderTargets(context, 0, nullptr, drawing->depth);
    ID3D11DeviceContext_OMSetDepthStencilState(context, nullptr, 0);
    ID3D11DeviceContext_VSSetShader(context, drawing->figure_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetShader(context, nullptr, nullptr, 0);
    for (size_t i = 0; i < count; i++)
        draw_sections(drawing, seen[i], pass);
}

// Colours that are hidden by what is nearer but hide nothing themselves, and can read the depth. marked: what the state is to ask for.
static void draw_colours(
    Drawing *drawing, const OnCard *on_card, Pass pass, ID3D11DepthStencilState *state, UINT marked, ID3D11BlendState *blend)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, drawing->depth_to_read);
    ID3D11DeviceContext_OMSetDepthStencilState(context, state, marked);
    ID3D11DeviceContext_OMSetBlendState(context, blend, nullptr, 0xffffffff);
    ID3D11DeviceContext_PSSetShaderResources(context, kDepthSlot, 1, &drawing->depth_view);
    ID3D11DeviceContext_VSSetShader(context, drawing->figure_vs, nullptr, 0);
    draw_sections(drawing, on_card, pass);
    ID3D11DeviceContext_OMSetBlendState(context, nullptr, nullptr, 0xffffffff);
}

static void draw_lines(Drawing *drawing, OnCard *const *seen, size_t count)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_PSSetShaderResources(context, kDepthSlot, 1, &(ID3D11ShaderResourceView *){nullptr});
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, drawing->depth);
    ID3D11DeviceContext_OMSetDepthStencilState(context, nullptr, 0);
    ID3D11DeviceContext_VSSetShader(context, drawing->line_vs, nullptr, 0);
    for (size_t i = 0; i < count; i++)
        draw_sections(drawing, seen[i], PASS_LINES);
}

// Puts a figure on the graphics card as it is now.
static void pose_figure(Drawing *drawing, const OnCard *on_card)
{
    const Figure *figure = on_card->figure;
    Matrix *next = on_card->from_mesh;
    for (uint32_t i = 0; i < figure->character->part_count; i++) {
        const Part *part = &figure->character->parts[i];
        for (uint32_t k = 0; k < part->head->joints; k++)
            *next++ = combined(&figure->places[part->joints[k].bone], &part->joints[k].from_mesh);
    }
    fill(drawing, on_card->joints, on_card->from_mesh);
    shift_vertices(drawing, on_card);
}

static void draw_shadow(Drawing *drawing, const Shadow *shadow, const Matrix *to)
{
    ID3D11DeviceContext *context = drawing->context;
    D3D11_VIEWPORT all = {0, 0, (float)shadow->size, (float)shadow->size, 0, 1};
    fill(drawing, drawing->to_picture, to);
    ID3D11DeviceContext_RSSetViewports(context, 1, &all);
    ID3D11DeviceContext_OMSetRenderTargets(context, 0, nullptr, shadow->target);
    for (size_t i = 0; i < drawing->seen_count; i++)
        draw_sections(drawing, drawing->seen[i], PASS_SHADOW);
}

// What the vertices of all figures go through.
static void set_vertices(Drawing *drawing)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_IASetInputLayout(context, drawing->vertex_layout);
    ID3D11DeviceContext_VSSetConstantBuffers(context, 0, 1, &drawing->constants);
    ID3D11DeviceContext_VSSetConstantBuffers(context, 2, 1, &drawing->material);
    ID3D11DeviceContext_VSSetConstantBuffers(context, kHeadSlot, 1, &drawing->head);
}

// Draws both pictures for the shadows; with nobody seen they are empty.
static void draw_shadows(Drawing *drawing, const Constants *constants)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_ClearDepthStencilView(context, drawing->from_light.target, D3D11_CLEAR_DEPTH, 1, 0);
    ID3D11DeviceContext_ClearDepthStencilView(context, drawing->from_below.target, D3D11_CLEAR_DEPTH, 1, 0);
    if (drawing->seen_count) {
        set_vertices(drawing);
        ID3D11DeviceContext_VSSetShader(context, drawing->shadow_vs, nullptr, 0);
        ID3D11DeviceContext_VSSetConstantBuffers(context, 3, 1, &drawing->to_picture);
        ID3D11DeviceContext_PSSetConstantBuffers(context, 2, 1, &drawing->material);
        draw_shadow(drawing, &drawing->from_light, &constants->to_shadow);
        draw_shadow(drawing, &drawing->from_below, &constants->to_below);
    }
}

static void draw_together(Drawing *drawing, OnCard *const *seen, size_t count)
{
    draw_depth(drawing, seen, count, PASS_DEPTH);
    for (size_t i = 0; i < count; i++) {
        draw_hair_shade(drawing, seen[i]);
        draw_colours(drawing, seen[i], PASS_FACE, drawing->marking, 0, nullptr);
        draw_colours(drawing, seen[i], PASS_EYES, drawing->behind_nothing, 0, drawing->laid_over);
    }
    draw_depth(drawing, seen, count, PASS_FADING_DEPTH);
    for (size_t i = 0; i < count; i++) {
        draw_colours(drawing, seen[i], PASS_COLOURS, drawing->behind_nothing, 0, nullptr);
        draw_colours(drawing, seen[i], PASS_FADING, drawing->where_unmarked, seen[i]->mark, nullptr);
        draw_colours(drawing, seen[i], PASS_FADING_THROUGH, drawing->where_marked, seen[i]->mark, drawing->laid_over);
    }
    draw_lines(drawing, seen, count);
    for (size_t i = 0; i < count; i++)
        draw_colours(drawing, seen[i], PASS_LAID_OVER, drawing->behind_nothing, 0, drawing->laid_over);
}

// Each after-image goes onto the graphics card in the place of who left it, once they are drawn: so it takes no room there of its own.
static void draw_figures(Drawing *drawing, const Frame *frame)
{
    ID3D11DeviceContext *context = drawing->context;
    ID3D11DeviceContext_ClearDepthStencilView(context, drawing->depth, D3D11_CLEAR_DEPTH | D3D11_CLEAR_STENCIL, 1, 0);
    set_vertices(drawing);
    ID3D11SamplerState *samplers[] = {drawing->smooth, drawing->bounded};
    ID3D11DeviceContext_PSSetConstantBuffers(context, 2, 1, &drawing->material);
    ID3D11DeviceContext_PSSetConstantBuffers(context, kHeadSlot, 1, &drawing->head);
    ID3D11DeviceContext_PSSetSamplers(context, 0, ARRAYSIZE(samplers), samplers);

    draw_together(drawing, drawing->seen, drawing->seen_count);
    for (size_t i = 0; i < frame->after_image_count; i++) {
        OnCard *on_card = on_card_of(drawing, frame->after_images[i].character);
        on_card->figure = &frame->after_images[i];
        pose_figure(drawing, on_card);
        draw_together(drawing, &on_card, 1);
    }
    ID3D11DeviceContext_RSSetState(context, drawing->within_bounds);
    ID3D11DeviceContext_VSSetShader(context, drawing->full_vs, nullptr, 0);
}

// Draws one picture over all of another: target is as large as that, and a blend says what becomes of what is there.
static void draw_over(Drawing *drawing, ID3D11PixelShader *how, ID3D11ShaderResourceView *from, ID3D11RenderTargetView *to, int width,
    int height, ID3D11BlendState *blend)
{
    ID3D11DeviceContext *context = drawing->context;
    D3D11_VIEWPORT view = {0, 0, (float)width, (float)height, 0, 1};
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &(ID3D11ShaderResourceView *){nullptr});
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &to, nullptr);
    ID3D11DeviceContext_OMSetBlendState(context, blend, nullptr, 0xffffffff);
    ID3D11DeviceContext_PSSetShader(context, how, nullptr, 0);
    ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &from);
    ID3D11DeviceContext_Draw(context, 3, 0);
}

static void draw_glow(Drawing *drawing)
{
    const Glow *glows = drawing->glows;
    int count = drawing->glow_count;
    ID3D11DeviceContext_PSSetSamplers(drawing->context, 1, 1, &drawing->bounded);
    for (int i = 0; i < count; i++)
        draw_over(drawing, i ? drawing->smaller_ps : drawing->gather_ps, i ? glows[i - 1].view : drawing->picture_view, glows[i].target,
            glows[i].width, glows[i].height, nullptr);
    for (int i = count - 2; i >= 0; i--)
        draw_over(drawing, drawing->larger_ps, glows[i + 1].view, glows[i].target, glows[i].width, glows[i].height, drawing->added);
    if (count)
        draw_over(drawing, drawing->glow_ps, glows[0].view, drawing->picture_target, drawing->width, drawing->height, drawing->brightened);
    ID3D11DeviceContext_PSSetShaderResources(drawing->context, 0, 1, &(ID3D11ShaderResourceView *){nullptr});
}

// For what is laid over the whole picture, or a part of it.
static void set_up(Drawing *drawing, const Frame *frame)
{
    ID3D11DeviceContext *context = drawing->context;
    D3D11_VIEWPORT view = {0, 0, (float)frame->width, (float)frame->height, 0, 1};
    D3D11_RECT everywhere = {0, 0, frame->width, frame->height};
    ID3D11Buffer *buffers[] = {drawing->constants, drawing->place};
    ID3D11DeviceContext_RSSetState(context, drawing->within_bounds);
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_RSSetScissorRects(context, 1, &everywhere);
    ID3D11DeviceContext_VSSetShader(context, drawing->full_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(context, 0, 2, buffers);
}

// They are laid over all that stands there, and what glows of that goes on glowing.
static bool draw_effects(Drawing *drawing, const Frame *frame, Reason *why)
{
    Canvas canvas = {.device = drawing->device, .context = drawing->context, .width = frame->width, .height = frame->height, .points = POINTS_IN_PIXEL,
        .picture = drawing->picture_target, .before = drawing->points_view, .depth = drawing->depth_view, .hides = drawing->depth,
        .nearest = 0.02f, .furthest = 100};  // as figure.hlsl has them
    bool drawn;
    if (!effects_draw(&drawing->effects, &canvas, frame, &drawn, why))
        return false;
    if (drawn)
        set_up(drawing, frame);
    return true;
}

bool drawing_draw(Drawing *drawing, const Frame *frame, Reason *why)
{
    if (!fit_picture(drawing, frame->width, frame->height, why) ||
        !take_figures(drawing, frame, why) ||
        (frame->backdrop && !take_backdrop(drawing, frame->backdrop, why)))
        return false;
    for (size_t i = 0; i < MOST_OVERLAYS; i++)
        if (!take_overlay(drawing, &frame->overlays[i], i, why))
            return false;

    ID3D11DeviceContext *context = drawing->context;
    Constants constants = constants_of(frame);
    for (size_t i = 0; i < drawing->seen_count; i++)
        pose_figure(drawing, drawing->seen[i]);
    if (drawing->seen_count)
        surround(&constants, drawing);
    fill(drawing, drawing->constants, &constants);

    ID3D11DeviceContext_ClearState(context);
    ID3D11DeviceContext_IASetPrimitiveTopology(context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    draw_shadows(drawing, &constants);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, nullptr);
    set_up(drawing, frame);

    ID3D11ShaderResourceView *shadows[] = {drawing->from_light.view, drawing->from_below.view};
    ID3D11DeviceContext_PSSetShaderResources(context, kShadowSlot, ARRAYSIZE(shadows), shadows);
    ID3D11SamplerState *for_shadows[] = {drawing->nearer, drawing->between};
    ID3D11DeviceContext_PSSetSamplers(context, 2, ARRAYSIZE(for_shadows), for_shadows);

    if (frame->backdrop) {
        ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &drawing->backdrop);
        ID3D11DeviceContext_PSSetSamplers(context, 1, 1, &drawing->bounded);
    }
    ID3D11DeviceContext_PSSetShader(context, frame->backdrop ? drawing->backdrop_ps : drawing->stage_ps, nullptr, 0);
    ID3D11DeviceContext_Draw(context, 3, 0);

    if (drawing->seen_count)
        draw_figures(drawing, frame);

    ID3D11DeviceContext_ResolveSubresource(
        context, (ID3D11Resource *)drawing->picture, 0, (ID3D11Resource *)drawing->points, 0, kColourFormat);
    if (!draw_effects(drawing, frame, why))
        return false;
    if (!frame->without_glow)
        draw_glow(drawing);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->picture_target, nullptr);

    for (size_t i = 0; i < MOST_OVERLAYS; i++) {
        const Overlay *overlay = &frame->overlays[i];
        if (!overlay->picture)
            continue;
        Place place = {.left = overlay->left, .top = overlay->top};
        fill(drawing, drawing->place, &place);
        D3D11_RECT covered = {
            max(overlay->left, 0),
            max(overlay->top, 0),
            min(overlay->left + overlay->picture->width, frame->width),
            min(overlay->top + overlay->picture->height, frame->height),
        };
        ID3D11DeviceContext_RSSetScissorRects(context, 1, &covered);
        ID3D11DeviceContext_OMSetBlendState(context, drawing->laid_over, nullptr, 0xffffffff);
        ID3D11DeviceContext_PSSetShader(context, drawing->overlay_ps, nullptr, 0);
        ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &drawing->overlays[i]);
        ID3D11DeviceContext_Draw(context, 3, 0);
    }
    return true;
}

bool drawing_show(Drawing *drawing, bool *seen, Reason *why)
{
    ID3D11DeviceContext_ClearState(drawing->context);
    if (drawing->shown_width != drawing->width || drawing->shown_height != drawing->height) {
        HRESULT result = IDXGISwapChain1_ResizeBuffers(
            drawing->swap_chain, 0, (UINT)drawing->width, (UINT)drawing->height, DXGI_FORMAT_UNKNOWN, 0);
        if (failed(result, "follow the size of the window", why))
            return false;
        drawing->shown_width = drawing->width;
        drawing->shown_height = drawing->height;
    }
    ID3D11Texture2D *back = nullptr;
    HRESULT result = IDXGISwapChain1_GetBuffer(drawing->swap_chain, 0, &IID_ID3D11Texture2D, (void **)&back);
    if (failed(result, "reach the window", why))
        return false;
    ID3D11DeviceContext_CopyResource(drawing->context, (ID3D11Resource *)back, (ID3D11Resource *)drawing->picture);
    RELEASE(back);
    result = IDXGISwapChain1_Present(drawing->swap_chain, 1, 0);
    *seen = result != DXGI_STATUS_OCCLUDED;
    return !failed(result, "show the picture", why);
}

bool drawing_read(Drawing *drawing, Picture *picture, Reason *why)
{
    D3D11_TEXTURE2D_DESC wanted;
    ID3D11Texture2D_GetDesc(drawing->picture, &wanted);
    wanted.Usage = D3D11_USAGE_STAGING;
    wanted.BindFlags = 0;
    wanted.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    ID3D11Texture2D *copy = nullptr;
    D3D11_MAPPED_SUBRESOURCE mapped;
    HRESULT result = ID3D11Device_CreateTexture2D(drawing->device, &wanted, nullptr, &copy);
    if (SUCCEEDED(result)) {
        ID3D11DeviceContext_CopyResource(drawing->context, (ID3D11Resource *)copy, (ID3D11Resource *)drawing->picture);
        result = ID3D11DeviceContext_Map(drawing->context, (ID3D11Resource *)copy, 0, D3D11_MAP_READ, 0, &mapped);
    }
    if (SUCCEEDED(result)) {
        *picture = picture_create(drawing->width, drawing->height);
        if (!picture->pixels)
            result = E_OUTOFMEMORY;
        size_t row = (size_t)drawing->width * 4;
        for (size_t y = 0; picture->pixels && y < (size_t)drawing->height; y++)
            memcpy(picture->pixels + y * row, (const BYTE *)mapped.pData + y * mapped.RowPitch, row);
        ID3D11DeviceContext_Unmap(drawing->context, (ID3D11Resource *)copy, 0);
    }
    RELEASE(copy);
    return !failed(result, "read the picture back", why);
}

bool drawing_is_on_processor(const Drawing *drawing) { return drawing->on_processor; }

size_t drawing_taken(const Drawing *drawing, const Character **characters, size_t room)
{
    for (size_t i = 0; i < drawing->on_card_count && i < room; i++)
        characters[i] = drawing->on_card[i].character;
    return drawing->on_card_count;
}

int drawing_refused(const Drawing *drawing, const Reason **why) { return effects_refused(drawing->effects, why); }
