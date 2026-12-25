#include "replay_bar.h"

#include <math.h>
#include <stdio.h>

// At a scale of 1.
enum { MARGIN = 12, CLOSER = 4, PADDING = 8, BUTTON = 28, HIGH = 25, GAP = 4, SPEED = 40, TIME = 62, LIVE = 52, TRACK_HIGH = 22 };
enum { KNOB = 6, LINE = 4, HINT = 15, SHORTEST_TRACK = 120, ROOMY = 560 };
static const float kLabelSize = 12.5f, kHintSize = 10.5f;

static const char kHint[] = "%s: pause, go on   \u00b7   , and . : one picture   \u00b7   Backspace: backwards   \u00b7   \u2212 and = : speed   \u00b7   End: live";

static const char *const kNames[BAR_PARTS] = {[BAR_BACKWARDS] = "backwards", [BAR_PAUSE] = "pause", [BAR_ONE_BACK] = "one back",
    [BAR_ONE_ON] = "one on", [BAR_SPEED] = "speed", [BAR_TRACK] = "track", [BAR_LIVE] = "live"};

static Words hint_with(Key pause)
{
    char letter[2];
    Words hint;
    snprintf(hint.text, WORDS_SIZE, kHint, key_name(pause, letter));
    return hint;
}

static int to_scale(const ReplayBar *bar, float length) { return (int)lroundf(length * bar->scale); }

void replay_bar_free(ReplayBar *bar) { picture_free(&bar->picture); }

// ---- Where its parts are ----

static Area next_to(int *left, int top, int width, int height, int gap)
{
    Area area = {*left, top, *left + width, top + height};
    *left += width + gap;
    return area;
}

void replay_bar_lay_out(ReplayBar *bar, int left, int right, int height, float scale)
{
    picture_free(&bar->picture);
    *bar = (ReplayBar){.scale = scale, .version = bar->version};
    int wide = right - left - 2 * to_scale(bar, MARGIN), padding = to_scale(bar, PADDING), gap = to_scale(bar, GAP), high = to_scale(bar, HIGH);
    bool roomy = wide >= to_scale(bar, ROOMY);  // for all of it in one row
    int margin = to_scale(bar, roomy ? MARGIN : CLOSER);
    Area all = {left + margin, 0, right - margin, height - margin};
    all.top = all.bottom - 2 * padding - high - (roomy ? 0 : to_scale(bar, TRACK_HIGH) + gap);
    int buttons = 4 * to_scale(bar, BUTTON) + to_scale(bar, SPEED) + 4 * gap, live = to_scale(bar, LIVE);
    if (all.right - all.left < 2 * padding + buttons + 2 * gap + live || all.top < height / 2)
        return;

    bar->area = all;
    int x = all.left + padding, top = all.bottom - padding - high;
    for (BarPart part = BAR_BACKWARDS; part <= BAR_SPEED; part++)
        bar->parts[part] = next_to(&x, top, to_scale(bar, part == BAR_SPEED ? SPEED : BUTTON), high, gap);
    bar->parts[BAR_LIVE] = (Area){all.right - padding - live, top, all.right - padding, top + high};
    int time = to_scale(bar, TIME), knob = to_scale(bar, KNOB);
    if (roomy) {
        bar->time = next_to(&x, top, time, high, gap);
        bar->parts[BAR_TRACK] = (Area){x + knob, all.top + padding / 2, bar->parts[BAR_LIVE].left - 2 * gap - knob, 0};
        bar->parts[BAR_TRACK].bottom = bar->parts[BAR_TRACK].top + to_scale(bar, TRACK_HIGH);
        Area hint = {bar->parts[BAR_TRACK].left, bar->parts[BAR_TRACK].bottom - to_scale(bar, 1), bar->parts[BAR_TRACK].right, all.bottom - gap / 2};
        if (paper_measure(hint_with(' ').text, kHintSize * scale, REGULAR, 0, ONE_LINE).width <= hint.right - hint.left)
            bar->hint = hint;
    } else {
        top = all.top + padding;
        bar->time = (Area){all.right - padding - time, top, all.right - padding, top + to_scale(bar, TRACK_HIGH)};
        bar->parts[BAR_TRACK] = (Area){all.left + padding + knob, top, bar->time.left - gap - knob, bar->time.bottom};
    }
    if (bar->parts[BAR_TRACK].right - bar->parts[BAR_TRACK].left < to_scale(bar, SHORTEST_TRACK))
        *bar = (ReplayBar){.scale = scale, .version = bar->version};
}

// The knob can be taken hold of at either end as well, where half of it lies beyond the track.
BarPart replay_bar_at(const ReplayBar *bar, int x, int y)
{
    if (!area_holds(bar->area, x, y))
        return BAR_NOWHERE;
    for (BarPart part = BAR_BACKWARDS; part < BAR_PARTS; part++) {
        Area area = bar->parts[part];
        int more = part == BAR_TRACK ? to_scale(bar, KNOB) : 0;
        area.left -= more;
        area.right += more;
        if (area_holds(area, x, y))
            return part;
    }
    return BAR_BETWEEN;
}

static int length_of_track(const ReplayBar *bar) { return bar->parts[BAR_TRACK].right - 1 - bar->parts[BAR_TRACK].left; }

float replay_bar_share(const ReplayBar *bar, int x)
{
    float share = (float)(x - bar->parts[BAR_TRACK].left) / (float)(length_of_track(bar) > 0 ? length_of_track(bar) : 1);
    return share < 0 ? 0 : share > 1 ? 1 : share;
}

// ---- How it looks ----

bool replay_bar_is_on(const Replay *replay, BarPart part)
{
    switch (part) {
    case BAR_BACKWARDS:
        return replay->looking && replay->plays && replay->backwards;
    case BAR_PAUSE:
        return replay->looking && !replay->plays;
    case BAR_SPEED:
        return replay->speed;
    case BAR_LIVE:
        return !replay->looking;
    default:
        return false;
    }
}

static Area from_corner(const ReplayBar *bar, Area area)
{
    int left = bar->area.left, top = bar->area.top;
    return (Area){area.left - left, area.top - top, area.right - left, area.bottom - top};
}

// A sign of so many pixels, about the middle of a button: triangles that point to the left (-1) or the right (1), and upright bars.
static void paint_sign(const ReplayBar *bar, Area button, BarPart part, bool goes_on, Colour colour, Paper *paper)
{
    int x = (button.left + button.right) / 2, y = (button.top + button.bottom) / 2, half = to_scale(bar, 5), thin = to_scale(bar, 2);
    Area sign = {x - half, y - half, x + half, y + half};
    switch (part) {
    case BAR_BACKWARDS:
        paper_point(paper, sign, false, colour);
        break;
    case BAR_PAUSE:
        if (goes_on) {
            paper_card(paper, (Area){sign.left, sign.top, sign.left + thin + thin / 2, sign.bottom}, 1, colour);
            paper_card(paper, (Area){sign.right - thin - thin / 2, sign.top, sign.right, sign.bottom}, 1, colour);
        } else {
            paper_point(paper, sign, true, colour);
        }
        break;
    case BAR_ONE_BACK:
        paper_card(paper, (Area){sign.left, sign.top, sign.left + thin, sign.bottom}, 1, colour);
        paper_point(paper, (Area){sign.left + thin + thin / 2, sign.top, sign.right, sign.bottom}, false, colour);
        break;
    case BAR_ONE_ON:
        paper_point(paper, (Area){sign.left, sign.top, sign.right - thin - thin / 2, sign.bottom}, true, colour);
        paper_card(paper, (Area){sign.right - thin, sign.top, sign.right, sign.bottom}, 1, colour);
        break;
    default:
        break;
    }
}

static void paint_track(const ReplayBar *bar, int knob, Paper *paper)
{
    Area track = from_corner(bar, bar->parts[BAR_TRACK]);
    int y = (track.top + track.bottom) / 2, half = to_scale(bar, LINE) / 2, round = to_scale(bar, KNOB);
    Area line = {track.left - half, y - half, track.right + half, y + half};
    paper_card(paper, line, (float)half, kLine);
    line.right = track.left + knob + half;
    paper_card(paper, line, (float)half, kOn);
    paper_card(paper, (Area){track.left + knob - round, y - round, track.left + knob + round, y + round}, (float)round, kOn);
}

static void paint(const ReplayBar *bar, const Replay *replay, const BarShown *shown, Paper *paper)
{
    float scale = bar->scale;
    paper_card(paper, from_corner(bar, bar->area), 13 * scale, colour_of_card(0.92f));
    for (BarPart part = BAR_BACKWARDS; part < BAR_PARTS; part++) {
        Area area = from_corner(bar, bar->parts[part]);
        if (part == BAR_TRACK) {
            paint_track(bar, shown->knob, paper);
            continue;
        }
        bool on = replay_bar_is_on(replay, part);
        Colour letters = on ? kOnLetters : kLetters;
        paper_card(paper, area, 8 * scale, on ? kOn : part == bar->under ? kUnderMouse : kButton);
        if (part == BAR_SPEED || part == BAR_LIVE)
            paper_write(paper, area, part == BAR_LIVE ? "Live" : replay_speed(replay), kLabelSize * scale, SEMIBOLD, letters, CENTRED);
        else
            paint_sign(bar, area, part, !replay->looking || replay->plays, letters, paper);
    }
    char ago[32] = "now";
    if (shown->ago)
        snprintf(ago, sizeof ago, "\u2212%d.%02d s", shown->ago / 100, shown->ago % 100);
    paper_write(paper, from_corner(bar, bar->time), ago, kLabelSize * scale, SEMIBOLD, kLetters, CENTRED);
    if (bar->hint.right)
        paper_write(paper, from_corner(bar, bar->hint), hint_with(shown->pause).text, kHintSize * scale, REGULAR, kQuiet, CENTRED);
}

// While nothing is looked back at, all of that stays the same from picture to picture, and need not be painted.
void replay_bar_paint(ReplayBar *bar, const Replay *replay, Key pause)
{
    if (!bar->area.right)
        return;
    BarShown shown = {
        .pause = pause,
        .looking = replay->looking,
        .plays = replay->plays,
        .backwards = replay->backwards,
        .speed = replay->speed,
        .ago = (int)((replay_ago(replay) + 5000) / 10000),
        .knob = (int)lroundf(replay_share(replay) * (float)length_of_track(bar)),
    };
    const BarShown *before = &bar->painted;
    if (bar->picture.pixels && bar->under == bar->painted_under && shown.pause == before->pause && shown.looking == before->looking && shown.plays == before->plays &&
        shown.backwards == before->backwards && shown.speed == before->speed && shown.ago == before->ago && shown.knob == before->knob)
        return;
    Paper *paper = paper_create(bar->area.right - bar->area.left, bar->area.bottom - bar->area.top);
    if (!paper)
        return;
    paint(bar, replay, &shown, paper);
    picture_free(&bar->picture);
    bar->picture = paper_finish(paper);
    bar->version++;
    bar->painted = shown;
    bar->painted_under = bar->under;
}

static void report_part(const char *name, Area area, bool on, FILE *out)
{
    fprintf(out, "replay bar %s: %d %d %d %d, %s\n", name, area.left, area.top, area.right, area.bottom, on ? "on" : "off");
}

void replay_bar_report(const ReplayBar *bar, const Replay *replay, FILE *out)
{
    report_part("all", bar->area, false, out);
    for (BarPart part = BAR_BACKWARDS; part < BAR_PARTS; part++)
        report_part(kNames[part], bar->parts[part], replay_bar_is_on(replay, part), out);
    if (bar->hint.right)
        fprintf(out, "along the lower edge: %s\n", hint_with(bar->painted.pause).text);
}
