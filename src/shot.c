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

bool shot_looks(const Doing *doing)
{
    const Track *camera = doing->clip && doing->state ? track_of(doing->clip, TRACK_CAMERA) : nullptr;
    if (!camera)
        return false;
    float now[9];
    track_take(camera, floor(doing->frame), now);
    return now[7];
}

bool shot_take(const Playing *playing, Shot *shot)
{
    Doing doing = playing_doing(playing);
    if (!shot_looks(&doing))
        return false;
    Moment now = playing_moment(playing);
    const Track *camera = track_of(now.clip, TRACK_CAMERA);
    double frame = now.seconds * now.clip->head->rate;
    float at[9], before[9], after[9];
    track_take(camera, frame, at);
    track_take(camera, floor(frame), before);
    track_take(camera, floor(frame) + 1, after);
    // From where they stood as the clip began.
    Spot spot = playing_began_at(playing);
    Quaternion faced = turn_about_up(spot.turned), turned_by = both(faced, whole((Quaternion){at[3], at[4], at[5], at[6]}));
    Vector place = sum((Vector){spot.x, 0, spot.z}, turned(faced, (Vector){at[0], at[1], at[2]}));
    *shot = (Shot){.sight = {place, sum(place, turned(turned_by, (Vector){0, 0, 1})), turned(turned_by, (Vector){0, 1, 0}), after[7] ? at[7] : before[7]}, .dark = before[8]};
    return true;
}
