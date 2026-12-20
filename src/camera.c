#include "camera.h"

static const float kRadians = 0.01745329252f;  // in a degree
static const float kHeightOfView = 0.61f;
static const float kHalfTurn = 180;  // degrees for a drag as long as the picture is high
static const float kSteepest = 85;   // degrees: straight from above no side would be up
static const float kNearest = 0.6f, kFarthest = 12;
static const float kHighest = 2;             // metres, for the point looked at
static const float kClosest = 0.05f;         // metres, to the ground
static const float kCloserPerNotch = 0.88f;  // of the distance that is left

static float between(float least, float value, float most) { return fminf(fmaxf(value, least), most); }

// The ground is not to be seen from below: so the lower the point looked at, the less the camera goes beneath it.
static void stay_above_ground(Camera *camera)
{
    float deepest = asinf(between(-1, (kClosest - camera->height) / camera->distance, 1)) / kRadians;
    camera->above = between(fmaxf(-kSteepest, deepest), camera->above, kSteepest);
}

Camera camera_create(void) { return (Camera){.above = 4, .distance = 4.2f, .height = 0.8f}; }

void camera_orbit(Camera *camera, float right, float down)
{
    camera->round = fmodf(camera->round + right * kHalfTurn, 360);
    if (camera->round < 0)
        camera->round += 360;
    camera->above += down * kHalfTurn;
    stay_above_ground(camera);
}

void camera_raise(Camera *camera, float down)
{
    float height_seen = 2 * camera->distance * tanf(kHeightOfView / 2);
    camera->height = between(0, camera->height + down * height_seen, kHighest);
    stay_above_ground(camera);
}

void camera_come_closer(Camera *camera, float notches)
{
    camera->distance = between(kNearest, camera->distance * powf(kCloserPerNotch, notches), kFarthest);
    stay_above_ground(camera);
}

Vector camera_eye(const Camera *camera)
{
    float round = camera->round * kRadians, above = camera->above * kRadians;
    Vector towards = {cosf(above) * sinf(round), sinf(above), cosf(above) * cosf(round)};
    return sum(camera_target(camera), scaled(towards, camera->distance));
}

Vector camera_target(const Camera *camera) { return (Vector){0, camera->height, 0}; }

float camera_height_of_view(void) { return kHeightOfView; }
