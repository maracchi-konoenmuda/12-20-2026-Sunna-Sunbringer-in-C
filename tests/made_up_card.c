// The song (src/song.c) as it is, by a sound card and a clock that are made up here: so a test hears nothing, and hours pass at once. test_song.py builds and starts it.
//
//     made_up_card LATE FROM BEGAN SECONDS ...
//
// The card is heard so many seconds after it was told to play. Then it goes on for so many SECONDS from that place in the song, by the beginning BEGAN; and the same for each three that follow. FROM below 0 asks for
// silence. For each it says how often the song was set, how far it was from where it is to be at the most, once a fifth of a second is over, and in the last tenth of a second; or that nothing is heard.
#include <windows.h>

#include <mmsystem.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static struct {
    double time, late, told;  // now, and when it was told to play
    const char *plays;        // from there on; null for nothing
    unsigned long size, rate, align;
    int set;
} card;

static MMRESULT card_open(HWAVEOUT *out, const WAVEFORMATEX *format)
{
    *out = (HWAVEOUT)&card;
    card.rate = format->nSamplesPerSec;
    card.align = format->nBlockAlign;
    return 0;
}

static MMRESULT card_plays(const WAVEHDR *header)
{
    card.plays = header->lpData;
    card.size = header->dwBufferLength;
    card.told = card.time;
    card.set++;
    return 0;
}

static MMRESULT card_stops(void)
{
    card.plays = nullptr;
    return 0;
}

static double card_has_played(void) { return fmin(fmax(card.time - card.told - card.late, 0), (double)(card.size / card.align) / card.rate); }

static MMRESULT card_is_at(MMTIME *time)
{
    time->u.sample = (DWORD)(card_has_played() * card.rate);
    return 0;
}

#define waveOutOpen(out, which, format, a, b, c) card_open(out, format)
#define waveOutPrepareHeader(out, header, size) 0
#define waveOutUnprepareHeader(out, header, size) 0
#define waveOutWrite(out, header, size) card_plays(header)
#define waveOutReset(out) card_stops()
#define waveOutClose(out) 0
#define waveOutGetPosition(out, time, size) card_is_at(time)
#define GetTickCount() ((DWORD)(1000 + card.time * 1000))

#include "../src/song.c"

// Where in the song the card is heard just now; below 0 if it is not.
static double heard(void)
{
    if (!card.plays || card.time - card.told < card.late || card_has_played() * card.rate * card.align >= card.size)
        return -1;
    return (double)((card.plays - song.sound) / (long long)card.align) / card.rate + card_has_played();
}

int main(int count, char **given)
{
    static const double kPicture = 1.0 / 60;
    card.late = atof(given[1]);
    for (int i = 2; i + 2 < count; i += 3) {
        double from = atof(given[i]), seconds = atof(given[i + 2]), most = 0, last = 0;
        bool any = false;
        card.set = 0;
        for (double gone = 0; gone < seconds; gone += kPicture, card.time += kPicture) {
            song_follow(from < 0 ? -1 : from + gone, atoll(given[i + 1]));
            double at = heard(), off = fabs(at - from - gone);
            any = at >= 0;
            if (at >= 0 && gone > 0.2)
                most = fmax(most, off);
            if (at >= 0 && gone > seconds - 0.1)
                last = fmax(last, off);
        }
        if (any)
            printf("%d %.3f %.3f\n", card.set, most, last);
        else
            printf("nothing\n");
    }
}
