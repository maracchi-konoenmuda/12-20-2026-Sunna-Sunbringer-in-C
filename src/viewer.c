#include "viewer.h"

#include "notice.h"

#include <string.h>

static const struct {
    const char *name;
    Key key;
} kKeys[] = {{"Escape", KEY_ESCAPE}, {"F11", KEY_F11}};

Key key_named(const char *name)
{
    for (size_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (!strcmp(name, kKeys[i].name))
            return kKeys[i].key;
    return KEY_NONE;
}

Viewer viewer_create(const char *assets) { return (Viewer){.game_data = game_data_find(assets)}; }

void viewer_free(Viewer *viewer) { picture_free(&viewer->notice); }

void viewer_wait(Viewer *viewer, int64_t microseconds) { viewer->time += microseconds; }

void viewer_resize(Viewer *viewer, int width, int height, float scale)
{
    if (viewer->width == width && viewer->height == height && viewer->scale == scale)
        return;
    viewer->width = width;
    viewer->height = height;
    viewer->scale = scale;
    if (!viewer->game_data.found) {
        picture_free(&viewer->notice);
        viewer->notice = notice_write("There is no game data yet", viewer->game_data.told, width, scale);
        viewer->notice_version++;
    }
}

void viewer_press(Viewer *viewer, Key key)
{
    switch (key) {
    case KEY_F11:
        viewer->full_screen = !viewer->full_screen;
        break;
    case KEY_ESCAPE:
        viewer->full_screen = false;
        break;
    case KEY_NONE:
        break;
    }
}

Frame viewer_frame(const Viewer *viewer)
{
    const Picture *notice = viewer->notice.pixels ? &viewer->notice : nullptr;
    return (Frame){
        .width = viewer->width,
        .height = viewer->height,
        .camera = {.position = {0, 1.1f, 4.2f}, .target = {0, 0.8f, 0}, .height_of_view = 0.61f},
        .overlay = {
            .picture = notice,
            .version = viewer->notice_version,
            .left = (viewer->width - viewer->notice.width) / 2,
            .top = (viewer->height - viewer->notice.height) / 2,
        },
    };
}

void viewer_report(const Viewer *viewer, FILE *out)
{
    int64_t milliseconds = (viewer->time + 500) / 1000;
    fprintf(out, "time: %lld.%03lld s\n", (long long)(milliseconds / 1000), (long long)(milliseconds % 1000));
    fprintf(out, "picture size: %d x %d\n", viewer->width, viewer->height);
    fprintf(out, "full screen: %s\n", viewer->full_screen ? "yes" : "no");
    fprintf(out, "game data: %s\n", viewer->game_data.found ? "found" : "missing");
    if (!viewer->game_data.found) {
        fprintf(out, "told: ");
        for (const char *letter = viewer->game_data.told; *letter; letter++)
            fputc(*letter == '\n' ? ' ' : *letter, out);
        fputc('\n', out);
    }
}
