#define COBJMACROS
#include "effects_d3d11.h"

#include <math.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

static const BYTE kWholeVs[] = {
#embed "effect_whole_vs.cso"
};
static const BYTE kTakeUpPs[] = {
#embed "take_up_ps.cso"
};
static const BYTE kTakeDepthPs[] = {
#embed "take_depth_ps.cso"
};
static const BYTE kFloorPs[] = {
#embed "floor_ps.cso"
};
static const BYTE kTakeBrightPs[] = {
#embed "take_bright_ps.cso"
};
static const BYTE kShrinkPs[] = {
#embed "shrink_ps.cso"
};
static const BYTE kGrowPs[] = {
#embed "grow_ps.cso"
};
static const BYTE kLayOverPs[] = {
#embed "lay_over_ps.cso"
};

// What of the light spreads, how much of it, and how much each wider spread adds: set by eye beside footage of the game.
static const float kSpreadsFrom = 1.0f, kSpreadsMuch = 0.3f, kWider = 0.8f;
static const float kFloor = -0.01f;  // metres: a little lower than it is, so that what lies on it is before it
static const DXGI_FORMAT kLight = DXGI_FORMAT_R16G16B16A16_FLOAT;

// As effect.hlsl has it.
typedef struct Whole {
    float pixel[2], from, much;
} Whole;

typedef struct Target {  // a picture that is drawn into and read
    int width, height;
    ID3D11Texture2D *texture;
    ID3D11RenderTargetView *target;
    ID3D11ShaderResourceView *view;
} Target;

typedef enum TargetFor {
    TARGET_POINTS,   // the light of all, at each point of a pixel,
    TARGET_PICTURE,  // and of the whole pixel
    TARGET_DEPTH,
    TARGET_BENDS,
    TARGET_SPREAD,   // from here on each is half as large as the one before
    TARGETS = TARGET_SPREAD + 7,
} TargetFor;

typedef struct CardPass {
    bool refused;
    ID3D11VertexShader *vertex;
    ID3D11PixelShader *pixel;
    ID3D11InputLayout *corners;
    ID3D11BlendState *blend;
    ID3D11DepthStencilState *hidden;
    ID3D11RasterizerState *sides;
    ID3D11Buffer *buffers[2][MOST_BUFFERS];
    uint8_t *numbers[2][MOST_BUFFERS];  // what goes into those that have moving ones
} CardPass;

typedef struct CardTexture {
    ID3D11ShaderResourceView *view;
    ID3D11SamplerState *edges;
} CardTexture;

struct EffectsCard {
    const EffectsFile *file;
    CardTexture *textures;
    CardPass *passes;
    int refused;
    Reason why;  // the first was

    ID3D11VertexShader *whole_vs;
    ID3D11PixelShader *take_up, *floor, *take_depth, *take_bright, *shrink, *grow, *lay_over;
    ID3D11Buffer *whole;
    ID3D11SamplerState *held, *single;
    CardTexture no_shadow;
    ID3D11BlendState *added, *colours_only;
    ID3D11RasterizerState *all_sides;
    ID3D11DepthStencilState *floor_hides;

    Target targets[TARGETS];
    ID3D11Buffer *corners, *indices;
    size_t corner_room, index_room;
};

#define RELEASE(thing)                           \
    do {                                         \
        if (thing)                               \
            IUnknown_Release((IUnknown *)thing); \
        thing = nullptr;                         \
    } while (0)

static bool failed(HRESULT result, const char *what, Reason *why)
{
    if (SUCCEEDED(result))
        return false;
    refuse(why, "Direct3D 11 could not %s (0x%08lx).", what, (unsigned long)result);
    return true;
}

// ---- What is on the card for good ----

static HRESULT create_own_passes(EffectsCard *card, ID3D11Device *device)
{
    const struct {
        const BYTE *bytes;
        size_t size;
        ID3D11PixelShader **made;
    } kPasses[] = {{kTakeUpPs, sizeof kTakeUpPs, &card->take_up}, {kFloorPs, sizeof kFloorPs, &card->floor}, {kTakeDepthPs, sizeof kTakeDepthPs, &card->take_depth},
        {kTakeBrightPs, sizeof kTakeBrightPs, &card->take_bright}, {kShrinkPs, sizeof kShrinkPs, &card->shrink},
        {kGrowPs, sizeof kGrowPs, &card->grow}, {kLayOverPs, sizeof kLayOverPs, &card->lay_over}};
    HRESULT result = ID3D11Device_CreateVertexShader(device, kWholeVs, sizeof kWholeVs, nullptr, &card->whole_vs);
    for (size_t i = 0; SUCCEEDED(result) && i < ARRAYSIZE(kPasses); i++)
        result = ID3D11Device_CreatePixelShader(device, kPasses[i].bytes, kPasses[i].size, nullptr, kPasses[i].made);
    D3D11_BUFFER_DESC numbers = {.ByteWidth = sizeof(Whole), .BindFlags = D3D11_BIND_CONSTANT_BUFFER};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateBuffer(device, &numbers, nullptr, &card->whole);
    D3D11_SAMPLER_DESC sampler = {.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR, .AddressU = D3D11_TEXTURE_ADDRESS_CLAMP,
        .AddressV = D3D11_TEXTURE_ADDRESS_CLAMP, .AddressW = D3D11_TEXTURE_ADDRESS_CLAMP, .MaxLOD = D3D11_FLOAT32_MAX};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateSamplerState(device, &sampler, &card->held);
    sampler.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateSamplerState(device, &sampler, &card->single);
    D3D11_BLEND_DESC blend = {.RenderTarget[0] = {.BlendEnable = TRUE, .SrcBlend = D3D11_BLEND_ONE, .DestBlend = D3D11_BLEND_ONE,
        .BlendOp = D3D11_BLEND_OP_ADD, .SrcBlendAlpha = D3D11_BLEND_ONE, .DestBlendAlpha = D3D11_BLEND_ONE, .BlendOpAlpha = D3D11_BLEND_OP_ADD,
        .RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL}};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateBlendState(device, &blend, &card->added);
    blend.RenderTarget[0].BlendEnable = FALSE;
    blend.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL & ~D3D11_COLOR_WRITE_ENABLE_ALPHA;
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateBlendState(device, &blend, &card->colours_only);
    D3D11_RASTERIZER_DESC sides = {.FillMode = D3D11_FILL_SOLID, .CullMode = D3D11_CULL_NONE, .DepthClipEnable = TRUE};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRasterizerState(device, &sides, &card->all_sides);
    D3D11_DEPTH_STENCIL_DESC hides = {.DepthEnable = TRUE, .DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL, .DepthFunc = D3D11_COMPARISON_LESS};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateDepthStencilState(device, &hides, &card->floor_hides);
    return result;
}

// Of many layers, as the game's is, and with a sampler that finds light whatever it compares.
static HRESULT make_no_shadow(ID3D11Device *device, CardTexture *shadow)
{
    D3D11_TEXTURE2D_DESC wanted = {.Width = 1, .Height = 1, .MipLevels = 1, .ArraySize = 1, .Format = DXGI_FORMAT_R32_FLOAT, .SampleDesc.Count = 1,
        .Usage = D3D11_USAGE_IMMUTABLE, .BindFlags = D3D11_BIND_SHADER_RESOURCE};
    D3D11_SHADER_RESOURCE_VIEW_DESC layers = {.Format = wanted.Format, .ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2DARRAY,
        .Texture2DArray = {.MipLevels = 1, .ArraySize = 1}};
    D3D11_SAMPLER_DESC light = {.Filter = D3D11_FILTER_COMPARISON_MIN_MAG_MIP_POINT, .AddressU = D3D11_TEXTURE_ADDRESS_CLAMP,
        .AddressV = D3D11_TEXTURE_ADDRESS_CLAMP, .AddressW = D3D11_TEXTURE_ADDRESS_CLAMP, .ComparisonFunc = D3D11_COMPARISON_ALWAYS};
    static const float kFurthest = 1;
    D3D11_SUBRESOURCE_DATA texel = {.pSysMem = &kFurthest, .SysMemPitch = sizeof kFurthest};
    ID3D11Texture2D *made = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, &texel, &made);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)made, &layers, &shadow->view);
    RELEASE(made);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateSamplerState(device, &light, &shadow->edges);
    return result;
}

static HRESULT take_texture(ID3D11Device *device, const EffectTexture *from, CardTexture *to)
{
    const TextureHead *head = from->texture.head;
    bool blocks = is_packed(head->format);
    D3D11_SUBRESOURCE_DATA mips[32] = {};
    const uint8_t *next = from->texture.bytes;
    for (uint32_t i = 0; i < head->mips; i++) {
        UINT width = max(head->width >> i, 1), height = max(head->height >> i, 1), row = blocks ? (width + 3) / 4 * 16 : width * 4;
        mips[i] = (D3D11_SUBRESOURCE_DATA){.pSysMem = next, .SysMemPitch = row};
        next += (size_t)row * (blocks ? (height + 3) / 4 : height);
    }
    D3D11_TEXTURE2D_DESC wanted = {.Width = head->width, .Height = head->height, .MipLevels = head->mips, .ArraySize = 1, .Format = (DXGI_FORMAT)head->format,
        .SampleDesc.Count = 1, .Usage = D3D11_USAGE_IMMUTABLE, .BindFlags = D3D11_BIND_SHADER_RESOURCE};
    ID3D11Texture2D *made = nullptr;
    HRESULT result = ID3D11Device_CreateTexture2D(device, &wanted, mips, &made);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateShaderResourceView(device, (ID3D11Resource *)made, nullptr, &to->view);
    RELEASE(made);
    D3D11_SAMPLER_DESC edges = {.Filter = from->edges->smooth ? D3D11_FILTER_MIN_MAG_MIP_LINEAR : D3D11_FILTER_MIN_MAG_MIP_POINT,
        .AddressU = (D3D11_TEXTURE_ADDRESS_MODE)from->edges->across, .AddressV = (D3D11_TEXTURE_ADDRESS_MODE)from->edges->down,
        .AddressW = D3D11_TEXTURE_ADDRESS_CLAMP, .MaxLOD = D3D11_FLOAT32_MAX};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateSamplerState(device, &edges, &to->edges);
    return result;
}

static HRESULT create_corner_layout(ID3D11Device *device, const Program *program, ID3D11InputLayout **layout)
{
    D3D11_INPUT_ELEMENT_DESC corner[12] = {
        {.SemanticName = "POSITION", .Format = DXGI_FORMAT_R32G32B32_FLOAT, .AlignedByteOffset = offsetof(SeenCorner, place)},
        {.SemanticName = "NORMAL", .Format = DXGI_FORMAT_R32G32B32_FLOAT, .AlignedByteOffset = offsetof(SeenCorner, normal)},
        {.SemanticName = "TANGENT", .Format = DXGI_FORMAT_R32G32B32A32_FLOAT, .AlignedByteOffset = offsetof(SeenCorner, tangent)},
        {.SemanticName = "COLOR", .Format = DXGI_FORMAT_R32G32B32A32_FLOAT, .AlignedByteOffset = offsetof(SeenCorner, colour)},
    };
    for (UINT i = 0; i < 8; i++)
        corner[4 + i] = (D3D11_INPUT_ELEMENT_DESC){.SemanticName = "TEXCOORD", .SemanticIndex = i, .Format = DXGI_FORMAT_R32G32B32A32_FLOAT,
            .AlignedByteOffset = (UINT)offsetof(SeenCorner, given) + i * 16};
    return ID3D11Device_CreateInputLayout(device, corner, ARRAYSIZE(corner), program->bytes, program->size, layout);
}

static HRESULT create_numbers(ID3D11Device *device, const EffectBuffer *from, ID3D11Buffer **buffer, uint8_t **numbers)
{
    D3D11_BUFFER_DESC wanted = {.ByteWidth = from->head->size, .BindFlags = D3D11_BIND_CONSTANT_BUFFER};
    HRESULT result = ID3D11Device_CreateBuffer(device, &wanted, &(D3D11_SUBRESOURCE_DATA){.pSysMem = from->bytes}, buffer);
    if (FAILED(result) || !from->head->moving)
        return result;
    *numbers = malloc(from->head->size);
    if (!*numbers)
        return E_OUTOFMEMORY;
    memcpy(*numbers, from->bytes, from->head->size);
    return result;
}

static HRESULT take_pass(ID3D11Device *device, const EffectsFile *file, const EffectPass *from, CardPass *to)
{
    const PassHead *head = from->head;
    const Program *vertex = &file->programs[head->uses[0].program], *pixel = &file->programs[head->uses[1].program];
    HRESULT result = ID3D11Device_CreateVertexShader(device, vertex->bytes, vertex->size, nullptr, &to->vertex);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, pixel->bytes, pixel->size, nullptr, &to->pixel);
    if (SUCCEEDED(result))
        result = create_corner_layout(device, vertex, &to->corners);
    D3D11_BLEND_DESC blend = {.RenderTarget[0] = {.BlendEnable = TRUE, .SrcBlend = (D3D11_BLEND)head->own, .DestBlend = (D3D11_BLEND)head->there,
        .BlendOp = (D3D11_BLEND_OP)head->how, .SrcBlendAlpha = D3D11_BLEND_ONE, .DestBlendAlpha = D3D11_BLEND_ONE, .BlendOpAlpha = D3D11_BLEND_OP_ADD,
        .RenderTargetWriteMask = (UINT8)head->channels}};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateBlendState(device, &blend, &to->blend);
    D3D11_DEPTH_STENCIL_DESC hidden = {.DepthEnable = head->nearer > 0,
        .DepthWriteMask = head->hides ? D3D11_DEPTH_WRITE_MASK_ALL : D3D11_DEPTH_WRITE_MASK_ZERO,
        .DepthFunc = (D3D11_COMPARISON_FUNC)(head->nearer ? head->nearer : D3D11_COMPARISON_ALWAYS)};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateDepthStencilState(device, &hidden, &to->hidden);
    D3D11_RASTERIZER_DESC sides = {.FillMode = D3D11_FILL_SOLID, .CullMode = (D3D11_CULL_MODE)head->sides, .DepthBias = (INT)head->pushed_more,
        .SlopeScaledDepthBias = head->pushed, .DepthClipEnable = TRUE};
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRasterizerState(device, &sides, &to->sides);
    for (int k = 0; k < 2; k++)
        for (uint32_t i = 0; SUCCEEDED(result) && i < head->uses[k].buffers; i++)
            result = create_numbers(device, &from->buffers[k][i], &to->buffers[k][i], &to->numbers[k][i]);
    return result;
}

static const char *material_of(const EffectsFile *file, uint32_t pass)
{
    for (uint32_t i = 0; i < file->head->materials; i++)
        if (pass - file->materials[i].first_pass < file->materials[i].passes)
            return file->materials[i].name.text;
    return "nothing";
}

static EffectsCard *take(ID3D11Device *device, const EffectsFile *file, Reason *why)
{
    EffectsCard *card = calloc(1, sizeof *card);
    if (card) {
        card->file = file;
        card->textures = calloc(file->head->textures + 1, sizeof *card->textures);
        card->passes = calloc(file->head->passes + 1, sizeof *card->passes);
    }
    if (!card || !card->textures || !card->passes) {
        effects_let_go(card);
        refuse(why, "There is no memory to draw effects with.");
        return nullptr;
    }
    HRESULT result = create_own_passes(card, device);
    if (SUCCEEDED(result))
        result = make_no_shadow(device, &card->no_shadow);
    for (uint32_t i = 0; SUCCEEDED(result) && i < file->head->textures; i++)
        result = take_texture(device, &file->textures[i], &card->textures[i]);
    if (failed(result, "take the effects", why)) {
        effects_let_go(card);
        return nullptr;
    }
    for (uint32_t i = 0; i < file->head->passes; i++) {
        HRESULT taken = take_pass(device, file, &file->passes[i], &card->passes[i]);
        card->passes[i].refused = FAILED(taken);
        if (FAILED(taken) && !card->refused++)
            refuse(&card->why, "the graphics card does not take the programs of its material %s (0x%08lx).", material_of(file, i), (unsigned long)taken);
    }
    return card;
}

void effects_let_go_of_picture(EffectsCard *card)
{
    for (int i = 0; card && i < TARGETS; i++) {
        RELEASE(card->targets[i].view);
        RELEASE(card->targets[i].target);
        RELEASE(card->targets[i].texture);
    }
}

static void let_go_of_pass(CardPass *pass)
{
    for (int k = 0; k < 2; k++)
        for (int i = 0; i < MOST_BUFFERS; i++) {
            RELEASE(pass->buffers[k][i]);
            free(pass->numbers[k][i]);
        }
    RELEASE(pass->sides);
    RELEASE(pass->hidden);
    RELEASE(pass->blend);
    RELEASE(pass->corners);
    RELEASE(pass->pixel);
    RELEASE(pass->vertex);
}

void effects_let_go(EffectsCard *card)
{
    if (!card)
        return;
    effects_let_go_of_picture(card);
    for (uint32_t i = 0; card->passes && i < card->file->head->passes; i++)
        let_go_of_pass(&card->passes[i]);
    for (uint32_t i = 0; card->textures && i < card->file->head->textures; i++) {
        RELEASE(card->textures[i].edges);
        RELEASE(card->textures[i].view);
    }
    free(card->passes);
    free(card->textures);
    RELEASE(card->indices);
    RELEASE(card->corners);
    RELEASE(card->all_sides);
    RELEASE(card->colours_only);
    RELEASE(card->added);
    RELEASE(card->single);
    RELEASE(card->no_shadow.view);
    RELEASE(card->no_shadow.edges);
    RELEASE(card->held);
    RELEASE(card->whole);
    RELEASE(card->lay_over);
    RELEASE(card->grow);
    RELEASE(card->shrink);
    RELEASE(card->take_bright);
    RELEASE(card->take_depth);
    RELEASE(card->floor);
    RELEASE(card->floor_hides);
    RELEASE(card->take_up);
    RELEASE(card->whole_vs);
    free(card);
}

int effects_refused(const EffectsCard *card, const Reason **why)
{
    if (!card)
        return 0;
    *why = &card->why;
    return card->refused;
}

// ---- What is as large as the picture ----

static HRESULT fit_picture(EffectsCard *card, const Canvas *canvas)
{
    if (card->targets[TARGETS - 1].view)
        return S_OK;
    effects_let_go_of_picture(card);
    HRESULT result = S_OK;
    for (int i = 0; SUCCEEDED(result) && i < TARGETS; i++) {
        Target *target = &card->targets[i];
        int halved = i >= TARGET_SPREAD ? i - TARGET_SPREAD + 1 : 0;
        target->width = max(canvas->width >> halved, 1);
        target->height = max(canvas->height >> halved, 1);
        D3D11_TEXTURE2D_DESC wanted = {.Width = (UINT)target->width, .Height = (UINT)target->height, .MipLevels = 1, .ArraySize = 1,
            .Format = i == TARGET_DEPTH ? DXGI_FORMAT_R32G32_FLOAT : kLight, .SampleDesc.Count = i == TARGET_POINTS ? (UINT)canvas->points : 1,
            .BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE};
        result = ID3D11Device_CreateTexture2D(canvas->device, &wanted, nullptr, &target->texture);
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateRenderTargetView(canvas->device, (ID3D11Resource *)target->texture, nullptr, &target->target);
        if (SUCCEEDED(result))
            result = ID3D11Device_CreateShaderResourceView(canvas->device, (ID3D11Resource *)target->texture, nullptr, &target->view);
    }
    return result;
}

static HRESULT lay_list(const Canvas *canvas, UINT kind, const void *list, size_t count, size_t size, size_t *room, ID3D11Buffer **buffer)
{
    HRESULT result = S_OK;
    if (count > *room) {
        RELEASE(*buffer);
        *room = 0;
        size_t wanted = count + count / 2 + 4096;
        D3D11_BUFFER_DESC large = {.ByteWidth = (UINT)(wanted * size), .Usage = D3D11_USAGE_DYNAMIC, .BindFlags = kind,
            .CPUAccessFlags = D3D11_CPU_ACCESS_WRITE};
        result = ID3D11Device_CreateBuffer(canvas->device, &large, nullptr, buffer);
        if (FAILED(result))
            return result;
        *room = wanted;
    }
    D3D11_MAPPED_SUBRESOURCE mapped;
    result = ID3D11DeviceContext_Map(canvas->context, (ID3D11Resource *)*buffer, 0, D3D11_MAP_WRITE_DISCARD, 0, &mapped);
    if (FAILED(result))
        return result;
    memcpy(mapped.pData, list, count * size);
    ID3D11DeviceContext_Unmap(canvas->context, (ID3D11Resource *)*buffer, 0);
    return result;
}

// ---- The numbers that move ----

typedef struct Numbers {
    float of[MOVING_KINDS][16];
} Numbers;

static void put_columns(const float rows[4][4], float *columns)
{
    for (int i = 0; i < 16; i++)
        columns[i] = rows[i % 4][i / 4];
}

// As figure.hlsl has the camera, but in the game's way: matrices, and the camera looking along its own z.
static Numbers numbers_of(const Canvas *canvas, const Frame *frame)
{
    const Sight *sight = &frame->sight;
    Eye eye = eye_of(sight);
    Vector ahead = eye.ahead, right = eye.right, up = eye.up;
    float w = (float)canvas->width, h = (float)canvas->height, n = canvas->nearest, f = canvas->furthest;
    float high = 1 / tanf(sight->height_of_view / 2), across = high * h / w, a = f / (f - n), b = -n * f / (f - n);
    Vector e = sight->position;
    float x = -along(right, e), y = -along(up, e), z = -along(ahead, e);
    float view[4][4] = {{right.x, right.y, right.z, x}, {up.x, up.y, up.z, y}, {-ahead.x, -ahead.y, -ahead.z, -z}, {0, 0, 0, 1}};
    float projection[4][4] = {{across, 0, 0, 0}, {0, high, 0, 0}, {0, 0, -a, b}, {0, 0, -1, 0}}, both_of[4][4], back_of[4][4];
    for (int k = 0; k < 4; k++) {
        both_of[0][k] = across * view[0][k];
        both_of[1][k] = high * view[1][k];
        both_of[2][k] = b * (k == 3) - a * view[2][k];
        both_of[3][k] = -view[2][k];
    }
    // From the picture (x, y, depth, 1): the place in the view is (x / across, y / high, 1), all over (depth - a) / b.
    const float *r = &right.x, *u = &up.x, *d = &ahead.x, *at = &e.x;
    for (int i = 0; i < 4; i++) {
        back_of[i][0] = i < 3 ? r[i] / across : 0;
        back_of[i][1] = i < 3 ? u[i] / high : 0;
        back_of[i][2] = (i < 3 ? at[i] : 1) / b;
        back_of[i][3] = (i < 3 ? d[i] : 0) - (i < 3 ? at[i] : 1) * a / b;
    }
    Numbers numbers = {.of = {[MOVING_EYE] = {e.x, e.y, e.z}, [MOVING_SIZE] = {w, h, 1 / w, 1 / h}, [MOVING_SIZE_AND_MORE] = {w, h, 1 + 1 / w, 1 + 1 / h},
        [MOVING_DEPTH] = {1 - f / n, f / n, (1 - f / n) / f, 1 / n}, [MOVING_PLANES] = {-1, n, f, 1 / f}}};
    put_columns(view, numbers.of[MOVING_VIEW]);
    put_columns(projection, numbers.of[MOVING_PROJECTION]);
    put_columns(both_of, numbers.of[MOVING_TO_PICTURE]);
    put_columns(back_of, numbers.of[MOVING_FROM_PICTURE]);
    return numbers;
}

// ---- Drawing ----

static void draw_whole(EffectsCard *card, const Canvas *canvas, ID3D11PixelShader *how, ID3D11RenderTargetView *to, int width, int height,
    ID3D11ShaderResourceView *const from[3], Whole whole, ID3D11BlendState *blend)
{
    ID3D11DeviceContext *context = canvas->context;
    D3D11_VIEWPORT view = {0, 0, (float)width, (float)height, 0, 1};
    ID3D11ShaderResourceView *nothing[3] = {};
    ID3D11DeviceContext_PSSetShaderResources(context, 0, 3, nothing);
    ID3D11DeviceContext_UpdateSubresource(context, (ID3D11Resource *)card->whole, 0, nullptr, &whole, 0, 0);
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_RSSetState(context, card->all_sides);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &to, nullptr);
    ID3D11DeviceContext_OMSetBlendState(context, blend, nullptr, 0xffffffff);
    ID3D11DeviceContext_VSSetShader(context, card->whole_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetShader(context, how, nullptr, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(context, 0, 1, &card->whole);
    ID3D11DeviceContext_PSSetSamplers(context, 0, 1, &card->held);
    ID3D11DeviceContext_PSSetShaderResources(context, 0, 3, from);
    ID3D11DeviceContext_Draw(context, 3, 0);
    ID3D11DeviceContext_PSSetShaderResources(context, 0, 3, nothing);
}

static void unset_all(const Canvas *canvas)
{
    ID3D11DeviceContext_ClearState(canvas->context);
    ID3D11DeviceContext_IASetPrimitiveTopology(canvas->context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
}

// Puts the floor into the depth, where only the figures are: so it hides what of an effect is below it, and smoke fades out above it.
static void lay_floor(EffectsCard *card, const Canvas *canvas, const Frame *frame)
{
    const Sight *sight = &frame->sight;
    if (sight->position.y <= kFloor || frame->bare)
        return;
    ID3D11DeviceContext *context = canvas->context;
    Eye eye = eye_of(sight);
    float w = (float)canvas->width, h = (float)canvas->height, n = canvas->nearest, f = canvas->furthest, high = tanf(sight->height_of_view / 2);
    // At so much of one over the metres ahead the depth is f / (f - n) less n * f / (f - n) of it. The way through a pixel goes down by ahead.y,
    // from the middle to the upper edge by high * up.y, and to the right one, if the camera leans over, by as much of right.y as that is further.
    float falls = n * f / (f - n) / (sight->position.y - kFloor);
    float to_right = high * eye.right.y, to_top = high * eye.up.y;  // for half a height of the picture
    Whole depth = {{2 / h * to_right * falls, -2 / h * to_top * falls}, f / (f - n) + (eye.ahead.y + to_top - w / h * to_right) * falls, 0};
    ID3D11DeviceContext_UpdateSubresource(context, (ID3D11Resource *)card->whole, 0, nullptr, &depth, 0, 0);
    D3D11_VIEWPORT view = {0, 0, (float)canvas->width, h, 0, 1};
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_RSSetState(context, card->all_sides);
    ID3D11DeviceContext_OMSetRenderTargets(context, 0, nullptr, canvas->hides);
    ID3D11DeviceContext_OMSetDepthStencilState(context, card->floor_hides, 0);
    ID3D11DeviceContext_VSSetShader(context, card->whole_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetShader(context, card->floor, nullptr, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(context, 0, 1, &card->whole);
    ID3D11DeviceContext_Draw(context, 3, 0);
    unset_all(canvas);
}

static void set_numbers(const EffectPass *pass, const CardPass *on_card, const Canvas *canvas, const Numbers *numbers)
{
    for (int k = 0; k < 2; k++)
        for (uint32_t i = 0; i < pass->head->uses[k].buffers; i++) {
            const EffectBuffer *buffer = &pass->buffers[k][i];
            for (uint32_t m = 0; m < buffer->head->moving; m++)
                memcpy(on_card->numbers[k][i] + buffer->moving[m].at, numbers->of[buffer->moving[m].kind], buffer->moving[m].numbers * sizeof(float));
            if (buffer->head->moving)
                ID3D11DeviceContext_UpdateSubresource(canvas->context, (ID3D11Resource *)on_card->buffers[k][i], 0, nullptr, on_card->numbers[k][i], 0, 0);
            if (k)
                ID3D11DeviceContext_PSSetConstantBuffers(canvas->context, buffer->head->slot, 1, &on_card->buffers[k][i]);
            else
                ID3D11DeviceContext_VSSetConstantBuffers(canvas->context, buffer->head->slot, 1, &on_card->buffers[k][i]);
        }
}

static void set_textures(const EffectsCard *card, const EffectPass *pass, ID3D11DeviceContext *context)
{
    for (int k = 0; k < 2; k++)
        for (uint32_t i = 0; i < pass->head->uses[k].textures; i++) {
            const TextureUse *use = &pass->textures[k][i];
            CardTexture depth = {card->targets[TARGET_DEPTH].view, card->single};
            const CardTexture *texture = use->texture == TEXTURE_IS_DEPTH ? &depth
                                       : use->texture == TEXTURE_IS_SHADOW ? &card->no_shadow : &card->textures[use->texture];
            if (k)
                ID3D11DeviceContext_PSSetShaderResources(context, use->slot, 1, &texture->view);
            else
                ID3D11DeviceContext_VSSetShaderResources(context, use->slot, 1, &texture->view);
            if (use->sampler == NO_SAMPLER)
                continue;
            if (k)
                ID3D11DeviceContext_PSSetSamplers(context, use->sampler, 1, &texture->edges);
            else
                ID3D11DeviceContext_VSSetSamplers(context, use->sampler, 1, &texture->edges);
        }
}

static bool any_of(const EffectsCard *card, const EffectsSeen *seen, PassKind kind)
{
    for (size_t i = 0; i < seen->piece_count; i++) {
        const EffectMaterial *material = &card->file->materials[seen->pieces[i].material];
        for (uint32_t p = 0; p < material->passes; p++)
            if (card->file->passes[material->first_pass + p].head->kind == kind && !card->passes[material->first_pass + p].refused)
                return true;
    }
    return false;
}

static void draw_pieces(EffectsCard *card, const Canvas *canvas, const EffectsSeen *seen, Numbers *numbers, PassKind kind)
{
    ID3D11DeviceContext *context = canvas->context;
    D3D11_VIEWPORT view = {0, 0, (float)canvas->width, (float)canvas->height, 0, 1};
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_IASetVertexBuffers(context, 0, 1, &card->corners, &(UINT){sizeof(SeenCorner)}, &(UINT){0});
    ID3D11DeviceContext_IASetIndexBuffer(context, card->indices, DXGI_FORMAT_R32_UINT, 0);
    for (size_t i = 0; i < seen->piece_count; i++) {
        const Piece *piece = &seen->pieces[i];
        const EffectMaterial *material = &card->file->materials[piece->material];
        numbers->of[MOVING_SECONDS][0] = piece->seconds;
        numbers->of[MOVING_SHOWS][0] = piece->shows;
        numbers->of[MOVING_GONE][0] = piece->gone;
        for (uint32_t p = material->first_pass; p < material->first_pass + material->passes; p++) {
            const EffectPass *pass = &card->file->passes[p];
            const CardPass *on_card = &card->passes[p];
            if (pass->head->kind != kind || on_card->refused)
                continue;
            set_numbers(pass, on_card, canvas, numbers);
            set_textures(card, pass, context);
            ID3D11DeviceContext_IASetInputLayout(context, on_card->corners);
            ID3D11DeviceContext_VSSetShader(context, on_card->vertex, nullptr, 0);
            ID3D11DeviceContext_PSSetShader(context, on_card->pixel, nullptr, 0);
            ID3D11DeviceContext_OMSetBlendState(context, on_card->blend, nullptr, 0xffffffff);
            ID3D11DeviceContext_OMSetDepthStencilState(context, on_card->hidden, 0);
            ID3D11DeviceContext_RSSetState(context, on_card->sides);
            ID3D11DeviceContext_DrawIndexed(context, piece->count, piece->first, 0);
        }
    }
}

// What is too bright, at half the size, then smaller and smaller; and back up, each laid over the next larger.
static void spread_light(EffectsCard *card, const Canvas *canvas)
{
    for (int i = TARGET_SPREAD; i < TARGETS; i++) {
        const Target *to = &card->targets[i], *from = &card->targets[i == TARGET_SPREAD ? TARGET_PICTURE : i - 1];
        draw_whole(card, canvas, i == TARGET_SPREAD ? card->take_bright : card->shrink, to->target, to->width, to->height,
            (ID3D11ShaderResourceView *[]){from->view, nullptr, nullptr}, (Whole){{1 / (float)from->width, 1 / (float)from->height}, kSpreadsFrom, 1}, nullptr);
    }
    for (int i = TARGETS - 2; i >= TARGET_SPREAD; i--) {
        const Target *to = &card->targets[i], *from = &card->targets[i + 1];
        draw_whole(card, canvas, card->grow, to->target, to->width, to->height, (ID3D11ShaderResourceView *[]){from->view, nullptr, nullptr},
            (Whole){{1 / (float)from->width, 1 / (float)from->height}, 0, kWider}, card->added);
    }
}

static void draw_all(EffectsCard *card, const Canvas *canvas, const Frame *frame)
{
    ID3D11DeviceContext *context = canvas->context;
    const Target *targets = card->targets;
    int w = canvas->width, h = canvas->height;
    Whole pixel = {{1 / (float)w, 1 / (float)h}, 0, kSpreadsMuch};
    Numbers numbers = numbers_of(canvas, frame);

    unset_all(canvas);
    draw_whole(card, canvas, card->take_up, targets[TARGET_POINTS].target, w, h,
        (ID3D11ShaderResourceView *[]){canvas->before, nullptr, nullptr}, pixel, nullptr);
    lay_floor(card, canvas, frame);
    draw_whole(card, canvas, card->take_depth, targets[TARGET_DEPTH].target, w, h,
        (ID3D11ShaderResourceView *[]){canvas->depth, nullptr, nullptr}, pixel, nullptr);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &targets[TARGET_POINTS].target, canvas->hides);
    draw_pieces(card, canvas, frame->effects_seen, &numbers, PASS_LIGHT);
    unset_all(canvas);
    ID3D11DeviceContext_ResolveSubresource(
        context, (ID3D11Resource *)targets[TARGET_PICTURE].texture, 0, (ID3D11Resource *)targets[TARGET_POINTS].texture, 0, kLight);

    ID3D11DeviceContext_ClearRenderTargetView(context, targets[TARGET_BENDS].target, (float[4]){});
    if (any_of(card, frame->effects_seen, PASS_BENDS)) {
        ID3D11DeviceContext_OMSetRenderTargets(context, 1, &targets[TARGET_BENDS].target, nullptr);
        draw_pieces(card, canvas, frame->effects_seen, &numbers, PASS_BENDS);
        unset_all(canvas);
    }
    spread_light(card, canvas);
    draw_whole(card, canvas, card->lay_over, canvas->picture, w, h,
        (ID3D11ShaderResourceView *[]){targets[TARGET_PICTURE].view, targets[TARGET_BENDS].view, targets[TARGET_SPREAD].view}, pixel, card->colours_only);
    unset_all(canvas);
}

bool effects_draw(EffectsCard **card, const Canvas *canvas, const Frame *frame, bool *drawn, Reason *why)
{
    *drawn = false;
    if (!frame->effects)
        return true;
    if (!*card && !(*card = take(canvas->device, frame->effects, why)))
        return false;
    const EffectsSeen *seen = frame->effects_seen;
    if (!seen->piece_count)
        return true;
    HRESULT result = fit_picture(*card, canvas);
    if (SUCCEEDED(result))
        result = lay_list(canvas, D3D11_BIND_VERTEX_BUFFER, seen->corners, seen->corner_count, sizeof *seen->corners, &(*card)->corner_room, &(*card)->corners);
    if (SUCCEEDED(result))
        result = lay_list(canvas, D3D11_BIND_INDEX_BUFFER, seen->indices, seen->index_count, sizeof *seen->indices, &(*card)->index_room, &(*card)->indices);
    if (failed(result, "draw the effects", why))
        return false;
    draw_all(*card, canvas, frame);
    *drawn = true;
    return true;
}
