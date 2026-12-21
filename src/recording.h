// The last while of what a character did, picture by picture as it was seen. It keeps what came of it all, and works nothing out again: how
// they were on the stage, with all that swings on them and their face, and a copy of what they played (Playing) as it stands. So whatever
// else moves them is in it without a word here, as long as it does so before playing_take is done, and what is to be known
// of it later lies in Playing itself and not behind a pointer.
#pragma once

#include "playing.h"

enum { RECORDING_KEEPS = 120 * 1000000 };               // microseconds of their time,
enum { RECORDING_LARGEST = 256 * 1024 * 1024 };         // but no more than so many bytes

typedef struct Recorded {
    Playing playing;  // what it points to is not of that moment, but for clips
    Pose pose;        // places and shapes are its own; it has no placed
    float numbers[];  // for those
} Recorded;

typedef struct Recording {
    const Character *character;
    size_t size;         // of one moment, in bytes
    Recorded **moments;  // in a ring: the earliest is at first
    size_t room, first, count;
    Recorded *spare;     // the memory of one that has gone, for the next
    size_t taken;        // how many bytes there are of them
    Playing between;     // what they played between two moments, where it was looked at last
} Recording;

bool recording_create(const Character *character, Recording *recording);  // with nothing in it; false if there is no memory for it
void recording_free(Recording *recording);

// Takes in how they are now. At the same time as the last they are left out, as that is how they were seen then. The earliest go
// when they are too long ago, or there is no more room.
void recording_add(Recording *recording, const Playing *playing, const Pose *pose);

// Once there is something in it. Moments go by their time (Playing), and are numbered from the earliest.
const Recorded *recording_moment(const Recording *recording, size_t number);
int64_t recording_first(const Recording *recording);
int64_t recording_last(const Recording *recording);
size_t recording_before(const Recording *recording, int64_t time);   // the last that is not later; the earliest if all are
size_t recording_nearest(const Recording *recording, int64_t time);

// How they were then. At a moment that was seen it is exactly that; between two, between them, unless those are too far apart to know:
// then it is the earlier. It gives what they played at the earlier, in
// the place where they were; that stays until something is added, or this is asked for again.
const Playing *recording_take(Recording *recording, int64_t time, Pose *pose);
