#include "paper.h"

#include <windows.h>

#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { LONGEST_TEXT = 2048 };
enum { FINER = 4 };  // letters are written so many times as large and then made small: Windows alone makes small ones crooked

struct Paper {
    Picture picture;
    Area within;
};

Paper *paper_create(int width, int height)
{
    Paper *paper = malloc(sizeof *paper);
    if (!paper)
        return nullptr;
    *paper = (Paper){.picture = picture_create(width, height), .within = {0, 0, width, height}};
    if (paper->picture.pixels)
        return paper;
    free(paper);
    return nullptr;
}

Picture paper_finish(Paper *paper)
{
    Picture picture = paper->picture;
    free(paper);
    return picture;
}

// Lays a colour over a pixel, which covers so much of it.
static void blend(uint8_t *pixel, Colour colour, float covered)
{
    float over = colour.alpha * covered, under = (float)pixel[3] / 255 * (1 - over), all = over + under;
    if (over <= 0)
        return;
    const uint8_t channels[3] = {colour.blue, colour.green, colour.red};
    if (!pixel[3] || over >= 1) {  // most of them: nothing shows through
        memcpy(pixel, channels, 3);
        pixel[3] = (uint8_t)(255 * over + 0.5f);
        return;
    }
    for (int i = 0; i < 3; i++)
        pixel[i] = (uint8_t)lroundf(((float)channels[i] * over + (float)pixel[i] * under) / all);
    pixel[3] = (uint8_t)lroundf(255 * all);
}

static uint8_t *pixel_at(const Paper *paper, int x, int y)
{
    return paper->picture.pixels + ((size_t)y * (size_t)paper->picture.width + (size_t)x) * 4;
}

static Area within_paper(const Paper *paper, Area area)
{
    Area within = paper->within;
    return (Area){max(area.left, within.left), max(area.top, within.top), min(area.right, within.right), min(area.bottom, within.bottom)};
}

void paper_keep_within(Paper *paper, Area area) { paper->within = within_paper(paper, area); }

void paper_card(Paper *paper, Area area, float corner, Colour colour)
{
    Area seen = within_paper(paper, area);
    float half_width = (float)(area.right - area.left) / 2, half_height = (float)(area.bottom - area.top) / 2;
    corner = fminf(corner, fminf(half_width, half_height));
    for (int y = seen.top; y < seen.bottom; y++)
        for (int x = seen.left; x < seen.right; x++) {
            float dx = fmaxf(fabsf((float)(x - area.left) + 0.5f - half_width) - (half_width - corner), 0);
            float dy = fmaxf(fabsf((float)(y - area.top) + 0.5f - half_height) - (half_height - corner), 0);
            blend(pixel_at(paper, x, y), colour, fminf(fmaxf(corner - (dx > 0 && dy > 0 ? hypotf(dx, dy) : dx + dy) + 0.5f, 0), 1));
        }
}

void paper_point(Paper *paper, Area area, bool to_right, Colour colour)
{
    Area seen = within_paper(paper, area);
    float width = (float)(area.right - area.left), half = (float)(area.bottom - area.top) / 2;
    float slope = hypotf(width, half) / width;  // how much further it is to the edge up or down than straight to it
    for (int y = seen.top; y < seen.bottom; y++)
        for (int x = seen.left; x < seen.right; x++) {
            float along = (float)(x - area.left) + 0.5f, aside = fabsf((float)(y - area.top) + 0.5f - half);
            float inside = half * (to_right ? width - along : along) / width - aside;
            blend(pixel_at(paper, x, y), colour, fminf(fmaxf(inside / slope + 0.5f, 0), 1));
        }
}

static const UINT kFits[] = {
    [ONE_LINE] = DT_SINGLELINE | DT_VCENTER | DT_END_ELLIPSIS,
    [CENTRED] = DT_SINGLELINE | DT_VCENTER | DT_CENTER | DT_END_ELLIPSIS,
    [WORDS_BREAK] = DT_WORDBREAK | DT_EDITCONTROL,
};

// Writes a text, or with DT_CALCRECT only measures it, into the rectangle. It and the size are in the finer pixels.
static void write(HDC to, const char *text, float size, Weight weight, RECT *where, UINT how)
{
    wchar_t wide[LONGEST_TEXT];
    if (!MultiByteToWideChar(CP_UTF8, 0, text, -1, wide, LONGEST_TEXT))
        return;
    HFONT font = CreateFontW(-(int)lroundf(size), 0, 0, 0, weight, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
        CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, weight == SEMIBOLD ? L"Segoe UI Semibold" : L"Segoe UI");
    HGDIOBJ before = SelectObject(to, font);
    DrawTextW(to, wide, -1, where, how | DT_NOPREFIX);
    SelectObject(to, before);
    DeleteObject(font);
}

// How much of a pixel the letters cover: they are white on black, so many finer pixels to a row.
static float covered(const uint8_t *letters, size_t row, int x, int y)
{
    unsigned all = 0;
    for (size_t down = 0; down < FINER; down++)
        for (size_t across = 0; across < FINER; across++)
            all += letters[(((size_t)y * FINER + down) * row + (size_t)x * FINER + across) * 4 + 1];
    return (float)all / (255 * FINER * FINER);
}

void paper_write(Paper *paper, Area area, const char *text, float size, Weight weight, Colour colour, Fit fit)
{
    if (fit == ONE_LINE) {  // what lies beyond its end need not be looked at
        int end = area.left + paper_measure(text, size, weight, 0, fit).width + 1;
        area.right = end < area.right ? end : area.right;
    }
    Area seen = within_paper(paper, area);
    int width = area.right - area.left, height = area.bottom - area.top;
    if (seen.left >= seen.right || seen.top >= seen.bottom)
        return;
    BITMAPINFO form = {.bmiHeader = {
        .biSize = sizeof(BITMAPINFOHEADER),
        .biWidth = width * FINER,
        .biHeight = -height * FINER,
        .biPlanes = 1,
        .biBitCount = 32,
        .biCompression = BI_RGB,
    }};
    uint8_t *letters = nullptr;
    HDC to = CreateCompatibleDC(nullptr);
    HBITMAP bitmap = CreateDIBSection(to, &form, DIB_RGB_COLORS, (void **)&letters, nullptr, 0);
    if (bitmap) {
        HGDIOBJ before = SelectObject(to, bitmap);
        RECT where = {0, 0, width * FINER, height * FINER};
        SetBkMode(to, TRANSPARENT);
        SetTextColor(to, RGB(255, 255, 255));
        write(to, text, size * FINER, weight, &where, kFits[fit]);
        GdiFlush();
        for (int y = seen.top; y < seen.bottom; y++)
            for (int x = seen.left; x < seen.right; x++)
                blend(pixel_at(paper, x, y), colour, covered(letters, (size_t)width * FINER, x - area.left, y - area.top));
        SelectObject(to, before);
        DeleteObject(bitmap);
    }
    DeleteDC(to);
}

Extent paper_measure(const char *text, float size, Weight weight, int width, Fit fit)
{
    HDC to = CreateCompatibleDC(nullptr);
    RECT where = {0, 0, width * FINER, 0};
    write(to, text, size * FINER, weight, &where, (kFits[fit] & ~(UINT)(DT_END_ELLIPSIS | DT_VCENTER | DT_CENTER)) | DT_CALCRECT);
    DeleteDC(to);
    return (Extent){(where.right + FINER - 1) / FINER, (where.bottom + FINER - 1) / FINER};
}
