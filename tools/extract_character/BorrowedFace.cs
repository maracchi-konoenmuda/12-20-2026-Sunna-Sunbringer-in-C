// How somebody shuts their eyes in a dance that is not theirs (docs/adr/0006-sunbringer-and-lindverne-dance-it-too.md). The other's clip pushes the lower lids all the way up on top of the shapes that shut the
// eyes, which suits the other's face alone. So wherever it shuts her eyes, her lids are as in a mood of her own that has them shut, and where they stay shut so are her brows and her mouth.
using System;
using System.Collections.Generic;
using System.Linq;

static partial class ExtractCharacter
{
    const float shutsFrom = .6f;     // of 1: a lid that the clip does not bring so far down is not shut, but lowered
    const float asGoodAsShut = .9f;  // of the way down: from there on the eyes count as shut
    const float lastBit = .85f;      // and there it begins that a lid goes as far as in the mood
    const float staysShut = .25f;    // seconds: shut for less than that they take only the lids from the mood, or her mouth would twitch

    // How far an eye is on its way to be shut at each frame, from 0 to 1: as softly as the clip has its lid go down and up again. And the frame at which it is shut furthest that time.
    static (float[] Share, int[] Most) Shutting(float[] wink)
    {
        var (share, furthest) = (new float[wink.Length], new int[wink.Length]);
        for (int from = 0, to; from < wink.Length; from = to + 1)
        {
            for (to = from; to < wink.Length && wink[to] > shutsFrom; to++) { }
            if (to == from) continue;
            var (before, after, most) = (from, to - 1, Enumerable.Range(from, to - from).MaxBy(f => wink[f]));
            while (before > 0 && wink[before - 1] < wink[before]) before--;
            while (after < wink.Length - 1 && wink[after + 1] < wink[after]) after++;
            for (int f = before; f <= after; f++)
            {
                float open = wink[f < most ? before : after];
                // A lid that is shut furthest at the clip's last frame, or stays level to its end, has no way up again: it is shut.
                (share[f], furthest[f]) = (wink[most] > open ? Math.Clamp((wink[f] - open) / (wink[most] - open), 0, 1) : 1, most);
            }
        }
        return (share, furthest);
    }

    // The tracks of a face in a clip, with the eyes shut as they are in the middle of that mood.
    static List<Track> ShutAsIn(Clip mood, List<Track> face, List<Shape> shapes, int frames, float rate)
    {
        float[] Keys(string name)
        {
            var keys = face.FirstOrDefault(t => shapes[t.Target].Name == name)?.Keys ?? new float[1];
            return keys.Length == 1 ? Enumerable.Repeat(keys[0], frames).ToArray() : keys;
        }
        var (left, right) = (Shutting(Keys("Fac_Eye_L_Wink")), Shutting(Keys("Fac_Eye_R_Wink")));
        var either = left.Share.Zip(right.Share, MathF.Max).ToArray();
        var both = left.Share.Zip(right.Share, MathF.Min).ToArray();
        for (int from = 0, to; from < frames; from = to + 1)
        {
            for (to = from; to < frames && both[to] > 0; to++) { }
            if (both[from..to].Count(x => x >= asGoodAsShut) < staysShut * rate) Array.Clear(both, from, to - from);
        }

        var made = new List<Track>();
        for (int i = 0; i < shapes.Count; i++)
        {
            var name = shapes[i].Name;
            var its = mood.Tracks.Find(t => t.Moves == 3 && t.Target == i)?.Keys ?? new float[1];
            float there = its[its.Length / 2];
            var (keys, track) = (Keys(name), face.Find(t => t.Target == i));
            float[] now;
            // What shuts one eye goes as in the clip, and only on the last bit of the way further, or not as far, than there: where the clip is fastest it is no faster. The lower lids and the like
            // are one shape for both eyes: in a wink they are as in the mood too, and the open eye opens wider for it.
            if (name.StartsWith("Fac_Eye_L_") || name.StartsWith("Fac_Eye_R_"))
            {
                var (share, most) = name.StartsWith("Fac_Eye_L_") ? left : right;
                now = keys.Select((key, f) => key + (there - keys[most[f]]) * Math.Clamp((share[f] - lastBit) / (1 - lastBit), 0, 1)).ToArray();
            }
            else now = keys.Select((key, f) => key + (there - key) * (name.StartsWith("Fac_Eye_") ? either : both)[f]).ToArray();
            if (!now.SequenceEqual(keys)) made.Add(new(3, i, 1, now));
            else if (track != null) made.Add(track);
        }
        return made;
    }
}
