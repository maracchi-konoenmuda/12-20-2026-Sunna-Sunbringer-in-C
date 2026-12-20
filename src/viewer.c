#include "viewer.h"

#include "notice.h"

#include <stdlib.h>
#include <string.h>

static const struct {
    const char *name;
    Key key;
} kKeys[] = {{"Escape", KEY_ESCAPE}, {"F11", KEY_F11}, {"0", KEY_STAND}, {"1", KEY_FIRST_DANCE}, {"2", KEY_SECOND_DANCE}, {"B", KEY_STAGE}};

static const char *const kStages[STAGES] = {[STAGE_DREAM_WORLD] = "dream world", [STAGE_ULTIMATE] = "ultimate background"};

Key key_named(const char *name)
{
    for (size_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (!strcmp(name, kKeys[i].name))
            return kKeys[i].key;
    return KEY_NONE;
}

// After so many steps all that swings has settled, whatever was before.
enum { STEPS_TO_SETTLE = 10 * 1000000 / SWING_STEP };

// Has whoever is on the stage in the pose their clip has at that time.
static void take_pose(Viewer *viewer, int64_t time)
{
    Moment then = clip_moment(viewer->clip, time - viewer->clip_began);
    pose_take(&viewer->character, &then, &viewer->pose);
}

// Works out what hangs on them up to this time. What was before the last ten seconds no longer matters: so it takes no longer
// than that, however long the viewer was held up.
static void swing_until_now(Viewer *viewer)
{
    SwingState *swung = viewer->swung;
    int64_t last = viewer->time / SWING_STEP;
    if (!swing_has_any(&viewer->swing, viewer->clip))
        swung->step = last;
    if (last - swung->step > STEPS_TO_SETTLE) {
        swing_let_go(&viewer->swing, viewer->clip, &viewer->pose, swung);
        swung->step = last - STEPS_TO_SETTLE;
        take_pose(viewer, swung->step * SWING_STEP);
        swing_take_up(&viewer->swing, &viewer->pose, swung);
    }
    while (swung->step < last) {
        take_pose(viewer, (swung->step + 1) * SWING_STEP);
        swing_step(&viewer->swing, viewer->clip, &viewer->pose, swung);
    }
}

// How whoever is on the stage is at this time.
static void follow_clip(Viewer *viewer)
{
    if (!viewer->pose.places)
        return;
    swing_until_now(viewer);
    take_pose(viewer, viewer->time);
    swing_show(&viewer->swing, viewer->clip, viewer->swung, viewer->time, &viewer->pose);
}

// Begins a clip; null changes nothing.
static void play(Viewer *viewer, const Clip *clip)
{
    if (!clip)
        return;
    swing_let_go(&viewer->swing, viewer->clip, &viewer->pose, viewer->swung);
    viewer->clip = clip;
    viewer->clip_began = viewer->time;
    take_pose(viewer, viewer->time);
    swing_take_up(&viewer->swing, &viewer->pose, viewer->swung);
    follow_clip(viewer);
}

// Puts whoever was loaded on the stage, in their first pose, with all that hangs on them at rest. False if there is no memory for it.
static bool set_on_stage(Viewer *viewer)
{
    if (!pose_create(&viewer->character, &viewer->pose) || !swing_create(&viewer->character, &viewer->swing) ||
        !(viewer->swung = calloc(1, swing_state_size(&viewer->swing))))
        return false;
    viewer->clip = clip_find(&viewer->character, CLIP_STAND, 0);
    take_pose(viewer, 0);
    swing_let_go(&viewer->swing, viewer->clip, &viewer->pose, viewer->swung);
    swing_take_up(&viewer->swing, &viewer->pose, viewer->swung);
    for (int i = 0; i < STEPS_TO_SETTLE; i++) {
        take_pose(viewer, 0);
        swing_step(&viewer->swing, viewer->clip, &viewer->pose, viewer->swung);
    }
    viewer->swung->step = 0;
    follow_clip(viewer);
    return true;
}

static void clear_stage(Viewer *viewer)
{
    free(viewer->swung);
    swing_free(&viewer->swing);
    pose_free(&viewer->pose);
    character_free(&viewer->character);
    viewer->swung = nullptr;
    viewer->clip = nullptr;
}

Viewer viewer_create(const char *assets, const char *character)
{
    Viewer viewer = {.camera = camera_create(), .game_data = game_data_find(assets, character)};
    if (!viewer.game_data.found)
        return viewer;
    Reason why = {};
    if (character_load(viewer.game_data.file, &viewer.character, &why)) {
        if (set_on_stage(&viewer)) {
            backdrop_load(viewer.game_data.file, &viewer.backdrop, &viewer.no_backdrop);
            return viewer;
        }
        clear_stage(&viewer);
        refuse(&why, "there is no memory for it.");
    }
    game_data_refuse(&viewer.game_data, why.text);
    return viewer;
}

void viewer_free(Viewer *viewer)
{
    picture_free(&viewer->notice);
    backdrop_free(&viewer->backdrop);
    clear_stage(viewer);
}

void viewer_wait(Viewer *viewer, int64_t microseconds)
{
    viewer->time += microseconds;
    follow_clip(viewer);
}

Moment viewer_moment(const Viewer *viewer) { return clip_moment(viewer->clip, viewer->time - viewer->clip_began); }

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

bool viewer_has_stage(const Viewer *viewer, Stage stage) { return stage == STAGE_DREAM_WORLD || viewer->backdrop.file; }

void viewer_choose_stage(Viewer *viewer, Stage stage)
{
    if (viewer_has_stage(viewer, stage))
        viewer->stage = stage;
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
    case KEY_STAND:
        if (!viewer->clip || viewer->clip->head->use != CLIP_STAND)  // who stands already goes on as they are
            play(viewer, clip_find(&viewer->character, CLIP_STAND, 0));
        break;
    case KEY_FIRST_DANCE:
        play(viewer, clip_find(&viewer->character, CLIP_DANCE, 0));
        break;
    case KEY_SECOND_DANCE:
        play(viewer, clip_find(&viewer->character, CLIP_DANCE, 1));
        break;
    case KEY_STAGE: {
        Stage next = viewer->stage;
        do
            next = (next + 1) % STAGES;
        while (!viewer_has_stage(viewer, next));
        viewer_choose_stage(viewer, next);
        break;
    }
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
        .figure = {
            .character = viewer->pose.places ? &viewer->character : nullptr,
            .places = viewer->pose.places,
            .shapes = viewer->pose.shapes,
        },
        .without_glow = viewer->without_glow,
        .backdrop = viewer->stage == STAGE_ULTIMATE ? &viewer->backdrop.texture : nullptr,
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

static void report_box(const Box *box, FILE *out)
{
    fprintf(out, "fills: %.4f %.4f %.4f to %.4f %.4f %.4f\n", box->low.x, box->low.y, box->low.z, box->high.x, box->high.y,
        box->high.z);
}

static void report_boxes(const Character *character, const Pose *pose, FILE *out)
{
    Box all = {}, box;
    bool any = false;
    for (uint32_t i = 0; i < character->part_count; i++)
        if (pose_box(character, pose, i, &box)) {
            all = any ? box_round(&all, &box) : box;
            any = true;
            fprintf(out, "part %s ", character->parts[i].head->name.text);
            report_box(&box, out);
        }
    if (any)
        report_box(&all, out);
}

static void report_character(const Character *character, const Moment *now, const Pose *pose, FILE *out)
{
    fprintf(out, "character: %s\n", character->name);
    report_parts(character, true, out);
    report_parts(character, false, out);
    if (now->clip) {
        const ClipHead *clip = now->clip->head;
        fprintf(out, "clip: %s\n", clip->name.text);
        fprintf(out, "moment: %.4f of %.4f s, round %lld\n", now->seconds, clip->length, (long long)now->round);
    }
    report_boxes(character, pose, out);
    for (uint32_t i = 0; i < character->shape_count; i++) {
        const ShapeHead *shape = character->shapes[i].head;
        fprintf(out, "shape %s %s: %.4f\n", character->parts[shape->part].head->name.text, shape->name.text, pose->shapes[i]);
    }
    for (uint32_t i = 0; i < character->bone_count; i++)
        fprintf(out, "bone %s: %.4f %.4f %.4f\n", character->bones[i].name.text, pose->places[i].row[0][3],
            pose->places[i].row[1][3], pose->places[i].row[2][3]);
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
    fprintf(out, "stage: %s\n", kStages[viewer->stage]);
    fprintf(out, "ultimate background: %s%s\n", viewer->backdrop.file ? "found" : *viewer->no_backdrop.text ? "refused: " : "missing",
        viewer->no_backdrop.text);
    const GameData *data = &viewer->game_data;
    fprintf(out, "game data: %s\n", data->found ? "found" : *data->file ? "refused" : "missing");
    if (!viewer->game_data.found) {
        fprintf(out, "told: ");
        for (const char *letter = viewer->game_data.told; *letter; letter++)
            fputc(*letter == '\n' ? ' ' : *letter, out);
        fputc('\n', out);
    }
    if (viewer->pose.places) {
        Moment now = viewer_moment(viewer);
        report_character(&viewer->character, &now, &viewer->pose, out);
        swing_report(&viewer->swing, viewer->clip, &viewer->pose, out);
    }
}
