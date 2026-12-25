#include "song.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>

#include <mmsystem.h>

static const double kOff = 0.1, kFarOff = 0.5;  // seconds that it may be off: setting it anew is heard
static const DWORD kSettles = 1500;             // milliseconds until that counts, after it was set: a sound card is late at first. But not if it is far off

static struct {
    bool tried;
    char *file;  // all of it; null if there is none
    char *sound;
    DWORD size;
    WAVEFORMATEX format;
    HWAVEOUT out;  // null while it is still
    WAVEHDR header;
    double from;  // where in it that began, in seconds: ahead of what was asked for by as much as the card is late,
    DWORD since;  // and when
    int64_t began;  // and by which beginning of the performance;
    DWORD refused;  // when there last was nothing to hear it by; 0 for never
    double late;
} song = {.late = 0.1};

static bool read_song(void)
{
    wchar_t path[1024];
    DWORD length = GetModuleFileNameW(nullptr, path, 900);
    for (int up = 0; up < 2; up++)  // out of build\, where the viewer is
        while (length && path[--length] != L'\\')
            ;
    wcscpy(path + length, L"\\assets\\songs\\Together_ReDreamingAngel.wav");
    FILE *in = _wfopen(path, L"rb");
    if (!in)
        return false;
    fseek(in, 0, SEEK_END);
    long size = ftell(in);
    rewind(in);
    song.file = size > 12 ? malloc((size_t)size) : nullptr;
    bool good = song.file && fread(song.file, 1, (size_t)size, in) == (size_t)size && !memcmp(song.file, "RIFF", 4) && !memcmp(song.file + 8, "WAVE", 4);
    fclose(in);
    for (size_t at = 12; good && at + 8 <= (size_t)size;) {
        DWORD part;
        memcpy(&part, song.file + at + 4, sizeof part);
        if (part > (size_t)size - at - 8)
            break;
        if (!memcmp(song.file + at, "fmt ", 4) && part >= 16)
            memcpy(&song.format, song.file + at + 8, 16);
        if (!memcmp(song.file + at, "data", 4)) {
            song.sound = song.file + at + 8;
            song.size = part;
        }
        at += 8 + part + (part & 1);
    }
    good = good && song.sound && song.format.wFormatTag == WAVE_FORMAT_PCM && song.format.nBlockAlign && song.format.nSamplesPerSec;
    if (!good) {
        free(song.file);
        song.file = nullptr;
    }
    return good;
}

static void be_still(void)
{
    if (!song.out)
        return;
    waveOutReset(song.out);
    waveOutUnprepareHeader(song.out, &song.header, sizeof song.header);
    waveOutClose(song.out);
    song.out = nullptr;
}

static double is_at(void)
{
    MMTIME time = {.wType = TIME_SAMPLES};
    if (waveOutGetPosition(song.out, &time, sizeof time) || time.wType != TIME_SAMPLES)
        return -1;
    return song.from + (double)time.u.sample / song.format.nSamplesPerSec;
}

void song_follow(double seconds, int64_t began)
{
    if (seconds < 0) {
        be_still();
        return;
    }
    if (!song.tried)
        read_song();
    song.tried = true;
    if (!song.file)
        return;
    if (song.out && song.began == began) {
        double behind = seconds - is_at(), off = fabs(behind);
        if (off < kOff || (off < kFarOff && GetTickCount() - song.since < kSettles))
            return;
        if (off < kFarOff)
            song.late = fmin(fmax(song.late + behind, 0), kFarOff);
    }
    if (song.refused && GetTickCount() - song.refused < 1000)
        return;
    be_still();
    song.from = seconds + song.late;
    size_t from = (size_t)(song.from * song.format.nSamplesPerSec) * song.format.nBlockAlign;
    if (from >= song.size)
        return;
    if (waveOutOpen(&song.out, WAVE_MAPPER, &song.format, 0, 0, CALLBACK_NULL)) {
        song.out = nullptr;
        song.refused = GetTickCount() | 1;  // there is nothing to hear it by: again in a second
        return;
    }
    song.header = (WAVEHDR){.lpData = song.sound + from, .dwBufferLength = song.size - (DWORD)from};
    song.since = GetTickCount();
    song.began = began;
#ifdef MUTED
    waveOutSetVolume(song.out, 0);
#endif
    if (waveOutPrepareHeader(song.out, &song.header, sizeof song.header) || waveOutWrite(song.out, &song.header, sizeof song.header))
        be_still();
}
