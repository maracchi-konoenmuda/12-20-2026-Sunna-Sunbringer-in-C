// Draws what the owner sees. This is the one interface to the graphics card: it is told where things are and never why, and
// knows nothing of clips or keys. drawing_d3d11.c is it for Direct3D 11; another graphics interface would be another such file.
#pragma once

#include "character.h"
#include "picture.h"

// Where the picture is seen from.
typedef struct Sight {
    Vector position, target;
    float height_of_view;  // the angle from the lower to the upper edge, in radians
} Sight;

// Somebody on the stage.
typedef struct Figure {
    const Character *character;  // null for nobody; stays as it is for as long as anything is drawn
    const Matrix *places;        // where each bone is
    const float *shapes;         // how much of each shape there is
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
    Figure figure;
    const Texture *backdrop;  // behind them instead of the plain stage; null for that. Stays as it is for as long as anything is drawn
    Vector middle;  // of the stage, on its ground: there is its ring
    float marks;    // how strong the marks on the ground are, which stay where they are: from 0 to 1
    bool without_glow;
    bool light_on_stage;  // the light stays where it is on the stage, and does not go round with the camera
    Overlay overlays[MOST_OVERLAYS];  // each over those before it
} Frame;

typedef struct Drawing Drawing;

// For a window (its handle), or for none (null), to be read only. On the processor alone if asked, or if there is no
// graphics card that can do it. Null if that fails.
Drawing *drawing_create(void *window, bool on_processor, Reason *why);
void drawing_free(Drawing *drawing);

bool drawing_draw(Drawing *drawing, const Frame *frame, Reason *why);

// Shows in the window what was drawn last, waiting for the screen. seen is false if the window cannot be seen: nothing waits then.
bool drawing_show(Drawing *drawing, bool *seen, Reason *why);

// What was drawn last, to be freed by the caller.
bool drawing_read(Drawing *drawing, Picture *picture, Reason *why);

bool drawing_is_on_processor(const Drawing *drawing);
