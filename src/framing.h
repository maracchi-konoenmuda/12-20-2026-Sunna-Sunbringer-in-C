// Where in the picture whoever stands on the stage is to be, for each view. It is found out from their mesh alone: the points near their
// middle line, as they were built, say where they and their upper body are now and which way these face, and those of the parts
// that make a face say it of that. So the arms, wings and hair that swing about do not count.
#pragma once

#include "camera.h"
#include "gaze.h"
#include "pose.h"

// One point of a mesh, and how much it counts.
typedef struct Sample {
    const Part *part;
    const Vertex *vertex;
    float at;      // for where they are: all of these together are 1
    float facing;  // for the way they face: such sums are that way
} Sample;

enum { MOST_SAMPLES = 400 };

typedef struct Sampled {
    Sample samples[MOST_SAMPLES];
    int count;
    float height;  // of what is to be seen
    float width;
} Sampled;

typedef struct Frames {
    Sampled whole, upper, face;
    float middle;  // of all of them, above the ground
    const Character *character;
    Matrix *ahead;  // the places of their bones if they looked at nothing, to work with
} Frames;

bool frames_create(const Character *character, Frames *frames);  // false if there is no memory for it
void frames_free(Frames *frames);

// In a picture so many times as wide as it is high. The way they face is that of their clip, whatever looking at the camera adds.
// How much higher than on the ground they are to be seen, as in a leap: 0 for whatever they do with their feet near it.
float frames_lift(const Frames *frames, const Pose *pose);

Framing frames_take(const Frames *frames, const Pose *pose, const Gazed *gazed, View view, float shape);
