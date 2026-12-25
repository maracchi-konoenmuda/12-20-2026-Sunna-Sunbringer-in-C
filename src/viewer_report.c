#include "viewer.h"

static const char *const kViews[VIEWS] = {"stage", "whole body", "upper body", "face", "back"};

static void report_parts(const Character *character, const Pose *pose, uint32_t too, bool shown, FILE *out)
{
    const char *between = "";
    fprintf(out, "%s parts: ", shown ? "shown" : "hidden");
    for (uint32_t i = 0; i < character->part_count; i++)
        if ((part_is_there(&character->parts[i], pose->seen[i] > 0, pose->places, too) && pose_has_size(pose, &character->parts[i])) == shown) {
            fprintf(out, "%s%s", between, character->parts[i].head->name.text);
            between = ", ";
        }
    fputc('\n', out);
}

// How much is seen of what is there only in part, as it dissolves or comes.
static void report_dissolving(const Character *character, const Pose *pose, uint32_t too, FILE *out)
{
    for (uint32_t i = 0; i < character->part_count; i++)
        if (pose->seen[i] < 1 && part_is_there(&character->parts[i], pose->seen[i] > 0, pose->places, too))
            fprintf(out, "%s is seen: %.2f of it\n", character->parts[i].head->name.text, pose->seen[i]);
}

static void report_box(const Box *box, FILE *out)
{
    fprintf(out, "fills: %.4f %.4f %.4f to %.4f %.4f %.4f\n", box->low.x, box->low.y, box->low.z, box->high.x, box->high.y,
        box->high.z);
}

static void report_boxes(const Character *character, const Pose *pose, uint32_t too, const Swing *swing, const Clip *clip, FILE *out)
{
    static bool swings[MOST_BONES];
    swing_mark(swing, clip, swings);
    Box all = {}, box;
    bool any = false;
    for (uint32_t i = 0; i < character->part_count; i++)
        if (pose_box(character, pose, i, too, &box)) {
            all = any ? box_round(&all, &box) : box;
            any = true;
            fprintf(out, "part %s ", character->parts[i].head->name.text);
            report_box(&box, out);
            if (pose_box_without(character, pose, i, too, swings, &box)) {  // what is where the clip has it
                fprintf(out, "still of %s ", character->parts[i].head->name.text);
                report_box(&box, out);
            }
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
    if (playing->time < playing->arrived)
        fprintf(out, "passing into it: %.6f of %.6f s\n", (double)(playing->time - playing->picked) / 1e6,
            (double)(playing->arrived - playing->picked) / 1e6);
    fprintf(out, "facing: %.1f degrees\n", playing->spot.turned * 180 / 3.14159265f);
    fprintf(out, "place: %.4f %.4f\n", playing->spot.x, playing->spot.z);
    fprintf(out, "driven: %s\n", playing->is_driven ? "yes" : "no");
    Doing doing = playing_doing(playing);
    if (doing.state)
        fprintf(out, "state: %s, since %.3f s, from frame %.1f, now frame %.1f\n", doing.state, (double)doing.since / 1e6, doing.from, doing.frame);
    const Character *character = playing->character;
    if (energy_is_known(character)) {
        Press special = energy_asks(character, &playing->energy);
        fprintf(out, "energy: %.3f of %.0f, %s\n", energy_of(&playing->energy), character->energy->most, character->energy->called.text);
        fprintf(out, "special attack by its key: %s\n", special == PRESS_SECOND_EX_SPECIAL ? "the second EX" : special == PRESS_EX_SPECIAL ? "EX" : "plain");
    }
    fprintf(out, "in a fight: %s\n", playing_fights(playing) ? "yes" : "no");
    fprintf(out, "marks on the ground: %.2f\n", playing->under_way);
    fprintf(out, "looks at the camera: %s\n", playing->gaze.on ? "yes" : "no");
    fprintf(out, "expression: %s\n", playing->expression.clip ? playing->expression.clip->head->name.text : "that of the clip");
}

static void report_song(const Viewer *viewer, FILE *out)
{
    const Song *song = &viewer->them.song;
    int64_t at = somebody_song_at(&viewer->them);
    if (at >= 0)
        fprintf(out, "song: %.3f of %.3f s, %s\n", (double)at / 1e6, (double)song->length / 1e6, song->parts[somebody_song_part(&viewer->them, at)].name.text);
    double heard = viewer_performs_for(viewer);
    if (heard >= 0)
        fprintf(out, "song is to be heard from: %.3f s\n", heard);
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
    Area area = viewer_card_area(viewer);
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
        fprintf(out, ", key %s, %s\n", control->key ? key_label(control->key, letter) : "-", control->on ? "on" : "off");
    }
    if (*viewer->controls.note.text)
        fprintf(out, "beside the name of %s: %s\n", viewer->controls.noted, viewer->controls.note.text);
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
        if (!clip) {
            fprintf(out, "heading\n");
            continue;
        }
        fprintf(out, "%s | %s | %s\n", clip->head->plain.text, clip->head->name.text, clip->head->why_not.text);
        Reason about;
        clip_list_about(list, clip, &about);
        if (*about.text && clip_can_be_played(clip))
            fprintf(out, "about row %d: %s\n", i, about.text);
    }
}

static void report_character(const Character *character, const Pose *pose, const Swing *swing, const Clip *clip, uint32_t too, FILE *out)
{
    fprintf(out, "character: %s\noutfit: %s\n", character->name, character->outfit);
    report_parts(character, pose, too, true, out);
    report_parts(character, pose, too, false, out);
    report_dissolving(character, pose, too, out);
    report_boxes(character, pose, too, swing, clip, out);
    for (uint32_t i = 0; i < character->shape_count; i++) {
        const ShapeHead *shape = character->shapes[i].head;
        fprintf(out, "shape %s %s: %.4f\n", character->parts[shape->part].head->name.text, shape->name.text, pose->shapes[i]);
    }
    for (uint32_t i = 0; i < character->bone_count; i++)
        fprintf(out, "bone %s: %.4f %.4f %.4f\n", character->bones[i].name.text, pose->places[i].row[0][3],
            pose->places[i].row[1][3], pose->places[i].row[2][3]);
}

// Whoever is leaving while another form comes.
static void report_leaving(const Outfit *beside, const Playing *playing, FILE *out)
{
    Moment now = playing_moment(playing);
    fprintf(out, "leaving: %s in %s\nshe leaves by: %s\nshe is at: %.4f s\n", beside->form->name.text, beside->name.text, now.clip->head->name.text, now.seconds);
    for (uint32_t i = 0; i < beside->character.bone_count; i++)
        fprintf(out, "her bone %s: %.4f %.4f %.4f\n", beside->character.bones[i].name.text, beside->pose.places[i].row[0][3], beside->pose.places[i].row[1][3],
            beside->pose.places[i].row[2][3]);
}

// Whoever fights beside them, by her number.
static void report_beside(int number, const Outfit *beside, const Playing *playing, FILE *out)
{
    Moment now = playing_moment(playing);
    char called[32];
    snprintf(called, sizeof called, "beside %d", number);
    fprintf(out, "%s: %s in %s\n%s plays: %s\n%s is at: %.4f s\n", called, beside->form->name.text, beside->name.text, called, now.clip->head->name.text, called, now.seconds);
    for (uint32_t i = 0; i < beside->character.part_count; i++) {
        const Part *part = &beside->character.parts[i];
        if (!part_is_seen(part, SEEN_IN_FIGHT))
            continue;
        bool there = part_is_there(part, beside->pose.seen[i] > 0, beside->pose.places, SEEN_IN_FIGHT);
        fprintf(out, "%s part %s: %s", called, part->head->name.text, there ? "seen" : "not seen");
        if (there && beside->pose.seen[i] < 1)
            fprintf(out, ", %.2f of it", beside->pose.seen[i]);
        fputc('\n', out);
    }
    for (uint32_t i = 0; i < beside->character.bone_count; i++)
        fprintf(out, "%s bone %s: %.4f %.4f %.4f\n", called, beside->character.bones[i].name.text, beside->pose.places[i].row[0][3], beside->pose.places[i].row[1][3],
            beside->pose.places[i].row[2][3]);
    snprintf(called, sizeof called, "beside %d effect", number);
    effects_report_shown(&beside->form->effects, called, out);
}

static void report_after_images(const Somebody *them, FILE *out)
{
    for (size_t i = 0; i < them->after_image_count; i++) {
        const Matrix *root = &them->shown->before[i].places[0];
        fprintf(out, "after-image %zu: left at %.3f s, shows %.2f, at %.4f %.4f %.4f\n", i + 1, (double)them->after_images[i].at / 1e6, (double)them->after_images[i].shows,
            (double)root->row[0][3], (double)root->row[1][3], (double)root->row[2][3]);
    }
}

static void report_cat(const Somebody *them, Vector eye, FILE *out)
{
    const Cat *cat = &them->cat;
    const CatNow *now = &them->cat_seen;
    if (!cat_can_come(cat)) {
        fprintf(out, "cat: %s%s\n", *cat->why_not.text ? "refused: " : "none", cat->why_not.text);
        return;
    }
    if (cat->hidden)
        fprintf(out, "cat: hidden\n");
    else if (now->there && now->faded > 0)
        fprintf(out, "cat: fading, %.2f of it is seen\n", cat_seen(now));
    else
        fprintf(out, "cat: %s\n", playing_shows_cat(them->seen) ? "in their own model" : !now->there ? "not there" : now->unseen ? "not seen for a moment" : "there");
    const Pose *seen = somebody_cat(them);
    if (seen)
        fprintf(out, "cat's share left out for the camera: %.3f\n", cat_left_out(&cat->file.character, seen, false, eye));
    if (!now->there)
        return;
    const Character *character = &cat->file.character;
    const Matrix *places = (them->replay.looking ? &them->cat_then : &cat->pose)->places;
    fprintf(out, "cat's clip: %s\ncat's frame: %.2f\ncat's state: %s\n", now->doing.clip->head->name.text, now->doing.frame, now->doing.state);
    fprintf(out, "cat's place: %.4f %.4f\ncat's facing: %.1f degrees\n", now->spot.x, now->spot.z, now->spot.turned * 180 / 3.14159265f);
    for (uint32_t i = 0; i < character->bone_count; i++)
        fprintf(out, "cat's bone %s: %.4f %.4f %.4f\n", character->bones[i].name.text, places[i].row[0][3], places[i].row[1][3], places[i].row[2][3]);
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
    Eye ways = eye_of(&viewer->sight);
    float level = hypotf(ways.ahead.x, ways.ahead.z), over = atan2f(0 - ways.right.y, ways.up.y);  // to its own right
    fprintf(out, "camera leans over: %.1f\nheight of view: %.1f degrees\n", level > 1e-3f ? over * 180 / 3.14159265f : 0, viewer->sight.height_of_view * 180 / 3.14159265f);
    fprintf(out, "seen through: the %s camera\n", viewer->in_shot ? "game's" : "owner's");
    fprintf(out, "keys: %s\n", viewer->in_combat ? "combat" : "town");
    fprintf(out, "looking round with the mouse: %s\n", viewer->takes_mouse ? "asked for" : "not asked for");
    fprintf(out, "view: %s\n", viewer->camera.moved ? "the owner's own" : kViews[viewer->camera.view]);
    if (*viewer->about_picture.text)
        fprintf(out, "%s: %s\n", viewer->picture_saved ? "saved picture" : "no picture saved", viewer->about_picture.text);
    fprintf(out, "stage: %s\n", stage_name(viewer->stage));
    fprintf(out, "ultimate background: %s%s\n", viewer->them.backdrop.file ? "found" : *viewer->them.no_backdrop.text ? "refused: " : "missing",
        viewer->them.no_backdrop.text);
    const GameData *data = &viewer->them.game_data;
    fprintf(out, "game data: %s\n", data->found ? "found" : *data->file ? "refused" : "missing");
    if (!viewer->them.game_data.found) {
        fprintf(out, "told: ");
        report_words(viewer->them.game_data.told, out);
    }
    report_card(viewer, out);
    if (somebody_is_there(&viewer->them)) {
        Moment now = viewer_moment(viewer);
        report_time(&viewer->them.replay, viewer->them.seen, out);
        report_playing(viewer->them.seen, &now, out);
        report_song(viewer, out);
        effects_report(&viewer->them.shown->form->effects, out);
        report_after_images(&viewer->them, out);
        report_controls(viewer, out);
        replay_bar_report(&viewer->bar, &viewer->them.replay, out);
        report_character(&viewer->them.shown->character, &viewer->them.shown->pose, &viewer->them.shown->playing.swing, viewer->them.seen->clip, somebody_seen_too(&viewer->them, viewer->them.seen), out);
        report_cat(&viewer->them, eye, out);
        effects_report_whether(&viewer->them.cat_effects, "cat's effects", out);
        effects_report_shown(&viewer->them.cat_effects, "cat's effect", out);
        swing_report(&viewer->them.shown->playing.swing, viewer->them.seen->clip, &viewer->them.shown->pose, out);
        for (int i = 0; i < viewer->them.beside_count; i++)
            if (somebody_changes(&viewer->them))
                report_leaving(viewer->them.beside[i], viewer->them.seen_beside[i], out);
            else
                report_beside(i + 1, viewer->them.beside[i], viewer->them.seen_beside[i], out);
    }
}

void viewer_watch(const Viewer *viewer, FILE *out)
{
    const Character *character = &viewer->them.shown->character;
    if (!somebody_is_there(&viewer->them) || !driving_can(character))
        return;
    Moment now = viewer_moment(viewer);
    const Spot *spot = &viewer->them.seen->spot;
    fprintf(out, "%.4f %s %.4f %.5f %.5f %.3f", (double)viewer->time / 1e6, now.clip->head->name.text, now.seconds, spot->x, spot->z,
        spot->turned * 180 / 3.14159265f);
    for (int side = 0; side < 2; side++) {
        const uint32_t *leg = character->driving->legs[side];
        const Matrix *ball = &viewer->them.shown->pose.places[leg[3]], *ankle = &viewer->them.shown->pose.places[leg[2]];
        fprintf(out, " %.5f %.5f %.5f %.5f %d", ball->row[0][3], ball->row[1][3], ball->row[2][3], ankle->row[1][3],
            viewer->them.seen->down[side]);
    }
    const Matrix *hips = &viewer->them.shown->pose.places[character->bones[character->driving->legs[0][0]].parent];
    fprintf(out, " %.5f %.5f %.5f %d\n", hips->row[0][3], hips->row[1][3], hips->row[2][3], viewer->them.seen->cut_short);
}
