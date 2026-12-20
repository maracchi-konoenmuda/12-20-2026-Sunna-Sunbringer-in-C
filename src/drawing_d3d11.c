// Drawing with Direct3D 11. Everything is drawn into a picture of our own, which is then shown in the window or read back:
// so what is saved is what is seen.
#define COBJMACROS
#include "drawing.h"

#include <windows.h>

#include <d3d11.h>
#include <dxgi1_4.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

static const BYTE kFullVs[] = {
#embed "full_vs.cso"
};
static const BYTE kStagePs[] = {
#embed "stage_ps.cso"
};
static const BYTE kOverlayPs[] = {
#embed "overlay_ps.cso"
};

// As the shaders have them, in drawing.hlsl: each vector begins a row of four.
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

struct Drawing {
    bool on_processor;
    ID3D11Device *device;
    ID3D11DeviceContext *context;
    ID3D11VertexShader *full_vs;
    ID3D11PixelShader *stage_ps, *overlay_ps;
    ID3D11Buffer *constants, *place;
    ID3D11RasterizerState *within_bounds;  // draws only within the scissor rectangle
    ID3D11BlendState *laid_over;

    int width, height;  // of the picture that was drawn last
    ID3D11Texture2D *picture;
    ID3D11RenderTargetView *picture_target;

    unsigned overlay_version;
    ID3D11ShaderResourceView *overlay;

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

static bool create_what_draws(Drawing *drawing, Reason *why)
{
    ID3D11Device *device = drawing->device;
    HRESULT result = ID3D11Device_CreateVertexShader(device, kFullVs, sizeof kFullVs, nullptr, &drawing->full_vs);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kStagePs, sizeof kStagePs, nullptr, &drawing->stage_ps);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreatePixelShader(device, kOverlayPs, sizeof kOverlayPs, nullptr, &drawing->overlay_ps);
    if (SUCCEEDED(result))
        result = create_constants(device, sizeof(Constants), &drawing->constants);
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

void drawing_free(Drawing *drawing)
{
    if (!drawing)
        return;
    RELEASE(drawing->swap_chain);
    RELEASE(drawing->overlay);
    RELEASE(drawing->picture_target);
    RELEASE(drawing->picture);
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

static bool fit_picture(Drawing *drawing, int width, int height, Reason *why)
{
    if (drawing->picture_target && drawing->width == width && drawing->height == height)
        return true;
    RELEASE(drawing->picture_target);
    RELEASE(drawing->picture);
    D3D11_TEXTURE2D_DESC wanted = {
        .Width = (UINT)width,
        .Height = (UINT)height,
        .MipLevels = 1,
        .ArraySize = 1,
        .Format = DXGI_FORMAT_B8G8R8A8_UNORM_SRGB,
        .SampleDesc.Count = 1,
        .BindFlags = D3D11_BIND_RENDER_TARGET,
    };
    HRESULT result = ID3D11Device_CreateTexture2D(drawing->device, &wanted, nullptr, &drawing->picture);
    if (SUCCEEDED(result))
        result = ID3D11Device_CreateRenderTargetView(
            drawing->device, (ID3D11Resource *)drawing->picture, nullptr, &drawing->picture_target);
    if (failed(result, "make a picture of this size", why))
        return false;
    drawing->width = width;
    drawing->height = height;
    return true;
}

static bool take_overlay(Drawing *drawing, const Overlay *overlay, Reason *why)
{
    if (drawing->overlay && drawing->overlay_version == overlay->version)
        return true;
    RELEASE(drawing->overlay);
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
            drawing->device, (ID3D11Resource *)texture, nullptr, &drawing->overlay);
    RELEASE(texture);
    drawing->overlay_version = overlay->version;
    return !failed(result, "take what is laid over the picture", why);
}

static Vector scaled(Vector a, float by) { return (Vector){a.x * by, a.y * by, a.z * by}; }
static Vector from_to(Vector a, Vector b) { return (Vector){b.x - a.x, b.y - a.y, b.z - a.z}; }
static Vector cross(Vector a, Vector b)
{
    return (Vector){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
static Vector normalized(Vector a) { return scaled(a, 1 / sqrtf(a.x * a.x + a.y * a.y + a.z * a.z)); }

static Constants constants_of(const Frame *frame)
{
    const Camera *camera = &frame->camera;
    Vector forward = normalized(from_to(camera->position, camera->target));
    Vector right = normalized(cross((Vector){0, 1, 0}, forward));
    float half_height = tanf(camera->height_of_view / 2);
    return (Constants){
        .eye = camera->position,
        .forward = forward,
        .to_right = scaled(right, half_height * (float)frame->width / (float)frame->height),
        .to_top = scaled(cross(forward, right), half_height),
    };
}

static void fill(Drawing *drawing, ID3D11Buffer *buffer, const void *values)
{
    ID3D11DeviceContext_UpdateSubresource(drawing->context, (ID3D11Resource *)buffer, 0, nullptr, values, 0, 0);
}

bool drawing_draw(Drawing *drawing, const Frame *frame, Reason *why)
{
    const Overlay *overlay = &frame->overlay;
    if (!fit_picture(drawing, frame->width, frame->height, why) ||
        (overlay->picture && !take_overlay(drawing, overlay, why)))
        return false;

    ID3D11DeviceContext *context = drawing->context;
    Constants constants = constants_of(frame);
    fill(drawing, drawing->constants, &constants);

    D3D11_VIEWPORT view = {0, 0, (float)frame->width, (float)frame->height, 0, 1};
    D3D11_RECT everywhere = {0, 0, frame->width, frame->height};
    ID3D11Buffer *buffers[] = {drawing->constants, drawing->place};
    ID3D11DeviceContext_ClearState(context);
    ID3D11DeviceContext_OMSetRenderTargets(context, 1, &drawing->picture_target, nullptr);
    ID3D11DeviceContext_RSSetState(context, drawing->within_bounds);
    ID3D11DeviceContext_RSSetViewports(context, 1, &view);
    ID3D11DeviceContext_RSSetScissorRects(context, 1, &everywhere);
    ID3D11DeviceContext_IASetPrimitiveTopology(context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ID3D11DeviceContext_VSSetShader(context, drawing->full_vs, nullptr, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(context, 0, 2, buffers);

    ID3D11DeviceContext_PSSetShader(context, drawing->stage_ps, nullptr, 0);
    ID3D11DeviceContext_Draw(context, 3, 0);

    if (overlay->picture) {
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
        ID3D11DeviceContext_PSSetShaderResources(context, 0, 1, &drawing->overlay);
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
