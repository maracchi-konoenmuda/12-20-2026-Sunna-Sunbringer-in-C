// Draws the effects of a picture with Direct3D 11, by the game's own programs, which come with them. For drawing_d3d11.c alone.
#pragma once

#include "drawing.h"

#include <d3d11.h>

typedef struct EffectsCard EffectsCard;  // what the graphics card has of them

// What they are drawn into. Everything else is in it already.
typedef struct Canvas {
    ID3D11Device *device;
    ID3D11DeviceContext *context;
    int width, height, points;
    ID3D11RenderTargetView *picture;          // comes of the next, and what it glows by stays as it is
    ID3D11ShaderResourceView *before;         // at each point of a pixel
    ID3D11ShaderResourceView *depth;          // the same
    ID3D11DepthStencilView *hides;            // the same, to be drawn on
    float nearest, furthest;                  // metres before the camera, where that is 0 and 1
} Canvas;

// Takes them onto the graphics card, whoever is seen, if they are not there yet: that takes a while. Then draws what is seen of them, and sets
// drawn if that is anything; the state of the context is then no longer what it was.
bool effects_draw(EffectsCard **card, const Canvas *canvas, const Frame *frame, bool *drawn, Reason *why);
void effects_let_go(EffectsCard *card);
void effects_let_go_of_picture(EffectsCard *card);  // whose size has changed

// How many of their materials the card could not take, and which was the first, and why. They are not drawn.
int effects_refused(const EffectsCard *card, const Reason **why);
