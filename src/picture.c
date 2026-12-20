#define COBJMACROS
#include "picture.h"

#include <windows.h>

#include <stdlib.h>
#include <wincodec.h>

Picture picture_create(int width, int height)
{
    return (Picture){width, height, calloc((size_t)width * (size_t)height, 4)};
}

void picture_free(Picture *picture)
{
    free(picture->pixels);
    *picture = (Picture){};
}

// Writes rows of blue, green and red as a PNG with the encoder that is part of Windows.
static HRESULT write_png(IWICImagingFactory *factory, const wchar_t *path, UINT width, UINT height, BYTE *rows)
{
    IWICStream *stream = nullptr;
    IWICBitmapEncoder *encoder = nullptr;
    IWICBitmapFrameEncode *frame = nullptr;
    WICPixelFormatGUID format = GUID_WICPixelFormat24bppBGR;

    HRESULT result = IWICImagingFactory_CreateStream(factory, &stream);
    if (SUCCEEDED(result))
        result = IWICStream_InitializeFromFilename(stream, path, GENERIC_WRITE);
    if (SUCCEEDED(result))
        result = IWICImagingFactory_CreateEncoder(factory, &GUID_ContainerFormatPng, nullptr, &encoder);
    if (SUCCEEDED(result))
        result = IWICBitmapEncoder_Initialize(encoder, (IStream *)stream, WICBitmapEncoderNoCache);
    if (SUCCEEDED(result))
        result = IWICBitmapEncoder_CreateNewFrame(encoder, &frame, nullptr);
    if (SUCCEEDED(result))
        result = IWICBitmapFrameEncode_Initialize(frame, nullptr);
    if (SUCCEEDED(result))
        result = IWICBitmapFrameEncode_SetSize(frame, width, height);
    if (SUCCEEDED(result))
        result = IWICBitmapFrameEncode_SetPixelFormat(frame, &format);
    if (SUCCEEDED(result) && !IsEqualGUID(&format, &GUID_WICPixelFormat24bppBGR))
        result = WINCODEC_ERR_UNSUPPORTEDPIXELFORMAT;
    if (SUCCEEDED(result))
        result = IWICBitmapFrameEncode_WritePixels(frame, height, width * 3, width * 3 * height, rows);
    if (SUCCEEDED(result))
        result = IWICBitmapFrameEncode_Commit(frame);
    if (SUCCEEDED(result))
        result = IWICBitmapEncoder_Commit(encoder);

    if (frame)
        IWICBitmapFrameEncode_Release(frame);
    if (encoder)
        IWICBitmapEncoder_Release(encoder);
    if (stream)
        IWICStream_Release(stream);
    return result;
}

bool picture_save_png(const Picture *picture, const char *path, Reason *why)
{
    wchar_t wide[MAX_PATH];
    if (!MultiByteToWideChar(CP_UTF8, 0, path, -1, wide, MAX_PATH))
        return refuse(why, "The picture cannot be saved: its name is too long: %s", path);

    size_t count = (size_t)picture->width * (size_t)picture->height;
    BYTE *rows = malloc(count * 3);
    if (!rows)
        return refuse(why, "The picture cannot be saved, for want of memory: %s", path);
    for (size_t i = 0; i < count; i++)
        for (size_t channel = 0; channel < 3; channel++)
            rows[i * 3 + channel] = picture->pixels[i * 4 + channel];

    IWICImagingFactory *factory = nullptr;
    HRESULT begun = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    HRESULT result = CoCreateInstance(
        &CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, &IID_IWICImagingFactory, (void **)&factory);
    if (SUCCEEDED(result)) {
        result = write_png(factory, wide, (UINT)picture->width, (UINT)picture->height, rows);
        IWICImagingFactory_Release(factory);
    }
    if (SUCCEEDED(begun))
        CoUninitialize();
    free(rows);
    if (FAILED(result))
        return refuse(why, "The picture cannot be saved (0x%08lx): %s", (unsigned long)result, path);
    return true;
}
