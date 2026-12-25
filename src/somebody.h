// Somebody who can be on the stage: all that belongs to one character and to nobody else. What they do and how they swing, their time and
// what is looked back at of it, where the camera finds them, and the second stage, which is theirs too. So there can be more than one.
//
// They have outfits, and wear one of them. Each is loaded from the first, with all it takes to be worn (docs/outfits.md); to change into it
// is to go on in it with what they do.
//
// They may have other forms too (docs/forms.md). Each is a character by herself, with a skeleton, clips and outfits of her own, and is loaded from the first as well. But who is not
// there does nothing: she comes where they are as they change into her. If the game has a clip for that, whoever was there is still seen leaving in it. And in some attacks another
// form is there as well, for as long as the game shows her (Partner in character.h).
#pragma once

#include "after_images.h"
#include "backdrop.h"
#include "cat.h"
#include "effects.h"
#include "framing.h"
#include "game_data.h"
#include "outside.h"
#include "playing.h"
#include "replay.h"

typedef struct Form Form;

// Them in one outfit.
typedef struct Outfit {
    const Form *form;     // whose it is
    Name name;            // as its file has it; of one that cannot be worn, as that is called
    const char *file;     // where it comes from
    Reason why_not;       // it cannot be worn; empty if it can
    Character character;  // without bones if nobody is there
    Playing playing;      // what they do; an outfit they do not wear goes along
    Pose pose;            // how they are in what is seen; without places if nobody is there
    Frames frames;        // how each view has them
    Outside outside;      // of them the camera stays
    Pose before[MOST_AFTER_IMAGES];  // how they were as each of the after-images was left that are seen; without places if there never are any
} Outfit;

static inline bool outfit_can_be_worn(const Outfit *outfit) { return !*outfit->why_not.text; }

// One of the characters they can be. If she cannot be used, her default outfit says why, and is all she has.
typedef struct Form {
    Name name;            // as her file has it; of one that cannot be used, as that is called
    Outfit *outfits;      // of all of theirs those that are hers, the default one first
    int outfit_count;
    char outfit_files[MOST_OUTFITS][LONGEST_FILE];
    Effects effects;      // of her clips. The file is their own form's, and has those of all of them
} Form;

enum { MOST_WORN = MOST_FORMS * (1 + MOST_OUTFITS) };  // each form in each of her outfits

// Who has a part in the dance they perform together, and where: metres to the right as they face, and forwards.
typedef struct Dancer {
    Name form;
    Vector at;
} Dancer;

enum { MOST_SONG_PARTS = 32 };

// The song they dance to, in microseconds from its beginning on. Its sound is another file (song.h).
typedef struct Song {
    int64_t danced_from;  // there their dance begins; before and after it they stand
    int64_t length;       // if the file says nothing of it, as long as the dance
    struct SongPart {
        Name name;
        int64_t from;
    } parts[MOST_SONG_PARTS];
    int part_count;       // of all; from any of them it can be begun
} Song;

typedef struct Somebody {
    GameData game_data;   // where they come from, or why they do not
    char form_files[MOST_FORMS - 1][LONGEST_FILE];
    Form forms[MOST_FORMS];    // their own first
    int form_count;
    Dancer dancers[1 + MOST_BESIDE];  // the one in the middle first; from the file beside theirs, NAME.together
    int dancer_count;     // 0 if there is none
    Song song;            // from the same file
    Form *in_turn[MOST_FORMS];  // the same: their own, then the others from the tallest to the smallest, as the game counts its figures' sizes
    Outfit outfits[MOST_WORN];  // of all forms, one after the other
    int outfit_count;
    Reason left_out;      // which more there are, and why they are not here; empty if there are none
    Outfit *worn;         // now, whatever is looked back at; and by it, which form they are
    const Form *before;         // who was there before them; null for nobody yet
    Outfit *with[MOST_BESIDE];  // other forms of theirs, who are there as well:
    int with_count;
    bool leaves;          // only one, who is still seen as she leaves;
    bool performs;        // or who dance together with them,
    uint32_t together;    // or those who fight beside them since they went into a clip for so many times (Entered); 0 for no such clip
    Outfit *shown;        // in what is seen: that which they wear, or wore then
    Outfit *beside[MOST_BESIDE];  // and who else is there in it, or was then
    int beside_count;
    Replay replay;        // how their time passes, and what is looked back at
    const Playing *seen;  // what they do in it, or did then,
    const Playing *seen_beside[MOST_BESIDE];  // and what they do
    Backdrop backdrop;    // without a file if there is none
    Reason no_backdrop;   // why, if there is one that cannot be used
    Cat cat;              // that they call,
    CatNow cat_seen;      // and how it is in what is seen, or was then,
    Pose cat_then;        // with where it was then: only places and shapes count; without places if there is none
    bool effects_off;     // the owner wants to see none
    Effects cat_effects;  // of the cat's clips, from the same file as theirs: none while it is hidden
    EffectsSeen effects_seen;  // both, in the last picture
    Recording left;       // how they were at each moment at which they leave an after-image, whether there was a picture then or not; empty if they never do
    AfterImage after_images[MOST_AFTER_IMAGES];  // those that are seen, in the outfit that was shown: each has its pose there (before)
    size_t after_image_count;
} Somebody;

// With the game data of that folder, and of it that character, as game_data_find has it. False if nobody comes of it; game_data then says why. They
// stay where they are from then on. An outfit that cannot be worn, or a form's default one, says why itself, and they are there without it.
bool somebody_create(const char *assets, const char *character, Somebody *them);
void somebody_free(Somebody *them);                          // all but their game data
void somebody_refuse(Somebody *them, const char *why);       // the same, and that says why

static inline bool somebody_is_there(const Somebody *them) { return them->worn && them->worn->pose.places; }

static inline const Effects *somebody_effects(const Somebody *them) { return &them->forms[0].effects; }  // whether there are any, and what is wrong with them, is told of these

static inline const char *somebody_name(const Somebody *them) { return them->forms[0].name.text; }  // whichever form they are

// Of the form that they are:
Outfit *somebody_next_outfit(Somebody *them);                // the next that can be worn; that which they wear if there is no other
Outfit *somebody_outfit_named(Somebody *them, const char *name);  // null if there is none

// The next form, or the one of that name, in the outfit that is called as the one they wear, or if she has none of that name in her default one.
Outfit *somebody_next_form(Somebody *them, bool back);       // or the one before; the one they wear if there is no other
Outfit *somebody_form_named(Somebody *them, const char *name);    // null if there is none

// Has them wear it and go on with what they do. If it is another form's, she comes instead, just where they are, and is there at once. They are to be live.
void somebody_wear(Somebody *them, Outfit *outfit);

// The same, but another form comes by the clip that the game has for it, while whoever was there leaves. She is there at once all the same if there is no such clip, if they are on their
// way, as that clip is made for the spot, or if somebody is still leaving.
void somebody_change(Somebody *them, Outfit *outfit);

// Has them play it (playing_pick), and has them look there (playing_look). A face and a gaze are also those of whoever else is there: she has the face of that name, or if there is none
// for her that of her clip.
void somebody_pick(Somebody *them, const Clip *clip);
void somebody_look(Somebody *them, bool on, Vector at);
void somebody_stand(Somebody *them);  // the same with playing_stand; if they perform that is over, and the others stand too

// What is seen of them besides what always is (SeenToo), as they do that. The cat in their own model comes and goes with the other: without its
// file, and while the owner does not want to see it, there is neither.
uint32_t somebody_seen_too(const Somebody *them, const Playing *playing);

const Playing *somebody_beside(const Somebody *them, const Outfit *outfit);  // what is seen of a form in that outfit as she is there besides; null if she is not
// The dance of all three forms together (docs/forms.md): they turn into the one in the middle, in the outfit that is called as theirs, and the other two stand beside her. Null if any of them has not her part of it.
Outfit *somebody_in_the_middle(Somebody *them);
// They begin it so many microseconds into the song, wherever that is in their dance. Before it and after it they stand; once the song is over they stay so until something else is asked of them.
// Whoever is in the middle is worn by then.
void somebody_perform(Somebody *them, int64_t from);
bool somebody_dances_together(const Somebody *them);  // whether they perform in what is seen, also while they stand before or after the dance
int64_t somebody_song_at(const Somebody *them);  // how far into the song that is; -1 if they do not perform
int somebody_song_part(const Somebody *them, int64_t at);  // which part of it that belongs to; the first one also before it begins
bool somebody_changes(const Somebody *them);  // whether in what is seen one form leaves while another comes

// What there is of the cat in what is seen: its pose if it is there, and is not hidden or for a moment not to be seen; null if nothing is.
const Pose *somebody_cat(const Somebody *them);

// So much of their time passes, for them, for whoever else is there, and for the cat and the effects of both. In a fight a clip can lead them into another form: then they are she from then on,
// in the outfit that is called as theirs.
void somebody_wait(Somebody *them, int64_t microseconds);
void somebody_record(Somebody *them);  // how they are now, to be looked back at

// Has them, and whoever else is there, be seen as they are, or as they were at the moment that is looked back at, in the outfit they wore then.
void somebody_show(Somebody *them);

// And what is to be seen of the effects then, looked at from there (effects_show).
const EffectsSeen *somebody_show_effects(Somebody *them, const Eye *eye, float larger);

// Finds which after-images of them are to be seen then (after_images). They are among the effects: with those off there are none.
void somebody_show_after_images(Somebody *them);
