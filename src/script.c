#include "script.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { SCREEN_WIDTH = 1920, SCREEN_HEIGHT = 1080, LONGEST_LINE = 1024 };
enum { SMALLEST_SIDE = 64, LARGEST_SIDE = 8192 };  // that a script can ask for, in pixels

typedef struct Step {
    enum { WAIT, PRESS, RESIZE, SAVE_PICTURE, SAVE_REPORT } kind;
    int64_t microseconds;
    Key key;
    int width, height;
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

static bool save_picture(const Viewer *viewer, Drawing *drawing, const char *path, Reason *why)
{
    Frame frame = viewer_frame(viewer);
    Picture picture = {};
    bool saved = drawing_draw(drawing, &frame, why) && drawing_read(drawing, &picture, why) &&
                 picture_save_png(&picture, path, why);
    picture_free(&picture);
    return saved;
}

static bool save_report(const Viewer *viewer, const Drawing *drawing, const char *path, Reason *why)
{
    FILE *file = fopen(path, "wb");
    if (!file)
        return refuse(why, "The report cannot be written: %s", path);
    viewer_report(viewer, file);
    fprintf(file, "drawn by: %s\n", drawing_is_on_processor(drawing) ? "the processor" : "the graphics card");
    bool written = !ferror(file);
    if (fclose(file) || !written)
        return refuse(why, "The report cannot be written: %s", path);
    return true;
}

static bool do_steps(const Script *script, Viewer *viewer, Drawing *drawing, Reason *why)
{
    int width = 1280, height = 720;  // of the window, also while it is full screen
    viewer_resize(viewer, width, height, 1);
    for (size_t i = 0; i < script->count; i++) {
        const Step *step = &script->steps[i];
        switch (step->kind) {
        case WAIT:
            viewer_wait(viewer, step->microseconds);
            break;
        case PRESS:
            viewer_press(viewer, step->key);
            break;
        case RESIZE:
            width = step->width;
            height = step->height;
            break;
        case SAVE_PICTURE:
            if (!save_picture(viewer, drawing, step->name, why))
                return false;
            break;
        case SAVE_REPORT:
            if (!save_report(viewer, drawing, step->name, why))
                return false;
            break;
        }
        if (viewer->full_screen)
            viewer_resize(viewer, SCREEN_WIDTH, SCREEN_HEIGHT, 1);
        else
            viewer_resize(viewer, width, height, 1);
    }
    return true;
}

bool script_run(const char *path, Viewer *viewer, bool on_processor, Reason *why)
{
    Script script = {};
    Drawing *drawing = nullptr;
    bool done = read_script(path, &script, why) && (drawing = drawing_create(nullptr, on_processor, why)) &&
                do_steps(&script, viewer, drawing, why);
    drawing_free(drawing);
    free(script.steps);
    return done;
}
