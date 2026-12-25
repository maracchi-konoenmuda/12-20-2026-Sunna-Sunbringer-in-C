// What a character plays: which clip, since when, what follows it, how one passes into the next, and the expression laid over it all.
// Everyone on the stage has their own. It goes by the times at which something was asked for or came to its end, never by how often
// it is looked at, so it is the same at any number of pictures a second. What
// hangs on them swings in steps of its own (swing.h), which go through the passages too.
//
// A clip that does not go round is followed by the one its data names, and without one the character stands again. The middle of a
// gesture goes round: at least once, and until they are let go.
//
// In another outfit something else hangs on them, and how it hangs comes of all they did before. So they do the same in all of their outfits all the time, each with a
// Playing of its own, and change by going on in another. What is asked is asked of the outfit that is worn. That one alone decides what comes when: how long a passage takes,
// and when they are driven into which clip. The others do it at the same time.
#pragma once

#include "driving.h"
#include "energy.h"
#include "expression.h"
#include "gaze.h"
#include "passage.h"
#include "swing.h"

// The state of the game's controller they are in while they are driven, and how they came into it.
typedef struct Entered {
    uint32_t number;    // which of the clips they are driven by,
    uint32_t count;     // and how many they have gone into since they are driven: the same attack again is another
    int64_t since;      // their time then, in microseconds,
    float from;         // and how far into the clip that was, in seconds
    uint32_t answers;   // the key that led there (Press); 0 if none did
    uint32_t waits;     // the one that is still to be answered; 0 for none
} Entered;

typedef struct Playing {
    // What is the same in all of their outfits. Some of it is worked out only in the one that is worn: playing_dress copies all of it.
    int64_t time;     // in microseconds
    int64_t picked;   // their clip was, at that time; the passage to it lies between this
    int64_t arrived;  // and this
    int64_t began;    // their clip did: as they arrived, or before if they were led into the midst of it
    bool held;        // a gesture that is to go on until it is let go
    bool leaves;      // what goes round is left for what follows it once its first round is over
    bool goes_along;  // with another form who is driven (playing_go_along): then what comes after their clip is hers to say
    Spot along;       // and their clip takes them over the stage from there,
    Vector stands_off;  // which is so far from where the other began, as that one faced
    Spot spot;        // where they stand, and which way they face
    Gaze gaze;          // whether they look at the camera,
    Gazed gazed;        // and what that made of them when they were taken last
    bool is_driven;        // instead of all that: then their clip is the one they are driven by,
    bool down[2];          // whether it has their left and right foot down and leaves them there;
    Entered entered;       // that is this one of them;
    bool cut_short;        // whether how they were is mixed into it, held, as one crossing came before the mixing of another was over;
    const Crossing *turns_into;  // by this one of their crossings they are to leave now, out into another form: null if they are not. Until that is done they stay just before it;
    bool in_combat;        // they stand as in a fight, whatever they did before (playing_begin_fight)
    Energy energy;         // what they have for their special attacks, at the last step of SWING_STEP
    bool to_song;          // they perform to the song (somebody_perform), whether they dance just then or stand,
    int64_t song_began;    // and it began at that time of theirs
    float under_way;       // from 0 to 1: it grows while that takes them along the ground, and shrinks again

    // What each outfit has of its own.
    const Character *character;
    struct Playing *next_outfit;  // they are in a ring: this one itself if they have no other
    const Clip *clip;  // null for nothing: then they are as they were built
    Passage passage;
    Expression expression;
    Swing swing;        // what hangs on them,
    SwingState *swung;  // and how it does
    Driving driving;
    DrivingState *drives;  // and this is how, at the last step of SWING_STEP,
    DrivingState *shown;   // and now
    Moment driven;         // where that has them in their clip
    Pose now, near, next, after, seen;  // to work with
} Playing;

// Standing, as from the first; false if there is no memory for it. It has to stay where it is.
bool playing_create(const Character *character, Playing *playing);
void playing_free(Playing *playing);

// Has them do the same in another of their outfits from now on. Both are as they were made.
void playing_join(Playing *playing, Playing *other);

void playing_wait(Playing *playing, int64_t microseconds);

// How long they may be waited for, of so many microseconds, without passing over the moment at which they go into another clip while they are driven.
int64_t playing_stays_for(const Playing *playing, int64_t most);

// Has them go that way over the stage, by their own clips, for as long as it is asked: it is asked again whenever it is to be otherwise.
// Asked to stop they come to stand, and stay where they are. Whatever else is picked is played there.
void playing_drive(Playing *playing, Asked asked);

// A key was pressed once that asks this of them, such as to attack. They do it by the crossings of their data as soon as those let them.
void playing_press(Playing *playing, Press press);

// What they are doing, now or at the moment that is looked back at. Whatever goes with a clip, such as its effects, goes by this alone.
typedef struct Doing {
    const Clip *clip;     // null for nothing
    const char *state;    // of the game's controller, by its name there; null if they are not driven, but the clip was picked
    int64_t since;        // their time as they went into it, in microseconds. It tells one attack from the next of the same name.
    float from, frame;    // in frames of the clip: where it began for them, and where it is now
    uint32_t answers;     // the key it answers (Press), or 0
    uint32_t waits;       // the one that still waits, or 0
} Doing;

Doing playing_doing(const Playing *playing);

static inline bool playing_fights(const Playing *playing) { return playing->clip && playing->clip->head->fights; }
bool playing_shows_cat(const Playing *playing);  // the one in their own model, in the clip they are seen in

// Plays a clip from its beginning; null changes nothing. One that is for the face alone is laid over what they do, or taken off if it
// is the one they wear. A gesture is held, and goes on until it is let go.
void playing_pick(Playing *playing, const Clip *clip);
void playing_let_go(Playing *playing);
void playing_stand(Playing *playing);  // facing the front again; a gesture ends by its own clip first, if it has not yet
void playing_begin_fight(Playing *playing);  // from now on they stand and go as in a fight, if they have clips for it
void playing_end_fight(Playing *playing);  // no longer: they stand as every day, the way they face; nothing changes out of a fight
void playing_wear(Playing *playing, const Clip *expression);  // null for the face of their clip

// Whether they are to look there, the camera, from now on. Off until they are asked, and whenever they cannot.
void playing_look(Playing *playing, bool on, Vector at);

// Where they stood, and which way they faced, as the clip they are driven by began: that has taken them on since, and turned them.
Spot playing_began_at(const Playing *playing);

Moment playing_moment(const Playing *playing);  // during the passage to a clip it is at its beginning
void playing_take(Playing *playing, Pose *pose);  // how they are now

// They change from the outfit that is worn into another that was joined to it: that has done all of it too, so it is as if it had been worn all along.
void playing_dress(const Playing *worn, Playing *playing);

// They change into another form in one of her outfits, who shares no clip with them and did nothing meanwhile. She stands where they are and faces as they do; or, if they are driven,
// she is where they are and as fast. She has the same expression, if there is one of that name for her, and looks at the camera if they do.
void playing_become(Playing *worn, Playing *playing);

// Which way out they are to go now; null for none. Whoever is to have them do it has opened that way (playing_open), and asks as often as playing_stays_for says. Then she is there in
// that state, in all of her outfits, where they are, and is asked what they were.
const WayOut *playing_turns_into(const Playing *playing);
void playing_open(Playing *playing, uint32_t which);
void playing_came_after(Playing *playing, uint32_t which);  // of each way out a bit: these lead to her who was there before them, and count as such
bool playing_has_ways_out(const Playing *playing);  // any that are open
void playing_turn_into(Playing *worn, Playing *playing);

// Over how many seconds they went over into the clip they are driven by, or are to by the way out that they are to go now.
float playing_blends(const Playing *playing);

// She does what they do in a fight, by that clip of hers: it is as far as theirs, or began at a later moment of theirs, and where they stood or beside that, as their data has it. Whoever was there until now goes over into it within so many seconds;
// or else she is there at once. Her time passes as theirs does (playing_wait), and after each while of it she is to be told where they are by now.
void playing_go_along(Playing *worn, Playing *playing, const Clip *clip, const Partner *partner, bool was_there, float blend);
// They are in the middle of the stage at once, face the front and are so many microseconds into that clip, whatever they did and wherever they were driven.
void playing_dance_in_the_middle(Playing *worn, const Clip *clip, int64_t into);
// She is as far into the same clip of her own, so far from them (to the right and forwards as they face).
void playing_dance_beside(Playing *worn, Playing *playing, const Clip *clip, Vector stands_off);
// Whoever was put there by one of these two, and stands, goes over into the beginning of that clip within so many seconds.
void playing_dance_on(Playing *playing, const Clip *clip, float seconds);
bool playing_goes_along_by(const Playing *playing, const Clip *clip);  // whether it is by that one
void playing_stay_beside(const Playing *worn, Playing *playing);

// The same by the clip in which they leave and she comes, both on the spot where they are. They pass into it from what they do, and she is as at its beginning until then. From then on both
// are at the same moment of it as long as the same time passes for both. False, and nothing is changed, if there is none for the two, or they are driven and to go on.
bool playing_change(Playing *worn, Playing *playing);
bool playing_has_left(const Playing *playing);  // whether they are no longer seen in it
