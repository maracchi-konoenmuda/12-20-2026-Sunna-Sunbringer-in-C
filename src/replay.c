#include "replay.h"

static const struct {
    const char *named;
    int parts;  // the time that passes is one of so many of the owner's
} kSpeeds[] = {{"1", 1}, {"1/2", 2}, {"1/4", 4}, {"1/10", 10}};

enum { SPEEDS = sizeof kSpeeds / sizeof *kSpeeds };

bool replay_create(const Character *character, Replay *replay)
{
    *replay = (Replay){};
    return recording_create(character, &replay->recording);
}

void replay_free(Replay *replay)
{
    recording_free(&replay->recording);
    *replay = (Replay){};
}

int64_t replay_pass(Replay *replay, int64_t microseconds)
{
    if (replay->looking && !replay->plays)
        return 0;
    int parts = kSpeeds[replay->speed].parts;
    replay->owed += microseconds;
    int64_t passed = replay->owed / parts;
    replay->owed %= parts;
    if (!replay->looking)
        return passed;
    int64_t first = recording_first(&replay->recording), last = recording_last(&replay->recording);
    replay->at += replay->backwards ? -passed : passed;
    if (replay->backwards ? replay->at <= first : replay->at >= last) {
        replay->at = replay->backwards ? first : last;
        replay->plays = false;
    }
    return 0;
}

void replay_record(Replay *replay, const Playing *playing, const Pose *pose)
{
    recording_add(&replay->recording, playing, pose);
    replay->at = playing->time;
}

static void go_to(Replay *replay, size_t number) { replay->at = recording_moment(&replay->recording, number)->playing.time; }

// What stands still is always just as it was seen, and never between two pictures.
void replay_pause(Replay *replay)
{
    if (replay->looking && replay->plays)
        go_to(replay, recording_nearest(&replay->recording, replay->at));
    replay->looking = true;
    replay->plays = false;
}

static bool is_at_last(const Replay *replay) { return replay->at >= recording_last(&replay->recording); }

void replay_pause_or_go_on(Replay *replay)
{
    if (!replay->looking || replay->plays) {
        replay_pause(replay);
    } else if (is_at_last(replay)) {
        replay_go_live(replay);
    } else {
        replay->plays = true;
        replay->backwards = false;
    }
}

void replay_play_backwards(Replay *replay)
{
    if (replay->looking && replay->plays && replay->backwards) {
        replay_pause(replay);
        return;
    }
    if (replay->at <= recording_first(&replay->recording))
        replay->at = recording_last(&replay->recording);
    replay->looking = replay->plays = replay->backwards = true;
}

int64_t replay_step(Replay *replay, bool on)
{
    replay_pause(replay);
    size_t number = recording_before(&replay->recording, replay->at);
    if (on && is_at_last(replay))
        return REPLAY_ONE_ON;
    if (on || number)
        go_to(replay, on ? number + 1 : number - 1);
    return 0;
}

void replay_go_to(Replay *replay, float share)
{
    int64_t first = recording_first(&replay->recording), last = recording_last(&replay->recording);
    replay->looking = true;
    replay->plays = false;
    go_to(replay, recording_nearest(&replay->recording, first + (int64_t)((double)(last - first) * share)));
}

void replay_go_live(Replay *replay)
{
    replay->looking = replay->plays = false;
    replay->at = recording_last(&replay->recording);
}

void replay_change_speed(Replay *replay, int slower)
{
    int speed = replay->speed + slower;
    replay->speed = speed < 0 ? 0 : speed >= SPEEDS ? SPEEDS - 1 : speed;
    replay->owed = 0;
}

void replay_next_speed(Replay *replay)
{
    replay->speed = (replay->speed + 1) % SPEEDS;
    replay->owed = 0;
}

const char *replay_speed(const Replay *replay) { return kSpeeds[replay->speed].named; }

float replay_share(const Replay *replay)
{
    int64_t first = recording_first(&replay->recording), last = recording_last(&replay->recording);
    return last > first ? (float)((double)(replay->at - first) / (double)(last - first)) : 1;
}

int64_t replay_ago(const Replay *replay) { return recording_last(&replay->recording) - replay->at; }

bool replay_begin_anew(const Character *character, Replay *replay)
{
    Recording recording;
    if (!recording_create(character, &recording))
        return false;
    recording_free(&replay->recording);
    replay->recording = recording;
    replay->looking = replay->plays = false;
    return true;
}
