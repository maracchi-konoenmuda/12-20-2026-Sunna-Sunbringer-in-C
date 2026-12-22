// The cat that a character calls by their attacks: when it comes and where, which of its own clips it plays, and how it goes. All that differs
// between characters is in its file (cat_file.h). It is not there until a clip of theirs calls it, and goes once their fight is over. In a clip that shows
// the cat in their own model it is not there either.
//
// Its time is theirs. What it does goes by the times at which something of theirs came about, never by how often it is looked at; so it is
// the same at any number of pictures a second. How it is at one moment is a CatNow and its places: these are recorded with theirs
// (recording.h), and the cat itself is not touched while they are looked back at.
//
// Where it is lies in the clip it plays (CatRun): where that began, and the way the clip leads from there. What it is to do once an attack is over is asked
// at steps of one length (following.h); as it comes round, its clip is laid anew from where it stands (lay_from), and what else takes it over the stage is
// how it drifts from there until the next step.
#pragma once

#include "cat_file.h"
#include "following.h"
#include "playing.h"

// A clip of its own that it plays.
typedef struct CatRun {
    const Clip *clip;
    int64_t began;  // their time as the clip was at its beginning, which may lie before it came
    int64_t since;  // and as it went into it
    Spot from;      // where it stood at the clip's beginning, or would have
} CatRun;

// How it is at one moment.
typedef struct CatNow {
    bool there;
    bool unseen;    // for a moment, before it is at another place
    Doing doing;    // which clip of its own, since when, and where in it: whatever goes with that, such as its effects, goes by this alone
    Spot spot;      // where it stands
    float faded;    // how much of it is no longer seen: from 0 to 1 for all
    uint32_t came;  // how many times it has come. From one place to another it goes at once
} CatNow;

typedef struct Cat {
    CatFile file;
    Reason why_not;       // why there is none; empty if there is one, or none is to be
    bool hidden;          // the owner does not want to see it. It goes on all the same
    int64_t time;         // theirs, up to which all this is known
    const char *their;    // the clip they are in,
    int64_t their_since;  // since when,
    bool answered;        // and whether it has come for that already
    bool unseen;          // it is about to
    const CatCall *after; // has it come so long after their clip, now that they have left that; null if nothing does
    int64_t after_since;  // since then

    bool there;
    uint32_t state;       // which one of its controller it is in,
    bool called;          // whether that is the one it came into, which nothing but its clip moves it in;
    CatRun run, before;   // what it plays; and what it played before, which is mixed into that
    float blend;          // over so many seconds
    uint32_t came;
    int64_t stepped;      // their time up to which it was asked what it is to do; and how that is:
    CatFollowing following;
    Spot them;            // where they were then,
    Vector gives_way;     // and how fast it was giving way to them, in metres to the second
    Vector drifts;        // beside the way its clip takes it, also in metres to the second,
    int64_t drifts_since; // since then
    bool goes;            // it fades, as their fight is over
    int64_t goes_since;   // since then

    CatNow now;           // as it is at that time
    Pose pose, other;     // of it; and one to work with
} Cat;

// The one of the character of that file. If there is none, and they have one in their own model, why_not says why. It stays where it is from then on.
void cat_create(const char *character_file, const Character *character, Cat *cat);
void cat_free(Cat *cat);
static inline bool cat_can_come(const Cat *cat) { return cat->file.file; }

// How much of it is seen, from 1 for all of it to 0.
static inline float cat_seen(const CatNow *now) { return now->there && !now->unseen ? 1 - now->faded : 0; }

// How much of the cat is left out of the picture as it is close to the camera, from 0 to 1 for all, so that nobody sees it from inside: it flies
// where its clips lead it, and past the camera if that is in its way. That is of a cat's own character, or of the one in somebody's model.
float cat_left_out(const Character *character, const Pose *pose, bool in_their_model, Vector eye);

// How long they may go on, of so many microseconds, before the cat has to be told: it goes to where they are as they call it, not a little later.
int64_t cat_due_in(const Cat *cat, const Playing *them, int64_t most);
void cat_wait(Cat *cat, const Playing *them);  // that is what they do now
