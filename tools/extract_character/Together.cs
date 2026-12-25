// The dance that three forms perform together. The game has none: the owner chose Kei's, and tools/trio_dance.py makes of it what the other whose dance they have would do, one file for each place on
// the stage. From there on it is carried over onto each as that dance is (Borrowed.cs). Those files are not in this repository, and may not be: without them nobody has this clip.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

static partial class ExtractCharacter
{
    const string Together = "Together_ReDreamingAngel";

    // Who dances in the middle, and who on which side: the letters are those of Kei's files.
    static readonly (string Wanted, string File)[] together = { ("CampusLead", "C.motion"), ("Lindverne", "L.motion"), ("Sunbringer", "R.motion") };

    // What hangs on her is worked out as if a clip went round and round (Following.cs). This one does not: she would begin it with her hair and her cape still flying from the turn it ends with. So
    // she stands still in its first pose for a while, until they hang, and in its last for a moment; and those frames are left out again (OfTheDance).
    const int stillBefore = 150, stillAfter = 20;

    static float[] Still(float[] keys, int numbers, int own)
    {
        for (int f = 0; f < keys.Length / numbers; f++)
            if (Math.Clamp(f, stillBefore, stillBefore + own - 1) is var from && from != f) Array.Copy(keys, from * numbers, keys, f * numbers, numbers);
        return keys;
    }

    static List<Track> OfTheDance(List<Track> tracks, int all) => tracks
        .Select(t => t.Keys.Length == all * t.Numbers ? t with { Keys = t.Keys[(stillBefore * t.Numbers)..^(stillAfter * t.Numbers)] } : t).ToList();

    // Her part of it, as the other would dance it; null if there is none here.
    static Clip TogetherOf(string wanted, Figure other)
    {
        var file = together.FirstOrDefault(x => x.Wanted == wanted).File;
        if (file == null || Environment.GetEnvironmentVariable("TOGETHER") is not { Length: > 0 } folder) return null;
        using var r = new BinaryReader(File.OpenRead(Path.Combine(folder, file)));
        string Words(int size) => Encoding.UTF8.GetString(r.ReadBytes(size)).TrimEnd('\0');
        if (Words(8) != "MOTION01") throw Wrong($"{file} is not a motion that tools/trio_dance.py has made");
        var clip = new Clip { Frames = r.ReadInt32(), Rate = r.ReadSingle() };
        int own = clip.Frames;
        clip.Frames += stillBefore + stillAfter;
        clip.Length = (clip.Frames - 1) / clip.Rate;
        int bones = r.ReadInt32(), shapes = r.ReadInt32();
        for (int b = 0; b < bones; b++)
        {
            string name = Words(64);
            int bone = other.Bones.FindIndex(x => NameOf(x) == name);
            if (bone < 0) throw Wrong($"{file} moves {name}, which {other.Name} has not");
            var (place, turn) = (new float[3 * clip.Frames], new float[4 * clip.Frames]);
            for (int f = stillBefore; f < stillBefore + own; f++)
            {
                for (int k = 0; k < 3; k++) place[3 * f + k] = r.ReadSingle();
                for (int k = 0; k < 4; k++) turn[4 * f + k] = r.ReadSingle();
            }
            clip.Tracks.Add(new(0, bone, 3, Still(place, 3, own)));
            clip.Tracks.Add(new(1, bone, 4, Still(turn, 4, own)));
        }
        for (int s = 0; s < shapes; s++)
        {
            string name = Words(64);
            int shape = other.Shapes.FindIndex(x => x.Name == name);
            var keys = new float[clip.Frames];
            for (int f = stillBefore; f < stillBefore + own; f++) keys[f] = r.ReadSingle();
            if (shape < 0) throw Wrong($"{file} moves {name}, which the face of {other.Name} has not");
            clip.Tracks.Add(new(3, shape, 1, Still(keys, 1, own)));
        }
        return clip;
    }

    // While it is Kei's motion, and not the game's clip that comes into it: how much of it that is, from 0 to 1, at each frame. The same moments are in tools/trio_dance.py.
    static float[] FreeHands(Clip clip) => Enumerable.Range(0, clip.Frames).Select(f => (f - stillBefore) / clip.Rate).Select(at => 1 - (1 - Fading(at, 37.88f, 38.38f)) * Fading(at, 48, 48.5f)).ToArray();
}
