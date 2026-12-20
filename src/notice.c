#include "notice.h"

#include <windows.h>

#include <math.h>
#include <stdlib.h>

enum { WIDEST = 560, MARGIN = 20, PADDING = 22, GAP = 8, CORNER = 14 };  // at a scale of 1

static const double kCard[3] = {255, 252, 255};    // blue, green, red
static const double kLetters[3] = {96, 48, 84};    // a deep plum
static const double kCardAlpha = 0.9;

static HFONT font(float size, int weight)
{
    return CreateFontW(-(int)lroundf(size), 0, 0, 0, weight, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
        CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, L"Segoe UI");
}

// Writes a text at the top of the area, or only measures it, and gives its height. Words break where a line ends.
static int write(HDC to, HFONT with, const wchar_t *text, RECT area, UINT more)
{
    HGDIOBJ before = SelectObject(to, with);
    int height = DrawTextW(to, text, -1, &area, DT_WORDBREAK | DT_EDITCONTROL | DT_NOPREFIX | more);
    SelectObject(to, before);
    return height;
}

// How much of the pixel at x, y a card with round corners covers, 0 to 1.
static double covered(int x, int y, int width, int height, double corner)
{
    double dx = fmax(fabs(x + 0.5 - width / 2.0) - (width / 2.0 - corner), 0);
    double dy = fmax(fabs(y + 0.5 - height / 2.0) - (height / 2.0 - corner), 0);
    return fmin(fmax(corner - hypot(dx, dy) + 0.5, 0), 1);
}

Picture notice_write(const char *title, const char *text, int width_of_view, float scale)
{
    wchar_t wide_title[256], wide_text[2048];
    if (!MultiByteToWideChar(CP_UTF8, 0, title, -1, wide_title, 256) ||
        !MultiByteToWideChar(CP_UTF8, 0, text, -1, wide_text, 2048))
        return (Picture){};

    int padding = (int)(PADDING * scale), gap = (int)(GAP * scale);
    int width = (int)fminf(WIDEST * scale, (float)width_of_view - 2 * MARGIN * scale);
    if (width < 4 * padding)
        return (Picture){};  // no room to read anything

    HDC paper = CreateCompatibleDC(nullptr);
    HFONT large = font(19 * scale, FW_SEMIBOLD), small = font(14 * scale, FW_NORMAL);
    RECT area = {padding, padding, width - padding, padding};
    int title_height = write(paper, large, wide_title, area, DT_CALCRECT);
    int text_height = write(paper, small, wide_text, area, DT_CALCRECT);
    int height = padding + title_height + gap + text_height + padding;

    // White letters on black first: how bright a pixel is then says how much of it a letter covers.
    BITMAPINFO form = {.bmiHeader = {
        .biSize = sizeof(BITMAPINFOHEADER),
        .biWidth = width,
        .biHeight = -height,
        .biPlanes = 1,
        .biBitCount = 32,
        .biCompression = BI_RGB,
    }};
    uint8_t *letters = nullptr;
    HBITMAP bitmap = CreateDIBSection(paper, &form, DIB_RGB_COLORS, (void **)&letters, nullptr, 0);
    Picture card = {};
    if (bitmap) {
        HGDIOBJ before = SelectObject(paper, bitmap);
        SetBkMode(paper, TRANSPARENT);
        SetTextColor(paper, RGB(255, 255, 255));
        area.bottom = height;
        write(paper, large, wide_title, area, 0);
        area.top += title_height + gap;
        write(paper, small, wide_text, area, 0);
        GdiFlush();

        card = picture_create(width, height);
        for (int y = 0; card.pixels && y < height; y++)
            for (int x = 0; x < width; x++) {
                size_t at = ((size_t)y * (size_t)width + (size_t)x) * 4;
                double letter = letters[at + 1] / 255.0;
                for (size_t channel = 0; channel < 3; channel++)
                    card.pixels[at + channel] =
                        (uint8_t)lround(kCard[channel] + (kLetters[channel] - kCard[channel]) * letter);
                double alpha = kCardAlpha + (1 - kCardAlpha) * letter;
                card.pixels[at + 3] = (uint8_t)lround(255 * alpha * covered(x, y, width, height, CORNER * scale));
            }
        SelectObject(paper, before);
        DeleteObject(bitmap);
    }
    DeleteObject(large);
    DeleteObject(small);
    DeleteDC(paper);
    return card;
}
