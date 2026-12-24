#include "shot.h"

static const Track *track_of(const Clip *clip, TrackMoves moves)
{
    for (uint32_t i = 0; i < clip->track_count; i++)
        if (clip->tracks[i].head->moves == moves)
            return &clip->tracks[i];
    return nullptr;
}

// The game's backgrounds reach to both sides of such a window as the camera sees most. In a wider one they would end before it does: that is ours.
static const float kWidest = 21.f / 9;

float shot_enlarges(float shape) { return fmaxf(shape / kWidest, 1); }

bool shot_has_camera(const Clip *clip) { return track_of(clip, TRACK_CAMERA); }

bool shot_take(const Playing *playing, Sight *sight)
{
    Moment now = playing_moment(playing);
    const Track *camera = playing->is_driven && now.clip ? track_of(now.clip, TRACK_CAMERA) : nullptr;
    if (!camera)
        return false;
    const Track *way = track_of(now.clip, TRACK_WAY), *turn = track_of(now.clip, TRACK_TURN);
    double frame = now.seconds * now.clip->head->rate;
    float at[8], gone[3] = {}, by[4] = {0, 0, 0, 1};
    track_take(camera, frame, at);
    if (way)
        track_take(way, frame, gone);
    if (turn)
        track_take(turn, frame, by);
    // The clip has taken them so far since, and turned them: from where they are now that is taken off again.
    Quaternion faced = turn_about_up(playing->spot.turned - 2 * atan2f(by[1], by[3])), turned_by = both(faced, whole((Quaternion){at[3], at[4], at[5], at[6]}));
    Vector place = sum((Vector){playing->spot.x, 0, playing->spot.z}, turned(faced, (Vector){at[0] - gone[0], at[1], at[2] - gone[2]}));
    *sight = (Sight){place, sum(place, turned(turned_by, (Vector){0, 0, 1})), turned(turned_by, (Vector){0, 1, 0}), at[7]};
    return true;
}
