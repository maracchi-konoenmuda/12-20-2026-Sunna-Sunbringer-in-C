// How somebody's lids go in a dance that is not hers (docs/adr/0006-sunbringer-and-lindverne-dance-it-too.md). The other's clip pushes the lower lids up nearly all through it, and shuts the eyes
// by the two wink shapes on top of that, which suits the other's face alone. So what is one shape for both her eyes has no more in the dance than in her own happy face. And wherever the clip shuts
// her eyes, they go shut and open again by the frames of a mood of her own that shuts them, as fast as there; where they stay shut, her brows and her mouth are as in that mood too.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

static partial class ExtractCharacter
{
    const float shutsFrom = .6f;     // of 1: a lid that the clip does not bring so far down is not shut, but lowered
    const float asGoodAsShut = .9f;  // of the way down: from there on the eyes count as shut
    const float staysShut = .25f;    // seconds: shut for less than that they take only the lids from the mood, or her mouth would twitch
    const float atRest = 1e-3f;      // of 1: a shape that is no further from where it ends up has come to rest
    const float joins = .01f;        // and two clips that differ by no more go on from one another

    // How her own clips have her face, on one of her figures. Of each shape: how much of it there is while that mood lasts, and in her happy face; and its keys in the two clips by which the mood
    // begins and ends. And where in those her lids are on their way. In the first: the last frame at which none has moved yet, the one at which her eyes are widest, the first at which they are as
    // good as shut, and the one from which they rest. In the last: the last frame at which they are still as good as shut, the one at which they are widest again, and the one from which they rest.
    sealed record Lids(float[] Shut, float[] Happy, float[][] In, float[][] Out, float Rate, int Begins, int Widest, int ShutAt, int Rests, int Leaves, int WideAgain, int Over);

    static Clip HappyFace(List<Clip> all) => all.FirstOrDefault(c => c.Use == Expression && Regex.IsMatch(c.Rest, "^Gal(game)?_Facial_Happy$"));

    static bool IsOfEyes(Shape shape) => shape.Name.StartsWith("Fac_Eye_");
    static int EyeOf(Shape shape) => shape.Name.StartsWith("Fac_Eye_L_") ? 0 : shape.Name.StartsWith("Fac_Eye_R_") ? 1 : -1;  // -1 for what is one shape for both

    // The mood of her own by which somebody shuts her eyes where the owner chose that she does, in a dance and in a face; null if she shuts them as the other does.
    static Clip ShutsBy(string wanted, List<Clip> all)
    {
        string rest = borrowed.FirstOrDefault(x => x.Wanted == wanted).ShutsAsIn;
        return string.IsNullOrEmpty(rest) ? null : all.Find(c => c.Rest == rest && c.Frames > 0) ?? throw Wrong($"she has no {rest}, by which she is to shut her eyes");
    }

    static Lids LidsOf(Clip mood, List<Clip> all, Movable on)
    {
        var (happy, start, end) = (HappyFace(all), all.Find(c => c.Then == mood && c.Frames > 0), mood.Then);
        if (happy == null || start == null || end == null || end.Frames == 0) throw Wrong($"she has no happy face, or nothing by which {mood.Rest} begins and ends: so her lids cannot go by them");
        Clip Read(Clip clip)
        {
            var read = new Clip();
            ReadTracks(read, clip.From[0], on);
            return read;
        }
        var (lasts, face, first, last) = (Read(mood), Read(happy), Read(start), Read(end));
        float[][] Keys(Clip read) => on.Shapes.Select((_, i) => read.Tracks.Find(t => t.Moves == 3 && t.Target == i)?.Keys is not { } keys ? new float[read.Frames] :
            keys.Length > 1 ? keys : Enumerable.Repeat(keys[0], read.Frames).ToArray()).ToArray();
        var (shut, open, down, up) = (Keys(lasts).Select(keys => keys[keys.Length / 2]).ToArray(), Keys(face).Select(keys => keys[0]).ToArray(), Keys(first), Keys(last));

        var eyes = Enumerable.Range(0, on.Shapes.Count).Where(i => IsOfEyes(on.Shapes[i])).ToList();
        var winks = Winks(on.Shapes);
        if (winks.Any(wink => wink < 0) || winks.Min(wink => shut[wink]) < shutsFrom) throw Wrong($"{mood.Rest} does not shut her eyes");
        float enough = asGoodAsShut * winks.Min(wink => shut[wink]);
        float[] Wink(float[][] keys) => Enumerable.Range(0, keys[0].Length).Select(f => winks.Min(wink => keys[wink][f])).ToArray();
        bool Same(float[][] keys, int f, int other) => eyes.All(i => MathF.Abs(keys[i][f] - keys[i][other]) < atRest);
        int Least(float[] of, int from, int to) => Enumerable.Range(from, to - from + 1).MinBy(f => of[f]);
        var (closes, opens) = (Wink(down), Wink(up));
        int begins = Enumerable.Range(0, closes.Length).TakeWhile(f => Same(down, f, 0)).Last(), shutAt = Array.FindIndex(closes, wink => wink >= enough);
        int rests = Enumerable.Range(0, closes.Length).Last(f => f == 0 || !Same(down, f - 1, closes.Length - 1));
        int leaves = Array.FindIndex(opens, wink => wink < enough) - 1, over = Enumerable.Range(0, opens.Length).Last(f => f == 0 || !Same(up, f - 1, opens.Length - 1));
        bool joined = eyes.All(i => MathF.Abs(down[i][^1] - shut[i]) < joins && MathF.Abs(up[i][0] - shut[i]) < joins && MathF.Abs(up[i][^1] - down[i][0]) < joins);
        if (!joined || begins + 1 >= shutAt || shutAt > rests || leaves < 0 || leaves + 1 >= over || first.Rate != last.Rate)
            throw Wrong($"{mood.Rest} does not begin and end as a mood that shuts her eyes and opens them again");
        return new(shut, open, down, up, first.Rate, begins, Least(closes, begins + 1, shutAt), shutAt, rests, leaves, Least(opens, leaves + 1, over - 1), over);
    }

    // How far an eye is on its way to be shut at each frame, from 0 to 1: as softly as the clip has its lid go down and up again. And the frame that has the lid as it is before that way, or after it.
    static (float[] Share, int[] Open) Shutting(float[] wink)
    {
        var (share, open) = (new float[wink.Length], Enumerable.Range(0, wink.Length).ToArray());
        for (int from = 0, to; from < wink.Length; from = to + 1)
        {
            for (to = from; to < wink.Length && wink[to] > shutsFrom; to++) { }
            if (to == from) continue;
            var (before, after, most) = (from, to - 1, Enumerable.Range(from, to - from).MaxBy(f => wink[f]));
            while (before > 0 && wink[before - 1] < wink[before]) before--;
            while (after < wink.Length - 1 && wink[after + 1] < wink[after]) after++;
            for (int f = before; f <= after; f++)
            {
                open[f] = f < most ? before : after;
                // A lid that is shut furthest at the clip's last frame, or stays level to its end, has no way up again: it is shut.
                share[f] = wink[most] > wink[open[f]] ? Math.Clamp((wink[f] - wink[open[f]]) / (wink[most] - wink[open[f]]), 0, 1) : 1;
            }
        }
        return (share, open);
    }

    // The first and the last frame at which an eye is as good as shut, of each time that the clip shuts it.
    static List<(int First, int Last)> Shut(float[] share)
    {
        var shut = new List<(int, int)>();
        for (int from = 0, to; from < share.Length; from = to + 1)
        {
            for (to = from; to < share.Length && share[to] >= asGoodAsShut; to++) { }
            if (to > from) shut.Add((from, to - 1));
        }
        return shut;
    }

    // The tracks of a face in a clip, with her lids as her own clips have them.
    static List<Track> ShutAsIn(Lids lids, List<Track> face, List<Shape> shapes, int frames, float rate)
    {
        if (lids.Rate != rate) throw Wrong("the mood by which she is to shut her eyes has not as many frames a second as the dance");
        float[] Keys(string name)
        {
            var keys = face.FirstOrDefault(t => shapes[t.Target].Name == name)?.Keys ?? new float[1];
            return keys.Length == 1 ? Enumerable.Repeat(keys[0], frames).ToArray() : keys;
        }
        var eyes = new[] { Shutting(Keys("Fac_Eye_L_Wink")), Shutting(Keys("Fac_Eye_R_Wink")) };
        var both = eyes[0].Share.Zip(eyes[1].Share, MathF.Min).ToArray();
        for (int from = 0, to; from < frames; from = to + 1)
        {
            for (to = from; to < frames && both[to] > 0; to++) { }
            if (both[from..to].Count(x => x >= asGoodAsShut) < staysShut * rate) Array.Clear(both, from, to - from);
        }

        // An eye is shut when the clip has it so, and begins to open when it does there. It gets there by the frames of the clip by which her mood begins, and back by those of the one by which it
        // ends: at each frame what both have more or less of a shape than while the mood lasts. Shut for a moment only, what the first still had to settle goes on top of the last.
        // All of the eye is the mood's from where that has her eyes widest before they shut to where it has them widest again. Before and after, what the clip has gives way to it and comes back;
        // and where the clip shuts an eye again before that, the next time takes over from the one before.
        var shut = eyes.Select(eye => Shut(eye.Share)).ToArray();
        float At(float[] keys, int frame) => keys[Math.Clamp(frame, 0, keys.Length - 1)];
        float[] WithMood(int shape, int eye, float[] own) => own.Select((now, f) =>
        {
            foreach (var (first, last) in shut[eye])
            {
                float mood = At(lids.In[shape], lids.ShutAt + f - first) + At(lids.Out[shape], lids.Leaves + f - last) - lids.Shut[shape];
                float share = MathF.Min(1 - Fading(f, first - (lids.ShutAt - lids.Begins), first - (lids.ShutAt - lids.Widest)), Fading(f, last + lids.WideAgain - lids.Leaves, last + lids.Over - lids.Leaves));
                now += (mood - now) * share;
            }
            return now;
        }).ToArray();

        var made = new List<Track>();
        for (int i = 0; i < shapes.Count; i++)
        {
            var (keys, track, eye) = (Keys(shapes[i].Name), face.Find(t => t.Target == i), EyeOf(shapes[i]));
            float[] now;
            if (!IsOfEyes(shapes[i])) now = keys.Select((key, f) => key + (lids.Shut[i] - key) * both[f]).ToArray();
            // One eye's own lids stay as they are before the clip begins to shut them, until the mood does.
            else if (eye >= 0) now = WithMood(i, eye, keys.Select((_, f) => keys[eyes[eye].Open[f]]).ToArray());
            // What is one shape for both eyes has no more than in her happy face, and of the mood only what both eyes have of it: when one alone winks, the other is not to blink with it.
            // The mood moves her eyes by shapes that the clip leaves alone, and by none that the clip moves.
            else if (keys.Select(key => MathF.Min(key, MathF.Max(lids.Happy[i], 0))).ToArray() is var open) now = WithMood(i, 0, open).Zip(WithMood(i, 1, open), MathF.Min).ToArray();
            else continue;
            if (!now.SequenceEqual(keys)) made.Add(new(3, i, 1, now));
            else if (track != null) made.Add(track);
        }
        return made;
    }
}
