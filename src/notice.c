#include "notice.h"

#include "paper.h"

#include <math.h>

enum { WIDEST = 560, MARGIN = 20, PADDING = 22, GAP = 8, CORNER = 14, TITLE = 19, TEXT = 14 };  // at a scale of 1

static const Colour kCard = {255, 252, 255, 0.9f};
static const Colour kLetters = {84, 48, 96, 1};  // a deep plum

Picture notice_write(const char *title, const char *text, int width_of_view, float scale)
{
    int padding = (int)(PADDING * scale), gap = (int)(GAP * scale);
    int width = (int)fminf(WIDEST * scale, (float)width_of_view - 2 * MARGIN * scale), inside = width - 2 * padding;
    if (width < 4 * padding)
        return (Picture){};  // no room to read anything

    int below_title = padding + paper_measure(title, TITLE * scale, SEMIBOLD, inside, WORDS_BREAK).height;
    int bottom = below_title + gap + paper_measure(text, TEXT * scale, REGULAR, inside, WORDS_BREAK).height;
    Paper *paper = paper_create(width, bottom + padding);
    if (!paper)
        return (Picture){};
    paper_card(paper, (Area){0, 0, width, bottom + padding}, CORNER * scale, kCard);
    paper_write(paper, (Area){padding, padding, width - padding, below_title}, title, TITLE * scale, SEMIBOLD, kLetters, WORDS_BREAK);
    paper_write(paper, (Area){padding, below_title + gap, width - padding, bottom}, text, TEXT * scale, REGULAR, kLetters, WORDS_BREAK);
    return paper_finish(paper);
}
