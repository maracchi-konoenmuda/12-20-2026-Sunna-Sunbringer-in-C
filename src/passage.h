// What passes a character from how they are into the beginning of a clip. It lies between the two: the clip is played as keyed, all of
// it, once this is over. Every bone and shape sets out as fast as it was going, and arrives as fast as the clip goes on.
#pragma once

#include "alike.h"
#include "pose.h"

// One number on its way: where from and to, and how fast at both ends, over the whole of the passage.
typedef struct Course {
    float from, to, leaving, arriving;
} Course;

typedef struct Passage {
    float seconds;  // 0 if the clip goes on from where they are as it is
    Quaternion *from;  // of each bone: its turn before
    Course (*bones)[9];  // position, turn since, scale
    Course *shapes;
    float blink;
    bool *seen;  // whether anything that is seen hangs on that bone
} Passage;

// How somebody is, and how they were or will be so many seconds before or after; 0 if that is not known: then they stand still.
typedef struct Going {
    const Pose *at, *near;
    float apart;
} Going;

bool passage_create(const Character *character, Passage *passage);  // false if there is no memory for it
void passage_free(Passage *passage);

// Lays it between the two. The further apart what is seen of them, the longer it takes.
void passage_lay(const Character *character, Going from, Going to, Passage *passage);
void passage_lay_over(const Character *character, Going from, Going to, float seconds, Passage *passage);  // the same, but it takes so long

// How they are so many seconds into it: all of the pose but its places.
void passage_take(const Character *character, const Passage *passage, float seconds, Pose *pose);

// The same passage in another outfit. What only that outfit has stays as it was laid there.
void passage_dress(const Alike *alike, const Passage *from, Passage *to);
