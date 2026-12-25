#include "script.h"

#include "act_keys.h"
#include "saved_picture.h"
#include "window.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { SCREEN_WIDTH = 1920, SCREEN_HEIGHT = 1080, LONGEST_LINE = 1024 };
enum { SMALLEST_SIDE = 64, LARGEST_SIDE = 8192 };  // that a script can ask for, in pixels
enum { LONGEST_DRAG = 10000, MOST_NOTCHES = 200 };

// What a script may name instead of a key: then it is the key for that, whichever that is. One that only fights have a key for goes into combat first.
typedef struct Thing {
    const char *name;
    Press press;  // or else
    Deed deed;
} Thing;

static const Thing kThings[] = {{"Attack", .press = PRESS_ATTACK}, {"Evade", .press = PRESS_EVADE}, {"Special", .press = PRESS_SPECIAL}, {"ExSpecial", .press = PRESS_EX_SPECIAL},
    {"SecondExSpecial", .press = PRESS_SECOND_EX_SPECIAL}, {"Counter", .press = PRESS_COUNTER}, {"HeavyBlow", .press = PRESS_HEAVY_BLOW}, {"Ultimate", .press = PRESS_ULTIMATE},
    {"ChainAttack", .press = PRESS_CHAIN_ATTACK}, {"Pause", .deed = DO_PAUSE}, {"Cat", .deed = DO_CAT}, {"Form", .deed = DO_FORM}, {"Combat", .deed = DO_COMBAT}, {"Town", .deed = DO_COMBAT}};

typedef struct Step {
    enum { WAIT, PLAY, PRESS, HOLD, LET_GO, TYPE, SEND, POINT, CLICK, TOUCH, DRAG, SCROLL, LOOK, LOOK_AWAY, RESIZE, FIGURE, HIDE,
        SAVE_PICTURE, SAVE_REPORT, WATCH } kind;
    int64_t microseconds;
    Key key;
    const Thing *thing;  // or what the key is for
    unsigned code;  // of a key, as Windows has it
    int width, height;
    float scale;
    int x, y;
    Button button;
    bool held;  // that button, while the wheel is turned
    int right, down;
    float notches;
    Vector place;  // of a figure
    char name[LONGEST_LINE];
} Step;

typedef struct Script {
    Step *steps;
    size_t count;
} Script;

static const Thing *thing_named(const char *name)
{
    for (size_t i = 0; i < sizeof kThings / sizeof *kThings; i++)
        if (!strcmp(kThings[i].name, name))
            return &kThings[i];
    return nullptr;
}

static bool read_key(const char *name, Step *step)
{
    step->key = key_named(name);
    step->thing = step->key ? nullptr : thing_named(name);
    return step->key || step->thing;
}

// Reads one line into a step; false if it is not understood.
static bool read_step(const char *line, Step *step)
{
    char verb[16], key[32];
    int used = 0, end = 0;
    if (sscanf(line, "%15s %n", verb, &used) != 1)
        return false;
    const char *rest = line + used;
    if (!strcmp(verb, "wait") || !strcmp(verb, "play")) {
        double seconds;
        step->kind = verb[0] == 'w' ? WAIT : PLAY;
        if (sscanf(rest, "%lf%n", &seconds, &end) != 1 || rest[end] || !(seconds >= 0 && seconds <= 86400))
            return false;
        step->microseconds = llround(seconds * 1e6);
        return true;
    }
    if (!strcmp(verb, "press") || !strcmp(verb, "hold")) {
        step->kind = verb[0] == 'p' ? PRESS : HOLD;
        if (sscanf(rest, "%31s%n", key, &end) != 1 || rest[end])
            return false;
        return read_key(key, step);
    }
    if (!strcmp(verb, "let")) {
        step->kind = LET_GO;
        if (sscanf(rest, "go %31s%n", key, &end) == 1 && !rest[end])
            return read_key(key, step);
        return !strcmp(rest, "go");
    }
    if (!strcmp(verb, "look")) {
        step->kind = strcmp(rest, "away") ? LOOK : LOOK_AWAY;
        return step->kind == LOOK_AWAY || (sscanf(rest, "%6d %6d%n", &step->right, &step->down, &end) == 2 && !rest[end]);
    }
    if (!strcmp(verb, "watch")) {
        double seconds;
        step->kind = WATCH;
        if (sscanf(rest, "%lf %n", &seconds, &end) != 1 || !(seconds >= 0 && seconds <= 86400))
            return false;
        step->microseconds = llround(seconds * 1e6);
        strcpy(step->name, rest + end);
        return *step->name;
    }
    if (!strcmp(verb, "type")) {
        step->kind = TYPE;
        strcpy(step->name, rest);
        return *rest;
    }
    if (!strcmp(verb, "point") || !strcmp(verb, "click") || !strcmp(verb, "touch")) {
        step->kind = verb[0] == 'p' ? POINT : verb[0] == 'c' ? CLICK : TOUCH;
        return sscanf(rest, "%5d %5d%n", &step->x, &step->y, &end) == 2 && !rest[end] && step->x >= 0 && step->y >= 0;
    }
    if (!strcmp(verb, "send")) {
        step->kind = SEND;
        return sscanf(rest, "%4x%n", &step->code, &end) == 1 && !strncmp(rest, "0x", 2) && !rest[end] && step->code > 0 &&
               step->code < 256;
    }
    if (!strcmp(verb, "drag")) {
        step->kind = DRAG;
        int skipped = 0;
        sscanf(rest, "right %n", &skipped);
        step->button = skipped ? BUTTON_RIGHT : BUTTON_LEFT;
        rest += skipped;
        return sscanf(rest, "%6d %6d%n", &step->right, &step->down, &end) == 2 && !rest[end] && abs(step->right) <= LONGEST_DRAG &&
               abs(step->down) <= LONGEST_DRAG;
    }
    if (!strcmp(verb, "scroll")) {
        step->kind = SCROLL;
        int left = 0, right = 0;
        sscanf(rest, "left %n", &left);
        sscanf(rest, "right %n", &right);
        step->held = left || right;
        step->button = right ? BUTTON_RIGHT : BUTTON_LEFT;
        rest += left + right;
        return sscanf(rest, "%f%n", &step->notches, &end) == 1 && !rest[end] && fabsf(step->notches) <= MOST_NOTCHES;
    }
    if (!strcmp(verb, "resize")) {
        step->kind = RESIZE;
        step->scale = 1;
        if (sscanf(rest, "%5d %5d%n", &step->width, &step->height, &end) != 2)
            return false;
        if (rest[end] && (sscanf(rest += end, "%f%n", &step->scale, &end) != 1 || !(step->scale >= 1 && step->scale <= 5)))
            return false;
        return !rest[end] && step->width >= SMALLEST_SIDE && step->width <= LARGEST_SIDE && step->height >= SMALLEST_SIDE &&
               step->height <= LARGEST_SIDE;
    }
    if (!strcmp(verb, "figure")) {
        step->kind = FIGURE;
        return sscanf(rest, "%1023s %f %f%n", step->name, &step->place.x, &step->place.z, &end) == 3 && !rest[end];
    }
    if (!strcmp(verb, "hide")) {
        step->kind = HIDE;
        strcpy(step->name, rest);
        return *rest;
    }
    if (!strcmp(verb, "picture") || !strcmp(verb, "report")) {
        step->kind = verb[0] == 'p' ? SAVE_PICTURE : SAVE_REPORT;
        strcpy(step->name, rest);  // part of a line, and as long as one may be
        return *rest;
    }
    return false;
}

static bool read_script(const char *path, Script *script, Reason *why)
{
    FILE *file = fopen(path, "r");
    if (!file)
        return refuse(why, "The script cannot be opened: %s", path);
    char line[LONGEST_LINE];
    bool good = true;
    for (int number = 1; good && fgets(line, sizeof line, file); number++) {
        size_t length = strlen(line);
        if (length == sizeof line - 1) {
            good = refuse(why, "%s, line %d is too long.", path, number);
            break;
        }
        while (length && strchr(" \t\r\n", line[length - 1]))
            line[--length] = 0;
        if (!length || line[0] == '#')
            continue;
        Step *more = realloc(script->steps, (script->count + 1) * sizeof *more);
        if (!more) {
            good = refuse(why, "There is no memory for the script: %s", path);
            break;
        }
        script->steps = more;
        Step *step = &script->steps[script->count++];
        *step = (Step){};
        if (!read_step(line, step))
            good = refuse(why, "%s, line %d is not understood: %s", path, number, line);
    }
    if (good && ferror(file))
        good = refuse(why, "The script cannot be read to its end: %s", path);
    fclose(file);
    return good;
}

// Somebody whom the script has set down beside whoever is on the stage.
typedef struct Other {
    const char *name;  // of the file
    Character character;
    Pose pose;
    bool hidden;
} Other;

enum { MOST_OTHERS = 32 };

// What a script is being done with.
typedef struct Run {
    Viewer *viewer;
    Window *window;  // null without one: then this does what it would do, and gives the viewer its keys and its size
    Drawing *drawing;
    int width, height;  // without a window: its size before it went full screen
    float scale;
    Key held;
    int x, y;  // where the mouse went down
    Other others[MOST_OTHERS];
    size_t other_count;
    Reason *why;        // if something cannot be done
} Run;

static bool resize(Run *run, int width, int height, float scale)
{
    if (run->viewer->full_screen)
        return refuse(run->why, "The window cannot be resized while it is full screen.");
    if (run->window && scale != 1)
        return refuse(run->why, "The window takes its scale from the screen, not from a script.");
    if (run->window)
        return window_resize(run->window, width, height);
    run->width = width;
    run->height = height;
    run->scale = scale;
    viewer_resize(run->viewer, width, height, scale);
    return true;
}

static bool hold(Run *run, Key key)
{
    run->held = key;
    if (run->window)
        return window_hold(run->window, key);
    viewer_press(run->viewer, key);
    if (run->viewer->full_screen)
        viewer_resize(run->viewer, SCREEN_WIDTH, SCREEN_HEIGHT, run->scale);
    else
        viewer_resize(run->viewer, run->width, run->height, run->scale);
    return true;
}

static bool touch(Run *run, int x, int y)
{
    run->held = KEY_NONE;
    run->x = x;
    run->y = y;
    if (run->window)
        return window_touch(run->window, x, y);
    viewer_point(run->viewer, x, y);
    viewer_touch(run->viewer, x, y);
    return true;
}

static bool let_go_of(Run *run, Key key)
{
    if (run->held == key)
        run->held = KEY_NONE;
    if (run->window)
        return window_release(run->window, key);
    viewer_release(run->viewer, key);
    return true;
}

static bool look_away(Run *run)
{
    run->held = KEY_NONE;
    if (run->window)
        return window_look_away(run->window);
    viewer_look_away(run->viewer);
    return true;
}

static bool let_go(Run *run)
{
    Key held = run->held;
    run->held = KEY_NONE;
    if (run->window)
        return held ? window_release(run->window, held) : window_let_go(run->window, run->x, run->y);
    if (held)
        viewer_release(run->viewer, held);
    else
        viewer_lift(run->viewer);
    return true;
}

// Letter by letter: each is one to three bytes of UTF-8 here, and the first of them says how many.
static bool type(Run *run, const char *text)
{
    while (*text) {
        unsigned letter = (unsigned char)*text++;
        letter = letter >= 0xE0 ? letter & 15 : letter >= 0xC0 ? letter & 31 : letter;
        while ((*text & 0xC0) == 0x80)
            letter = letter << 6 | ((unsigned char)*text++ & 63);
        if (run->window && !window_type(run->window, letter))
            return false;
        if (!run->window)
            viewer_type(run->viewer, letter);
    }
    return true;
}

static bool send(Run *run, unsigned code)
{
    if (!run->window)
        return refuse(run->why, "A key can be sent by its number only to the real window: --window.");
    return window_send(run->window, code);
}

static Other *other_named(Run *run, const char *name)
{
    for (size_t i = 0; i < run->other_count; i++)
        if (!strcmp(run->others[i].name, name))
            return &run->others[i];
    return nullptr;
}

static bool set_down(Run *run, const char *name, Vector place)
{
    Other *other = other_named(run, name);
    if (!other) {
        if (run->other_count == MOST_OTHERS)
            return refuse(run->why, "A script can have no more than %d others on the stage.", MOST_OTHERS);
        other = &run->others[run->other_count];
        if (!character_load(name, nullptr, &other->character, run->why))
            return false;
        run->other_count++;
        other->name = name;
        if (!pose_create(&other->character, &other->pose))
            return refuse(run->why, "There is no memory for %s.", name);
    }
    other->hidden = false;
    pose_take(&other->character, &(Moment){}, &other->pose);
    pose_shift(&other->character, place, &other->pose);
    pose_place(&other->character, &other->pose);
    return true;
}

static bool hide(Run *run, const char *name)
{
    Other *other = other_named(run, name);
    if (!other)
        return refuse(run->why, "There is nobody to hide who came from %s.", name);
    other->hidden = true;
    return true;
}

static bool save_picture(Run *run, const char *path)
{
    Frame frame = viewer_frame(run->viewer);
    Figure figures[MOST_FIGURES + MOST_OTHERS];
    memcpy(figures, frame.figures, frame.figure_count * sizeof *figures);
    for (size_t i = 0; i < run->other_count; i++) {
        const Other *other = &run->others[i];
        figures[frame.figure_count++] = (Figure){.character = &other->character, .places = other->pose.places, .shapes = other->pose.shapes, .seen = other->pose.seen, .hidden = other->hidden};
    }
    frame.figures = figures;
    Picture picture = {};
    bool saved = drawing_draw(run->drawing, &frame, run->why) && drawing_read(run->drawing, &picture, run->why) &&
                 picture_save_png(&picture, path, run->why);
    picture_free(&picture);
    return saved;
}

static bool save_report(Run *run, const char *path)
{
    FILE *file = fopen(path, "wb");
    if (!file)
        return refuse(run->why, "The report cannot be written: %s", path);
    viewer_frame(run->viewer);  // brings to now what is worked out for a picture only, such as the effects
    viewer_report(run->viewer, file);
    fprintf(file, "drawn by: %s\n", drawing_is_on_processor(run->drawing) ? "the processor" : "the graphics card");
    const Character *taken[MOST_FIGURES + MOST_OTHERS];
    size_t count = drawing_taken(run->drawing, taken, sizeof taken / sizeof *taken);
    fprintf(file, "on the graphics card: ");
    for (size_t i = 0; i < count; i++)
        fprintf(file, "%s%s%s%s", i ? ", " : "", taken[i]->name, taken[i]->bone_in_default ? " in " : "", taken[i]->bone_in_default ? taken[i]->outfit : "");
    fputc('\n', file);
    if (run->window)
        window_report(run->window, file);
    bool written = !ferror(file);
    if (fclose(file) || !written)
        return refuse(run->why, "The report cannot be written: %s", path);
    return true;
}

static bool watch(Run *run, int64_t microseconds, const char *path)
{
    FILE *file = fopen(path, "ab");
    if (!file)
        return refuse(run->why, "What is watched cannot be written: %s", path);
    for (int64_t gone = 0, i = 1; gone < microseconds; i++) {
        int64_t until = i * 1000000 / 60 < microseconds ? i * 1000000 / 60 : microseconds;
        viewer_wait(run->viewer, until - gone);
        viewer_watch(run->viewer, file);
        gone = until;
    }
    bool written = !ferror(file);
    if (fclose(file) || !written)
        return refuse(run->why, "What is watched cannot be written: %s", path);
    return true;
}

static bool switch_to(Run *run, bool combat) { return run->viewer->in_combat == combat || (hold(run, KEY_TAB) && let_go(run)); }

// The key of that step, which may be none for what nobody can do here. Before it goes down they are brought where it counts.
static bool find_key(Run *run, const Step *step, Key *key)
{
    const Thing *thing = step->thing;
    *key = step->key;
    if (!thing)
        return true;
    if (thing->press || thing->deed == DO_COMBAT) {
        if (step->kind != LET_GO && !switch_to(run, strcmp(thing->name, "Town")))
            return false;
        *key = act_key_for(thing->press);
        return true;
    }
    *key = viewer_key_to(run->viewer, thing->deed);
    return true;
}

static const Press kSpecials = PRESS_SPECIAL | PRESS_EX_SPECIAL | PRESS_SECOND_EX_SPECIAL;

static bool do_step(Run *run, const Step *step)
{
    Key key;
    if (!find_key(run, step, &key))
        return false;
    if (step->thing && step->thing->press & kSpecials && step->kind != LET_GO)
        viewer_ask(run->viewer, step->thing->press);
    if (step->thing && !key)
        return true;
    switch (step->kind) {
    case WAIT:
        viewer_wait(run->viewer, step->microseconds);
        return true;
    case PLAY:
        return run->window ? window_play(run->window, step->microseconds) : refuse(run->why, "Only the real window goes by the clock: --window");
    case PRESS:
        return hold(run, key) && let_go(run);
    case HOLD:
        return hold(run, key);
    case LET_GO:
        return key ? let_go_of(run, key) : let_go(run);
    case LOOK:
        viewer_look(run->viewer, (float)step->right, (float)step->down);
        return true;
    case LOOK_AWAY:
        return look_away(run);
    case WATCH:
        return watch(run, step->microseconds, step->name);
    case TYPE:
        return type(run, step->name);
    case POINT:
        if (run->window)
            return window_point(run->window, step->x, step->y);
        viewer_point(run->viewer, step->x, step->y);
        return true;
    case CLICK:
        return touch(run, step->x, step->y) && let_go(run);
    case TOUCH:
        return touch(run, step->x, step->y);
    case SEND:
        return send(run, step->code);
    case DRAG:
        if (run->window)
            return window_drag(run->window, step->button, step->right, step->down);
        viewer_drag(run->viewer, step->button, (float)step->right, (float)step->down);
        return true;
    case SCROLL:
        if (run->window)
            return step->held ? window_scroll_held(run->window, step->button, step->notches) : window_scroll(run->window, step->notches);
        if (step->held)
            viewer_scroll_held(run->viewer, step->button, step->notches);
        else
            viewer_scroll(run->viewer, step->notches);
        return true;
    case RESIZE:
        return resize(run, step->width, step->height, step->scale);
    case FIGURE:
        return set_down(run, step->name, step->place);
    case HIDE:
        return hide(run, step->name);
    case SAVE_PICTURE:
        return save_picture(run, step->name);
    case SAVE_REPORT:
        return save_report(run, step->name);
    }
    return false;
}

bool script_run(const char *path, Viewer *viewer, bool in_window, bool on_processor, Reason *why)
{
    Script script = {};
    if (!read_script(path, &script, why)) {
        free(script.steps);
        return false;
    }
    Run run = {.viewer = viewer, .why = why};
    if (in_window) {
        run.window = window_open(viewer, true, on_processor, why);
        run.drawing = run.window ? window_drawing(run.window) : nullptr;
    } else {
        run.drawing = drawing_create(nullptr, on_processor, why);
    }
    bool good = run.drawing && resize(&run, 1280, 720, 1);
    for (size_t i = 0; good && i < script.count; i++)
        if ((good = do_step(&run, &script.steps[i]))) {
            saved_picture_if_asked(viewer, run.drawing);
            const Reason *why_not = nullptr;
            int refused = drawing_refused(run.drawing, &why_not);
            viewer_tell_of_refused(viewer, refused, why_not);
        }

    if (in_window)
        window_close(run.window);
    else
        drawing_free(run.drawing);
    for (size_t i = 0; i < run.other_count; i++) {
        pose_free(&run.others[i].pose);
        character_free(&run.others[i].character);
    }
    free(script.steps);
    return good;
}
