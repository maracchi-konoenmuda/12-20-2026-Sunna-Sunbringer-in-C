#include "controls.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

// At a scale of 1.
enum { MARGIN = 12, PADDING = 9, INSIDE = 178, WIDER = 250, HIGH = 25, GAP = 4, HEADING = 17, BETWEEN_GROUPS = 7, SIDE = 9, KEY_GAP = 6 };
static const float kLabelSize = 12.5f, kKeySize = 10.5f, kHeadingSize = 11;

void controls_add(Controls *controls, const char *group, const char *label, Key key, Deed deed, const Clip *clip)
{
    if (controls->count == MOST_CONTROLS)
        return;
    Control *control = &controls->all[controls->count++];
    *control = (Control){.group = group, .key = key, .deed = deed, .clip = clip};
    snprintf(control->label.text, NAME_SIZE, "%s", label);
}

void controls_clear(Controls *controls)
{
    controls->count = 0;
    controls->noted = nullptr;
    *controls->note.text = 0;
}

void controls_note(Controls *controls, const char *group, const char *note)
{
    controls->noted = group;
    snprintf(controls->note.text, NAME_SIZE, "%s", note);
}

void controls_free(Controls *controls) { picture_free(&controls->picture); }

static int scaled_to(int length, float scale) { return (int)lroundf((float)length * scale); }

static int width_of(const Control *control, float scale, bool without_keys)
{
    int width = 2 * scaled_to(SIDE, scale) + paper_measure(control->label.text, kLabelSize * scale, SEMIBOLD, 0, ONE_LINE).width;
    if (control->key && !without_keys)
        width += scaled_to(KEY_GAP, scale) + paper_measure(key_label(control->key, (char[2]){}), kKeySize * scale, REGULAR, 0, ONE_LINE).width;
    return width;
}

static bool begins_group(const Controls *controls, int number)
{
    const char *group = controls->all[number].group;
    return number == 0 || group != controls->all[number - 1].group;
}

// How close together they are, in pixels.
typedef struct Room {
    int margin, padding, between_groups, heading, gap, inside;
    bool without_keys;
} Room;

// The closer, the less there is.
static Room room_for(int closeness, int width, float scale)
{
    Room room = {scaled_to(MARGIN, scale), scaled_to(PADDING, scale), scaled_to(BETWEEN_GROUPS, scale), scaled_to(HEADING, scale),
        scaled_to(GAP, scale), scaled_to(INSIDE, scale), false};
    if (closeness > 0) {
        room.margin /= 3;
        room.padding = room.padding * 2 / 3;
        room.between_groups /= 2;
        room.heading = room.heading * 5 / 6;
    }
    if (closeness > 1) {  // and wider, but the greater half of the window stays free
        int widest = width * 9 / 20 - 2 * (room.margin + room.padding), wider = scaled_to(WIDER, scale);
        if (closeness == 2 && wider < widest)
            widest = wider;
        room.inside = widest > room.inside ? widest : room.inside;
    }
    if (closeness > 2) {
        room.gap = room.between_groups = scaled_to(2, scale);
        room.without_keys = true;
    }
    return room;
}

// Puts each group under the one before it, its buttons in rows; one that does not fit any more begins a column beside them.
// Gives how many columns there are.
static int place(Controls *controls, int height, const Room *room)
{
    float scale = controls->scale;
    int high = scaled_to(HIGH, scale), gap = room->gap, inside = room->inside, first = room->margin + room->padding;
    int left = first, top = first, columns = 1;
    for (int i = 0, end; i < controls->count; i = end) {
        int heading = controls->all[i].group ? room->heading : 0, x = 0, y = heading;
        for (end = i; end < controls->count && (end == i || !begins_group(controls, end)); end++) {
            int wide = width_of(&controls->all[end], scale, room->without_keys);
            if (x && x + wide > inside) {
                x = 0;
                y += high + gap;
            }
            controls->all[end].area = (Area){x, y, x + wide, y + high};
            x += wide + gap;
        }
        if (i && top + y + high > height - first) {
            columns++;
            left += inside + 2 * gap;
            top = first;
        }
        for (int k = i; k < end; k++) {
            Area *area = &controls->all[k].area;
            *area = (Area){area->left + left, area->top + top, area->right + left, area->bottom + top};
        }
        top += y + high + room->between_groups;
    }
    return columns;
}

void controls_lay_out(Controls *controls, int width, int height, float scale, bool hidden)
{
    Room room;
    controls->scale = scale;
    controls->hidden = hidden;
    controls->under = -1;
    controls->area = (Area){};
    picture_free(&controls->picture);
    int closeness = 0, columns;
    do {  // closer together, they may do with one column
        room = room_for(closeness, width, scale);
        columns = place(controls, height, &room);
    } while (columns > 1 && ++closeness < 4);
    int right = room.margin + room.padding + (hidden ? 0 : room.inside), bottom = 0;
    for (int i = 0; i < controls->count; i++) {
        Control *control = &controls->all[i];
        int corner = room.margin + room.padding;
        if (hidden && control->deed == DO_HIDE)
            control->area = (Area){corner, corner, corner + width_of(control, scale, false), corner + scaled_to(HIGH, scale)};
        else if (hidden)
            control->area = (Area){};
        right = right > control->area.right ? right : control->area.right;
        bottom = bottom > control->area.bottom ? bottom : control->area.bottom;
    }
    if (right + room.padding + room.margin <= width && bottom + room.padding <= height)
        controls->area = (Area){room.margin, room.margin, right + room.padding, bottom + room.padding};
    else  // there is no room for them
        for (int i = 0; i < controls->count; i++)
            controls->all[i].area = (Area){};
    controls->heading = room.heading;
    controls->inside = room.inside;
    controls->without_keys = room.without_keys && !hidden;
}

void controls_point(Controls *controls, int x, int y)
{
    int width = scaled_to(2 * MARGIN + 2 * PADDING + INSIDE, controls->scale);
    controls->near = x >= 0 && y >= 0 && x < width && y < 2 * width;
    Control *under = controls_at(controls, x, y);
    controls->under = under ? (int)(under - controls->all) : -1;
}

bool controls_are_seen(const Controls *controls) { return controls->area.right && (!controls->hidden || controls->near); }

Control *controls_at(Controls *controls, int x, int y)
{
    if (!controls_are_seen(controls))
        return nullptr;
    for (int i = 0; i < controls->count; i++)
        if (area_holds(controls->all[i].area, x, y))
            return &controls->all[i];
    return nullptr;
}

Control *controls_by_deed(Controls *controls, Deed deed)
{
    for (int i = 0; i < controls->count; i++)
        if (controls->all[i].deed == deed)
            return &controls->all[i];
    return nullptr;
}

Control *controls_by_key(Controls *controls, Key key)
{
    for (int i = 0; i < controls->count; i++)
        if (key && controls->all[i].key == key)
            return &controls->all[i];
    return nullptr;
}

static Area from_corner(const Controls *controls, Area area)
{
    int left = controls->area.left, top = controls->area.top;
    return (Area){area.left - left, area.top - top, area.right - left, area.bottom - top};
}

static void paint_control(const Controls *controls, int number, Paper *paper)
{
    const Control *control = &controls->all[number];
    float scale = controls->scale;
    Area area = from_corner(controls, control->area);
    if (control->group && begins_group(controls, number)) {
        Area heading = {area.left + scaled_to(2, scale), area.top - controls->heading, area.left + controls->inside, area.top};
        char text[2 * NAME_SIZE];
        bool noted = controls->noted == control->group && *controls->note.text;
        snprintf(text, sizeof text, noted ? "%s  \u00b7  %s" : "%s", control->group, controls->note.text);
        paper_write(paper, heading, text, kHeadingSize * scale, SEMIBOLD, kQuiet, ONE_LINE);
    }
    paper_card(paper, area, 8 * scale, control->on ? kOn : number == controls->under ? kUnderMouse : kButton);
    area.left += scaled_to(SIDE, scale);
    paper_write(paper, area, control->label.text, kLabelSize * scale, SEMIBOLD, control->on ? kOnLetters : kLetters, ONE_LINE);
    if (control->key && !controls->without_keys) {
        const char *key = key_label(control->key, (char[2]){});
        area.right -= scaled_to(SIDE, scale);
        area.left = area.right - paper_measure(key, kKeySize * scale, REGULAR, 0, ONE_LINE).width;
        area.right += scaled_to(2, scale);
        paper_write(paper, area, key, kKeySize * scale, REGULAR, control->on ? kOnQuiet : kQuiet, ONE_LINE);
    }
}

void controls_paint(Controls *controls)
{
    uint64_t on = 0;
    for (int i = 0; i < controls->count; i++)
        on |= (uint64_t)controls->all[i].on << i;
    if (!controls->area.right || (controls->picture.pixels && on == controls->painted_on && controls->under == controls->painted_under && !strcmp(controls->note.text, controls->painted_note.text)))
        return;
    picture_free(&controls->picture);
    int width = controls->area.right - controls->area.left, height = controls->area.bottom - controls->area.top;
    Paper *paper = paper_create(width, height);
    if (!paper)
        return;
    paper_card(paper, (Area){0, 0, width, height}, 13 * controls->scale, colour_of_card(0.92f));
    for (int i = 0; i < controls->count; i++)
        if (controls->all[i].area.right)
            paint_control(controls, i, paper);
    controls->picture = paper_finish(paper);
    controls->version++;
    controls->painted_on = on;
    controls->painted_note = controls->note;
    controls->painted_under = controls->under;
}
