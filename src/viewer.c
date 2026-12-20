#include "viewer.h"

#include "notice.h"

#include <stdlib.h>
#include <string.h>

static const struct {
    const char *name;
    Key key;
} kNamedKeys[] = {{"Escape", KEY_ESCAPE}, {"Enter", KEY_ENTER}, {"Up", KEY_UP}, {"Down", KEY_DOWN}, {"PageUp", KEY_PAGE_UP},
    {"PageDown", KEY_PAGE_DOWN}, {"F1", KEY_F1}, {"F2", KEY_F2}, {"F3", KEY_F3}, {"F4", KEY_F4},
    {"F11", KEY_F11}, {"F12", KEY_F12},
    {"Space", ' '}, {"Backspace", KEY_BACKSPACE}, {"Comma", ','}, {"Period", '.'}, {"Minus", '-'}, {"Equals", '='}, {"End", KEY_END},
    {"Shift", KEY_SHIFT}, {"Ctrl", KEY_CONTROL}, {"Tab", KEY_TAB}};

static const int64_t kAtOnce = 16000;          // microseconds that pass at once, at most, while somebody is driven
static const float kRoundPerCount = 0.05f / 180;  // half turns for each count of the mouse: at 800 an inch all the way round in 9 inches

static const char *const kStages[STAGES] = {[STAGE_DREAM_WORLD] = "dream world", [STAGE_ULTIMATE] = "ultimate background"};

static const int64_t kTold = 8 * 1000000, kToldAtFirst = 20 * 1000000;  // microseconds for which a card is seen: of a picture, and of what is wrong at the start

static const char kSaved[] = "The picture is saved", kNotSaved[] = "No picture was saved";

static const char *const kViews[VIEWS] = {"stage", "whole body", "upper body", "face", "back"};

Key key_named(const char *name)
{
    if (!name[1] && ((*name >= '0' && *name <= '9') || (*name >= 'A' && *name <= 'Z')))
        return *name;
    for (size_t i = 0; i < sizeof kNamedKeys / sizeof *kNamedKeys; i++)
        if (!strcmp(name, kNamedKeys[i].name))
            return kNamedKeys[i].key;
    return KEY_NONE;
}

const char *key_name(Key key, char letter[2])
{
    for (size_t i = 0; i < sizeof kNamedKeys / sizeof *kNamedKeys; i++)
        if (key == kNamedKeys[i].key)
            return kNamedKeys[i].name;
    letter[0] = (char)key;
    letter[1] = 0;
    return letter;
}

// ---- The buttons ----

// One for each clip of that use that has a button, with one of these keys after the other.
static void add_clips(Viewer *viewer, const char *group, ClipUse use, const char *keys)
{
    const Clip *clip;
    for (uint32_t i = 0; (clip = clip_find(&viewer->character, use, i)); i++)
        if (*clip->head->button.text)
            controls_add(&viewer->controls, group, clip->head->button.text, *keys ? *keys++ : KEY_NONE, DO_PLAY, clip);
}

static void add_controls(Viewer *viewer)
{
    Controls *controls = &viewer->controls;
    controls_add(controls, "Dance", "Stand", '0', DO_STAND, nullptr);
    add_clips(viewer, "Dance", CLIP_DANCE, "12");
    add_clips(viewer, "Mood  \u00b7  hold to go on", CLIP_MOOD, "3456789");
    add_clips(viewer, "Face, with any clip", CLIP_EXPRESSION, "RTYUIOP");
    if (driving_can(&viewer->character)) {
        const char *group = "Drive  \u00b7  Shift sprint, Ctrl walk";
        controls_add(controls, group, "\u2191", 'W', DO_GO, nullptr);
        controls_add(controls, group, "\u2190", 'A', DO_GO, nullptr);
        controls_add(controls, group, "\u2193", 'S', DO_GO, nullptr);
        controls_add(controls, group, "\u2192", 'D', DO_GO, nullptr);
        controls_add(controls, group, "Mouse", KEY_TAB, DO_LOOK_ROUND, nullptr);
    }
    controls_add(controls, "Camera", "Whole body", KEY_F1, DO_SEE_WHOLE, nullptr);
    controls_add(controls, "Camera", "Upper body", KEY_F2, DO_SEE_UPPER, nullptr);
    controls_add(controls, "Camera", "Face", KEY_F3, DO_SEE_FACE, nullptr);
    controls_add(controls, "Camera", "Back", KEY_F4, DO_SEE_BACK, nullptr);
    controls_add(controls, "Camera", "Save picture", KEY_F12, DO_PICTURE, nullptr);
    if (gaze_is_possible(&viewer->character))
        controls_add(controls, nullptr, "Look at camera", 'G', DO_LOOK, nullptr);
    controls_add(controls, nullptr, "Hide", 'H', DO_HIDE, nullptr);  // where it shares a row: the smallest window has none to spare
    if (viewer_has_stage(viewer, STAGE_ULTIMATE))
        controls_add(controls, nullptr, "Ultimate stage", 'B', DO_STAGE, nullptr);
    controls_add(controls, nullptr, "All clips", 'L', DO_LIST, nullptr);
}

static bool card_is_seen(const Viewer *viewer) { return viewer->time < viewer->card.until && viewer->card.picture.pixels; }

static const char *picture_title(const Viewer *viewer) { return viewer->picture_saved ? kSaved : kNotSaved; }

static View view_of(Deed deed) { return VIEW_WHOLE + (View)(deed - DO_SEE_WHOLE); }

// Whether what a button does is so now.
static bool is_on(const Viewer *viewer, const Control *control)
{
    const Clip *now = viewer->seen->clip;
    switch (control->deed) {
    case DO_STAND:
        return now && now->head->use == CLIP_STAND && !viewer->seen->is_driven;
    case DO_PLAY:
        if (control->clip == viewer->seen->expression.clip)
            return true;
        for (const Clip *clip = control->clip; clip; clip = clip_after(&viewer->character, clip))
            if (clip == now)
                return true;
        return false;
    case DO_LOOK:
        return viewer->seen->gaze.on;
    case DO_STAGE:
        return viewer->stage != STAGE_DREAM_WORLD;
    case DO_SEE_WHOLE:
    case DO_SEE_UPPER:
    case DO_SEE_FACE:
    case DO_SEE_BACK:
        return viewer->camera.view == view_of(control->deed) && !viewer->camera.moved;
    case DO_PICTURE:
        return viewer->card.title == picture_title(viewer) && card_is_seen(viewer);  // while the owner is told what came of it
    case DO_LIST:
        return viewer->list.open;
    case DO_HIDE:
        return false;
    case DO_GO:
        return drive_keys_hold(&viewer->drive_keys, control->key);
    case DO_LOOK_ROUND:
        return viewer->takes_mouse;
    }
    return false;
}

static void lay_out(Viewer *viewer)
{
    if (!viewer->width)
        return;
    controls_lay_out(&viewer->controls, viewer->width, viewer->height, viewer->scale, viewer->hidden);
    clip_list_lay_out(&viewer->list, viewer->hidden ? 0 : viewer->width, viewer->height, viewer->scale);
    if (viewer->list.area.right && viewer->list.area.left < viewer->controls.area.right)  // there is room for one of them
        controls_lay_out(&viewer->controls, 0, 0, viewer->scale, false);
    int left = viewer->controls.area.right, right = viewer->list.area.right ? viewer->list.area.left : viewer->width;
    replay_bar_lay_out(&viewer->bar, left, viewer->hidden ? left : right, viewer->height, viewer->scale);
}

// ---- The card ----

// The stage between the buttons and the list, from the left to the right, or all of it if that is too narrow.
static Area room_for_card(const Viewer *viewer)
{
    const Area *buttons = &viewer->controls.area, *list = &viewer->list.area;
    Area room = {controls_are_seen(&viewer->controls) ? buttons->right : 0, 0, list->right ? list->left : viewer->width, viewer->height};
    return (float)(room.right - room.left) < 240 * viewer->scale ? (Area){0, 0, viewer->width, viewer->height} : room;
}

static Area area_of_card(const Viewer *viewer)
{
    const Picture *card = &viewer->card.picture;
    Area room = room_for_card(viewer);
    int left = (room.left + room.right - card->width) / 2, top = (int)(16 * viewer->scale);
    return card_is_seen(viewer) ? (Area){left, top, left + card->width, top + card->height} : (Area){};
}

// Writes it for the room there is.
static void write_card(Viewer *viewer)
{
    Card *card = &viewer->card;
    Area room = room_for_card(viewer);
    card->width = room.right - room.left;
    picture_free(&card->picture);
    card->picture = notice_write(card->title, card->text.text, card->width, viewer->scale);
    card->version++;
}

static void tell(Viewer *viewer, const char *title, int64_t how_long)
{
    viewer->card.title = title;
    viewer->card.until = viewer->time + how_long;
    if (viewer->width)  // or else once it is known how large everything is
        write_card(viewer);
}

// The buttons and the list come and go: then it is to fit the room that is left.
static void fit_card(Viewer *viewer)
{
    Area room = room_for_card(viewer);
    if (card_is_seen(viewer) && viewer->card.width != room.right - room.left)
        write_card(viewer);
}

// Sees to it that the buttons, the list and the card show what is so.
static void repaint(Viewer *viewer)
{
    if (!viewer->pose.places)
        return;
    Controls *controls = &viewer->controls;
    for (int i = 0; i < controls->count; i++)
        controls->all[i].on = is_on(viewer, &controls->all[i]);
    bool over_list = area_holds(viewer->list.area, viewer->mouse_x, viewer->mouse_y);
    controls_point(controls, over_list ? -1 : viewer->mouse_x, viewer->mouse_y);
    clip_list_playing(&viewer->list, viewer->seen->clip);
    viewer->bar.under = replay_bar_at(&viewer->bar, viewer->mouse_x, viewer->mouse_y);
    replay_bar_paint(&viewer->bar, &viewer->replay);
    controls_paint(controls);
    clip_list_paint(&viewer->list);
    fit_card(viewer);
}

// ---- What is remembered ----

static const Clip *clip_named(const Character *character, const char *name)
{
    for (uint32_t i = 0; i < character->clip_count; i++)
        if (!strcmp(character->clips[i].head->name.text, name) && clip_can_be_played(&character->clips[i]))
            return &character->clips[i];
    return nullptr;
}

// The expression and the last clip are this character's own.
static void name_choice(const Viewer *viewer, const char *what, char name[CHOICE_SIZE])
{
    snprintf(name, CHOICE_SIZE, "%s of %s", what, viewer->character.name);
}

static void remember(Viewer *viewer)
{
    const Clip *expression = viewer->playing.expression.clip;
    char name[CHOICE_SIZE];
    name_choice(viewer, "expression", name);
    if (!expression || expression->head->goes_round)  // not one that is over in a moment
        choices_set(&viewer->choices, name, expression ? expression->head->name.text : "none");
    choices_set(&viewer->choices, "buttons", viewer->hidden ? "hidden" : "shown");
    choices_set(&viewer->choices, "list", viewer->list.open ? "open" : "shut");
}

static void take_up_choices(Viewer *viewer)
{
    char name[CHOICE_SIZE];
    for (Stage stage = 0; stage < STAGES; stage++)  // one that is not there any more is not chosen: then it is the plain one
        if (!strcmp(choices_get(&viewer->choices, "stage"), kStages[stage]))
            viewer_choose_stage(viewer, stage);
    viewer->hidden = !strcmp(choices_get(&viewer->choices, "buttons"), "hidden");
    clip_list_open(&viewer->list, !strcmp(choices_get(&viewer->choices, "list"), "open"));
    viewer->list.typing = false;
    name_choice(viewer, "last clip", name);
    clip_list_show(&viewer->list, clip_named(&viewer->character, choices_get(&viewer->choices, name)));
    name_choice(viewer, "expression", name);
    const Clip *expression = clip_named(&viewer->character, choices_get(&viewer->choices, name));
    if (expression && expression->head->use == CLIP_EXPRESSION)
        playing_wear(&viewer->playing, expression);
}

// ---- The camera ----

static Vector stands_at(const Viewer *viewer) { return (Vector){viewer->seen->spot.x, 0, viewer->seen->spot.z}; }

static Framing framing(const Viewer *viewer, View view)
{
    if (view == VIEW_STAGE) {
        Vector at = stands_at(viewer);
        at.y = camera_create().at.y;
        return (Framing){.at = at};
    }
    float shape = viewer->height ? (float)viewer->width / (float)viewer->height : 1;
    return frames_take(&viewer->frames, &viewer->pose, &viewer->seen->gazed, view, shape);
}

// Sees to it that the camera is where it is to be.
static void look(Viewer *viewer)
{
    Camera camera = viewer->camera;
    // Further back it may have to be higher above the ground, and there it may have to be still further back.
    for (int i = 0; viewer->pose.places && i < 16; i++) {
        float distance = outside_distance(
            &viewer->outside, &viewer->pose, camera_target(&camera), camera_towards(&camera), camera.distance);
        if (distance <= camera.distance)
            break;
        camera_keep_away(&camera, distance);
    }
    viewer->sight = (Sight){camera_eye(&camera), camera_target(&camera), camera_height_of_view()};
    viewer->distance = camera.distance;
}

// ---- What the owner does ----

// Has whoever is on the stage be seen as they are at this time, or as they were at the one that is looked back at.
static void follow_clip(Viewer *viewer)
{
    if (!viewer->pose.places)
        return;
    viewer->seen = &viewer->playing;
    if (viewer->replay.looking)
        viewer->seen = recording_take(&viewer->replay.recording, viewer->replay.at, &viewer->pose);
    else
        playing_take(&viewer->playing, &viewer->pose);
    outside_moved(&viewer->outside);
    look(viewer);
    repaint(viewer);
}

// Whatever is asked of them is asked of them now: they go on from where they were left, and do it.
static void go_live(Viewer *viewer)
{
    viewer->scrubbing = false;
    replay_go_live(&viewer->replay);
}

// So much of their time passes. They follow the camera with their eyes only then: what is looked back at stays as it was, wherever it is now.
static void go_on(Viewer *viewer, int64_t microseconds)
{
    playing_look(&viewer->playing, viewer->playing.gaze.on, viewer->sight.position);
    playing_wait(&viewer->playing, microseconds);
}

// Has them go where the keys say.
static void drive(Viewer *viewer)
{
    if (viewer->pose.places && viewer->drive_keys.counts)
        playing_drive(&viewer->playing, drive_keys_ask(&viewer->drive_keys));
}

// While they are looked back at it can wait until they go on.
static void drive_if_live(Viewer *viewer)
{
    if (!viewer->replay.looking)
        drive(viewer);
}

// The owner has turned the camera: ahead is where it looks now.
static void turn_ahead(Viewer *viewer) { viewer->drive_keys.looks = camera_looks(&viewer->camera); }

static void step(Viewer *viewer, bool on)
{
    int64_t further = replay_step(&viewer->replay, on);
    if (!further)
        return;
    drive(viewer);  // keys and camera may have changed while they were paused
    go_on(viewer, further);
    playing_take(&viewer->playing, &viewer->pose);
    replay_record(&viewer->replay, &viewer->playing, &viewer->pose);
}

static void press_bar(Viewer *viewer, BarPart part)
{
    switch (part) {
    case BAR_BACKWARDS:
        replay_play_backwards(&viewer->replay);
        break;
    case BAR_PAUSE:
        replay_pause_or_go_on(&viewer->replay);
        break;
    case BAR_ONE_BACK:
    case BAR_ONE_ON:
        step(viewer, part == BAR_ONE_ON);
        break;
    case BAR_SPEED:
        replay_next_speed(&viewer->replay);
        break;
    case BAR_TRACK:
        viewer->scrubbing = true;
        replay_go_to(&viewer->replay, replay_bar_share(&viewer->bar, viewer->mouse_x));
        break;
    case BAR_LIVE:
        go_live(viewer);
        break;
    default:
        break;
    }
}

// Whether that key has to do with their time. It lets go of nothing that is held.
static bool press_for_time(Viewer *viewer, Key key)
{
    static const BarPart kParts[] = {[KEY_BACKSPACE] = BAR_BACKWARDS, [' '] = BAR_PAUSE, [','] = BAR_ONE_BACK, ['.'] = BAR_ONE_ON, [KEY_END] = BAR_LIVE};
    if (!viewer->pose.places)
        return false;
    if (key == '-' || key == '=')
        replay_change_speed(&viewer->replay, key == '-' ? 1 : -1);
    else if (key < (Key)(sizeof kParts / sizeof *kParts) && kParts[key])
        press_bar(viewer, kParts[key]);
    else
        return false;
    return true;
}

// This key, or with none the mouse, takes hold of what it is about to have them do. Two things are not held at once; and nothing else lets
// go of one, for as long as its own key or button is down.
static void take_hold(Viewer *viewer, Key key)
{
    viewer_let_go(viewer);
    viewer->held = key;
    viewer->touching = !key;
}

static void pick(Viewer *viewer, const Clip *clip, Key by)
{
    if (!clip)
        return;
    if (clip_can_be_played(clip) && clip->head->use != CLIP_EXPRESSION)
        take_hold(viewer, by);
    if (clip_can_be_played(clip))
        go_live(viewer);
    viewer->drive_keys.counts = viewer->drive_keys.counts && clip->head->use == CLIP_EXPRESSION;  // what is asked for last is done
    char name[CHOICE_SIZE];
    name_choice(viewer, "last clip", name);
    playing_pick(&viewer->playing, clip);
    choices_set(&viewer->choices, name, clip->head->name.text);
}

static void show_list(Viewer *viewer, bool open)
{
    if (open)
        clip_list_search(&viewer->list, "");
    clip_list_open(&viewer->list, open);
    viewer->hidden = viewer->hidden && !open;
    lay_out(viewer);
}

static void go_to_next_stage(Viewer *viewer)
{
    Stage next = viewer->stage;
    do
        next = (next + 1) % STAGES;
    while (!viewer_has_stage(viewer, next));
    viewer_choose_stage(viewer, next);
    choices_set(&viewer->choices, "stage", kStages[viewer->stage]);
}

static void do_deed(Viewer *viewer, const Control *control, Key by)
{
    switch (control->deed) {
    case DO_STAND:
        take_hold(viewer, by);
        go_live(viewer);
        viewer->drive_keys.counts = false;
        playing_stand(&viewer->playing);
        break;
    case DO_PLAY:
        pick(viewer, control->clip, by);
        break;
    case DO_LOOK:  // never remembered: off is how they begin
        go_live(viewer);
        playing_look(&viewer->playing, !viewer->playing.gaze.on, viewer->sight.position);
        break;
    case DO_STAGE:
        go_to_next_stage(viewer);
        break;
    case DO_SEE_WHOLE:
    case DO_SEE_UPPER:
    case DO_SEE_FACE:
    case DO_SEE_BACK: {
        View view = view_of(control->deed);
        Framing now = framing(viewer, view);
        camera_pick(&viewer->camera, view, &now);
        break;
    }
    case DO_PICTURE:
        viewer->picture_asked = true;
        break;
    case DO_LIST:
        show_list(viewer, !viewer->list.open || viewer->hidden);
        break;
    case DO_HIDE:
        viewer->hidden = !viewer->hidden;
        viewer->list.typing = false;
        lay_out(viewer);
        break;
    case DO_GO:
        take_hold(viewer, by);
        go_live(viewer);
        drive_keys_touch(&viewer->drive_keys, control->key, camera_looks(&viewer->camera));
        drive(viewer);
        break;
    case DO_LOOK_ROUND:
        viewer->takes_mouse = !viewer->takes_mouse;
        break;
    }
}

static void press_escape(Viewer *viewer)
{
    if (viewer->takes_mouse)
        viewer->takes_mouse = false;
    else if (viewer_is_typing(viewer) && *viewer->list.search)
        clip_list_search(&viewer->list, "");
    else if (viewer->list.area.right)
        show_list(viewer, false);
    else
        viewer->full_screen = false;
}

static bool press_in_list(Viewer *viewer, Key key)
{
    if (!viewer->list.area.right)
        return false;
    switch (key) {
    case KEY_UP:
    case KEY_DOWN:
        clip_list_move(&viewer->list, key == KEY_DOWN ? 1 : -1);
        return true;
    case KEY_PAGE_UP:
    case KEY_PAGE_DOWN:
        clip_list_move(&viewer->list, key == KEY_PAGE_DOWN ? 10 : -10);
        return true;
    case KEY_ENTER:
        pick(viewer, clip_list_enter(&viewer->list), key);
        return true;
    default:
        return false;
    }
}

// Takes a key that drives them; false if it is none, or there is nobody to be driven.
static bool press_to_drive(Viewer *viewer, Key key)
{
    return viewer->pose.places && driving_can(&viewer->character) && drive_keys_press(&viewer->drive_keys, key, camera_looks(&viewer->camera));
}

void viewer_press(Viewer *viewer, Key key)
{
    if (key == KEY_F11) {
        viewer->full_screen = !viewer->full_screen;
    } else if (key == KEY_ESCAPE) {
        press_escape(viewer);
    } else if (!(viewer_is_typing(viewer) && key_writes(key)) && press_to_drive(viewer, key)) {
        if (drive_keys_ask(&viewer->drive_keys).goes) {
            viewer->held = KEY_NONE;  // what it held is over
            go_live(viewer);
            drive(viewer);
        }
    } else if (!(viewer_is_typing(viewer) && key_writes(key)) && !press_for_time(viewer, key)) {
        const Control *control = controls_by_key(&viewer->controls, key);
        if (!press_in_list(viewer, key) && control)
            do_deed(viewer, control, key);
    }
    if (viewer->pose.places)
        remember(viewer);
    follow_clip(viewer);
}

void viewer_release(Viewer *viewer, Key key)
{
    if (drive_keys_release(&viewer->drive_keys, key)) {
        drive_if_live(viewer);
        follow_clip(viewer);
    }
    if (key && key == viewer->held)
        viewer_let_go(viewer);
}

// With a drag nothing of them was held, and what a key holds goes on.
void viewer_lift(Viewer *viewer)
{
    viewer->scrubbing = false;
    if (viewer->touching)
        viewer_let_go(viewer);
}

void viewer_let_go(Viewer *viewer)
{
    viewer->held = KEY_NONE;
    viewer->touching = viewer->scrubbing = false;
    if (viewer->drive_keys.touched) {
        viewer->drive_keys.touched = KEY_NONE;
        drive_if_live(viewer);
    }
    if (viewer->pose.places)
        playing_let_go(&viewer->playing);
}

void viewer_look_away(Viewer *viewer)
{
    viewer->takes_mouse = false;
    viewer->drive_keys.down = 0;
    drive_if_live(viewer);
    viewer_let_go(viewer);
}

bool viewer_is_typing(const Viewer *viewer) { return viewer->list.typing && viewer->list.area.right; }

void viewer_type(Viewer *viewer, uint32_t letter)
{
    if (!viewer_is_typing(viewer))
        return;
    clip_list_type(&viewer->list, letter);
    repaint(viewer);
}

void viewer_point(Viewer *viewer, int x, int y)
{
    viewer->mouse_x = x;
    viewer->mouse_y = y;
    clip_list_point(&viewer->list, x, y);
    if (viewer->scrubbing) {
        replay_go_to(&viewer->replay, replay_bar_share(&viewer->bar, x));
        follow_clip(viewer);
        return;
    }
    repaint(viewer);
}

bool viewer_touch(Viewer *viewer, int x, int y)
{
    bool in_list = area_holds(viewer->list.area, x, y);
    const Control *control = in_list ? nullptr : controls_at(&viewer->controls, x, y);
    viewer_point(viewer, x, y);
    if (!in_list)
        viewer->list.typing = false;
    viewer->list.changed = true;
    BarPart part = replay_bar_at(&viewer->bar, x, y);
    if (part) {  // it lets go of nothing that a key holds
        press_bar(viewer, part);
        follow_clip(viewer);
        return true;
    }
    if (in_list || control) {
        if (in_list)
            pick(viewer, clip_list_touch(&viewer->list, x, y), KEY_NONE);
        else
            do_deed(viewer, control, KEY_NONE);
        remember(viewer);
    }
    follow_clip(viewer);
    return in_list || control || (controls_are_seen(&viewer->controls) && area_holds(viewer->controls.area, x, y));
}

// What goes with the character that was loaded; false if there is no memory for it.
static bool bring_on_stage(Viewer *viewer)
{
    const Character *character = &viewer->character;
    if (!playing_create(character, &viewer->playing) || !replay_create(character, &viewer->replay) ||
        !clip_list_create(character, &viewer->list) || !pose_create(character, &viewer->pose) ||
        !frames_create(character, &viewer->frames) || !outside_create(character, &viewer->outside))
        return false;
    if (!backdrop_load(viewer->game_data.file, &viewer->backdrop, &viewer->no_backdrop)) {
        refuse(&viewer->card.text, "The file of the second stage cannot be used, so there is only the plain one:\n%s\nWhat is wrong: %.1000s\n"
            "How to make it anew: README.md, under \"Game data\".", viewer->backdrop.path, viewer->no_backdrop.text);
        tell(viewer, "The second stage cannot be shown", kToldAtFirst);
    }
    add_controls(viewer);
    take_up_choices(viewer);
    follow_clip(viewer);
    replay_record(&viewer->replay, &viewer->playing, &viewer->pose);
    return true;
}

void viewer_create(Viewer *viewer, const char *assets, const char *character, const char *choices)
{
    *viewer = (Viewer){.camera = camera_create(), .seen = &viewer->playing, .game_data = game_data_find(assets, character), .mouse_x = -1, .mouse_y = -1};
    look(viewer);
    choices_read(choices, &viewer->choices);
    Reason why = {};
    if (!viewer->game_data.found)
        return;
    if (character_load(viewer->game_data.file, &viewer->character, &why)) {
        if (bring_on_stage(viewer))
            return;
        GameData data = viewer->game_data;
        viewer_free(viewer);
        viewer->game_data = data;
        refuse(&why, "there is no memory for it.");
    }
    game_data_refuse(&viewer->game_data, why.text);
}

void viewer_free(Viewer *viewer)
{
    controls_free(&viewer->controls);
    replay_bar_free(&viewer->bar);
    clip_list_free(&viewer->list);
    picture_free(&viewer->notice);
    picture_free(&viewer->card.picture);
    backdrop_free(&viewer->backdrop);
    replay_free(&viewer->replay);
    playing_free(&viewer->playing);
    pose_free(&viewer->pose);
    frames_free(&viewer->frames);
    outside_free(&viewer->outside);
    character_free(&viewer->character);
}

static void pass_time(Viewer *viewer, int64_t microseconds)
{
    viewer->time += microseconds;
    if (!viewer->pose.places)
        return;
    int64_t passed = replay_pass(&viewer->replay, microseconds);
    if (!viewer->replay.looking) {
        drive(viewer);
        go_on(viewer, passed);
    }
    follow_clip(viewer);
    Framing now = framing(viewer, viewer->camera.view);
    camera_wait(&viewer->camera, microseconds, &now);
    look(viewer);
}

void viewer_wait(Viewer *viewer, int64_t microseconds)
{
    do {
        // Where the camera comes to goes by how they are at that moment, not at some later one. And while they are driven it goes after them,
        // and they go where it looks: so that is done little by little.
        int64_t glides = camera_glides(&viewer->camera), now = microseconds;
        if (glides && glides < now)
            now = glides;
        if (viewer->playing.is_driven && !viewer->replay.looking && kAtOnce < now)
            now = kAtOnce;
        pass_time(viewer, now);
        microseconds -= now;
    } while (microseconds > 0);
    if (viewer->pose.places && !viewer->replay.looking)  // one moment for each picture, as it is seen
        replay_record(&viewer->replay, &viewer->playing, &viewer->pose);
}

void viewer_tell_of_picture(Viewer *viewer, bool saved, const char *about)
{
    viewer->picture_saved = saved;
    refuse(&viewer->about_picture, "%s", about);
    viewer->card.text = viewer->about_picture;
    tell(viewer, picture_title(viewer), kTold);
    repaint(viewer);
}

Moment viewer_moment(const Viewer *viewer) { return playing_moment(viewer->seen); }

void viewer_resize(Viewer *viewer, int width, int height, float scale)
{
    if (viewer->width == width && viewer->height == height && viewer->scale == scale)
        return;
    viewer->width = width;
    viewer->height = height;
    viewer->scale = scale;
    if (viewer->pose.places) {
        lay_out(viewer);
        repaint(viewer);
    }
    if (viewer->time < viewer->card.until)
        write_card(viewer);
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

void viewer_drag(Viewer *viewer, Button button, float right, float down)
{
    float height = (float)viewer->height;
    switch (button) {
    case BUTTON_LEFT:
        camera_orbit(&viewer->camera, right / height, down / height);
        turn_ahead(viewer);
        break;
    case BUTTON_RIGHT:
        camera_raise(&viewer->camera, down / height);
        break;
    }
    look(viewer);
    repaint(viewer);
}

void viewer_look(Viewer *viewer, float right, float down)
{
    if (!viewer->takes_mouse)
        return;
    camera_orbit(&viewer->camera, right * kRoundPerCount, down * kRoundPerCount);
    turn_ahead(viewer);
    look(viewer);
}

void viewer_scroll(Viewer *viewer, float notches)
{
    if (area_holds(viewer->list.area, viewer->mouse_x, viewer->mouse_y)) {
        clip_list_scroll(&viewer->list, notches);
        repaint(viewer);
    } else {
        viewer->camera.distance = viewer->distance;  // from where it is, not from where it could not come to
        camera_come_closer(&viewer->camera, notches);
        look(viewer);
        repaint(viewer);
    }
}

static Overlay overlay_of(const Picture *picture, unsigned version, Area area)
{
    bool seen = picture->pixels && area.right;
    return (Overlay){.picture = seen ? picture : nullptr, .version = version, .left = area.left, .top = area.top};
}

Frame viewer_frame(const Viewer *viewer)
{
    const Picture *notice = &viewer->notice;
    int left = (viewer->width - notice->width) / 2, top = (viewer->height - notice->height) / 2;
    return (Frame){
        .width = viewer->width,
        .height = viewer->height,
        .sight = viewer->sight,
        .figure = {
            .character = viewer->pose.places ? &viewer->character : nullptr,
            .places = viewer->pose.places,
            .shapes = viewer->pose.shapes,
        },
        .middle = stands_at(viewer),
        .marks = viewer->seen->under_way,
        .without_glow = viewer->without_glow,
        .backdrop = viewer->stage == STAGE_ULTIMATE ? &viewer->backdrop.texture : nullptr,
        .overlays = {
            overlay_of(&viewer->controls.picture, viewer->controls.version,
                controls_are_seen(&viewer->controls) ? viewer->controls.area : (Area){}),
            overlay_of(&viewer->list.picture, viewer->list.version, viewer->list.area),
            overlay_of(&viewer->bar.picture, viewer->bar.version, viewer->bar.area),
            overlay_of(notice, viewer->notice_version, (Area){left, top, left + notice->width, top + notice->height}),
            overlay_of(&viewer->card.picture, viewer->card.version, area_of_card(viewer)),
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

static void report_time(const Replay *replay, const Playing *seen, FILE *out)
{
    const Recording *recording = &replay->recording;
    bool at_last = replay->at == recording_last(recording);
    fprintf(out, "their time: %.6f s\n", (double)(replay->looking ? replay->at : seen->time) / 1e6);
    fprintf(out, "seen: %s%s\n", !replay->looking ? "" : !replay->plays ? "paused, " : replay->backwards ? "backwards, " : "forwards, ",
        !replay->looking || (!replay->plays && at_last) ? "live" : "looking back");
    fprintf(out, "speed: %s\n", replay_speed(replay));
    fprintf(out, "recorded: %.6f to %.6f s, %zu pictures, %zu bytes\n", (double)recording_first(recording) / 1e6,
        (double)recording_last(recording) / 1e6, recording->count, recording->taken);
}

static void report_playing(const Playing *playing, const Moment *now, FILE *out)
{
    if (now->clip) {
        const ClipHead *clip = now->clip->head;
        fprintf(out, "clip: %s\n", clip->name.text);
        fprintf(out, "moment: %.4f of %.4f s, round %lld\n", now->seconds, clip->length, (long long)now->round);
    }
    if (playing->time < playing->began)
        fprintf(out, "passing into it: %.6f of %.6f s\n", (double)(playing->time - playing->picked) / 1e6,
            (double)(playing->began - playing->picked) / 1e6);
    fprintf(out, "facing: %.1f degrees\n", playing->spot.turned * 180 / 3.14159265f);
    fprintf(out, "place: %.4f %.4f\n", playing->spot.x, playing->spot.z);
    fprintf(out, "driven: %s\n", playing->is_driven ? "yes" : "no");
    fprintf(out, "marks on the ground: %.2f\n", playing->under_way);
    fprintf(out, "looks at the camera: %s\n", playing->gaze.on ? "yes" : "no");
    fprintf(out, "expression: %s\n", playing->expression.clip ? playing->expression.clip->head->name.text : "that of the clip");
}

static void report_area(Area area, FILE *out) { fprintf(out, "%d %d %d %d", area.left, area.top, area.right, area.bottom); }

static void report_words(const char *text, FILE *out)  // on one line
{
    for (; *text; text++)
        fputc(*text == '\n' ? ' ' : *text, out);
    fputc('\n', out);
}

static void report_card(const Viewer *viewer, FILE *out)
{
    Area area = area_of_card(viewer);
    if (!area.right)
        return;
    fprintf(out, "card: ");
    report_area(area, out);
    fprintf(out, ", %s: ", viewer->card.title);
    report_words(viewer->card.text.text, out);
}

static void report_controls(const Viewer *viewer, FILE *out)
{
    fprintf(out, "buttons: %s\n", viewer->hidden ? "hidden" : "shown");
    for (int i = 0; i < viewer->controls.count; i++) {
        const Control *control = &viewer->controls.all[i];
        fprintf(out, "button %s%s%s: ", control->group ? control->group : "", control->group ? " - " : "", control->label.text);
        report_area(control->area, out);
        char letter[2];
        fprintf(out, ", key %s, %s\n", control->key ? key_name(control->key, letter) : "-", control->on ? "on" : "off");
    }
    const ClipList *list = &viewer->list;
    fprintf(out, "list: %s%s\n", list->area.right ? "open" : "shut", viewer_is_typing(viewer) ? ", typing" : "");
    if (!list->area.right)
        return;
    fprintf(out, "list fills: ");
    report_area(list->area, out);
    fprintf(out, "\nsearch: %s\nfound: %d of %u\n", list->search, list->found, list->character->clip_count);
    for (int i = 0; i < list->row_count; i++) {
        const Clip *clip = list->rows[i].clip;
        fprintf(out, "row %d: ", i);
        report_area(clip_list_row_area(list, i), out);
        fprintf(out, "%s | ", i == list->chosen ? ", chosen" : "");
        if (clip)
            fprintf(out, "%s | %s | %s\n", clip->head->plain.text, clip->head->name.text, clip->head->why_not.text);
        else
            fprintf(out, "heading\n");
    }
}

static void report_character(const Character *character, const Pose *pose, FILE *out)
{
    fprintf(out, "character: %s\n", character->name);
    report_parts(character, true, out);
    report_parts(character, false, out);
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
    Vector eye = viewer->sight.position, target = viewer->sight.target;
    fprintf(out, "camera: %.3f %.3f %.3f\n", eye.x, eye.y, eye.z);
    fprintf(out, "camera looks at: %.3f %.3f %.3f\n", target.x, target.y, target.z);
    fprintf(out, "looking round with the mouse: %s\n", viewer->takes_mouse ? "asked for" : "not asked for");
    fprintf(out, "view: %s\n", viewer->camera.moved ? "the owner's own" : kViews[viewer->camera.view]);
    if (*viewer->about_picture.text)
        fprintf(out, "%s: %s\n", viewer->picture_saved ? "saved picture" : "no picture saved", viewer->about_picture.text);
    fprintf(out, "stage: %s\n", kStages[viewer->stage]);
    fprintf(out, "ultimate background: %s%s\n", viewer->backdrop.file ? "found" : *viewer->no_backdrop.text ? "refused: " : "missing",
        viewer->no_backdrop.text);
    const GameData *data = &viewer->game_data;
    fprintf(out, "game data: %s\n", data->found ? "found" : *data->file ? "refused" : "missing");
    if (!viewer->game_data.found) {
        fprintf(out, "told: ");
        report_words(viewer->game_data.told, out);
    }
    report_card(viewer, out);
    if (viewer->pose.places) {
        Moment now = viewer_moment(viewer);
        report_time(&viewer->replay, viewer->seen, out);
        report_playing(viewer->seen, &now, out);
        report_controls(viewer, out);
        replay_bar_report(&viewer->bar, &viewer->replay, out);
        report_character(&viewer->character, &viewer->pose, out);
        swing_report(&viewer->playing.swing, viewer->seen->clip, &viewer->pose, out);
    }
}

void viewer_watch(const Viewer *viewer, FILE *out)
{
    const Character *character = &viewer->character;
    if (!viewer->pose.places || !driving_can(character))
        return;
    Moment now = viewer_moment(viewer);
    const Spot *spot = &viewer->seen->spot;
    fprintf(out, "%.4f %s %.4f %.5f %.5f %.3f", (double)viewer->time / 1e6, now.clip->head->name.text, now.seconds, spot->x, spot->z,
        spot->turned * 180 / 3.14159265f);
    for (int side = 0; side < 2; side++) {
        const uint32_t *leg = character->driving->legs[side];
        const Matrix *ball = &viewer->pose.places[leg[3]], *ankle = &viewer->pose.places[leg[2]];
        fprintf(out, " %.5f %.5f %.5f %.5f %d", ball->row[0][3], ball->row[1][3], ball->row[2][3], ankle->row[1][3],
            viewer->seen->down[side]);
    }
    const Matrix *hips = &viewer->pose.places[character->bones[character->driving->legs[0][0]].parent];
    fprintf(out, " %.5f %.5f %.5f\n", hips->row[0][3], hips->row[1][3], hips->row[2][3]);
}
