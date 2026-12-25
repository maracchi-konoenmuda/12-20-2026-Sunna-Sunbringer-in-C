// A dance that is carried over onto somebody takes minutes: her chest and her hair are worked out frame by frame. What comes of it is kept, and taken again as long as nothing that it is made of has
// changed: this program itself, the game's data, the dance, and what already hangs on her. So it is the same to the last bit, or it is worked out anew.
//     EXTRACT_KEEPS   the folder for it. Without it nothing is kept and nothing is taken.
//     EXTRACT_ONLY    of whom alone the dances are worked out, such as Lindverne. Then no file is written but those that are kept: so several can be worked out side by side, each by a run of its own.
//     EXTRACT_STRETCH which stretch alone of the dance of three is worked out, by its name in stretches.txt, such as Chorus 2 (Together.cs). It is given only with EXTRACT_ONLY.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

static partial class ExtractCharacter
{
    static readonly string keeps = Environment.GetEnvironmentVariable("EXTRACT_KEEPS"), only = Environment.GetEnvironmentVariable("EXTRACT_ONLY"), onlyStretch = Environment.GetEnvironmentVariable("EXTRACT_STRETCH");

    // Of a file that is not read whole, as it has gigabytes.
    static string Mark(string path) => new FileInfo(path) is { Exists: true } file ? $"{file.Length} {file.LastWriteTimeUtc.Ticks}" : throw Wrong($"{path} is not there, so what is kept cannot be told apart");

    static List<Track> CarriedOrKept(Clip clip, Figure to, Dictionary<string, Led> hangs, float[] free, Clip liesAsIn, Func<List<Track>> carried)
    {
        if (!string.IsNullOrEmpty(only) && !to.Name.Contains($"_{only}")) return new();
        if (string.IsNullOrEmpty(keeps)) return carried();

        using var all = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        void Words(string words) => all.AppendData(Encoding.UTF8.GetBytes(words + "\n"));
        void Numbers<T>(T[] numbers) where T : struct
        {
            Words($"{numbers?.Length ?? -1}");
            if (numbers != null) all.AppendData(MemoryMarshal.AsBytes<T>(numbers));
        }
        all.AppendData(File.ReadAllBytes(typeof(ExtractCharacter).Assembly.Location));
        Words(Mark(typeof(AnimeStudio.AnimationClip).Assembly.Location));
        Words(Bundles.GamesFiles);
        Words(Environment.GetEnvironmentVariable("TOGETHER_DRAFT") ?? "");
        Words($"{to.Name} {clip.Name} {clip.Rest} {clip.Frames} {clip.Rate:R} {clip.Length:R} {clip.Tracks.Count}");
        foreach (var track in clip.Tracks.Concat(liesAsIn == clip ? new() : liesAsIn.Tracks))
        {
            Words($"{track.Moves} {track.Target} {track.Numbers}");
            Numbers(track.Keys);
        }
        Numbers(free);
        foreach (var (name, led) in hangs.OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            Words(name);
            Numbers(led.Place);
            Numbers(led.Turn);
            Numbers(led.Size);
        }
        string path = Path.Combine(keeps, $"{to.Name}.{Convert.ToHexString(all.GetHashAndReset())[..32]}.kept");
        if (File.Exists(path))
        {
            Console.WriteLine($"  {to.Name}: taken from what is kept, as nothing of it has changed");
            return ReadKept(path, hangs);
        }
        var tracks = carried();
        Directory.CreateDirectory(keeps);
        string made = $"{path}.{Environment.ProcessId}";
        WriteKept(made, tracks, hangs);
        File.Move(made, path, true);
        return tracks;
    }

    static void WriteKept(string path, List<Track> tracks, Dictionary<string, Led> hangs)
    {
        using var w = new BinaryWriter(File.Create(path));
        void Numbers<T>(T[] numbers) where T : struct
        {
            w.Write(numbers?.Length ?? -1);
            if (numbers != null) w.Write(MemoryMarshal.AsBytes<T>(numbers));
        }
        w.Write(tracks.Count);
        foreach (var track in tracks)
        {
            w.Write(track.Moves);
            w.Write(track.Target);
            w.Write(track.Numbers);
            Numbers(track.Keys);
        }
        w.Write(hangs.Count);
        foreach (var (name, led) in hangs)
        {
            w.Write(name);
            Numbers(led.Place);
            Numbers(led.Turn);
            Numbers(led.Size);
        }
    }

    static List<Track> ReadKept(string path, Dictionary<string, Led> hangs)
    {
        using var r = new BinaryReader(File.OpenRead(path));
        T[] Numbers<T>() where T : struct
        {
            int count = r.ReadInt32();
            if (count < 0) return null;
            var numbers = new T[count];
            r.BaseStream.ReadExactly(MemoryMarshal.AsBytes<T>(numbers));
            return numbers;
        }
        var tracks = new List<Track>();
        for (int count = r.ReadInt32(); count > 0; count--) tracks.Add(new(r.ReadInt32(), r.ReadInt32(), r.ReadInt32(), Numbers<float>()));
        hangs.Clear();
        for (int count = r.ReadInt32(); count > 0; count--) hangs[r.ReadString()] = new(Numbers<Vector3>(), Numbers<Quaternion>(), Numbers<Vector3>());
        return tracks;
    }
}
