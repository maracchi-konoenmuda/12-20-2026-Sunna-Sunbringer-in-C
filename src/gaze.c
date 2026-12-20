#include "gaze.h"

// How quickly each follows: it is nine tenths of the way there after about four times one over that, in seconds.
static const double kEyesFollow = 25, kHeadFollows = 7;
static const double kNothing = 1e-4;  // of the whole: what is left of looking is dropped

bool gaze_is_possible(const Character *character) { return character->gaze->neck != NO_BONE; }

// ---- What they have come to ----

// As a weight on a spring that does not overshoot goes to where it is drawn, starting softly: worked out for the whole time at once.
static Following followed(Following from, double to, double quickly, double seconds)
{
    double off = from.is - to, gathers = from.speed + quickly * off, left = exp(-quickly * seconds);
    return (Following){
        .is = to + (off + gathers * seconds) * left,
        .speed = (from.speed - quickly * gathers * seconds) * left,
    };
}

static Looking looked(const Looking *from, bool on, Vector at, double quickly, double seconds)
{
    double round = atan2(at.x, at.z);
    round = from->round.is + remainder(round - from->round.is, 2 * (double)kHalfRound);  // the short way
    Looking looking = {
        .share = followed(from->share, on, quickly, seconds),
        .round = followed(from->round, round, quickly, seconds),
        .distance = followed(from->distance, hypot(at.x, at.z), quickly, seconds),
        .height = followed(from->height, at.y, quickly, seconds),
    };
    if (!on && looking.share.is < kNothing)
        looking.share = (Following){};
    return looking;
}

static Looking eyes_at(const Gaze *gaze, int64_t time)
{
    return looked(&gaze->eyes, gaze->on, gaze->at, kEyesFollow, (double)(time - gaze->since) / 1e6);
}

static Looking head_at(const Gaze *gaze, int64_t time)
{
    return looked(&gaze->head, gaze->on, gaze->at, kHeadFollows, (double)(time - gaze->since) / 1e6);
}

// One who does not look yet goes for it from where it is.
static Looking straight_to(Looking looking, Vector at)
{
    if (looking.share.is <= 0)
        looking = (Looking){.share = looking.share, .round = {.is = atan2(at.x, at.z)}, .distance = {.is = hypot(at.x, at.z)}, .height = {.is = at.y}};
    return looking;
}

void gaze_turn_to(Gaze *gaze, int64_t time, bool on, Vector at)
{
    if (gaze->on == on && gaze->at.x == at.x && gaze->at.y == at.y && gaze->at.z == at.z)
        return;
    *gaze = (Gaze){.on = on, .at = at, .since = time, .eyes = straight_to(eyes_at(gaze, time), at), .head = straight_to(head_at(gaze, time), at)};
}

// ---- What that makes of them ----

static Vector place_of(const Looking *looking)
{
    double round = looking->round.is, distance = looking->distance.is;
    return (Vector){(float)(distance * sin(round)), (float)looking->height.is, (float)(distance * cos(round))};
}

static float share_of(const Looking *looking) { return between(0, (float)looking->share.is, 1); }

static Quaternion turn_of(const Character *character, const Pose *pose, int32_t bone)
{
    Quaternion turn = {.w = 1};
    for (; bone >= 0; bone = character->bones[bone].parent)
        turn = both(pose->placed[bone].rotation, turn);
    return turn;
}

static float angle_between(Vector a, Vector b)
{
    Vector across = cross(a, b);
    return atan2f(length_of(across), along(a, b));
}

// The turn by so many radians that leads the shortest way from one direction towards another.
static Quaternion turn_towards(Vector from, Vector to, float radians)
{
    Vector axis = cross(from, to);
    float length = length_of(axis);
    if (length < 1e-6f)  // the same, or the opposite: that is never gone towards
        return (Quaternion){.w = 1};
    axis = scaled(axis, sinf(radians / 2) / length);
    return (Quaternion){axis.x, axis.y, axis.z, cosf(radians / 2)};
}

// How much is left of turning to what is so far round: all of it up to that last part of half a turn, and less and less within it. What
// is right behind is as good as not there: in the game it fades late and suddenly, and who turns round in a dance would throw their head
// from one shoulder to the other.
static float left_of(float angle, float clamp)
{
    float left = clamp > 0 ? between(0, (1 - angle / kHalfRound) / clamp, 1) : 1;
    return left * left * (3 - 2 * left);
}

// They were built looking straight ahead.
static Vector ahead_of(const Character *character, uint32_t bone, Quaternion turn)
{
    Quaternion built = {.w = 1};
    for (int32_t at = (int32_t)bone; at >= 0; at = character->bones[at].parent)
        built = both(character->bones[at].built.rotation, built);
    return turned(turn, turned(back(built), (Vector){0, 0, 1}));
}

// Turns a bone on the stage, about itself, by so much of the way from where it looks to there.
static void turn_bone(const Character *character, uint32_t bone, Vector towards, float share, Pose *pose)
{
    Quaternion on = turn_of(character, pose, character->bones[bone].parent), now = both(on, pose->placed[bone].rotation);
    Vector ahead = ahead_of(character, bone, now);
    Quaternion by_parent = both(back(on), both(turn_towards(ahead, towards, angle_between(ahead, towards) * share), now));
    pose->placed[bone].rotation = whole(by_parent);
}

static Vector ahead_now(const Character *character, uint32_t bone, const Pose *pose)
{
    return ahead_of(character, bone, turn_of(character, pose, (int32_t)bone));
}

// As the game's own solver turns them: the neck by its share of the way there; the head by its share to what lies, by that share again,
// between where the neck now looks and there.
static void turn_head(const Character *character, const GazeSettings *settings, Vector at, float share, Pose *pose)
{
    uint32_t neck = settings->neck, head = settings->head;
    Vector ahead = ahead_now(character, neck, pose);
    Vector there = normalized(from_to(pose_bone(character, pose, neck).position, at));
    float angle = angle_between(ahead, there);
    float reach = angle * left_of(angle, settings->neck_clamp);
    turn_bone(character, neck, turned(turn_towards(ahead, there, reach), ahead), settings->neck_share * share, pose);

    ahead = ahead_now(character, neck, pose);
    there = normalized(from_to(pose_bone(character, pose, head).position, at));
    there = normalized(sum(ahead, scaled(from_to(ahead, there), settings->head_share * share)));
    angle = angle_between(ahead, there);
    reach = angle * left_of(angle, settings->head_clamp);
    turn_bone(character, head, turned(turn_towards(ahead, there, reach), ahead), settings->head_share * share, pose);
}

// Where both eyes look once the head has come all the way: from where it then looks by their share of the way. That share is small, and
// yet they meet what they look at: their irises sit far before the bone that turns them, and go a long way for a small turn.
static Vector eyes_end(const Character *character, const GazeSettings *settings, Vector at, Pose *pose)
{
    Placement *neck = &pose->placed[settings->neck], *head = &pose->placed[settings->head];
    Quaternion neck_now = neck->rotation, head_now = head->rotation;
    turn_head(character, settings, at, 1, pose);
    Vector middle = scaled(sum(pose_bone(character, pose, settings->eyes[0]).position, pose_bone(character, pose, settings->eyes[1]).position), 0.5f);
    Vector ahead = ahead_now(character, settings->head, pose), there = normalized(from_to(middle, at));
    float angle = angle_between(ahead, there);
    float reach = angle * left_of(angle, settings->eyes_clamp) * settings->eyes_share;
    neck->rotation = neck_now;
    head->rotation = head_now;
    return turned(turn_towards(ahead, there, reach), ahead);
}

// They look there at once, and the head comes after; but never further from where it now looks than the settings ever have them.
static void turn_eyes(const Character *character, const GazeSettings *settings, Vector end, float share, Pose *pose)
{
    Vector ahead = ahead_now(character, settings->head, pose);
    float furthest = settings->eyes_share * (1 - settings->eyes_clamp) * kHalfRound;
    end = turned(turn_towards(ahead, end, fminf(angle_between(ahead, end), furthest)), ahead);
    for (int i = 0; i < 2; i++)
        turn_bone(character, settings->eyes[i], end, share, pose);
}

// What takes a point that was turned so about this place, which has itself come to that one, back to where it was.
static Matrix way_back(Quaternion was, Quaternion is, Vector from, Vector to)
{
    Quaternion by = both(was, back(is));
    Vector x = turned(by, (Vector){1, 0, 0}), y = turned(by, (Vector){0, 1, 0}), z = turned(by, (Vector){0, 0, 1});
    Vector shift = from_to(turned(by, to), from);
    return (Matrix){{{x.x, y.x, z.x, shift.x}, {x.y, y.y, z.y, shift.y}, {x.z, y.z, z.z, shift.z}}};
}

// The same, and says how to undo it.
static void turn_head_and_tell(const Character *character, const GazeSettings *settings, Vector at, float share, Pose *pose, Gazed *gazed)
{
    Placement neck = pose_bone(character, pose, settings->neck), head = pose_bone(character, pose, settings->head);
    turn_head(character, settings, at, share, pose);
    Placement neck_now = pose_bone(character, pose, settings->neck), head_now = pose_bone(character, pose, settings->head);
    *gazed = (Gazed){true, way_back(neck.rotation, neck_now.rotation, neck.position, neck_now.position),
        way_back(head.rotation, head_now.rotation, head.position, head_now.position)};
}

static bool is_on(const Character *character, int32_t bone, uint32_t other)
{
    while (bone >= 0 && (uint32_t)bone != other)
        bone = character->bones[bone].parent;
    return bone >= 0;
}

void gaze_take_off(const Character *character, const Gazed *gazed, const Pose *pose, Matrix *places)
{
    for (uint32_t i = 0; i < character->bone_count; i++) {
        bool on_head = is_on(character, (int32_t)i, character->gaze->head), on_neck = is_on(character, (int32_t)i, character->gaze->neck);
        places[i] = gazed->any && on_neck ? combined(on_head ? &gazed->head : &gazed->neck, &pose->places[i]) : pose->places[i];
    }
}

void gaze_lay(const Character *character, const Gaze *gaze, int64_t time, Vector stand, Pose *pose, Gazed *gazed)
{
    const GazeSettings *settings = character->gaze;
    Looking head = head_at(gaze, time), eyes = eyes_at(gaze, time);
    Vector end = eyes.share.is > 0 ? eyes_end(character, settings, sum(stand, place_of(&eyes)), pose) : (Vector){};
    Gazed unused;
    gazed = gazed ? gazed : &unused;
    gazed->any = false;
    if (head.share.is > 0)
        turn_head_and_tell(character, settings, sum(stand, place_of(&head)), share_of(&head), pose, gazed);
    if (eyes.share.is > 0)
        turn_eyes(character, settings, end, share_of(&eyes), pose);
}
