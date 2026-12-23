#include "camera.h"

static const float kRadians = 0.01745329252f;  // in a degree
static const float kHeightOfView = 0.61f;
static const float kHalfTurn = 180;  // degrees for a drag as long as the picture is high
static const float kSteepest = 85;   // degrees: straight from above no side would be up
static const float kNearest = 0.1f, kFarthest = 12;
static const float kHighest = 2;             // metres, for the point looked at
static const float kClosest = 0.05f;         // metres, to the ground
static const float kCloserPerNotch = 0.88f;  // of the distance that is left
static const float kFollows = 0.05f;         // seconds by which it is behind them,
static const float kFallsBehind = 0.1f;      // and metres that it is behind at most where it follows closely
static const float kLooksAhead = 0.035f;     // seconds of a leap: so it need not set off with a jerk, nor lose them
static const float kSoftly = 0.2f;           // metres of a leap in which it comes to go up as fast as they do
enum { GLIDE = 650000 };                     // microseconds

// The ground is not to be seen from below: so the lower the point looked at, the less the camera goes beneath it.
static void stay_above_ground(Camera *camera)
{
    float deepest = asinf(between(-1, (kClosest - camera_target(camera).y) / camera->distance, 1)) / kRadians;
    camera->above = between(fmaxf(-kSteepest, deepest), camera->above, kSteepest);
}

Camera camera_create(void)
{
    Vector at = {0, 0.8f, 0};
    return (Camera){.above = 4, .distance = 4.2f, .at = at, .there = at};
}

// ---- Gliding and following ----

// How many degrees it is from one to the other, the short way.
static float short_way(float from, float to) { return remainderf(to - from, 360); }

static float share(float from, float to, float part) { return from + (to - from) * part; }

// How much of its way it has glided: slowly at both ends.
static float part_done(const Camera *camera)
{
    float part = 1 - (float)camera->gliding / GLIDE;
    return part * part * (3 - 2 * part);
}

// The point to look at, if they go up so many metres a second.
static Vector point_of(const Framing *now, float speed)
{
    float leap = now->rises ? fmaxf(now->leap + speed * kLooksAhead, 0) : 0;
    return sum(now->at, (Vector){0, leap < kSoftly ? leap * leap / (2 * kSoftly) : leap - kSoftly / 2, 0});
}

void camera_pick(Camera *camera, View view, const Framing *now)
{
    camera->from = (Framing){camera_target(camera), camera->round, camera->above, camera->distance, false, false, 0};
    camera->to = *now;
    camera->to.round = camera->round + short_way(camera->round, now->round);
    camera->view = view;
    camera->at = camera->there = point_of(now, 0);
    camera->leap = now->leap;
    camera->lift = 0;
    camera->moved = false;
    camera->gliding = GLIDE;
}

void camera_cut(Camera *camera, View view, const Framing *now)
{
    camera_pick(camera, view, now);
    camera->round = remainderf(now->round, 360);
    camera->above = now->above;
    camera->distance = now->distance;
    camera->gliding = 0;
    camera->moved = true;
    stay_above_ground(camera);
}

int64_t camera_glides(const Camera *camera) { return camera->gliding; }

// How it follows a point that goes evenly from where it was to where it is now. So it makes no difference in how many pieces the time passes.
static float follow(float behind, float before, float now, float seconds, bool closely)
{
    float speed = (now - before) / seconds, follows = closely ? kFollows / (1 + fabsf(speed) * kFollows / kFallsBehind) : kFollows;
    float lag = speed * follows;
    return now - lag + (behind - before + lag) * expf(-seconds / follows);
}

void camera_wait(Camera *camera, int64_t microseconds, const Framing *now)
{
    if (microseconds <= 0)
        return;
    float seconds = (float)microseconds / 1e6f;
    Vector before = camera->there, at = camera->at, there = point_of(now, (now->leap - camera->leap) / seconds);
    camera->at = (Vector){follow(at.x, before.x, there.x, seconds, now->closely), follow(at.y, before.y, there.y, seconds, now->closely),
        follow(at.z, before.z, there.z, seconds, now->closely)};
    camera->there = there;
    camera->leap = now->leap;
    if (!camera->gliding)
        return;
    // They may be turning: then it goes before them all the same, the way round that it has begun.
    camera->to.round += short_way(camera->to.round, now->round);
    camera->to.above = now->above;
    camera->to.distance = now->distance;
    camera->gliding = camera->gliding > microseconds ? camera->gliding - microseconds : 0;
    float part = part_done(camera);
    camera->round = share(camera->from.round, camera->to.round, part);
    camera->above = share(camera->from.above, camera->to.above, part);
    camera->distance = share(camera->from.distance, camera->to.distance, part);
    stay_above_ground(camera);
}

// From here on it is the owner who moves it. It stays where it has come to.
static void take_over(Camera *camera)
{
    if (camera->gliding) {
        camera->at = camera_target(camera);
        camera->gliding = 0;
    }
    camera->moved = true;
}

void camera_orbit(Camera *camera, float right, float down)
{
    take_over(camera);
    camera->round = fmodf(camera->round + right * kHalfTurn, 360);
    if (camera->round < 0)
        camera->round += 360;
    camera->above += down * kHalfTurn;
    stay_above_ground(camera);
}

void camera_raise(Camera *camera, float down)
{
    take_over(camera);
    float height_seen = 2 * camera->distance * tanf(kHeightOfView / 2), at = camera->at.y;
    camera->lift = between(0, at + camera->lift + down * height_seen, fmaxf(kHighest, at)) - at;
    stay_above_ground(camera);
}

void camera_come_closer(Camera *camera, float notches)
{
    take_over(camera);
    camera->distance = between(kNearest, camera->distance * powf(kCloserPerNotch, notches), kFarthest);
    stay_above_ground(camera);
}

void camera_keep_away(Camera *camera, float distance)
{
    camera->distance = fmaxf(camera->distance, distance);
    stay_above_ground(camera);
}

// ---- Where it is ----

Vector camera_towards(const Camera *camera)
{
    float round = camera->round * kRadians, above = camera->above * kRadians;
    return (Vector){cosf(above) * sinf(round), sinf(above), cosf(above) * cosf(round)};
}

Vector camera_eye(const Camera *camera) { return sum(camera_target(camera), scaled(camera_towards(camera), camera->distance)); }

Vector camera_target(const Camera *camera)
{
    float part = part_done(camera);
    Vector at = sum(camera->at, (Vector){0, camera->lift, 0});
    if (part < 1)
        at = sum(scaled(camera->from.at, 1 - part), scaled(at, part));
    return (Vector){at.x, fmaxf(at.y, 0), at.z};
}

float camera_looks(const Camera *camera) { return remainderf((camera->round + kHalfTurn) * kRadians, 2 * kHalfTurn * kRadians); }

float camera_height_of_view(void) { return kHeightOfView; }
