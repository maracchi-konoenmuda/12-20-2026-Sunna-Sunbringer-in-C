// Somebody who can be on the stage: all that belongs to one character and to nobody else. What they do and how they swing, their time and
// what is looked back at of it, where the camera finds them, and the second stage, which is theirs too. So there can be more than one.
//
// They have outfits, and wear one of them. Each is loaded from the first, with all it takes to be worn (docs/outfits.md); to change into it
// is to go on in it with what they do.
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

// Them in one outfit.
typedef struct Outfit {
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

typedef struct Somebody {
    GameData game_data;   // where they come from, or why they do not
    char outfit_files[MOST_OUTFITS][LONGEST_FILE];
    Outfit outfits[1 + MOST_OUTFITS];  // the default one first
    int outfit_count;
    Reason left_out;      // which more there are, and why they are not here; empty if there are none
    Outfit *worn;         // now, whatever is looked back at
    Outfit *shown;        // in what is seen: that which they wear, or wore then
    Replay replay;        // how their time passes, and what is looked back at
    const Playing *seen;  // what they do in it, or did then
    Backdrop backdrop;    // without a file if there is none
    Reason no_backdrop;   // why, if there is one that cannot be used
    Cat cat;              // that they call,
    CatNow cat_seen;      // and how it is in what is seen, or was then,
    Pose cat_then;        // with where it was then: only places and shapes count; without places if there is none
    Effects effects;      // of their clips,
    Effects cat_effects;  // and of the cat's, from the same file: none while it is hidden
    EffectsSeen effects_seen;  // both, in the last picture
    Recording left;       // how they were at each moment at which they leave an after-image, whether there was a picture then or not; empty if they never do
    AfterImage after_images[MOST_AFTER_IMAGES];  // those that are seen, in the outfit that was shown: each has its pose there (before)
    size_t after_image_count;
} Somebody;

// With the game data of that folder, and of it that character, as game_data_find has it. False if nobody comes of it; game_data then says why. They
// stay where they are from then on. An outfit that cannot be worn says why itself, and they are there without it.
bool somebody_create(const char *assets, const char *character, Somebody *them);
void somebody_free(Somebody *them);                          // all but their game data
void somebody_refuse(Somebody *them, const char *why);       // the same, and that says why

static inline bool somebody_is_there(const Somebody *them) { return them->worn && them->worn->pose.places; }

Outfit *somebody_next_outfit(Somebody *them);                // the next that can be worn; that which they wear if there is no other
Outfit *somebody_outfit_named(Somebody *them, const char *name);  // null if there is none

// Has them wear it and go on with what they do. They are to be live.
void somebody_wear(Somebody *them, Outfit *outfit);

// What is seen of them besides what always is (SeenToo), in what is seen. The cat in their own model comes and goes with the other: without its
// file, and while the owner does not want to see it, there is neither.
uint32_t somebody_seen_too(const Somebody *them);

// What there is of the cat in what is seen: its pose if it is there, and is not hidden or for a moment not to be seen; null if nothing is.
const Pose *somebody_cat(const Somebody *them);

// So much of their time passes, for them and the cat and the effects of both.
void somebody_wait(Somebody *them, int64_t microseconds);

// Has them be seen as they are, or as they were at the moment that is looked back at, in the outfit they wore then.
void somebody_show(Somebody *them);

// And what is to be seen of the effects then, looked at from there (effects_show).
const EffectsSeen *somebody_show_effects(Somebody *them, const Eye *eye, float larger);

// Finds which after-images of them are to be seen then (after_images). They are among the effects: with those off there are none.
void somebody_show_after_images(Somebody *them);
