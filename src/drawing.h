// Draws what the owner sees. This is the one interface to the graphics card: it is told where things are and never why, and
// knows nothing of clips or keys. drawing_d3d11.c is it for Direct3D 11; another graphics interface would be another such file.
#pragma once

#include "effects_seen.h"
#include "picture.h"
#include "sight.h"

// Somebody on the stage, or who may come onto it.
typedef struct Figure {
    const Character *character;  // stays as it is for as long as anything is drawn
    const Matrix *places;        // where each bone is
    const float *shapes;         // how much of each shape there is
    const float *seen;           // how much of each part is seen now, from 0 to 1, if it is ever
    bool hidden;                 // not seen, and neither is their shadow
    uint32_t too;                // what of them is seen besides what always is (SeenToo)
    float faded;                 // so much of them is left out, and of their shadow: from 0 to 1
    bool is_cat;                 // all of them; else what is the cat's are the parts that are marked so (PART_CAT)
    float cat_left_out;          // so much of the cat is left out besides, but not of its shadow, as it is close to the camera
} Figure;

// Something flat laid over the picture at its own size.
typedef struct Overlay {
    const Picture *picture;  // null for none
    unsigned version;        // another number whenever the picture is another
    int left, top;
} Overlay;

enum { MOST_OVERLAYS = 5 };

// One picture to be drawn.
typedef struct Frame {
    int width, height;
    Sight sight;
    const Figure *figures;  // all together on the stage, each of another character
    size_t figure_count;
    const Figure *after_images;  // how some of those who are seen were a moment ago: drawn after all of them, without a shadow
    size_t after_image_count;
    const Texture *backdrop;  // behind them instead of the plain stage; null for that. Stays as it is for as long as anything is drawn
    float backdrop_seen;      // how much of its height is seen, from its middle on; 1 or more for as much as there is
    bool bare;      // there is no ground, nor its ring, marks and shadows: only they, the backdrop, or darkness without one, and the effects
    Vector middle;  // of the stage, on its ground: there is its ring
    float marks;    // how strong the marks on the ground are, which stay where they are: from 0 to 1
    bool ground_hides;  // what is under it, for whoever comes out of it. Else a sole that is a little too low is seen whole
    const EffectsFile *effects;      // all that there can be, seen or not; null for none. Stays as it is for as long as anything is drawn
    const EffectsSeen *effects_seen; // and what is to be seen of them now
    bool without_glow;
    bool light_on_stage;  // the light stays where it is on the stage, and does not go round with the camera
    Overlay overlays[MOST_OVERLAYS];  // each over those before it
} Frame;

typedef struct Drawing Drawing;

// For a window (its handle), or for none (null), to be read only. On the processor alone if asked, or if there is no
// graphics card that can do it. Null if that fails.
Drawing *drawing_create(void *window, bool on_processor, Reason *why);
void drawing_free(Drawing *drawing);

// Everybody in the frame, hidden or not, is taken onto the graphics card with their textures the first time, which takes a while; from then
// on they stay there. So whoever is about to be seen can be there at once, by being in the frames before, hidden.
bool drawing_draw(Drawing *drawing, const Frame *frame, Reason *why);

// Shows in the window what was drawn last, waiting for the screen. seen is false if the window cannot be seen: nothing waits then.
bool drawing_show(Drawing *drawing, bool *seen, Reason *why);

// What was drawn last, to be freed by the caller.
bool drawing_read(Drawing *drawing, Picture *picture, Reason *why);

bool drawing_is_on_processor(const Drawing *drawing);

// Who is on the graphics card, in the order they were taken: as many as there is room for. Gives how many there are.
size_t drawing_taken(const Drawing *drawing, const Character **characters, size_t room);

// How many materials of the effects it could not take, and of the first of them which it was and why. They are not drawn.
int drawing_refused(const Drawing *drawing, const Reason **why);
