// Has a character look at something: the camera, when the owner asks for it. It is laid over what their clip and their expression have
// them do, as a last turn of neck, head and eyes by the game's settings (character.h, GazeSettings): so all that is keyed on their head goes
// along, and what hangs on it feels it. It changes no shape, so they blink as ever.
//
// Their eyes go first and their head comes after. What they look at is followed likewise, a little late. Who looks at it from behind
// is not looked back at. Until they are asked to look, and once they have turned back, not a bone is touched.
//
// Gaze is plain state: copied, it is a moment that can be gone on from again. It holds from one change of what they look at to the next,
// and how they are at any time in between follows from it, however often that is asked for.
#pragma once

#include "pose.h"

typedef struct Following {  // of one number, softly
    double is, speed;       // to the second
} Following;

typedef struct Looking {
    Following share;                  // 1 for all of it, 0 for none
    Following round, distance, height;  // where it goes to: round them in radians, and how far from them and how high, in metres
} Looking;

typedef struct Gaze {
    bool on;         // they are asked to look
    Vector at;       // there, as seen from where they stand
    int64_t since;   // since that time, in microseconds; they were then
    Looking eyes, head;  // so far along
} Gaze;

// What that makes of a point on the stage which goes with their neck or their head, taken back: to where it would be if they looked at
// nothing.
typedef struct Gazed {
    bool any;
    Matrix neck, head;
} Gazed;

bool gaze_is_possible(const Character *character);  // whether they have what it takes

// From this time on, which is never before the last, they are to look there, as seen from where they stand, or not.
void gaze_turn_to(Gaze *gaze, int64_t time, bool on, Vector at);

// Turns neck, head and eyes in placed, as far as they have come at that time. They are on the stage already, and stand there on the ground.
void gaze_lay(const Character *character, const Gaze *gaze, int64_t time, Vector stand, Pose *pose, Gazed *gazed);  // null if nobody asks

// The places of all bones as they would be if they looked at nothing: for who wants to know which way they face by themselves. What has turned
// their eyes alone stays.
void gaze_take_off(const Character *character, const Gazed *gazed, const Pose *pose, Matrix *places);
