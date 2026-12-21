#include "clip_list.h"

#include "alike.h"
#include "clip.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// At a scale of 1.
enum { MARGIN = 12, WIDE = 336, NARROWEST = 220, PADDING = 10, FIELD = 30, BELOW_FIELD = 24, HEADING = 30, ROW = 38, WHY = 27, BAR = 4, SIDE = 9 };

static const Colour kField = {255, 255, 255, 1}, kAccent = {190, 44, 110, 1}, kFaint = {128, 106, 138, 1};
static const Colour kUnder = {255, 232, 242, 1}, kChosen = {250, 214, 230, 1}, kBar = {206, 180, 214, 0.9f}, kWhyNot = {168, 62, 72, 1};

static int to_scale(const ClipList *list, int length) { return (int)lroundf((float)length * list->scale); }

static uint32_t group_count(const Character *character)
{
    uint32_t count = 0;
    for (uint32_t i = 0; i < character->clip_count; i++)
        count += !i || strcmp(character->clips[i].head->group.text, character->clips[i - 1].head->group.text);
    return count;
}

static char lower(char letter) { return letter >= 'A' && letter <= 'Z' ? (char)(letter - 'A' + 'a') : letter; }

static bool has(const char *text, const char *word, size_t length)
{
    for (; *text; text++) {
        size_t same = 0;
        while (same < length && text[same] && lower(text[same]) == lower(word[same]))
            same++;
        if (same == length)
            return true;
    }
    return false;
}

static bool is_found(const ClipHead *clip, const char *search)
{
    while (*search) {
        size_t length = strcspn(search, " ");
        if (length && !has(clip->plain.text, search, length) && !has(clip->name.text, search, length) && !has(clip->group.text, search, length))
            return false;
        search += length + (search[length] == ' ');
    }
    return true;
}

// "A", "A and B", "A, B and C": the names of the outfits that have the clip. Gives how many.
static int name_outfits(const ClipList *list, const Clip *clip, Reason *names)
{
    const char *all[1 + MOST_OUTFITS];
    int count = 0;
    for (int i = 0; i < list->outfit_count; i++) {
        const Character *outfit = &list->outfits[i]->character;
        const Clip *there = alike_clip(list->character, outfit, clip);
        if (there && clip_can_be_played(there))
            all[count++] = outfit->outfit;
    }
    size_t length = 0;
    *names = (Reason){};
    for (int i = 0; i < count; i++)
        length += (size_t)snprintf(names->text + length, sizeof names->text - length, "%s%s", !i ? "" : i == count - 1 ? " and " : ", ", all[i]);
    return count;
}

// What becomes of what only that outfit has, if it has clips of its own and none for this one; false if there is nothing to be said.
static bool left_out_of(const Swing *outfit, const Clip *clip, OwnMoves *own)
{
    if (!clip || !clip_can_be_played(clip) || !clip->head->leaves_outfit)
        return false;
    *own = swing_own_in(outfit, clip);
    return own->swings || own->stays;
}

void clip_list_about(const ClipList *list, const Clip *clip, Reason *about)
{
    *about = (Reason){};
    OwnMoves own;
    if (!clip_can_be_played(clip)) {
        refuse(about, "%s", clip->head->why_not.text);
    } else if (clip->head->use == CLIP_DANCE && list->outfit_count > 1) {
        Reason in;
        int count = name_outfits(list, clip, &in);
        refuse(about, "In the outfit%s %.400s.", count == 1 ? "" : "s", in.text);
        for (int i = 0; i < list->outfit_count; i++) {
            const Character *outfit = &list->outfits[i]->character;
            size_t length = strlen(about->text);
            if (left_out_of(list->outfits[i], alike_clip(list->character, outfit, clip), &own))
                snprintf(about->text + length, sizeof about->text - length, " In %s nothing moves its own clothes: %s.", outfit->outfit,
                    !own.stays ? "they only swing" : own.swings ? "some swing, some stay as built" : "they stay as built");
        }
    } else {
        for (int i = 0; i < list->outfit_count; i++)
            if (list->outfits[i]->character.clips == list->character->clips && left_out_of(list->outfits[i], clip, &own))
                refuse(about, "No clip moves what only %s has here: %s.", list->character->outfit,
                    !own.stays ? "it only swings" : own.swings ? "some of it swings, some stays as built" : "it stays as built");
    }
}

static int height_of(const ClipList *list, const ListRow *row)
{
    Reason about = {};
    if (row->clip)
        clip_list_about(list, row->clip, &about);
    return to_scale(list, !row->clip ? HEADING : *about.text ? ROW + WHY : ROW);
}

static int top_of_rows(const ClipList *list) { return list->area.top + to_scale(list, PADDING + FIELD + BELOW_FIELD); }
static int bottom_of_rows(const ClipList *list) { return list->area.bottom - to_scale(list, PADDING); }

static int height_of_all(const ClipList *list)
{
    int height = 0;
    for (int i = 0; i < list->row_count; i++)
        height += height_of(list, &list->rows[i]);
    return height;
}

static void stay_within(ClipList *list)
{
    int most = height_of_all(list) - (bottom_of_rows(list) - top_of_rows(list));
    list->scrolled = list->scrolled > most ? most : list->scrolled;
    list->scrolled = list->scrolled < 0 ? 0 : list->scrolled;
    list->changed = true;
}

// Those rows that the search and the open groups leave. While something is searched for, all groups with anything found are open.
static void gather(ClipList *list)
{
    const Character *character = list->character;
    uint32_t group = UINT32_MAX;
    const char *called = nullptr;
    list->row_count = list->found = 0;
    for (uint32_t i = 0; i < character->clip_count; i++) {
        const ClipHead *clip = character->clips[i].head;
        if (!called || strcmp(called, clip->group.text))
            group++;
        called = clip->group.text;
        if (!is_found(clip, list->search))
            continue;
        list->found++;
        if (!list->row_count || list->rows[list->row_count - 1].group != group)
            list->rows[list->row_count++] = (ListRow){.group = group};
        if (*list->search || list->unfolded[group])
            list->rows[list->row_count++] = (ListRow){.group = group, .clip = &character->clips[i]};
    }
    list->under = -1;
    stay_within(list);
}

bool clip_list_create(const Character *character, ClipList *list)
{
    uint32_t groups = group_count(character);
    *list = (ClipList){
        .character = character,
        .unfolded = calloc((size_t)groups + 1, sizeof *list->unfolded),
        .rows = calloc((size_t)groups + character->clip_count + 1, sizeof *list->rows),
        .chosen = -1,
        .under = -1,
        .scale = 1,
    };
    if (!list->unfolded || !list->rows) {
        clip_list_free(list);
        return false;
    }
    gather(list);
    return true;
}

void clip_list_free(ClipList *list)
{
    free(list->unfolded);
    free(list->rows);
    picture_free(&list->picture);
    *list = (ClipList){};
}

void clip_list_knows_outfit(ClipList *list, const Swing *outfit)
{
    if (list->outfit_count > MOST_OUTFITS)
        return;
    list->outfits[list->outfit_count++] = outfit;
    list->changed = true;
}

void clip_list_lay_out(ClipList *list, int width, int height, float scale)
{
    list->scale = scale;
    list->area = (Area){};
    picture_free(&list->picture);
    int margin = to_scale(list, MARGIN), wide = to_scale(list, WIDE), narrowest = to_scale(list, NARROWEST);
    wide = wide > width * 9 / 20 ? width * 9 / 20 : wide;  // the rest is hers
    wide = wide < narrowest ? narrowest : wide;
    if (list->open && wide <= width - 2 * margin && height - 2 * margin >= to_scale(list, 2 * PADDING + FIELD + BELOW_FIELD + 2 * ROW))
        list->area = (Area){width - margin - wide, margin, width - margin, height - margin};
    stay_within(list);
}

void clip_list_open(ClipList *list, bool open)
{
    list->open = list->typing = open;
    list->changed = true;
}

static int top_of(const ClipList *list, int row)
{
    int top = top_of_rows(list) - list->scrolled;
    for (int i = 0; i < row; i++)
        top += height_of(list, &list->rows[i]);
    return top;
}

static void choose(ClipList *list, int row)
{
    list->chosen = row;
    list->changed = true;
    if (row < 0)
        return;
    int top = top_of(list, row), bottom = top + height_of(list, &list->rows[row]);
    if (bottom > bottom_of_rows(list))
        list->scrolled += bottom - bottom_of_rows(list);
    if (top < top_of_rows(list))
        list->scrolled -= top_of_rows(list) - top;
    stay_within(list);
}

void clip_list_show(ClipList *list, const Clip *clip)
{
    for (int again = 0; again < 2; again++) {
        for (int i = 0; i < list->row_count; i++)
            if (clip && list->rows[i].clip == clip) {
                choose(list, i);
                return;
            }
        uint32_t group = 0;
        for (uint32_t i = 1; i < list->character->clip_count && &list->character->clips[i - 1] != clip; i++)
            group += strcmp(list->character->clips[i].head->group.text, list->character->clips[i - 1].head->group.text) != 0;
        if (!clip)
            return;
        list->unfolded[group] = true;
        gather(list);
    }
}

void clip_list_playing(ClipList *list, const Clip *clip)
{
    if (list->playing == clip)
        return;
    list->playing = clip;
    list->changed = true;
}

static void search_anew(ClipList *list)
{
    list->scrolled = 0;
    gather(list);
    choose(list, *list->search && list->row_count > 1 ? 1 : -1);
}

void clip_list_type(ClipList *list, uint32_t letter)
{
    size_t length = strlen(list->search);
    if (letter == '\b') {
        while (length && (list->search[length - 1] & 0xC0) == 0x80)  // all bytes of one letter
            length--;
        if (length)
            list->search[length - 1] = 0;
    } else {
        char bytes[5] = {};
        if (letter < ' ' || letter == 0x7F || letter > 0xFFFF || (letter >= 0xD800 && letter < 0xE000))
            return;
        if (letter < 0x80) {
            bytes[0] = (char)letter;
        } else if (letter < 0x800) {
            bytes[0] = (char)(0xC0 | letter >> 6);
            bytes[1] = (char)(0x80 | (letter & 63));
        } else {
            bytes[0] = (char)(0xE0 | letter >> 12);
            bytes[1] = (char)(0x80 | (letter >> 6 & 63));
            bytes[2] = (char)(0x80 | (letter & 63));
        }
        if (length + strlen(bytes) > LONGEST_SEARCH)
            return;
        strcpy(list->search + length, bytes);
    }
    search_anew(list);
}

void clip_list_search(ClipList *list, const char *search)
{
    snprintf(list->search, sizeof list->search, "%s", search);
    search_anew(list);
}

void clip_list_move(ClipList *list, int rows)
{
    if (!list->row_count)
        return;
    int row = list->chosen < 0 && rows > 0 ? rows - 1 : list->chosen + rows;
    choose(list, row < 0 ? 0 : row >= list->row_count ? list->row_count - 1 : row);
}

void clip_list_scroll(ClipList *list, float notches)
{
    list->scrolled -= (int)lroundf(notches * 3 * (float)to_scale(list, ROW));
    list->under = -1;
    stay_within(list);
}

static int row_at(const ClipList *list, int x, int y)
{
    if (!area_holds(list->area, x, y) || y < top_of_rows(list) || y >= bottom_of_rows(list))
        return -1;
    int bottom = top_of_rows(list) - list->scrolled;
    for (int i = 0; i < list->row_count; i++)
        if (y < (bottom += height_of(list, &list->rows[i])))
            return i;
    return -1;
}

void clip_list_point(ClipList *list, int x, int y)
{
    int under = row_at(list, x, y);
    if (under == list->under)
        return;
    list->under = under;
    list->changed = true;
}

static const Clip *take_row(ClipList *list, int number)
{
    if (number < 0)
        return nullptr;
    ListRow row = list->rows[number];
    choose(list, number);
    if (row.clip) {
        if (!clip_can_be_played(row.clip))
            return nullptr;
        list->typing = false;  // so that the keys are free to have her do something else
        return row.clip;
    }
    if (!*list->search) {
        list->unfolded[row.group] = !list->unfolded[row.group];
        gather(list);
    }
    return nullptr;
}

const Clip *clip_list_touch(ClipList *list, int x, int y)
{
    int row = row_at(list, x, y);
    if (row < 0 && y < top_of_rows(list))
        list->typing = true;
    list->changed = true;
    return take_row(list, row);
}

const Clip *clip_list_enter(ClipList *list) { return take_row(list, list->chosen); }

Area clip_list_row_area(const ClipList *list, int row)
{
    int top = top_of(list, row), bottom = top + height_of(list, &list->rows[row]), highest = top_of_rows(list), lowest = bottom_of_rows(list);
    top = top < highest ? highest : top;
    bottom = bottom > lowest ? lowest : bottom;
    int side = to_scale(list, PADDING / 2);
    return !list->area.right || top >= bottom ? (Area){} : (Area){list->area.left + side, top, list->area.right - side, bottom};
}

static void paint_search(const ClipList *list, Paper *paper, int width)
{
    int padding = to_scale(list, PADDING), side = to_scale(list, SIDE), high = to_scale(list, FIELD), rim = to_scale(list, 1);
    rim = rim ? rim : 1;
    Area field = {padding, padding, width - padding, padding + high};
    float size = 13.5f * list->scale;
    paper_card(paper, field, 8 * list->scale, list->typing ? kOn : kLine);
    paper_card(paper, (Area){field.left + rim, field.top + rim, field.right - rim, field.bottom - rim}, 7 * list->scale, kField);
    Area text = {field.left + side, field.top, field.right - side, field.bottom};
    if (*list->search)
        paper_write(paper, text, list->search, size, REGULAR, kLetters, ONE_LINE);
    else
        paper_write(paper, (Area){text.left + to_scale(list, 4), text.top, text.right, text.bottom}, "Search the clips", size, REGULAR, kFaint, ONE_LINE);
    if (list->typing) {  // a stroke where the next letter goes
        int after = text.left + (*list->search ? paper_measure(list->search, size, REGULAR, 0, ONE_LINE).width : 0);
        after = after > text.right ? text.right : after;
        paper_card(paper, (Area){after, field.top + high / 4, after + rim, field.bottom - high / 4}, 0, kAccent);
    }
    char count[64];
    snprintf(count, sizeof count, "%d of %u clips", list->found, list->character->clip_count);
    paper_write(paper, (Area){text.left, field.bottom, text.right, field.bottom + to_scale(list, BELOW_FIELD)}, count, 11 * list->scale, REGULAR,
        kQuiet, ONE_LINE);
}

static void paint_row(const ClipList *list, int number, Area area, Paper *paper)
{
    const ListRow *row = &list->rows[number];
    float scale = list->scale;
    int side = to_scale(list, SIDE);
    if (number == list->chosen || number == list->under)
        paper_card(paper, area, 7 * scale, number == list->chosen ? kChosen : kUnder);
    Area text = {area.left + side, area.top, area.right - side, area.bottom};
    if (!row->clip) {
        const Clip *first = nullptr;
        uint32_t group = 0, in_group = 0;
        for (uint32_t i = 0; i < list->character->clip_count; i++) {
            const Clip *clip = &list->character->clips[i];
            group += i && strcmp(clip->head->group.text, clip[-1].head->group.text);
            if (group != row->group || !is_found(clip->head, list->search))
                continue;
            first = first ? first : clip;
            in_group++;
        }
        bool open = *list->search || list->unfolded[row->group];
        char count[32];
        snprintf(count, sizeof count, "%u", in_group);
        paper_write(paper, text, open ? "\u25BE" : "\u25B8", 12 * scale, REGULAR, kQuiet, ONE_LINE);
        text.left += to_scale(list, 16);
        paper_write(paper, text, first ? first->head->group.text : "", 13 * scale, SEMIBOLD, kLetters, ONE_LINE);
        text.left = text.right - paper_measure(count, 11 * scale, REGULAR, 0, ONE_LINE).width;
        paper_write(paper, text, count, 11 * scale, REGULAR, kQuiet, ONE_LINE);
        return;
    }
    const ClipHead *clip = row->clip->head;
    bool good = clip_can_be_played(row->clip), playing = row->clip == list->playing;
    int middle = area.top + to_scale(list, ROW * 11 / 20), below = area.top + to_scale(list, ROW - 3);
    text.left += to_scale(list, 16);
    if (playing)
        paper_card(paper, (Area){area.left + side, middle - to_scale(list, 11), area.left + side + to_scale(list, 6), middle - to_scale(list, 5)},
            3 * scale, kAccent);
    paper_write(paper, (Area){text.left, area.top + to_scale(list, 2), text.right, middle}, clip->plain.text, 13 * scale, playing ? SEMIBOLD : REGULAR,
        !good ? kFaint : playing ? kAccent : kLetters, ONE_LINE);
    paper_write(paper, (Area){text.left, middle, text.right, below}, clip->name.text, 10 * scale, REGULAR, good ? kQuiet : kFaint, ONE_LINE);
    Reason about;
    clip_list_about(list, row->clip, &about);
    if (*about.text)
        paper_write(paper, (Area){text.left, below, text.right, area.bottom}, about.text, 10 * scale, REGULAR, good ? kQuiet : kWhyNot, WORDS_BREAK);
}

void clip_list_paint(ClipList *list)
{
    if (!list->area.right || (list->picture.pixels && !list->changed))
        return;
    picture_free(&list->picture);
    int width = list->area.right - list->area.left, height = list->area.bottom - list->area.top;
    Paper *paper = paper_create(width, height);
    if (!paper)
        return;
    paper_card(paper, (Area){0, 0, width, height}, 13 * list->scale, colour_of_card(0.94f));
    paint_search(list, paper, width);

    int highest = top_of_rows(list) - list->area.top, lowest = bottom_of_rows(list) - list->area.top, side = to_scale(list, PADDING / 2);
    paper_keep_within(paper, (Area){0, highest, width, lowest});
    int top = highest - list->scrolled, all = height_of_all(list), seen = lowest - highest;
    for (int i = 0; i < list->row_count && top < lowest; i++) {
        int bottom = top + height_of(list, &list->rows[i]);
        if (bottom > highest)
            paint_row(list, i, (Area){side, top, width - side, bottom}, paper);
        top = bottom;
    }
    if (all > seen) {  // where in all of it that is
        int length = (int)((int64_t)seen * seen / all), from = highest + (int)((int64_t)list->scrolled * seen / all), bar = to_scale(list, BAR);
        paper_card(paper, (Area){width - bar, from, width, from + length}, 2 * list->scale, kBar);
    }
    list->picture = paper_finish(paper);
    list->version++;
    list->changed = false;
}

bool clip_list_dress(ClipList *list, const Character *character)
{
    ClipList worn;
    if (!clip_list_create(character, &worn))
        return false;
    // A group is known by the first clip in it.
    uint32_t group = UINT32_MAX, before = UINT32_MAX;
    for (uint32_t i = 0; i < character->clip_count; i++) {
        const char *called = character->clips[i].head->group.text;
        if (i && !strcmp(called, character->clips[i - 1].head->group.text))
            continue;
        group++;
        before = UINT32_MAX;
        for (uint32_t k = 0; k < list->character->clip_count; k++) {
            const char *there = list->character->clips[k].head->group.text;
            before += !k || strcmp(there, list->character->clips[k - 1].head->group.text);
            if (!strcmp(there, called)) {
                worn.unfolded[group] = list->unfolded[before];
                break;
            }
        }
    }
    const Clip *chosen = list->chosen < 0 ? nullptr : alike_clip(list->character, character, list->rows[list->chosen].clip);
    bool *unfolded = worn.unfolded;
    ListRow *rows = worn.rows;
    free(list->unfolded);
    free(list->rows);
    list->character = character;
    list->unfolded = unfolded;
    list->rows = rows;
    list->playing = nullptr;
    list->chosen = -1;
    gather(list);
    for (int i = 0; chosen && i < list->row_count; i++)
        if (list->rows[i].clip == chosen)
            list->chosen = i;
    return true;
}
