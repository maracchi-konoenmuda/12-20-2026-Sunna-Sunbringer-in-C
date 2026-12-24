// The last while of what a character did, picture by picture as it was seen. It keeps what came of it all, and works nothing out again: how
// they were on the stage, with all that swings on them and their face, and a copy of what they played (Playing) as it stands. Their cat is in it
// the same way: as it was (CatNow), and while it is there also where its bones were. So whatever
// else moves them is in it without a word here, as long as it does so before playing_take is done, and what is to be known
// of it later lies in Playing itself and not behind a pointer.
//
// Each moment is in the outfit they wore then, which is the character of its Playing, and has the size of that one. The outfits have to stay for as
// long as what is recorded of them. While one of their forms leaves and another comes, or fights beside them, she is beside them in it, and is kept just so.
#pragma once

#include "cat.h"
#include "playing.h"

enum { MOST_BESIDE = 2 };  // forms who are seen beside them at once
enum { RECORDING_KEEPS = 120 * 1000000 };               // microseconds of their time,
enum { RECORDING_LARGEST = 256 * 1024 * 1024 };         // but no more than so many bytes

typedef struct Recorded {
    int64_t at;       // its time, in their time; no two have the same: one in another outfit at the very time of the last is a microsecond after it
    Playing playing;  // what it points to is not of that moment, but for clips
    Pose pose;        // places and shapes are its own; it has no placed, and what is seen of it says its playing
    CatNow cat;
    float *cats;      // its places and shapes, one behind the other; null if it was not there
    struct Recorded *beside[MOST_BESIDE];  // who were seen beside them; null for nobody. The cat is not in that
    size_t size;      // of all this but beside, in bytes
    float numbers[];  // for places and shapes
} Recorded;

typedef struct Recording {
    Recorded **moments;  // in a ring: the earliest is at first
    size_t room, first, count;
    Recorded *begin;     // memory for the very first, so that there always is one
    size_t taken;        // how many bytes there are of them, and of the ring
    Playing between, beside[MOST_BESIDE];  // what they, and who were beside them, played between two moments, where it was looked at last
} Recording;

size_t recording_size(const Character *character, const Character *cat);  // of one moment in that outfit, in bytes, with that cat; null for none

// With nothing in it. No moment is larger than that. False if there is no memory for it.
bool recording_create(size_t largest, Recording *recording);
void recording_free(Recording *recording);

// Takes in how they are now. At the same time as the last, and in the same outfit, they are left out, as that is how they were seen then. The earliest go
// when they are too long ago, or there is no more room, in whichever outfit they are.
void recording_add(Recording *recording, const Playing *playing, const Pose *pose, const Cat *cat);

// To the last one belongs somebody who is seen beside them, if she is not there yet. Without memory for her, or beyond so many, she is left out.
void recording_add_beside(Recording *recording, const Playing *playing, const Pose *pose);

// Once there is something in it. Moments go by their time (at), and are numbered from the earliest.
const Recorded *recording_moment(const Recording *recording, size_t number);
int64_t recording_first(const Recording *recording);
int64_t recording_last(const Recording *recording);
size_t recording_before(const Recording *recording, int64_t time);   // the last that is not later; the earliest if all are
size_t recording_nearest(const Recording *recording, int64_t time);

// What they wore then: the outfit that the pose for recording_take has to be of.
const Character *recording_outfit(const Recording *recording, int64_t time);

// How they were then. At a moment that was seen it is exactly that; between two, between them, unless those are too far apart to know, or in two
// outfits: then it is the earlier. It gives what they played at the earlier, in
// the place where they were, and as far into the clip they are driven by; that stays until something is added, or this is asked for again.
const Playing *recording_take(Recording *recording, int64_t time, Pose *pose);

// The same of whoever was beside them, by their number from 0 on; null for nobody.
const Character *recording_outfit_beside(const Recording *recording, int64_t time, int which);
const Playing *recording_take_beside(Recording *recording, int64_t time, int which, Pose *pose);

// Only how they were, and what was seen of them, at the moment that was taken in at that time, or at most a step of theirs from it. False if there is none, or
// they wore another outfit then.
bool recording_take_pose(const Recording *recording, int64_t time, const Character *character, Pose *pose);

// The same of the cat, with its places and shapes if it was there. From one place to another it goes at once.
CatNow recording_take_cat(const Recording *recording, int64_t time, const Character *cat, Pose *pose);
