// The dance that three forms perform together. The game has none: the owner chose Kei's, and tools/trio_dance.py makes of it what the other whose dance they have would do, one file for each place on
// the stage. From there on it is carried over onto each as that dance is (Borrowed.cs). Those files are not in this repository, and may not be: without them nobody has this clip.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    const string Together = "Together_ReDreamingAngel";

    // Who dances in the middle, and who on which side: the letters are those of Kei's files.
    static readonly (string Wanted, string File)[] together = { ("CampusLead", "C.motion"), ("Lindverne", "L.motion"), ("Sunbringer", "R.motion") };

    // The dance is joined of stretches, and each is worked out by itself and kept by itself (KeptWork.cs), so that a new one does not have the others worked out again. What hangs on her is worked out
    // as if a clip went round and round (Following.cs). A stretch does not: she would begin it with her hair and her cape still flying from the turn it ends with. So where she dances she stands still in
    // its first pose for a while, until they hang, and in its last for a moment. Where she only stands between two, what comes before and after is taken instead, and it is that which gives way to both
    // (Joined). Those frames are left out again (OfTheDance).
    const int stillBefore = 150, stillAfter = 20;
    const int givesWay = 45;  // frames until what hangs on her goes its own way again

    sealed record Stretch(string Name, bool Dances, int First, int Count, Clip Clip, float[] Free)
    {
        public readonly Dictionary<string, Led> Hangs = new();  // the same in all her outfits that have it
    }

    static List<Track> OfTheDance(List<Track> tracks, int all) => tracks
        .Select(t => t.Keys.Length == all * t.Numbers ? t with { Keys = t.Keys[(stillBefore * t.Numbers)..^(stillAfter * t.Numbers)] } : t).ToList();

    // Of what stretches the dance is, by the file that says so; and how much of it is Kei's motion at each frame, from 0 to 1, and not the game's clip that comes into it.
    static List<Stretch> StretchesOf(Clip whole, string folder)
    {
        var lines = File.ReadAllLines(Path.Combine(folder, "stretches.txt")).Select(line => line.Split(' ')).ToList();
        float[] free = Enumerable.Repeat(1f, whole.Frames).ToArray();
        foreach (var game in lines.Where(x => x[0] == "game").Select(x => x.Skip(1).Select(n => float.Parse(n, CultureInfo.InvariantCulture)).ToArray()))
            for (int f = 0; f < whole.Frames; f++) free[f] *= 1 - (1 - Fading(f / whole.Rate, game[0], game[1])) * Fading(f / whole.Rate, game[2], game[3]);
        var stretches = new List<Stretch>();
        foreach (var line in lines.Where(x => x[0] != "game"))
        {
            if (line.Length < 4 || line[0] is not ("dances" or "stands")) throw Wrong("stretches.txt is not as tools/trio_dance.py writes it");
            var (dances, first, count) = (line[0] == "dances", int.Parse(line[1]), int.Parse(line[2]));
            if (first != stretches.Sum(x => x.Count) || count < 2 || first + count > whole.Frames || !dances && first == 0) throw Wrong("the stretches do not follow upon one another");
            var from = Enumerable.Range(first - stillBefore, stillBefore + count + stillAfter)
                .Select(f => dances ? Math.Clamp(f, first, first + count - 1) : Math.Clamp(f, 0, whole.Frames - 1)).ToArray();
            float[] Of(float[] keys, int numbers) => from.SelectMany(f => keys.AsSpan(f * numbers, numbers).ToArray()).ToArray();
            var clip = new Clip { Frames = from.Length, Rate = whole.Rate, Length = (from.Length - 1) / whole.Rate, Tracks = whole.Tracks.Select(t => t with { Keys = Of(t.Keys, t.Numbers) }).ToList() };
            stretches.Add(new(string.Join(' ', line.Skip(3)), dances, first, count, clip, dances ? Of(free, 1) : new float[from.Length]));
        }
        if (stretches.Sum(x => x.Count) != whole.Frames) throw Wrong("the stretches are not as long as the dance");
        if (!string.IsNullOrEmpty(onlyStretch) && (string.IsNullOrEmpty(only) || stretches.All(x => x.Name != onlyStretch))) throw Wrong($"EXTRACT_STRETCH goes with EXTRACT_ONLY, and there is no stretch but {string.Join(", ", stretches.Select(x => x.Name))}");
        return stretches;
    }

    // The whole dance of its stretches. Where she stands between two she begins with where everything is as the one before ends, and as fast, and ends so for the next; the others stay as they are.
    static List<Track> Joined(List<(Stretch Stretch, List<Track> Tracks)> parts)
    {
        if (parts.Any(x => x.Tracks.Count == 0)) return new();  // only some of it was to be worked out
        var all = parts.Select(x => x.Tracks.ToDictionary(t => (t.Moves, t.Target))).ToList();
        var whole = new List<Track>();
        foreach (var what in all.SelectMany(x => x.Keys).Distinct())
        {
            int numbers = all.First(x => x.ContainsKey(what))[what].Numbers;
            if (what.Moves != 3 && all.Any(x => !x.ContainsKey(what))) throw Wrong("not every stretch of the dance moves the same bones");
            float[][] Keys(int k)
            {
                float[] keys = all[k].TryGetValue(what, out var track) ? track.Keys : new float[numbers];  // a shape that is not there
                return Enumerable.Range(0, parts[k].Stretch.Count).Select(f => keys.AsSpan(keys.Length == numbers ? 0 : f * numbers, numbers).ToArray()).ToArray();
            }
            var keys = Enumerable.Range(0, parts.Count).Select(Keys).ToList();
            if (keys.All(part => part.All(key => key.AsSpan().SequenceEqual(keys[0][0]))))  // what stays still has one key: so what hangs there swings
            {
                whole.Add(new(what.Moves, what.Target, numbers, keys[0][0]));
                continue;
            }
            for (int k = 0; k < parts.Count; k++)
                if (!parts[k].Stretch.Dances)
                {
                    GiveWay(keys[k], keys[k - 1][^1], keys[k - 1][^2], what.Moves == 1);
                    if (k + 1 == parts.Count) continue;  // behind the last one the viewer goes on with how she stands
                    Array.Reverse(keys[k]);
                    GiveWay(keys[k], keys[k + 1][0], keys[k + 1][1], what.Moves == 1);
                    Array.Reverse(keys[k]);
                }
            whole.Add(new(what.Moves, what.Target, numbers, keys.SelectMany(part => part).SelectMany(key => key).ToArray()));
        }
        return whole;
    }

    // From the edge of the next stretch on, and as fast as that one comes to it. The same as fading, places_from and turns_from in tools/stretches.py.
    static void GiveWay(float[][] keys, float[] edge, float[] before, bool turns)
    {
        Quaternion Turn(float[] k) => Unit(new Quaternion(k[0], k[1], k[2], k[3]));
        static Vector3 Line(Quaternion q)
        {
            float sign = q.W < 0 ? -1 : 1, sine = MathF.Sqrt(q.X * q.X + q.Y * q.Y + q.Z * q.Z);
            return new Vector3(q.X, q.Y, q.Z) * (sign * (sine < 1e-6f ? 2 : 2 * MathF.Atan2(sine, sign * q.W) / sine));
        }
        var first = (float[])keys[0].Clone();
        for (int f = 0; f < Math.Min(givesWay, keys.Length); f++)
        {
            float x = (f + 1f) / givesWay, y = MathF.Min((f + 1f) / 18, 1), left = (1 - x) * (1 - x) * (1 + 2 * x), goesOn = (f + 1) * (1 - y) * (1 - y);
            if (!turns)
            {
                for (int n = 0; n < edge.Length; n++) keys[f][n] += (edge[n] - first[n]) * left + (edge[n] - before[n]) * goesOn;
                continue;
            }
            var line = Line(Both(Turn(edge), Back(Turn(first)))) * left + Line(Both(Turn(edge), Back(Turn(before)))) * goesOn;
            float far = line.Length(), share = far < 1e-6f ? .5f : MathF.Sin(far / 2) / far;
            var turn = Unit(Both(new Quaternion(line.X * share, line.Y * share, line.Z * share, MathF.Cos(far / 2)), Turn(keys[f])));
            keys[f] = new[] { turn.X, turn.Y, turn.Z, turn.W };
        }
    }

    // Her part of it, as the other would dance it; null if there is none here.
    static List<Stretch> TogetherOf(string wanted, Figure other)
    {
        var file = together.FirstOrDefault(x => x.Wanted == wanted).File;
        if (file == null || Environment.GetEnvironmentVariable("TOGETHER") is not { Length: > 0 } folder) return null;
        using var r = new BinaryReader(File.OpenRead(Path.Combine(folder, file)));
        string Words(int size) => Encoding.UTF8.GetString(r.ReadBytes(size)).TrimEnd('\0');
        if (Words(8) != "MOTION01") throw Wrong($"{file} is not a motion that tools/trio_dance.py has made");
        var clip = new Clip { Frames = r.ReadInt32(), Rate = r.ReadSingle() };
        int bones = r.ReadInt32(), shapes = r.ReadInt32();
        for (int b = 0; b < bones; b++)
        {
            string name = Words(64);
            int bone = other.Bones.FindIndex(x => NameOf(x) == name);
            if (bone < 0) throw Wrong($"{file} moves {name}, which {other.Name} has not");
            var (place, turn) = (new float[3 * clip.Frames], new float[4 * clip.Frames]);
            for (int f = 0; f < clip.Frames; f++)
            {
                for (int k = 0; k < 3; k++) place[3 * f + k] = r.ReadSingle();
                for (int k = 0; k < 4; k++) turn[4 * f + k] = r.ReadSingle();
            }
            clip.Tracks.Add(new(0, bone, 3, place));
            clip.Tracks.Add(new(1, bone, 4, turn));
        }
        for (int s = 0; s < shapes; s++)
        {
            string name = Words(64);
            int shape = other.Shapes.FindIndex(x => x.Name == name);
            var keys = new float[clip.Frames];
            for (int f = 0; f < clip.Frames; f++) keys[f] = r.ReadSingle();
            if (shape < 0) throw Wrong($"{file} moves {name}, which the face of {other.Name} has not");
            clip.Tracks.Add(new(3, shape, 1, keys));
        }
        return StretchesOf(clip, folder);
    }
}
