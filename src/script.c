#include "script.h"

#include "window.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { SCREEN_WIDTH = 1920, SCREEN_HEIGHT = 1080, LONGEST_LINE = 1024 };
enum { SMALLEST_SIDE = 64, LARGEST_SIDE = 8192 };  // that a script can ask for, in pixels
enum { LONGEST_DRAG = 10000, MOST_NOTCHES = 200 };

typedef struct Step {
    enum { WAIT, PRESS, SEND, DRAG, SCROLL, RESIZE, SAVE_PICTURE, SAVE_REPORT } kind;
    int64_t microseconds;
    Key key;
    unsigned code;  // of a key, as Windows has it
    int width, height;
    Button button;
    int right, down;
    float notches;
    char name[LONGEST_LINE];
} Step;

typedef struct Script {
    Step *steps;
    size_t count;
} Script;

// Reads one line into a step; false if it is not understood.
static bool read_step(const char *line, Step *step)
{
    char verb[16], key[32];
    int used = 0, end = 0;
    if (sscanf(line, "%15s %n", verb, &used) != 1)
        return false;
    const char *rest = line + used;
    if (!strcmp(verb, "wait")) {
        double seconds;
        step->kind = WAIT;
        if (sscanf(rest, "%lf%n", &seconds, &end) != 1 || rest[end] || !(seconds >= 0 && seconds <= 86400))
            return false;
        step->microseconds = llround(seconds * 1e6);
        return true;
    }
    if (!strcmp(verb, "press")) {
        step->kind = PRESS;
        if (sscanf(rest, "%31s%n", key, &end) != 1 || rest[end])
            return false;
        step->key = key_named(key);
        return step->key != KEY_NONE;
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
        return sscanf(rest, "%f%n", &step->notches, &end) == 1 && !rest[end] && fabsf(step->notches) <= MOST_NOTCHES;
    }
    if (!strcmp(verb, "resize")) {
        step->kind = RESIZE;
        return sscanf(rest, "%5d %5d%n", &step->width, &step->height, &end) == 2 && !rest[end] &&
               step->width >= SMALLEST_SIDE && step->width <= LARGEST_SIDE && step->height >= SMALLEST_SIDE &&
               step->height <= LARGEST_SIDE;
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

// What a script is being done with.
typedef struct Run {
    Viewer *viewer;
    Window *window;  // null without one: then this does what it would do, and gives the viewer its keys and its size
    Drawing *drawing;
    int width, height;  // without a window: its size before it went full screen
    Reason *why;        // if something cannot be done
} Run;

static bool resize(Run *run, int width, int height)
{
    if (run->viewer->full_screen)
        return refuse(run->why, "The window cannot be resized while it is full screen.");
    if (run->window)
        return window_resize(run->window, width, height);
    run->width = width;
    run->height = height;
    viewer_resize(run->viewer, width, height, 1);
    return true;
}

static bool press(Run *run, Key key)
{
    if (run->window)
        return window_press(run->window, key);
    viewer_press(run->viewer, key);
    if (run->viewer->full_screen)
        viewer_resize(run->viewer, SCREEN_WIDTH, SCREEN_HEIGHT, 1);
    else
        viewer_resize(run->viewer, run->width, run->height, 1);
    return true;
}

static bool send(Run *run, unsigned code)
{
    if (!run->window)
        return refuse(run->why, "A key can be sent by its number only to the real window: --window.");
    return window_send(run->window, code);
}

static bool save_picture(Run *run, const char *path)
{
    Frame frame = viewer_frame(run->viewer);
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
    viewer_report(run->viewer, file);
    fprintf(file, "drawn by: %s\n", drawing_is_on_processor(run->drawing) ? "the processor" : "the graphics card");
    if (run->window)
        window_report(run->window, file);
    bool written = !ferror(file);
    if (fclose(file) || !written)
        return refuse(run->why, "The report cannot be written: %s", path);
    return true;
}

static bool do_step(Run *run, const Step *step)
{
    switch (step->kind) {
    case WAIT:
        viewer_wait(run->viewer, step->microseconds);
        return true;
    case PRESS:
        return press(run, step->key);
    case SEND:
        return send(run, step->code);
    case DRAG:
        if (run->window)
            return window_drag(run->window, step->button, step->right, step->down);
        viewer_drag(run->viewer, step->button, (float)step->right, (float)step->down);
        return true;
    case SCROLL:
        if (run->window)
            return window_scroll(run->window, step->notches);
        viewer_scroll(run->viewer, step->notches);
        return true;
    case RESIZE:
        return resize(run, step->width, step->height);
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
    bool good = run.drawing && resize(&run, 1280, 720);
    for (size_t i = 0; good && i < script.count; i++)
        good = do_step(&run, &script.steps[i]);

    if (in_window)
        window_close(run.window);
    else
        drawing_free(run.drawing);
    free(script.steps);
    return good;
}
