// What the owner's buttons and notices are painted on: cards with round corners, and letters. Lengths are pixels.
#pragma once

#include "picture.h"

typedef struct Area {
    int left, top, right, bottom;  // right and bottom are past the last
} Area;

static inline bool area_holds(Area area, int x, int y) { return x >= area.left && x < area.right && y >= area.top && y < area.bottom; }

typedef struct Colour {
    uint8_t red, green, blue;
    float alpha;  // 0 to 1
} Colour;

// The colours that all of them share.
static const Colour kLetters = {84, 48, 96, 1}, kQuiet = {134, 100, 146, 1};  // a deep plum, and for what matters less
static const Colour kButton = {238, 222, 244, 1}, kUnderMouse = {255, 214, 231, 1}, kOn = {206, 58, 124, 1};
static const Colour kOnLetters = {255, 255, 255, 1}, kOnQuiet = {255, 222, 236, 1};  // the same on a button that is on
static const Colour kLine = {222, 200, 228, 1};
static inline Colour colour_of_card(float alpha) { return (Colour){255, 252, 255, alpha}; }

typedef enum Weight { REGULAR = 400, SEMIBOLD = 600 } Weight;

typedef enum Fit {
    ONE_LINE,    // in the middle of the height, from the left, with dots at the end of what is too long
    CENTRED,     // the same, in the middle of the width as well
    WORDS_BREAK  // where a line ends; from the top
} Fit;

typedef struct Paper Paper;

Paper *paper_create(int width, int height);  // clear throughout; null if there is no memory for it
Picture paper_finish(Paper *paper);          // what was painted, for the caller to free; the paper is gone

void paper_keep_within(Paper *paper, Area area);  // from now on nothing is painted outside it
void paper_card(Paper *paper, Area area, float corner, Colour colour);
void paper_point(Paper *paper, Area area, bool to_right, Colour colour);  // a triangle that fills it, and points to the right or left
void paper_write(Paper *paper, Area area, const char *text, float size, Weight weight, Colour colour, Fit fit);

// How wide and high a text is; with WORDS_BREAK its lines are no longer than the width.
typedef struct Extent {
    int width, height;
} Extent;

Extent paper_measure(const char *text, float size, Weight weight, int width, Fit fit);
