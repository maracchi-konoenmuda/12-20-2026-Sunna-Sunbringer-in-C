#include "viewer.h"

#include "act_keys.h"
#include "alike.h"
#include "notice.h"
#include "shot.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

static const int64_t kAtOnce = 16000;          // microseconds that pass at once, at most, while somebody is driven
static const float kRoundPerCount = 0.05f / 180;  // half turns for each count of the mouse: at 800 an inch all the way round in 9 inches

static const char *const kStages[STAGES] = {[STAGE_DREAM_WORLD] = "dream world", [STAGE_ULTIMATE] = "ultimate background"};

static const char kNoEffects[] = "Effects cannot be shown", kMakeAnew[] = "How to make it anew: README.md, under \"Game data\".";
static const int64_t kTold = 8 * 1000000, kToldAtFirst = 20 * 1000000;  // microseconds for which a card is seen: of a picture, and of what is wrong at the start

static const char kSaved[] = "The picture is saved", kNotSaved[] = "No picture was saved";
static const char kOneStage[] = "There is no second stage", kBadStage[] = "The second stage cannot be shown";

const char *stage_name(Stage stage) { return kStages[stage]; }

// ---- The buttons ----

// One for each clip of that use that has a button, with one of these keys after the other.
static void add_clips(Viewer *viewer, const char *group, ClipUse use, const char *keys)
{
    const Clip *clip;
    for (uint32_t i = 0; (clip = clip_find(&viewer->them.worn->character, use, i)); i++)
        if (*clip->head->button.text)
            controls_add(&viewer->controls, group, clip->head->button.text, *keys ? *keys++ : KEY_NONE, DO_PLAY, clip);
}

static void outfit_label(const Viewer *viewer, char label[NAME_SIZE])
{
    snprintf(label, NAME_SIZE, "Outfit: %.*s", NAME_SIZE - 9, viewer->them.shown->name.text);
}

static void form_label(const Viewer *viewer, char label[NAME_SIZE])
{
    snprintf(label, NAME_SIZE, "Form: %.*s", NAME_SIZE - 7, viewer->them.shown->form->name.text);
}

static void choice_of_part(const Viewer *viewer, char name[CHOICE_SIZE]);

// The part of the song that is heard in what is seen; if none is, the one that was begun last.
static int part_now(const Viewer *viewer)
{
    const Song *song = &viewer->them.song;
    int64_t at = somebody_song_at(&viewer->them);
    if (at >= 0)
        return somebody_song_part(&viewer->them, at);
    char name[CHOICE_SIZE];
    choice_of_part(viewer, name);
    for (int i = 0; i < song->part_count; i++)
        if (!strcmp(song->parts[i].name.text, choices_get(&viewer->choices, name)))
            return i;
    return 0;
}

static void part_label(const Viewer *viewer, char label[NAME_SIZE])
{
    snprintf(label, NAME_SIZE, "Part: %.*s", NAME_SIZE - 7, viewer->them.song.parts[part_now(viewer)].name.text);
}

static bool answers_key(const Character *character, const ActKey *key)
{
    return driving_answers(character, key->press == PRESS_WHICHEVER_SPECIAL ? PRESS_SPECIAL : key->press);
}

static const char kFight[] = "Fight";

static bool can_fight(const Character *character)
{
    for (int i = 0; i < kActKeyCount; i++)
        if (answers_key(character, &kActKeys[i]))
            return true;
    return false;
}

static void add_drive_controls(Controls *controls, const char *group)
{
    controls_add(controls, group, "\u2191", 'W', DO_GO, nullptr);
    controls_add(controls, group, "\u2190", 'A', DO_GO, nullptr);
    controls_add(controls, group, "\u2193", 'S', DO_GO, nullptr);
    controls_add(controls, group, "\u2192", 'D', DO_GO, nullptr);
}

static void add_town_controls(Viewer *viewer)
{
    Controls *controls = &viewer->controls;
    const Character *character = &viewer->them.worn->character;
    const char *dances = clip_find(character, CLIP_DANCE, 0) ? "Dance" : nullptr;  // who has none needs no heading for them
    controls_add(controls, dances, "Stand", '0', DO_STAND, nullptr);
    add_clips(viewer, dances, CLIP_DANCE, "12");
    add_clips(viewer, "Mood  \u00b7  hold to go on", CLIP_MOOD, !dances ? "3456712" : clip_find(character, CLIP_DANCE, 1) ? "34567" : "345672");
    add_clips(viewer, "Face, with any clip", CLIP_EXPRESSION, "RTYUIOPJ");
    if (driving_can(character)) {
        const char *group = "Drive  \u00b7  Shift sprint, Ctrl walk";
        add_drive_controls(controls, group);
        if (can_fight(character))
            controls_add(controls, group, "Combat", KEY_TAB, DO_COMBAT, nullptr);
        else
            controls_add(controls, group, "Mouse", KEY_TAB, DO_LOOK_ROUND, nullptr);
    }
}

// The game's own keys in a fight. They need the letters: moods, faces and dances have none meanwhile.
static void add_combat_controls(Viewer *viewer)
{
    Controls *controls = &viewer->controls;
    const char *drive = "Drive  \u00b7  Ctrl walk";
    add_drive_controls(controls, drive);
    controls_add(controls, drive, "Leave combat", KEY_TAB, DO_COMBAT, nullptr);
    for (int i = 0; i < kActKeyCount; i++)
        if (answers_key(&viewer->them.worn->character, &kActKeys[i]))
            controls_add(controls, kFight, kActKeys[i].label, kActKeys[i].key, DO_ACT, nullptr);
}

static void add_controls(Viewer *viewer)
{
    Controls *controls = &viewer->controls;
    if (viewer->in_combat)
        add_combat_controls(viewer);
    else
        add_town_controls(viewer);
    if (cat_can_come(&viewer->them.cat))
        controls_add(controls, kFight, "Cat", viewer->in_combat ? 'T' : 'C', DO_CAT, nullptr);
    if (effects_can_be_seen(somebody_effects(&viewer->them)))
        controls_add(controls, kFight, "Effects", 'N', DO_EFFECTS, nullptr);
    controls_add(controls, "Camera", "Whole body", KEY_F1, DO_SEE_WHOLE, nullptr);
    controls_add(controls, "Camera", "Upper body", KEY_F2, DO_SEE_UPPER, nullptr);
    controls_add(controls, "Camera", "Face", KEY_F3, DO_SEE_FACE, nullptr);
    controls_add(controls, "Camera", "Back", KEY_F4, DO_SEE_BACK, nullptr);
    controls_add(controls, "Camera", "Reset", KEY_HOME, DO_RESET, nullptr);
    controls_add(controls, "Camera", "Save picture", KEY_F12, DO_PICTURE, nullptr);
    if (gaze_is_possible(&viewer->them.worn->character))
        controls_add(controls, nullptr, "Look at camera", 'G', DO_LOOK, nullptr);
    if (viewer->in_combat)
        controls_add(controls, nullptr, "Pause", 'P', DO_PAUSE, nullptr);
    controls_add(controls, nullptr, "Hide", 'H', DO_HIDE, nullptr);  // where it shares a row: the smallest window has none to spare
    if (somebody_next_outfit(&viewer->them) != viewer->them.worn) {
        char label[NAME_SIZE];
        outfit_label(viewer, label);
        controls_add(controls, nullptr, label, 'V', DO_OUTFIT, nullptr);
    }
    if (somebody_next_form(&viewer->them, false) != viewer->them.worn) {
        char label[NAME_SIZE];
        form_label(viewer, label);
        controls_add(controls, nullptr, label, viewer->in_combat ? ' ' : KEY_F5, DO_FORM, nullptr);
        if (viewer->in_combat)
            controls_add(controls, nullptr, "Form before", 'C', DO_FORM_BEFORE, nullptr);
    }
    if (somebody_in_the_middle(&viewer->them))
        controls_add(controls, nullptr, "All three dance", KEY_F6, DO_PERFORM, nullptr);
    if (somebody_in_the_middle(&viewer->them) && viewer->them.song.part_count) {
        char label[NAME_SIZE];
        part_label(viewer, label);
        controls_add(controls, nullptr, label, KEY_F7, DO_PART, nullptr);
    }
    controls_add(controls, nullptr, viewer_has_stage(viewer, STAGE_ULTIMATE) ? "Ultimate stage" : "One stage only", 'B', DO_STAGE, nullptr);
    controls_add(controls, nullptr, "All clips", 'L', DO_LIST, nullptr);
}

static bool card_is_seen(const Viewer *viewer) { return viewer->time < viewer->card.until && viewer->card.picture.pixels; }

static const char *picture_title(const Viewer *viewer) { return viewer->picture_saved ? kSaved : kNotSaved; }

static View view_of(Deed deed) { return VIEW_WHOLE + (View)(deed - DO_SEE_WHOLE); }

// The one the camera has to begin with, and is brought back to.
static View first_view(const Viewer *viewer) { return somebody_dances_together(&viewer->them) ? VIEW_WHOLE : VIEW_STAGE; }

// What they play in what is seen, as the buttons and the list have it: those are for the outfit they wear, also while another is looked back at.
static const Clip *as_worn(const Viewer *viewer, const Clip *clip)
{
    const Somebody *them = &viewer->them;
    return them->shown == them->worn ? clip : alike_clip(&them->shown->character, &them->worn->character, clip);
}

// Whether what a button does is so in what is seen.
static bool is_on(const Viewer *viewer, const Control *control)
{
    const Clip *now = as_worn(viewer, viewer->them.seen->clip), *expression = as_worn(viewer, viewer->them.seen->expression.clip);
    switch (control->deed) {
    case DO_STAND:
        return now && now->head->use == CLIP_STAND && !viewer->them.seen->is_driven;
    case DO_PLAY:
        if (control->clip == expression)
            return true;
        for (const Clip *clip = control->clip; clip; clip = clip_after(&viewer->them.worn->character, clip))
            if (clip == now)
                return true;
        return false;
    case DO_LOOK:
        return viewer->them.seen->gaze.on;
    case DO_OUTFIT:
        return viewer->them.shown != viewer->them.shown->form->outfits;
    case DO_FORM:
        return viewer->them.shown->form != viewer->them.forms;
    case DO_PERFORM:
    case DO_PART:
        return somebody_dances_together(&viewer->them);
    case DO_STAGE:
        return viewer->stage != STAGE_DREAM_WORLD || (viewer->card.of_stage && card_is_seen(viewer));
    case DO_SEE_WHOLE:
    case DO_SEE_UPPER:
    case DO_SEE_FACE:
    case DO_SEE_BACK:
        return viewer->camera.view == view_of(control->deed) && !viewer->camera.moved;
    case DO_RESET:
        return viewer->camera.view == first_view(viewer) && !viewer->camera.moved;
    case DO_PICTURE:
        return viewer->card.title == picture_title(viewer) && card_is_seen(viewer);  // while the owner is told what came of it
    case DO_LIST:
        return viewer->list.open;
    case DO_HIDE:
    case DO_FORM_BEFORE:
        return false;
    case DO_PAUSE:
        return viewer->them.replay.looking && !viewer->them.replay.plays;
    case DO_COMBAT:
        return viewer->in_combat;
    case DO_GO:
        return drive_keys_hold(&viewer->drive_keys, control->key);
    case DO_ACT: {
        Doing doing = playing_doing(viewer->them.seen);
        uint32_t press = act_key_asks(control->key);
        if (press == PRESS_COUNTER && !driving_answers(&viewer->them.worn->character, PRESS_HEAVY_BLOW))
            press |= PRESS_HEAVY_BLOW;  // to her it is the same, and she has no button for it
        if (press == PRESS_WHICHEVER_SPECIAL)
            press |= PRESS_SPECIAL | PRESS_EX_SPECIAL | PRESS_SECOND_EX_SPECIAL;
        return (doing.answers | doing.waits) & press;
    }
    case DO_CAT:
        return !viewer->them.cat.hidden;
    case DO_EFFECTS:
        return !viewer->them.effects_off;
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

Area viewer_card_area(const Viewer *viewer)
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
    viewer->card.of_stage = false;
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

// Which special attack the key for it brings, and what they have for that.
static void special_label(const Viewer *viewer, char label[NAME_SIZE])
{
    Press asks = energy_asks(&viewer->them.shown->character, &viewer->them.seen->energy);
    snprintf(label, NAME_SIZE, "%s", asks == PRESS_EX_SPECIAL ? "EX special" : asks == PRESS_SECOND_EX_SPECIAL ? "Second EX special" : "Special");
}

static void show_energy(Viewer *viewer)
{
    const Character *character = &viewer->them.shown->character;
    Control *control = controls_by_key(&viewer->controls, act_key_for(PRESS_WHICHEVER_SPECIAL));
    if (!viewer->in_combat || !control || !energy_is_known(character))
        return;
    char label[NAME_SIZE], note[NAME_SIZE];
    snprintf(note, NAME_SIZE, "%.*s %d of %d", NAME_SIZE - 32, character->energy->called.text, (int)energy_of(&viewer->them.seen->energy), (int)character->energy->most);
    controls_note(&viewer->controls, kFight, note);
    special_label(viewer, label);
    if (strcmp(control->label.text, label)) {
        strcpy(control->label.text, label);
        lay_out(viewer);
    }
}

static void name_control(Viewer *viewer, Deed deed, const char *label)
{
    Control *control = controls_by_deed(&viewer->controls, deed);
    if (control && strcmp(control->label.text, label)) {
        strcpy(control->label.text, label);
        lay_out(viewer);
    }
}

// Their buttons say which outfit, which form and which part of the song is seen.
static void name_what_is_seen(Viewer *viewer)
{
    char label[NAME_SIZE];
    outfit_label(viewer, label);
    name_control(viewer, DO_OUTFIT, label);
    form_label(viewer, label);
    name_control(viewer, DO_FORM, label);
    part_label(viewer, label);
    name_control(viewer, DO_PART, label);
}

// Sees to it that the buttons, the list and the card show what is so.
static void repaint(Viewer *viewer)
{
    if (!somebody_is_there(&viewer->them))
        return;
    Controls *controls = &viewer->controls;
    name_what_is_seen(viewer);
    show_energy(viewer);
    for (int i = 0; i < controls->count; i++)
        controls->all[i].on = is_on(viewer, &controls->all[i]);
    bool over_list = area_holds(viewer->list.area, viewer->mouse_x, viewer->mouse_y);
    controls_point(controls, over_list ? -1 : viewer->mouse_x, viewer->mouse_y);
    clip_list_playing(&viewer->list, as_worn(viewer, viewer->them.seen->clip));
    viewer->bar.under = replay_bar_at(&viewer->bar, viewer->mouse_x, viewer->mouse_y);
    replay_bar_paint(&viewer->bar, &viewer->them.replay, viewer_key_to(viewer, DO_PAUSE));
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

// Each choice is this character's own, whichever form they are.
static void name_choice(const Viewer *viewer, const char *what, char name[CHOICE_SIZE])
{
    snprintf(name, CHOICE_SIZE, "%s of %s", what, somebody_name(&viewer->them));
}

static void choice_of_part(const Viewer *viewer, char name[CHOICE_SIZE]) { name_choice(viewer, "part", name); }

static void choose(Viewer *viewer, const char *what, const char *value)
{
    char name[CHOICE_SIZE];
    name_choice(viewer, what, name);
    choices_set(&viewer->choices, name, value);
}

// Of the stage, the buttons, the list, the effects and the cat. While the viewer had one character those had no name beside them: that counts until one is chosen anew.
static bool is_chosen(const Viewer *viewer, const char *what, const char *value)
{
    char name[CHOICE_SIZE];
    name_choice(viewer, what, name);
    const char *chosen = choices_get(&viewer->choices, name);
    return !strcmp(*chosen ? chosen : choices_get(&viewer->choices, what), value);
}

static void remember(Viewer *viewer)
{
    const Clip *expression = viewer->them.worn->playing.expression.clip;
    if (!expression || expression->head->goes_round)  // not one that is over in a moment
        choose(viewer, "expression", expression ? expression->head->name.text : "none");
    choose(viewer, "buttons", viewer->hidden ? "hidden" : "shown");
    choose(viewer, "list", viewer->list.open ? "open" : "shut");
}

// The list says of a clip what becomes of it in each outfit of the form that they are.
static void have_list_know_outfits(Viewer *viewer)
{
    const Form *form = viewer->them.worn->form;
    viewer->list.outfit_count = 0;
    for (int i = 0; i < form->outfit_count; i++)
        if (outfit_can_be_worn(&form->outfits[i]))
            clip_list_knows_outfit(&viewer->list, &form->outfits[i].playing.swing);
}

// The buttons and the list are for the outfit they wear now.
static void take_up_worn(Viewer *viewer)
{
    have_list_know_outfits(viewer);
    controls_clear(&viewer->controls);
    add_controls(viewer);
    lay_out(viewer);
}

// Has them go on in that outfit, or change into another form in hers, by one of these two; and the buttons and the list be for it.
static void wear(Viewer *viewer, Outfit *outfit, void (*somebody_does)(Somebody *them, Outfit *outfit))
{
    if (outfit == viewer->them.worn)
        return;
    Reason why = {};
    if (!clip_list_dress(&viewer->list, &outfit->character)) {
        refuse(&why, "There is no memory for it.");
        viewer->card.text = why;
        tell(viewer, "The outfit cannot be worn", kTold);
        return;
    }
    somebody_does(&viewer->them, outfit);
    take_up_worn(viewer);
}

// Which form they are to be, and if she is not there, or any cannot be used, what of it the owner is told.
static void take_up_form(Viewer *viewer, Reason *told)
{
    Somebody *them = &viewer->them;
    char name[CHOICE_SIZE];
    name_choice(viewer, "form", name);
    const char *chosen = choices_get(&viewer->choices, name);
    Outfit *there = *chosen ? somebody_form_named(them, chosen) : them->worn;
    for (int i = 0; i < them->form_count; i++) {
        const Outfit *defaults = them->forms[i].outfits;
        if (!outfit_can_be_worn(defaults))
            tell_more(told, "The file of the form %s cannot be used:\n%s\nWhat is wrong: %.300s\nHow to make it anew: README.md, under \"Game data\".",
                them->forms[i].name.text, defaults->file, defaults->why_not.text);
    }
    if (!there)
        tell_more(told, "The file of the form %s is not there any more. How to make it anew: README.md, under \"Game data\".", chosen);
    if (there && outfit_can_be_worn(there))
        wear(viewer, there, somebody_wear);
}

// Which one they are to wear, and the same of that.
static void take_up_outfit(Viewer *viewer, Reason *told)
{
    Somebody *them = &viewer->them;
    char name[CHOICE_SIZE];
    name_choice(viewer, "outfit", name);
    const char *chosen = choices_get(&viewer->choices, name);
    Outfit *outfit = *chosen ? somebody_outfit_named(them, chosen) : them->worn;
    for (int i = 0; i < them->outfit_count; i++)
        if (!outfit_can_be_worn(&them->outfits[i]) && &them->outfits[i] != them->outfits[i].form->outfits)
            tell_more(told, "The file of the outfit %s cannot be used:\n%s\nWhat is wrong: %.300s\nHow to make it anew: README.md, under \"Game data\".",
                them->outfits[i].name.text, them->outfits[i].file, them->outfits[i].why_not.text);
    if (*them->left_out.text)
        tell_more(told, "%s", them->left_out.text);
    if (!outfit)
        tell_more(told, "The file of the outfit %s is not there any more. How to make it anew: README.md, under \"Game data\".", chosen);
    if (outfit && outfit_can_be_worn(outfit))
        wear(viewer, outfit, somebody_wear);
    if (*told->text)
        tell_more(told, "%s wears the outfit %s.", them->worn->character.name, them->worn->name.text);
}

// What is wrong with their effects. That there are none is a fault only with somebody who fights: the game has some with every blow.
static void tell_of_effects(const Viewer *viewer, Reason *told)
{
    const Effects *effects = somebody_effects(&viewer->them), *of_cat = &viewer->them.cat_effects;
    const Character *character = &viewer->them.worn->character;
    bool fights = false;
    for (uint32_t i = 0; i < character->clip_count; i++)
        fights = fights || character->clips[i].head->fights;
    if (*effects->why_not.text)
        tell_more(told, "The file of the effects cannot be used, so there are none:\n%s\nWhat is wrong: %.1000s\n%s", effects->file.path,
            effects->why_not.text, kMakeAnew);
    else if (!effects_can_be_seen(effects) && fights)
        tell_more(told, "The file of the effects is not there, so there are none:\n%s\n%s", effects->file.path, kMakeAnew);
    else if (*of_cat->why_not.text)
        tell_more(told, "What the file of the effects has for the cat cannot be used, so it has none:\n%s\nWhat is wrong: %.1000s\n%s", of_cat->file.path,
            of_cat->why_not.text, kMakeAnew);
}

static void take_up_choices(Viewer *viewer)
{
    char name[CHOICE_SIZE];
    for (Stage stage = 0; stage < STAGES; stage++)  // one that is not there any more is not chosen: then it is the plain one
        if (is_chosen(viewer, "stage", kStages[stage]))
            viewer_choose_stage(viewer, stage);
    viewer->hidden = is_chosen(viewer, "buttons", "hidden");
    viewer->them.effects_off = is_chosen(viewer, "effects", "off");
    viewer->them.cat.hidden = is_chosen(viewer, "cat", "hidden");
    clip_list_open(&viewer->list, is_chosen(viewer, "list", "open"));
    viewer->list.typing = false;
    name_choice(viewer, "last clip", name);
    clip_list_show(&viewer->list, clip_named(&viewer->them.worn->character, choices_get(&viewer->choices, name)));
    name_choice(viewer, "expression", name);
    const Clip *expression = clip_named(&viewer->them.worn->character, choices_get(&viewer->choices, name));
    if (expression && expression->head->use == CLIP_EXPRESSION)
        playing_wear(&viewer->them.worn->playing, expression);
}

// ---- The camera ----

static Vector stands_at(const Viewer *viewer) { return (Vector){viewer->them.seen->spot.x, 0, viewer->them.seen->spot.z}; }

static Framing framing(const Viewer *viewer, View view)
{
    // It goes up with a leap in a fight. A dance has a leap or two as well, and is seen from one height.
    const Outfit *shown = viewer->them.shown;
    bool fights = playing_fights(viewer->them.seen);
    float leap = frames_leap(&shown->frames, &shown->pose);
    if (view == VIEW_STAGE) {
        Camera first = camera_create();
        Vector at = stands_at(viewer);
        at.y = first.at.y;
        return (Framing){.at = at, .round = first.round, .above = first.above, .distance = first.distance, .rises = fights, .leap = leap};
    }
    float shape = viewer->height ? (float)viewer->width / (float)viewer->height : 1;
    if (view == VIEW_WHOLE && somebody_dances_together(&viewer->them)) {
        // Of three no one is followed: they go round one another, and the camera would swing with her in the middle.
        static const float kWide = 2.35f, kHigh = 1.25f, kBehind = 0.5f, kAbove = 4;  // metres to each side and up from the middle of the picture, and back from her; degrees
        float half = tanf(camera_height_of_view() / 2), needs = fmaxf(kWide / fmaxf(shape, 0.1f), kHigh);
        return (Framing){.at = {viewer->them.seen->spot.x, 0.95f, viewer->them.seen->spot.z - kBehind}, .above = kAbove, .distance = needs / half};
    }
    Framing now = frames_take(&shown->frames, &shown->pose, &viewer->them.seen->gazed, view, shape);
    bool whole = view == VIEW_WHOLE || view == VIEW_BACK;
    now.rises = fights && whole;
    now.closely = fights && !whole;  // these go with what they show, and are so near that it would be out of the picture at once
    now.leap = leap;
    return now;
}

// Sees to it that the camera is outside of them in that outfit. False if it is so already.
static bool keep_outside(Camera *camera, Outfit *outfit)
{
    float distance = outside_distance(&outfit->outside, &outfit->pose, camera_target(camera), camera_towards(camera), camera->distance);
    if (distance == camera->distance)
        return false;
    if (distance > camera->distance)
        camera_keep_away(camera, distance);
    else
        camera_make_way(camera, camera->distance - distance);
    return true;
}

// Whether the camera is so near to who dances beside them that it may be inside of her.
static bool is_near(const Camera *camera, const Playing *playing)
{
    static const float kReach = 4;  // metres over the ground: more than any wing, and any step out of her place
    Vector eye = camera_eye(camera);
    return hypotf(eye.x - playing->spot.x, eye.z - playing->spot.z) < kReach;
}

// Sees to it that the camera is where it is to be.
static void look(Viewer *viewer)
{
    const Somebody *them = &viewer->them;
    Camera camera = viewer->camera;
    Shot shot;
    camera_keep_away(&camera, 0);  // they may have sunk down, and it with them
    bool moves = somebody_is_there(them), dance = moves && somebody_dances_together(them);
    // Further back it may have to be higher above the ground, and there it may have to be still further back.
    for (int i = 0; moves && i < 16; i++) {
        moves = keep_outside(&camera, them->shown);
        for (int k = 0; dance && k < them->beside_count; k++)
            moves = (is_near(&camera, them->seen_beside[k]) && keep_outside(&camera, them->beside[k])) || moves;
    }
    viewer->kept = camera;
    viewer->in_shot = somebody_is_there(&viewer->them) && shot_take(viewer->them.seen, &shot);
    viewer->dark = viewer->in_shot && shot.dark;
    viewer->sight = viewer->in_shot ? shot.sight : (Sight){camera_eye(&camera), camera_target(&camera), camera_up(&camera), camera_height_of_view()};
}

// The owner has turned the camera: ahead is where it looks now.
static void turn_ahead(Viewer *viewer) { viewer->drive_keys.looks = camera_looks(&viewer->camera); }

// The game's camera leaves off, and theirs is where the game has it then: behind them, by so much to one side, looking down a little.
static void leave_shot(Viewer *viewer)
{
    static const float kToOneSide = -15, kAbove = 10, kFurther = 1.3f;  // degrees, and times as far as from where all of them is seen
    Framing behind = framing(viewer, VIEW_BACK);
    behind.round = viewer->them.seen->spot.turned * 180 / kHalfRound + 180 + kToOneSide;  // and not by how their hips are turned at that moment
    behind.above = kAbove;
    behind.distance *= kFurther;
    camera_cut(&viewer->camera, VIEW_BACK, &behind);
    turn_ahead(viewer);
    viewer->shot_is_over = false;
}

// ---- What the owner does ----

// Has whoever is on the stage be seen as they are at this time, or as they were at the one that is looked back at.
static void follow_clip(Viewer *viewer)
{
    if (!somebody_is_there(&viewer->them))
        return;
    somebody_show(&viewer->them);
    if (viewer->shot_is_over)
        leave_shot(viewer);
    look(viewer);
    repaint(viewer);
}

// Whatever is asked of them is asked of them now: they go on from where they were left, and do it.
static void go_live(Viewer *viewer)
{
    viewer->scrubbing = false;
    replay_go_live(&viewer->them.replay);
}

// What they did has led them into another form.
static void take_up_other(Viewer *viewer)
{
    if (!clip_list_dress(&viewer->list, &viewer->them.worn->character)) {
        refuse(&viewer->card.text, "There is no memory for it.");
        tell(viewer, "The list is still that of the other form", kTold);
    }
    somebody_show(&viewer->them);
    take_up_worn(viewer);
    choose(viewer, "form", viewer->them.worn->form->name.text);
    choose(viewer, "outfit", viewer->them.worn->name.text);
}

// So much of their time passes. They follow the camera with their eyes only then: what is looked back at stays as it was, wherever it is now.
static void go_on(Viewer *viewer, int64_t microseconds)
{
    Playing *playing = &viewer->them.worn->playing;
    Shot shot;
    bool in_shot = shot_take(playing, &shot);
    somebody_look(&viewer->them, playing->gaze.on, viewer->sight.position);
    const Outfit *was = viewer->them.worn;
    somebody_wait(&viewer->them, microseconds);
    viewer->shot_is_over = in_shot && !shot_take(&viewer->them.worn->playing, &shot);
    if (viewer->them.worn != was)
        take_up_other(viewer);
}

// Has them go where the keys say.
static void drive(Viewer *viewer)
{
    if (somebody_is_there(&viewer->them))
        playing_drive(&viewer->them.worn->playing, drive_keys_ask(&viewer->drive_keys));
}

// While they are looked back at it can wait until they go on.
static void drive_if_live(Viewer *viewer)
{
    if (!viewer->them.replay.looking)
        drive(viewer);
}

static void step(Viewer *viewer, bool on)
{
    int64_t further = replay_step(&viewer->them.replay, on);
    if (!further)
        return;
    drive(viewer);  // keys and camera may have changed while they were paused
    go_on(viewer, further);
    somebody_record(&viewer->them);
}

static void press_bar(Viewer *viewer, BarPart part)
{
    // What is paused is how they are now, also if they have changed since the last picture.
    if (!viewer->them.replay.looking && part != BAR_SPEED && part != BAR_LIVE)
        somebody_record(&viewer->them);
    switch (part) {
    case BAR_BACKWARDS:
        replay_play_backwards(&viewer->them.replay);
        break;
    case BAR_PAUSE:
        replay_pause_or_go_on(&viewer->them.replay);
        break;
    case BAR_ONE_BACK:
    case BAR_ONE_ON:
        step(viewer, part == BAR_ONE_ON);
        break;
    case BAR_SPEED:
        replay_next_speed(&viewer->them.replay);
        break;
    case BAR_TRACK:
        viewer->scrubbing = true;
        replay_go_to(&viewer->them.replay, replay_bar_share(&viewer->bar, viewer->mouse_x));
        break;
    case BAR_LIVE:
        go_live(viewer);
        break;
    default:
        break;
    }
}

// Whether that key has to do with their time. It lets go of nothing that is held. In combat the space bar is for the next form, as it is for the next of a team in the game.
static bool press_for_time(Viewer *viewer, Key key)
{
    static const BarPart kParts[] = {[KEY_BACKSPACE] = BAR_BACKWARDS, [' '] = BAR_PAUSE, [','] = BAR_ONE_BACK, ['.'] = BAR_ONE_ON, [KEY_END] = BAR_LIVE};
    if (!somebody_is_there(&viewer->them))
        return false;
    if (key == ' ' && viewer->in_combat)
        return false;
    if (key == '-' || key == '=')
        replay_change_speed(&viewer->them.replay, key == '-' ? 1 : -1);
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
    somebody_pick(&viewer->them, clip);
    choose(viewer, "last clip", clip->head->name.text);
}

// In combat the mouse is caught, but for as long as the list is to be seen: then it is there to be used in that.
static void take_mouse_beside_list(Viewer *viewer)
{
    if (!viewer->in_combat)
        return;
    bool open = viewer->list.area.right;
    viewer->takes_mouse = !open;
    if (open) {  // what the mouse held is let go
        drive_keys_end_fight(&viewer->drive_keys);
        drive_if_live(viewer);
        viewer_let_go(viewer);
    }
}

static void show_list(Viewer *viewer, bool open)
{
    if (open)
        clip_list_search(&viewer->list, "");
    clip_list_open(&viewer->list, open);
    viewer->hidden = viewer->hidden && !open;
    lay_out(viewer);
    take_mouse_beside_list(viewer);
}

static void say_what_is_wrong_with_the_stage(const Viewer *viewer, Reason *told)
{
    tell_more(told, "The file of the second stage cannot be used, so there is only the plain one:\n%s\nWhat is wrong: %.1000s\n"
        "%s", viewer->them.backdrop.path, viewer->them.no_backdrop.text, kMakeAnew);
}

static void say_there_is_one_stage(Viewer *viewer)
{
    bool bad = *viewer->them.no_backdrop.text;
    viewer->card.text = (Reason){};
    if (bad)
        say_what_is_wrong_with_the_stage(viewer, &viewer->card.text);
    else
        tell_more(&viewer->card.text, "It would be the background of an ultimate, and there is none for %s here.\n"
            "Who has one, and why not everybody: README.md, under \"Game data\".", viewer->them.worn->character.name);
    tell(viewer, bad ? kBadStage : kOneStage, kTold);
    viewer->card.of_stage = true;
}

static void go_to_next_stage(Viewer *viewer)
{
    if (!viewer_has_stage(viewer, STAGE_ULTIMATE)) {
        say_there_is_one_stage(viewer);
        return;
    }
    Stage next = viewer->stage;
    do
        next = (next + 1) % STAGES;
    while (!viewer_has_stage(viewer, next));
    viewer_choose_stage(viewer, next);
    choose(viewer, "stage", kStages[viewer->stage]);
}

// They go on with what they do, and whatever holds it still does. What is looked back at has them in it from the next picture on.
static void go_to_next_outfit(Viewer *viewer)
{
    go_live(viewer);
    wear(viewer, somebody_next_outfit(&viewer->them), somebody_wear);
    choose(viewer, "outfit", viewer->them.worn->name.text);
}

// The other form comes in the outfit that is called as theirs, if she has one.
static void go_to_next_form(Viewer *viewer, bool back)
{
    go_live(viewer);
    wear(viewer, somebody_next_form(&viewer->them, back), somebody_change);
    choose(viewer, "form", viewer->them.worn->form->name.text);
    choose(viewer, "outfit", viewer->them.worn->name.text);
}

static void pick_view(Viewer *viewer, View view);

// All three forms dance together, from so many microseconds into the song on.
static void perform(Viewer *viewer, int64_t from)
{
    Outfit *middle = somebody_in_the_middle(&viewer->them);
    if (!middle)
        return;
    viewer->held = KEY_NONE;
    viewer->drive_keys.counts = false;
    go_live(viewer);
    wear(viewer, middle, somebody_wear);
    if (viewer->them.worn != middle)
        return;
    somebody_perform(&viewer->them, from);
    somebody_show(&viewer->them);
    viewer->framed = viewer->them.worn->form;
}

static void perform_all(Viewer *viewer)
{
    perform(viewer, 0);
    if (somebody_dances_together(&viewer->them))
        pick_view(viewer, VIEW_WHOLE);  // which takes in all three
}

// From the next part of the song on; with Shift, by the town keys, from the beginning of this one, or if that has only just begun of the one before. If they do not perform it is the part that was begun last. The camera
// stays where it is if they performed already.
static void perform_part(Viewer *viewer)
{
    static const int64_t kJustBegun = 2 * 1000000;
    const Song *song = &viewer->them.song;
    bool back = viewer->shift && !viewer->in_combat && !drive_keys_ask(&viewer->drive_keys).goes;
    go_live(viewer);
    somebody_show(&viewer->them);
    int64_t at = somebody_song_at(&viewer->them);
    int part = part_now(viewer), count = song->part_count;
    if (at >= 0 && !back)
        part = (part + 1) % count;
    else if (at >= 0 && at - song->parts[part].from < kJustBegun)
        part = (part + count - 1) % count;
    perform(viewer, song->parts[part].from);
    choose(viewer, "part", song->parts[part].name.text);
    if (at < 0 && somebody_dances_together(&viewer->them))
        pick_view(viewer, VIEW_WHOLE);
}

// While one form leaves and the other comes, it is only chosen: follow_with_camera goes there once the other is gone.
static void pick_view(Viewer *viewer, View view)
{
    Camera *camera = &viewer->camera;
    if (view != VIEW_STAGE && somebody_changes(&viewer->them)) {
        camera->view = view;
        camera->moved = false;
        viewer->framed = nullptr;
        return;
    }
    Framing now = framing(viewer, view);
    camera_pick(camera, view, &now);
}

// Asks that of them. Nothing is held by it; but what was held is over, such as a gesture.
static void act(Viewer *viewer, Press press)
{
    viewer->held = KEY_NONE;
    go_live(viewer);
    playing_press(&viewer->them.worn->playing, press);
}

void viewer_ask(Viewer *viewer, Press press)
{
    if (!somebody_is_there(&viewer->them) || !viewer->in_combat)
        return;
    act(viewer, press);
    drive(viewer);
    follow_clip(viewer);
}

// The other keys count from now on, and what was held is let go; a key that says a way goes on driving them. Whoever comes back to town is as every day again.
static void go_into_combat(Viewer *viewer, bool combat)
{
    viewer->in_combat = combat;
    viewer->takes_mouse = combat && !viewer->list.area.right;  // as when the list is opened in combat
    drive_keys_end_fight(&viewer->drive_keys);
    viewer_let_go(viewer);
    viewer->list.typing = false;
    go_live(viewer);
    if (combat)
        playing_begin_fight(&viewer->them.worn->playing);
    else
        playing_end_fight(&viewer->them.worn->playing);
    drive(viewer);
    take_up_worn(viewer);
}

static void do_deed(Viewer *viewer, const Control *control, Key by)
{
    switch (control->deed) {
    case DO_STAND:
        take_hold(viewer, by);
        go_live(viewer);
        viewer->drive_keys.counts = false;
        somebody_stand(&viewer->them);
        break;
    case DO_PLAY:
        pick(viewer, control->clip, by);
        break;
    case DO_LOOK:  // never remembered: off is how they begin
        go_live(viewer);
        somebody_look(&viewer->them, !viewer->them.worn->playing.gaze.on, viewer->sight.position);
        break;
    case DO_OUTFIT:
        go_to_next_outfit(viewer);
        break;
    case DO_FORM:
        go_to_next_form(viewer, viewer->shift && !viewer->in_combat && !drive_keys_ask(&viewer->drive_keys).goes);  // unless that has them sprint
        break;
    case DO_FORM_BEFORE:
        go_to_next_form(viewer, true);
        break;
    case DO_PAUSE:
        press_bar(viewer, BAR_PAUSE);
        break;
    case DO_PERFORM:
        perform_all(viewer);
        break;
    case DO_PART:
        perform_part(viewer);
        break;
    case DO_STAGE:
        go_to_next_stage(viewer);
        break;
    case DO_SEE_WHOLE:
    case DO_SEE_UPPER:
    case DO_SEE_FACE:
    case DO_SEE_BACK:
        if (!viewer->in_shot)
            pick_view(viewer, view_of(control->deed));
        break;
    case DO_RESET:
        if (!viewer->in_shot)
            pick_view(viewer, first_view(viewer));
        break;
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
        take_mouse_beside_list(viewer);
        break;
    case DO_GO:
        take_hold(viewer, by);
        go_live(viewer);
        drive_keys_touch(&viewer->drive_keys, control->key, camera_looks(&viewer->camera));
        drive(viewer);
        break;
    case DO_ACT:
        if (act_key_asks(control->key) == PRESS_EVADE)
            drive_keys_evade(&viewer->drive_keys, by);
        if (act_key_asks(control->key) == PRESS_ATTACK)
            drive_keys_attack(&viewer->drive_keys, by);
        act(viewer, act_key_asks(control->key));
        drive(viewer);
        break;
    case DO_COMBAT:
        go_into_combat(viewer, !viewer->in_combat);
        break;
    case DO_CAT:
        viewer->them.cat.hidden = !viewer->them.cat.hidden;
        choose(viewer, "cat", viewer->them.cat.hidden ? "hidden" : "shown");
        break;
    case DO_EFFECTS:
        viewer->them.effects_off = !viewer->them.effects_off;
        choose(viewer, "effects", viewer->them.effects_off ? "off" : "on");
        break;
    case DO_LOOK_ROUND:
        viewer->takes_mouse = !viewer->takes_mouse;
        break;
    }
}

static void press_escape(Viewer *viewer)
{
    if (viewer->takes_mouse && !viewer->in_combat)
        viewer->takes_mouse = false;
    else if (viewer_is_typing(viewer) && *viewer->list.search)
        clip_list_search(&viewer->list, "");
    else if (viewer->list.area.right)
        show_list(viewer, false);
    else if (viewer->in_combat)
        go_into_combat(viewer, false);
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
    return somebody_is_there(&viewer->them) && driving_can(&viewer->them.worn->character) && drive_keys_press(&viewer->drive_keys, key, camera_looks(&viewer->camera));
}

void viewer_press(Viewer *viewer, Key key)
{
    if (key_is_of_mouse(key) && !viewer->takes_mouse)
        return;
    viewer->shift = viewer->shift || key == KEY_SHIFT;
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
        const Control *control = controls_by_key(&viewer->controls, key);
        if (key == KEY_SHIFT && control && !viewer_is_typing(viewer))  // in combat it evades, and held on has them sprint
            do_deed(viewer, control, key);
    } else if (!(viewer_is_typing(viewer) && key_writes(key)) && !press_for_time(viewer, key)) {
        const Control *control = controls_by_key(&viewer->controls, key);
        if (!press_in_list(viewer, key) && control)
            do_deed(viewer, control, key);
    }
    if (somebody_is_there(&viewer->them))
        remember(viewer);
    follow_clip(viewer);
}

void viewer_release(Viewer *viewer, Key key)
{
    viewer->shift = viewer->shift && key != KEY_SHIFT;
    if (drive_keys_release(&viewer->drive_keys, key)) {
        drive_if_live(viewer);
        follow_clip(viewer);
    }
    if (key && key == viewer->held)
        viewer_let_go(viewer);
}

Key viewer_key_to(const Viewer *viewer, Deed deed)
{
    const Control *control = controls_by_deed((Controls *)&viewer->controls, deed);
    return control ? control->key : deed == DO_PAUSE ? ' ' : KEY_NONE;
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
    if (somebody_is_there(&viewer->them))
        playing_let_go(&viewer->them.worn->playing);
}

void viewer_look_away(Viewer *viewer)
{
    viewer->takes_mouse = viewer->shift = false;
    viewer->drive_keys.down = 0;
    drive_keys_end_fight(&viewer->drive_keys);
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
        replay_go_to(&viewer->them.replay, replay_bar_share(&viewer->bar, x));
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
    bool over_buttons = controls_are_seen(&viewer->controls) && area_holds(viewer->controls.area, x, y);
    if (viewer->in_combat && !viewer->takes_mouse && !in_list && !control && !over_buttons)
        return viewer->takes_mouse = true;
    return in_list || control || over_buttons;
}

void viewer_create(Viewer *viewer, const char *assets, const char *character, const char *choices)
{
    memset(viewer, 0, sizeof *viewer);  // it is too large to be made elsewhere first
    viewer->camera = camera_create();
    viewer->mouse_x = viewer->mouse_y = -1;
    choices_read(choices, &viewer->choices);
    Somebody *them = &viewer->them;
    bool there = somebody_create(assets, character, them);
    if (there && !clip_list_create(&them->worn->character, &viewer->list)) {
        somebody_refuse(them, "there is no memory for it.");
        there = false;
    }
    look(viewer);
    if (!there)
        return;
    have_list_know_outfits(viewer);
    Reason told = {};
    add_controls(viewer);
    take_up_form(viewer, &told);
    bool no_form = *told.text;
    take_up_outfit(viewer, &told);
    const char *title = no_form ? "A form is not there" : *told.text ? "An outfit cannot be worn" : *them->no_backdrop.text ? kBadStage : *them->cat.why_not.text ? "The cat cannot be shown"
        : effects_can_be_seen(somebody_effects(them)) ? "The cat's effects cannot be shown" : kNoEffects;
    if (*them->no_backdrop.text)
        say_what_is_wrong_with_the_stage(viewer, &told);
    if (*them->cat.why_not.text)
        tell_more(&told, "The file of the cat cannot be used, so it does not come:\n%s\nWhat is wrong: %.1000s\n%s", them->cat.file.path, them->cat.why_not.text, kMakeAnew);
    tell_of_effects(viewer, &told);
    if (*told.text) {
        viewer->card.text = told;
        tell(viewer, title, kToldAtFirst);
    }
    take_up_choices(viewer);
    viewer->framed = them->shown->form;
    follow_clip(viewer);
    somebody_record(them);
}

void viewer_free(Viewer *viewer)
{
    controls_free(&viewer->controls);
    replay_bar_free(&viewer->bar);
    clip_list_free(&viewer->list);
    picture_free(&viewer->notice);
    picture_free(&viewer->card.picture);
    somebody_free(&viewer->them);
}

// While one form leaves and the other comes, who may still be under the floor, a view of them stays as it is. Then it goes over to her, unless the owner moved it.
static void follow_with_camera(Viewer *viewer, int64_t microseconds)
{
    Camera *camera = &viewer->camera;
    const Somebody *them = &viewer->them;
    Framing now = framing(viewer, camera->view);
    if (camera->view != VIEW_STAGE && somebody_changes(them)) {
        now = camera->to;
        now.at = camera->there;
    } else if (viewer->framed != them->shown->form) {
        viewer->framed = them->shown->form;
        if (camera->view != VIEW_STAGE && !camera->moved)
            camera_pick(camera, camera->view, &now);
    }
    camera_wait(camera, microseconds, &now);
    look(viewer);
}

static void pass_time(Viewer *viewer, int64_t microseconds)
{
    viewer->time += microseconds;
    if (!somebody_is_there(&viewer->them))
        return;
    int64_t passed = replay_pass(&viewer->them.replay, microseconds);
    if (!viewer->them.replay.looking) {
        drive(viewer);
        go_on(viewer, passed);
    }
    follow_clip(viewer);
    follow_with_camera(viewer, microseconds);
}

void viewer_wait(Viewer *viewer, int64_t microseconds)
{
    do {
        // Where the camera comes to goes by how they are at that moment, not at some later one. And while they are driven it goes after them,
        // and they go where it looks: so that is done little by little.
        int64_t glides = camera_glides(&viewer->camera), now = microseconds;
        if (glides && glides < now)
            now = glides;
        if (viewer->them.worn->playing.is_driven && !viewer->them.replay.looking && kAtOnce < now)
            now = kAtOnce;
        pass_time(viewer, now);
        microseconds -= now;
    } while (microseconds > 0);
    if (somebody_is_there(&viewer->them) && !viewer->them.replay.looking)  // one moment for each picture, as it is seen
        somebody_record(&viewer->them);
}

void viewer_tell_of_picture(Viewer *viewer, bool saved, const char *about)
{
    viewer->picture_saved = saved;
    refuse(&viewer->about_picture, "%s", about);
    viewer->card.text = viewer->about_picture;
    tell(viewer, picture_title(viewer), kTold);
    repaint(viewer);
}

void viewer_tell_of_refused(Viewer *viewer, int refused, const Reason *why)
{
    if (!refused || viewer->refused)
        return;
    viewer->refused = refused;
    viewer->card.text = (Reason){};
    tell_more(&viewer->card.text, "The graphics card does not take %d of what the effects are drawn with, so that is not seen. The first: %.1000s",
        refused, why->text);
    tell(viewer, kNoEffects, kToldAtFirst);
    repaint(viewer);
}

Moment viewer_moment(const Viewer *viewer) { return playing_moment(viewer->them.seen); }

double viewer_performs_for(const Viewer *viewer)
{
    const Somebody *them = &viewer->them;
    int64_t at = somebody_is_there(them) && !them->replay.looking && !them->replay.speed ? somebody_song_at(them) : -1;
    return at >= 0 ? (double)at / 1e6 : -1;
}

void viewer_resize(Viewer *viewer, int width, int height, float scale)
{
    if (viewer->width == width && viewer->height == height && viewer->scale == scale)
        return;
    viewer->width = width;
    viewer->height = height;
    viewer->scale = scale;
    if (somebody_is_there(&viewer->them)) {
        lay_out(viewer);
        repaint(viewer);
    }
    if (viewer->time < viewer->card.until)
        write_card(viewer);
    if (!viewer->them.game_data.found) {
        const char *title = *viewer->them.game_data.file ? "The game data cannot be used" : "There is no game data yet";
        picture_free(&viewer->notice);
        viewer->notice = notice_write(title, viewer->them.game_data.told, width, scale);
        viewer->notice_version++;
    }
}

bool viewer_has_stage(const Viewer *viewer, Stage stage) { return stage == STAGE_DREAM_WORLD || viewer->them.backdrop.file; }

void viewer_choose_stage(Viewer *viewer, Stage stage)
{
    if (viewer_has_stage(viewer, stage))
        viewer->stage = stage;
}

void viewer_drag(Viewer *viewer, Button button, float right, float down)
{
    if (viewer->in_shot)  // the game's camera goes its own way
        return;
    float height = (float)viewer->height;
    switch (button) {
    case BUTTON_LEFT:
        camera_orbit(&viewer->camera, right / height, down / height);
        turn_ahead(viewer);
        break;
    case BUTTON_RIGHT:
        camera_be_at(&viewer->camera, &viewer->kept);
        camera_shift(&viewer->camera, right / height, down / height);
        break;
    }
    look(viewer);
    repaint(viewer);
}

void viewer_look(Viewer *viewer, float right, float down)
{
    if (!viewer->takes_mouse || viewer->in_shot)
        return;
    camera_look_round(&viewer->camera, right * kRoundPerCount, down * kRoundPerCount);
    turn_ahead(viewer);
    look(viewer);
}

void viewer_scroll(Viewer *viewer, float notches)
{
    if (area_holds(viewer->list.area, viewer->mouse_x, viewer->mouse_y)) {
        clip_list_scroll(&viewer->list, notches);
        repaint(viewer);
    } else if (!viewer->in_shot) {
        camera_be_at(&viewer->camera, &viewer->kept);  // from where it is, not from where it could not come to
        camera_come_closer(&viewer->camera, notches);
        look(viewer);
        repaint(viewer);
    }
}

void viewer_scroll_held(Viewer *viewer, Button button, float notches)
{
    if (viewer->in_shot)
        return;
    if (button == BUTTON_LEFT) {
        camera_lean(&viewer->camera, notches);
        look(viewer);
    }
    // Notch by notch, however many come at once: so it comes to a halt before them, and does not leap over them.
    for (float left = fabsf(notches); button == BUTTON_RIGHT && left > 0; left--) {
        camera_be_at(&viewer->camera, &viewer->kept);
        camera_go_ahead(&viewer->camera, copysignf(fminf(left, 1), notches));
        look(viewer);
    }
    repaint(viewer);
}

static Overlay overlay_of(const Picture *picture, unsigned version, Area area)
{
    bool seen = picture->pixels && area.right;
    return (Overlay){.picture = seen ? picture : nullptr, .version = version, .left = area.left, .top = area.top};
}

// How much of the cat in their own model is left out as the camera comes near it, while they are like that. The game's camera is as near to it as it is to be.
static float own_cat_left_out(const Viewer *viewer, const Pose *pose)
{
    const Somebody *them = &viewer->them;
    return somebody_seen_too(them, them->seen) & SEEN_CAT && !viewer->in_shot ? cat_left_out(&them->shown->character, pose, true, viewer->sight.position) : 0;
}

// Gives the figures on the stage, seen or not, and how many there are.
static size_t put_on_stage(const Viewer *viewer, Figure figures[MOST_FIGURES])
{
    size_t count = 0;
    const Somebody *them = &viewer->them;
    // The outfits that are not seen are hidden there too, so that the graphics card has all of them before they are worn.
    for (int i = 0; somebody_is_there(them) && i < them->outfit_count; i++) {
        const Outfit *outfit = &them->outfits[i];
        const Playing *beside = somebody_beside(them, outfit);
        uint32_t too = somebody_seen_too(them, beside ? beside : them->seen);
        if (outfit_can_be_worn(outfit) && count < MOST_FIGURES)
            figures[count++] = (Figure){.character = &outfit->character, .places = outfit->pose.places, .shapes = outfit->pose.shapes, .seen = outfit->pose.seen,
                .hidden = outfit != them->shown && !beside, .too = too};
        if (outfit == them->shown && count)
            figures[count - 1].cat_left_out = own_cat_left_out(viewer, &outfit->pose);
    }
    if (cat_can_come(&them->cat) && count < MOST_FIGURES) {
        const Pose *seen = somebody_cat(them), *pose = seen ? seen : &them->cat.pose;
        figures[count++] = (Figure){.character = &them->cat.file.character, .places = pose->places, .shapes = pose->shapes, .seen = pose->seen, .hidden = !seen,
            .faded = them->cat_seen.faded, .is_cat = true, .cat_left_out = seen ? cat_left_out(&them->cat.file.character, seen, false, viewer->sight.position) : 0};
    }
    return count;
}

// Gives how they were a moment ago, as far as that is to be seen, and how many of those there are.
static size_t put_after_images(Viewer *viewer, Figure figures[MOST_AFTER_IMAGES])
{
    Somebody *them = &viewer->them;
    if (!somebody_is_there(them))
        return 0;
    somebody_show_after_images(them);
    for (size_t i = 0; i < them->after_image_count; i++) {
        const Pose *pose = &them->shown->before[i];
        figures[i] = (Figure){.character = &them->shown->character, .places = pose->places, .shapes = pose->shapes, .seen = pose->seen, .too = somebody_seen_too(them, them->seen),
            .faded = 1 - them->after_images[i].shows, .cat_left_out = own_cat_left_out(viewer, pose)};
    }
    return them->after_image_count;
}

// What is to be seen of their effects, from where the camera is.
static const EffectsSeen *show_effects(Viewer *viewer)
{
    Somebody *them = &viewer->them;
    Eye eye = eye_of(&viewer->sight);
    return somebody_show_effects(them, &eye, viewer->height ? shot_enlarges((float)viewer->width / (float)viewer->height) : 1);
}

Frame viewer_frame(Viewer *viewer)
{
    bool effects = somebody_is_there(&viewer->them) && effects_can_be_seen(somebody_effects(&viewer->them));
    const Texture *backdrop = viewer->stage == STAGE_ULTIMATE || (viewer->dark && viewer->them.backdrop.file) ? &viewer->them.backdrop.texture : nullptr;
    const Picture *notice = &viewer->notice;
    int left = (viewer->width - notice->width) / 2, top = (viewer->height - notice->height) / 2;
    return (Frame){
        .width = viewer->width,
        .height = viewer->height,
        .sight = viewer->sight,
        .figures = viewer->figures,
        .figure_count = put_on_stage(viewer, viewer->figures),
        .after_images = viewer->after_images,
        .after_image_count = put_after_images(viewer, viewer->after_images),
        .middle = stands_at(viewer),
        .marks = viewer->them.seen->under_way,
        .ground_hides = viewer->them.beside_count,
        .effects = effects ? &somebody_effects(&viewer->them)->file : nullptr,
        .effects_seen = effects ? show_effects(viewer) : nullptr,
        .without_glow = viewer->without_glow,
        .light_on_stage = viewer->light_on_stage,
        .backdrop = backdrop,
        .backdrop_seen = viewer->in_shot && backdrop ? tanf(viewer->sight.height_of_view / 2) / viewer->them.backdrop.high : 1,
        .bare = viewer->dark,
        .overlays = {
            overlay_of(&viewer->controls.picture, viewer->controls.version,
                controls_are_seen(&viewer->controls) ? viewer->controls.area : (Area){}),
            overlay_of(&viewer->list.picture, viewer->list.version, viewer->list.area),
            overlay_of(&viewer->bar.picture, viewer->bar.version, viewer->bar.area),
            overlay_of(notice, viewer->notice_version, (Area){left, top, left + notice->width, top + notice->height}),
            overlay_of(&viewer->card.picture, viewer->card.version, viewer_card_area(viewer)),
        },
    };
}
