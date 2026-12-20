#include "viewer.h"

#include "notice.h"
#include "pose.h"

#include <stdlib.h>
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

Viewer viewer_create(const char *assets, const char *character)
{
    Viewer viewer = {.camera = camera_create(), .game_data = game_data_find(assets, character)};
    if (!viewer.game_data.found)
        return viewer;
    Reason why = {};
    if (character_load(viewer.game_data.file, &viewer.character, &why)) {
        viewer.places = calloc(viewer.character.bone_count, sizeof *viewer.places);
        if (viewer.places) {
            pose_built(&viewer.character, viewer.places);
            return viewer;
        }
        character_free(&viewer.character);
        refuse(&why, "there is no memory for it.");
    }
    game_data_refuse(&viewer.game_data, why.text);
    return viewer;
}

void viewer_free(Viewer *viewer)
{
    picture_free(&viewer->notice);
    free(viewer->places);
    character_free(&viewer->character);
}

void viewer_wait(Viewer *viewer, int64_t microseconds) { viewer->time += microseconds; }

void viewer_resize(Viewer *viewer, int width, int height, float scale)
{
    if (viewer->width == width && viewer->height == height && viewer->scale == scale)
        return;
    viewer->width = width;
    viewer->height = height;
    viewer->scale = scale;
    if (!viewer->game_data.found) {
        const char *title = *viewer->game_data.file ? "The game data cannot be used" : "There is no game data yet";
        picture_free(&viewer->notice);
        viewer->notice = notice_write(title, viewer->game_data.told, width, scale);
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

void viewer_drag(Viewer *viewer, Button button, float right, float down)
{
    float height = (float)viewer->height;
    switch (button) {
    case BUTTON_LEFT:
        camera_orbit(&viewer->camera, right / height, down / height);
        break;
    case BUTTON_RIGHT:
        camera_raise(&viewer->camera, down / height);
        break;
    }
}

void viewer_scroll(Viewer *viewer, float notches) { camera_come_closer(&viewer->camera, notches); }

Frame viewer_frame(const Viewer *viewer)
{
    const Picture *notice = viewer->notice.pixels ? &viewer->notice : nullptr;
    return (Frame){
        .width = viewer->width,
        .height = viewer->height,
        .sight = {
            .position = camera_eye(&viewer->camera),
            .target = camera_target(&viewer->camera),
            .height_of_view = camera_height_of_view(),
        },
        .figure = {.character = viewer->places ? &viewer->character : nullptr, .places = viewer->places},
        .overlay = {
            .picture = notice,
            .version = viewer->notice_version,
            .left = (viewer->width - viewer->notice.width) / 2,
            .top = (viewer->height - viewer->notice.height) / 2,
        },
    };
}

static void report_parts(const Character *character, bool shown, FILE *out)
{
    const char *between = "";
    fprintf(out, "%s parts: ", shown ? "shown" : "hidden");
    for (uint32_t i = 0; i < character->part_count; i++)
        if (part_is_seen(&character->parts[i]) == shown) {
            fprintf(out, "%s%s", between, character->parts[i].head->name.text);
            between = ", ";
        }
    fputc('\n', out);
}

static void report_character(const Character *character, const Matrix *places, FILE *out)
{
    fprintf(out, "character: %s\n", character->name);
    report_parts(character, true, out);
    report_parts(character, false, out);
    Vector low, high;
    if (pose_box(character, places, &low, &high))
        fprintf(out, "fills: %.4f %.4f %.4f to %.4f %.4f %.4f\n", low.x, low.y, low.z, high.x, high.y, high.z);
    for (uint32_t i = 0; i < character->bone_count; i++)
        fprintf(out, "bone %s: %.4f %.4f %.4f\n", character->bones[i].name.text, places[i].row[0][3], places[i].row[1][3],
            places[i].row[2][3]);
}

void viewer_report(const Viewer *viewer, FILE *out)
{
    int64_t milliseconds = (viewer->time + 500) / 1000;
    fprintf(out, "time: %lld.%03lld s\n", (long long)(milliseconds / 1000), (long long)(milliseconds % 1000));
    fprintf(out, "picture size: %d x %d\n", viewer->width, viewer->height);
    fprintf(out, "full screen: %s\n", viewer->full_screen ? "yes" : "no");
    Vector eye = camera_eye(&viewer->camera), target = camera_target(&viewer->camera);
    fprintf(out, "camera: %.3f %.3f %.3f\n", eye.x, eye.y, eye.z);
    fprintf(out, "camera looks at: %.3f %.3f %.3f\n", target.x, target.y, target.z);
    const GameData *data = &viewer->game_data;
    fprintf(out, "game data: %s\n", data->found ? "found" : *data->file ? "refused" : "missing");
    if (!viewer->game_data.found) {
        fprintf(out, "told: ");
        for (const char *letter = viewer->game_data.told; *letter; letter++)
            fputc(*letter == '\n' ? ' ' : *letter, out);
        fputc('\n', out);
    }
    if (viewer->places)
        report_character(&viewer->character, viewer->places, out);
}
