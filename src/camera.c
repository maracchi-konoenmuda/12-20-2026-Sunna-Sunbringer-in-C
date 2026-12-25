#include "camera.h"

static const float kRadians = 0.01745329252f;  // in a degree
static const float kHeightOfView = 0.61f;
static const float kHalfTurn = 180;  // degrees for a drag as long as the picture is high
static const float kSteepest = 85;   // degrees, for looking round
static const float kNearest = 0.1f, kFarthest = 12;
static const float kFurthestAside = 30;      // metres from the point of the view to the one looked at, and to the camera as that goes ahead or back
static const float kClosest = 0.05f;         // metres, to the ground
static const float kCloserPerNotch = 0.88f;  // of the distance that is left
static const float kLeastAhead = 0.05f;      // metres for each notch
static const float kLeanPerNotch = 5;        // degrees
static const float kFollows = 0.05f;         // seconds by which it is behind them,
static const float kFallsBehind = 0.1f;      // and metres that it is behind at most where it follows closely
static const float kLooksAhead = 0.035f;     // seconds of a leap: so it need not set off with a jerk, nor lose them
static const float kSoftly = 0.2f;           // metres of a leap in which it comes to go up as fast as they do
enum { GLIDE = 650000 };                     // microseconds

// The ground is not to be seen from below: so the lower the point looked at, the less the camera goes beneath it, on either side. Where it does
// not come to the ground it goes all the way round.
static void stay_above_ground(Camera *camera)
{
    float lowest = (kClosest - camera_target(camera).y) / camera->distance;
    if (lowest > -1) {
        float deepest = asinf(fminf(lowest, 1)) / kRadians;
        camera->above = between(deepest, camera->above, kHalfTurn - deepest);
    } else {
        camera->above = remainderf(camera->above - kHalfTurn / 2, 2 * kHalfTurn) + kHalfTurn / 2;
    }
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
    camera->from = (Framing){.at = camera_target(camera), .round = camera->round, .above = camera->above, .distance = camera->distance, .lean = camera->lean};
    camera->to = *now;
    camera->to.round = camera->round + short_way(camera->round, now->round);
    camera->view = view;
    camera->at = camera->there = point_of(now, 0);
    camera->leap = now->leap;
    camera->shift = (Vector){};
    camera->moved = false;
    camera->gliding = GLIDE;
}

void camera_cut(Camera *camera, View view, const Framing *now)
{
    camera_pick(camera, view, now);
    camera->round = remainderf(now->round, 360);
    camera->above = now->above;
    camera->distance = now->distance;
    camera->lean = now->lean;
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
    camera->lean = share(camera->from.lean, camera->to.lean, part);
    if (!camera->gliding) {  // there exactly, however far it came
        camera->round = now->round;
        camera->above = now->above;
        camera->distance = now->distance;
        camera->lean = now->lean;
    }
    stay_above_ground(camera);
}

// From here on it is the owner who moves it. It stays where it has come to.
static void take_over(Camera *camera)
{
    if (camera->gliding) {
        camera->shift = from_to(camera->at, camera_target(camera));
        camera->gliding = 0;
    }
    camera->moved = true;
}

static bool is_upside_down(const Camera *camera) { return camera->above > kHalfTurn / 2; }

static void turn(Camera *camera, float right, float down, bool over_the_top)
{
    take_over(camera);
    // As it leans, the way that is to the right in the picture is another one round them; and upside down it is the other way round.
    float c = cosf(camera->lean * kRadians), s = sinf(camera->lean * kRadians), round = right * c - down * s;
    camera->round = fmodf(camera->round + (is_upside_down(camera) ? -round : round) * kHalfTurn, 360);
    if (camera->round < 0)
        camera->round += 360;
    float was = camera->above;
    camera->above += (right * s + down * c) * kHalfTurn;
    if (!over_the_top)
        camera->above = between(fminf(was, -kSteepest), camera->above, fmaxf(was, kSteepest));
    stay_above_ground(camera);
}

void camera_orbit(Camera *camera, float right, float down) { turn(camera, right, down, true); }

void camera_look_round(Camera *camera, float right, float down) { turn(camera, right, down, false); }

// From there it is so far to them, which is the point of the view.
static float way_to_them(const Camera *camera, Vector eye) { return length_of(from_to(eye, camera->at)); }

// How far ahead of there they are; 0 if they are too far aside, or behind.
static float ahead_of(const Camera *camera, Vector eye)
{
    Vector way = from_to(eye, camera->at);
    float ahead = -along(way, camera_towards(camera));
    return ahead > length_of(way) / 2 ? ahead : 0;
}

// It is moved without turning. It stays above the ground, and so does the point looked at.
static void move(Camera *camera, Vector by)
{
    camera->shift = sum(camera->shift, by);
    float far = length_of(camera->shift), lowest = fmaxf(0, kClosest - camera_towards(camera).y * camera->distance);
    if (far > kFurthestAside)
        camera->shift = scaled(camera->shift, kFurthestAside / far);
    camera->shift.y = fmaxf(camera->shift.y, lowest - camera->at.y);
}

void camera_shift(Camera *camera, float right, float down)
{
    take_over(camera);
    // It is what is as far away as they are that stays under the mouse; without them in sight it goes about as fast.
    Vector eye = camera_eye(camera);
    float ahead = ahead_of(camera, eye), height_seen = 2 * (ahead > 0 ? ahead : way_to_them(camera, eye)) * tanf(kHeightOfView / 2);
    Vector towards = camera_towards(camera), up = normalized(from_to(scaled(towards, along(towards, camera_up(camera))), camera_up(camera)));
    move(camera, sum(scaled(cross(up, towards), right * height_seen), scaled(up, down * height_seen)));
}

void camera_come_closer(Camera *camera, float notches)
{
    take_over(camera);
    camera->distance = between(kNearest, camera->distance * powf(kCloserPerNotch, notches), fmaxf(kFarthest, camera->distance));
    stay_above_ground(camera);
}

void camera_go_ahead(Camera *camera, float notches)
{
    take_over(camera);
    Vector eye = camera_eye(camera), towards = camera_towards(camera);
    float far = way_to_them(camera, eye), ahead = notches * fmaxf((1 - kCloserPerNotch) * far, kLeastAhead);
    if (towards.y > 0)  // looking down, it comes to the ground at last
        ahead = fminf(ahead, fmaxf(eye.y - kClosest, 0) / towards.y);
    eye = sum(eye, scaled(towards, -ahead));
    float furthest = fmaxf(far, kFurthestAside), further = way_to_them(camera, eye);
    if (further > furthest)
        eye = sum(camera->at, scaled(from_to(camera->at, eye), furthest / further));
    // From now on it looks at the point that is as far ahead as they are, so that it is them it goes round. If they are not ahead, that is as
    // far as it was. It is never below the ground.
    float to_them = ahead_of(camera, eye), to_ground = towards.y > 0 ? eye.y / towards.y : INFINITY;
    camera->distance = fmaxf(fminf(to_them > 0 ? to_them : camera->distance, to_ground), kNearest);
    camera->shift = from_to(camera->at, from_to(scaled(towards, camera->distance), eye));
    move(camera, (Vector){});
}

void camera_lean(Camera *camera, float notches)
{
    take_over(camera);
    camera->lean = remainderf(camera->lean + notches * kLeanPerNotch, 2 * kHalfTurn);
}

void camera_keep_away(Camera *camera, float distance)
{
    camera->distance = fmaxf(camera->distance, distance);
    stay_above_ground(camera);
}

void camera_make_way(Camera *camera, float ahead)
{
    take_over(camera);
    move(camera, scaled(camera_towards(camera), -ahead));
}

void camera_be_at(Camera *camera, const Camera *is)
{
    take_over(camera);
    camera->distance = is->distance;
    camera->shift = from_to(camera->at, camera_target(is));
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
    Vector at = sum(camera->at, camera->shift);
    if (part < 1)
        at = sum(scaled(camera->from.at, 1 - part), scaled(at, part));
    return (Vector){at.x, fmaxf(at.y, 0), at.z};
}

Vector camera_up(const Camera *camera)
{
    float round = camera->round * kRadians, above = camera->above * kRadians, lean = camera->lean * kRadians;
    if (!camera->lean && fabsf(cosf(above)) > 0.01f)  // the same, and without what is rounded off
        return (Vector){0, is_upside_down(camera) ? -1 : 1, 0};
    Vector up = {-sinf(above) * sinf(round), cosf(above), -sinf(above) * cosf(round)}, right = {-cosf(round), 0, sinf(round)};
    return sum(scaled(up, cosf(lean)), scaled(right, sinf(lean)));
}

float camera_looks(const Camera *camera) { return remainderf((camera->round + kHalfTurn) * kRadians, 2 * kHalfTurn * kRadians); }

float camera_height_of_view(void) { return kHeightOfView; }
