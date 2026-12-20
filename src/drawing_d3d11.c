// Drawing with Direct3D 11. Everything is drawn into a picture of our own, which is then shown in the window or read back:
// so what is saved is what is seen.
#define COBJMACROS
#include "drawing.h"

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
static const BYTE kLinePs[] = {
#embed "line_ps.cso"
};
static const BYTE kOverlayPs[] = {
#embed "overlay_ps.cso"
};

// As the shaders have them, in view.hlsl: each vector begins a row of four.
typedef struct Constants {
    Vector eye;
    float gap1;
    Vector forward;
    float gap2;
    Vector to_right;
    float gap3;
    Vector to_top;
    float gap4;
} Constants;

typedef struct Place {
    int left, top, gap[2];
} Place;

// In figure.hlsl.
typedef struct MaterialConstants {
    float colour[4], piece[4];
    uint32_t first_joint;  // of the part, among all joints
    uint32_t skin, glows, matcaps_painted;
    float bumps, metallic, glossiness, highlights, line_width, line_back, gap[2];
    Stuff stuffs[STUFFS];
} MaterialConstants;
static_assert(sizeof(MaterialConstants) % 16 == 0 && offsetof(MaterialConstants, stuffs) % 16 == 0 && sizeof(Stuff) % 16 == 0);

// What the graphics card has of a character.
typedef struct OnCard {
    const Character *character;
    ID3D11Buffer *vertices, *indices, *joints;  // of all parts, one after the other
    ID3D11ShaderResourceView *joints_view;
    ID3D11ShaderResourceView **textures;
    Matrix *from_mesh;  // what goes into joints
    Vertex *shifted;    // room for the vertices of any one part, on their way into vertices
    uint32_t joint_count;
} OnCard;

static const DXGI_FORMAT kColourFormat = DXGI_FORMAT_B8G8R8A8_UNORM_SRGB;
static const UINT kDepthSlot = 10;  // where figure.hlsl has depths
static const DXGI_FORMAT kDepthFormat = DXGI_FORMAT_D32_FLOAT;
enum { POINTS_IN_PIXEL = 4 };  // at which each pixel is drawn, so that edges are smooth

struct Drawing {
    bool on_processor;
    ID3D11Device *device;
    ID3D11DeviceContext *context;
    ID3D11VertexShader *full_vs, *figure_vs, *line_vs;
    ID3D11PixelShader *stage_ps, *painted_ps, *drawn_ps, *line_ps, *overlay_ps;
    ID3D11InputLayout *vertex_layout;
    ID3D11Buffer *constants, *place, *material;
    ID3D11SamplerState *smooth, *bounded;  // the second does not go round at a texture's edge
    ID3D11ShaderResourceView *white;         // for what has no texture
    ID3D11RasterizerState *from_both_sides;  // also what is seen from behind
    ID3D11RasterizerState *from_behind;      // only that
    ID3D11DepthStencilState *behind_nothing; // hidden by what is before it, and hides nothing itself
    ID3D11RasterizerState *within_bounds;  // draws only within the scissor rectangle
    ID3D11BlendState *laid_over;

    int width, height;  // of the picture that was drawn last
    ID3D11Texture2D *picture;
    ID3D11RenderTargetView *picture_target;
    ID3D11Texture2D *points;  // the picture before the points of each pixel are made one
    ID3D11RenderTargetView *points_target;
    ID3D11DepthStencilView *depth, *depth_to_read;  // both of the points; the second lets it be read while it hides things
    ID3D11ShaderResourceView *depth_view;

    OnCard on_card;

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

static bool create_what_draws(Drawing *drawing, Reason *why)
{
    ID3D11Device *device = drawing->device;
    HRESULT result = ID3D11Device_CreateVertexShader(device, kFullVs, sizeof kFullVs, nullptr, &drawing->full_vs);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kStagePs, sizeof kStagePs, nullptr, &drawing->stage_ps);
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
    RELEASE(on_card->joints_view);
    RELEASE(on_card->joints);
    RELEASE(on_card->indices);
    RELEASE(on_card->vertices);
    *on_card = (OnCard){};
}

static void let_go_of_picture(Drawing *drawing)
{
    RELEASE(drawing->depth_view);
    RELEASE(drawing->depth_to_read);
    RELEASE(drawing->depth);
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
    let_go(&drawing->on_card);
    let_go_of_picture(drawing);
    RELEASE(drawing->behind_nothing);
    RELEASE(drawing->from_behind);
    RELEASE(drawing->from_both_sides);
    RELEASE(drawing->white);
    RELEASE(drawing->bounded);
    RELEASE(drawing->smooth);
    RELEASE(drawing->material);
    RELEASE(drawing->vertex_layout);
    RELEASE(drawing->line_ps);
    RELEASE(drawing->drawn_ps);
    RELEASE(drawing->painted_ps);
    RELEASE(drawing->line_vs);
    RELEASE(drawing->figure_vs);
    RELEASE(drawing->laid_over);
    RELEASE(drawing->within_bounds);
    RELEASE(drawing->place);
    RELEASE(drawing->constants);
    RELEASE(drawing->overlay_ps);
    RELEASE(drawing->stage_ps);
    RELEASE(drawing->full_vs);
    RELEASE(drawing->context);
    RELEASE(drawing->device);
    free(drawing);
}

static HRESULT create_target(
    ID3D11Device *device, D3D11_TEXTURE2D_DESC wanted, UINT points, ID3D11Texture2D **texture, ID3D11RenderTargetView **target)
{
    wanted.Format = kColourFormat;
    wanted.SampleDesc.Count = points;
    wanted.BindFlags = D3D11_BIND_RENDER_TARGET;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, nullptr, texture);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)*texture, nullptr, target);
    return result;
}

static HRESULT create_depth(Drawing *drawing, D3D11_TEXTURE2D_DESC wanted)
{
    ID3D11Device *device = drawing->device;
    wanted.Format = DXGI_FORMAT_R32_TYPELESS;
    wanted.SampleDesc.Count = POINTS_IN_PIXEL;
    wanted.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE;
    D3D11_DEPTH_STENCIL_VIEW_DESC hides = {.Format = kDepthFormat, .ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2DMS};
    D3D11_SHADER_RESOURCE_VIEW_DESC is_read = {.Format = DXGI_FORMAT_R32_FLOAT, .ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2DMS};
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

static bool fit_picture(Drawing *drawing, int width, int height, Reason *why)
{
    if (drawing->depth_view && drawing->width == width && drawing->height == height)
        return true;
    let_go_of_picture(drawing);
    D3D11_TEXTURE2D_DESC wanted = {.Width = (UINT)width, .Height = (UINT)height, .MipLevels = 1, .ArraySize = 1};
    HRESULT result = create_target(drawing->device, wanted, 1, &drawing->picture, &drawing->picture_target);
    if (SUCCEEDED(result))
        result = create_target(drawing->device, wanted, POINTS_IN_PIXEL, &drawing->points, &drawing->points_target);
    if (SUCCEEDED(result))
        result = create_depth(drawing, wanted);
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

// Gives the graphics card what it needs of a character, once.
static bool take_character(Drawing *drawing, const Character *character, Reason *why)
{
    OnCard *on_card = &drawing->on_card;
    if (on_card->character == character)
        return true;
    let_go(on_card);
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
    HRESULT result = on_card->textures && on_card->shifted ? S_OK : E_OUTOFMEMORY;
    for (uint32_t i = 0; SUCCEEDED(result) && i < character->texture_count; i++)
        result = create_texture(drawing->device, &character->textures[i], &on_card->textures[i]);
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
    return true;
}

static Constants constants_of(const Frame *frame)
{
    const Sight *sight = &frame->sight;
    Vector forward = normalized(from_to(sight->position, sight->target));
    Vector right = normalized(cross((Vector){0, 1, 0}, forward));
    float half_height = tanf(sight->height_of_view / 2);
    return (Constants){
        .eye = sight->position,
        .forward = forward,
        .to_right = scaled(right, half_height * (float)frame->width / (float)frame->height),
        .to_top = scaled(cross(forward, right), half_height),
    };
}

static void fill(Drawing *drawing, ID3D11Buffer *buffer, const void *values)
{
    ID3D11DeviceContext_UpdateSubresource(drawing->context, (ID3D11Resource *)buffer, 0, nullptr, values, 0, 0);
}

// In what order a figure is drawn.
typedef enum Pass {
    PASS_DEPTH,      // what hides what is behind it, for the light along the edges to know where they are
    PASS_COLOURS,    // the same, to be seen
    PASS_LINES,      // and the outlines of what has the drawn look
    PASS_LAID_OVER,  // what hides nothing
} Pass;

static bool belongs_to(const Material *material, Pass pass)
{
    if (pass == PASS_LINES)
        return !material->laid_over && material->look == LOOK_DRAWN && material->line_width > 0;
    return material->laid_over == (pass == PASS_LAID_OVER);
}

static void give_material(Drawing *drawing, const Material *material, uint32_t first_joint)
{
    OnCard *on_card = &drawing->on_card;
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
    };
    memcpy(values.colour, material->colour, sizeof values.colour);
    memcpy(values.piece, material->piece, sizeof values.piece);

    // As figure.hlsl has them: t0, t2 to t4, and t5 to t9.
    ID3D11ShaderResourceView *const *textures = on_card->textures;
    ID3D11DeviceContext_PSSetShaderResources(
        drawing->context, 0, 1, material->texture < 0 ? &drawing->white : &textures[material->texture]);
    if (material->look == LOOK_DRAWN) {
        memcpy(values.stuffs, material->stuffs, sizeof values.stuffs);
        ID3D11ShaderResourceView *more[3 + STUFFS] = {
            textures[material->normals], textures[material->made_of], textures[material->finish]};
        for (int i = 0; i < STUFFS; i++) {
            more[3 + i] = material->matcaps[i] < 0 ? drawing->white : textures[material->matcaps[i]];
            if (material->matcaps[i] < 0)
                values.stuffs[i].matcap_opacity = 0;
        }
        ID3D11DeviceContext_PSSetShaderResources(drawing->context, 2, ARRAYSIZE(more), more);
    }
    fill(drawing, drawing->material, &values);
}

static void draw_section(Drawing *drawing, Pass pass, const Section *section, uint32_t first_vertex, uint32_t first_index,
    uint32_t first_joint)
{
    ID3D11DeviceContext *context = drawing->context;
    const Material *material = &drawing->on_card.character->materials[section->material];
    give_material(drawing, material, first_joint);
    ID3D11DeviceContext_RSSetState(
        context, pass == PASS_LINES ? drawing->from_behind : material->both_sides ? drawing->from_both_sides : nullptr);
    if (pass == PASS_COLOURS || pass == PASS_LAID_OVER)
        ID3D11DeviceContext_PSSetShader(
            context, material->look == LOOK_DRAWN ? drawing->drawn_ps : drawing->painted_ps, nullptr, 0);
    ID3D11DeviceContext_DrawIndexed(context, section->count, first_index + section->first, (INT)first_vertex);
}

static void draw_sections(Drawing *drawing, Pass pass)
{
    const Character *character = drawing->on_card.character;
    uint32_t first_vertex = 0, first_index = 0, first_joint = 0;
    for (uint32_t i = 0; i < character->part_count; i++) {
        const Part *part = &character->parts[i];
        for (uint32_t k = 0; k < part->head->sections; k++) {
            const Section *section = &part->sections[k];
            if (section_is_seen(part, section) && belongs_to(&character->materials[section->material], pass))
                draw_section(drawing, pass, section, first_vertex, first_index, first_joint);
        }
        first_vertex += part->head->vertices;
        first_index += part->head->indices;
        first_joint += part->head->joints;
    }
}

// Those parts that have shapes are given to the graphics card anew for each picture. They are few and small: faces.
static void shift_vertices(Drawing *drawing, const Figure *figure)
{
    OnCard *on_card = &drawing->on_card;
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

static void draw_figure(Drawing *drawing, const Figure *figure)
{
    OnCard *on_card = &drawing->on_card;
    ID3D11DeviceContext *context = drawing->context;
    Matrix *next = on_card->from_mesh;
    for (uint32_t i = 0; i < figure->character->part_count; i++) {
        const Part *part = &figure->character->parts[i];
        for (uint32_t k = 0; k < part->head->joints; k++)
            *next++ = combined(&figure->places[part->joints[k].bone], &part->joints[k].from_mesh);
    }
    fill(drawing, on_card->joints, on_card->from_mesh);
    shift_vertices(drawing, figure);

    ID3D11DeviceContext_ClearDepthStencilView(context, drawing->depth, D3D11_CLEAR_DEPTH, 1, 0);
    ID3D11DeviceContext_IASetInputLayout(context, drawing->vertex_layout);
    ID3D11DeviceContext_IASetVertexBuffers(context, 0, 1, &on_card->vertices, &(UINT){sizeof(Vertex)}, &(UINT){0});
    ID3D11DeviceContext_IASetIndexBuffer(context, on_card->indices, DXGI_FORMAT_R32_UINT, 0);
    ID3D11DeviceContext_VSSetConstantBuffers(context, 0, 1, &drawing->constants);
    ID3D11DeviceContext_VSSetConstantBuffers(context, 2, 1, &drawing->material);
    ID3D11DeviceContext_VSSetShaderResources(context, 1, 1, &on_card->joints_view);
    ID3D11SamplerState *samplers[] = {drawing->smooth, drawing->bounded};
    ID3D11DeviceContext_PSSetConstantBuffers(context, 2, 1, &drawing->material);
    ID3D11DeviceContext_PSSetSamplers(context, 0, ARRAYSIZE(samplers), samplers);

    ID3D11DeviceContext_VSSetShader(context, drawing->figure_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetShader(context, nullptr, nullptr, 0);
    ID3D11DeviceContext_OMSetRenderTargets(context, 0, nullptr, drawing->depth);
    draw_sections(drawing, PASS_DEPTH);

    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, drawing->depth_to_read);
    ID3D11DeviceContext_OMSetDepthStencilState(context, drawing->behind_nothing, 0);
    ID3D11DeviceContext_PSSetShaderResources(context, kDepthSlot, 1, &drawing->depth_view);
    draw_sections(drawing, PASS_COLOURS);

    ID3D11DeviceContext_PSSetShaderResources(context, kDepthSlot, 1, &(ID3D11ShaderResourceView *){nullptr});
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, drawing->depth);
    ID3D11DeviceContext_OMSetDepthStencilState(context, nullptr, 0);
    ID3D11DeviceContext_VSSetShader(context, drawing->line_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetShader(context, drawing->line_ps, nullptr, 0);
    draw_sections(drawing, PASS_LINES);

    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, drawing->depth_to_read);
    ID3D11DeviceContext_OMSetDepthStencilState(context, drawing->behind_nothing, 0);
    ID3D11DeviceContext_OMSetBlendState(context, drawing->laid_over, nullptr, 0xffffffff);
    ID3D11DeviceContext_PSSetShaderResources(context, kDepthSlot, 1, &drawing->depth_view);
    ID3D11DeviceContext_VSSetShader(context, drawing->figure_vs, nullptr, 0);
    draw_sections(drawing, PASS_LAID_OVER);
    ID3D11DeviceContext_OMSetBlendState(context, nullptr, nullptr, 0xffffffff);
    ID3D11DeviceContext_RSSetState(context, drawing->within_bounds);
    ID3D11DeviceContext_VSSetShader(context, drawing->full_vs, nullptr, 0);
}

bool drawing_draw(Drawing *drawing, const Frame *frame, Reason *why)
{
    if (!fit_picture(drawing, frame->width, frame->height, why) ||
        (frame->figure.character && !take_character(drawing, frame->figure.character, why)))
        return false;
    for (size_t i = 0; i < MOST_OVERLAYS; i++)
        if (!take_overlay(drawing, &frame->overlays[i], i, why))
            return false;

    ID3D11DeviceContext *context = drawing->context;
    Constants constants = constants_of(frame);
    fill(drawing, drawing->constants, &constants);

    D3D11_VIEWPORT view = {0, 0, (float)frame->width, (float)frame->height, 0, 1};
    D3D11_RECT everywhere = {0, 0, frame->width, frame->height};
    ID3D11Buffer *buffers[] = {drawing->constants, drawing->place};
    ID3D11DeviceContext_ClearState(context);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->points_target, nullptr);
    ID3D11DeviceContext_RSSetState(context, drawing->within_bounds);
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_RSSetScissorRects(context, 1, &everywhere);
    ID3D11DeviceContext_IASetPrimitiveTopology(context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ID3D11DeviceContext_VSSetShader(context, drawing->full_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(context, 0, 2, buffers);

    ID3D11DeviceContext_PSSetShader(context, drawing->stage_ps, nullptr, 0);
    ID3D11DeviceContext_Draw(context, 3, 0);

    if (frame->figure.character)
        draw_figure(drawing, &frame->figure);

    ID3D11DeviceContext_ResolveSubresource(
        context, (ID3D11Resource *)drawing->picture, 0, (ID3D11Resource *)drawing->points, 0, kColourFormat);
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
