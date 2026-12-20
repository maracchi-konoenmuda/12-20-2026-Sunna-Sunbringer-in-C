// How a character is driven by keys, for the data file: by which of their clips they stand, set off, go, stop and turn, where one of
// those can be left for another, and the numbers of it.
//
// Which clip may follow which is the game's: the controller of the figure in town says it. From where to where is measured here: the two
// poses that are most alike, by where feet, knees, hands and head are and how fast they go. The numbers that no clip gives were
// searched by tools/search_driving.py, for each character anew.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // What they do in a clip (DriveKind in src/character.h), and how fast they are asked to go (Pace in src/character.h).
    const int Stands = 0, SetsOff = 1, Goes = 2, Stops = 3, TurnsBack = 4, TurnsRound = 5;
    const int Walks = 0, Runs = 1, Sprints = 2;

    // What they are to do next (Wish in src/character.h).
    const int ToStand = 1, ToWalk = 2, ToRun = 4, ToSprint = 8, ToTurnBack = 16, ToTurnLeft = 32, ToTurnRight = 64;

    // All that is searched. Angles are radians, lengths metres, times seconds.
    sealed record Found(
        float[] TurnsQuickly, float[] TurnsAtMost,  // from standing, and at each pace: how quickly they come round, and no faster than
        float Astray,        // a foot that comes down so far from where the clip has it steps on,
        float LeftBehind,    // and so does one that they have got so far past,
        float LeftFar,       // or while the other does so already, so far
        float StepTakes,     // for so long
        float LetsGo);       // a foot that is up gets most of the way back to the clip in this time

    // Before the search, for a character that nobody has searched for yet.
    static readonly Found unsearched = new(new[] { 18f, 11, 12, 10 }, new[] { 14f, 7, 8.5f, 6.5f }, .05f, .15f, .16f, .16f, .065f);
    static readonly Dictionary<string, Found> found = new()
    {
        ["Summer"] = new(new[] { 26f, 18, 17.36f, 16 }, new[] { 11.5f, 8.8f, 11.4f, 10 }, .0546f, .115f, .128f, .15f, .0884f),
    };

    // What goes by their body and their clips beyond that, and was set for them by hand.
    sealed record Built(
        float Furthest, float FurthestTurned,    // a foot is kept no further than that from where the clip has it, nor turned further
        float NearTheGround,                     // below this a foot that comes down astray begins to step
        float ComesDownIn,                       // so far above the lowest one that goes lower is slowed
        float LowestStep, float HighestStep,     // how high a step goes
        float Deepest,                           // by which the hips give way at most
        float AstrayAtRest, float TurnedAtRest,  // at rest a foot steps that is further than this from where the clip has it
        float SetsOffFor,                        // so long into a clip that sets off they turn as from standing
        float TurnsBackFrom, float TurnsRoundFrom);  // degrees: asked to go further round than this, they do so by the clips for it

    static readonly Built unbuilt = new(.22f, .8f, .09f, .004f, .04f, .06f, .05f, .015f, .1f, .3f, 135, 60);  // for who has none of their own yet
    static readonly Dictionary<string, Built> built = new()
    {
        ["Summer"] = new(.22f, .8f, .09f, .004f, .04f, .06f, .05f, .015f, .1f, .3f, 135, 60),
    };

    // One of the clips they are driven by: its name after the figure's, what they do in it and how fast, and what follows at its end.
    static readonly (string Name, int Kind, int Pace, string Then)[] driven =
    {
        ("Idle_Loop", Stands, Walks, ""),
        ("Walk_Start", SetsOff, Walks, "Walk_Loop"), ("Walk_Loop", Goes, Walks, ""),
        ("Walk_End_L", Stops, Walks, "Idle_Loop"), ("Walk_End_R", Stops, Walks, "Idle_Loop"),
        ("Walk_End_02_L", Stops, Walks, "Idle_Loop"), ("Walk_End_02_R", Stops, Walks, "Idle_Loop"),
        ("Run_Start", SetsOff, Runs, "Run_Loop"), ("Run_Loop", Goes, Runs, ""),
        ("Run_End_L", Stops, Runs, "Idle_Loop"), ("Run_End_R", Stops, Runs, "Idle_Loop"), ("Run_Start_End", Stops, Runs, "Idle_Loop"),
        ("RunToWalk", Goes, Walks, "Walk_Loop"), ("Run_TurnBack", TurnsBack, Runs, "Run_Loop"), ("Sprint_Loop", Goes, Sprints, ""),
        ("TurnAround_L", TurnsRound, Walks, "Idle_Loop"), ("TurnAround_R", TurnsRound, Walks, "Idle_Loop"),
    };

    // From any pose of the one within these, wanting this, they can go into the other at any pose within those. They may wait for a
    // better one, so many poses at most. Both names are patterns.
    const int Any = 9999;
    static readonly (string From, int First, int Last, int When, string To, int EntryFirst, int EntryLast, int Wait)[] choices =
    {
        ("Idle_Loop", 0, Any, ToWalk, "Walk_Start", 0, 0, 0),
        ("Idle_Loop", 0, Any, ToRun | ToSprint, "Run_Start", 0, 0, 0),
        ("Idle_Loop", 0, Any, ToTurnLeft, "TurnAround_L", 0, 0, 0),
        ("Walk_End.*|Run_.*End.*", 45, Any, ToTurnLeft, "TurnAround_L", 0, 0, 0),
        ("Idle_Loop", 0, Any, ToTurnRight, "TurnAround_R", 0, 0, 0),
        ("Walk_End.*|Run_.*End.*", 45, Any, ToTurnRight, "TurnAround_R", 0, 0, 0),
        ("TurnAround_[LR]", 38, Any, ToWalk, "Walk_Start", 0, 60, 6),
        ("TurnAround_[LR]", 0, Any, ToRun | ToSprint, "Run_Start", 0, 34, 6),

        ("Walk_Start|Walk_Loop", 0, Any, ToStand, "Walk_End.*", 0, 34, 6),
        ("Walk_Start|Walk_Loop", 0, Any, ToRun | ToSprint, "Run_Start", 0, 34, 8),

        ("Run_Start", 0, 33, ToStand, "Run_Start_End", 0, 60, 8),
        ("Run_Start", 0, Any, ToStand, "Run_End_[LR]", 0, 28, 16),
        ("Run_Start", 0, Any, ToWalk, "RunToWalk", 0, 20, 30),
        ("Run_Start", 11, Any, ToSprint, "Sprint_Loop", 0, Any, 16),
        ("Run_Start", 36, Any, ToTurnBack, "Run_TurnBack", 0, 10, 20),
        ("Run_Loop", 0, Any, ToStand, "Run_End_[LR]", 0, 19, 16),
        ("Run_Loop", 0, Any, ToWalk, "RunToWalk", 0, 20, 30),
        ("Run_Loop", 0, Any, ToSprint, "Sprint_Loop", 0, Any, 8),
        ("Run_Loop|Sprint_Loop", 0, Any, ToTurnBack, "Run_TurnBack", 0, 10, 20),
        ("Sprint_Loop", 0, Any, ToStand, "Run_End_[LR]", 0, 19, 16),
        ("Sprint_Loop", 0, Any, ToRun, "Run_Loop", 0, Any, 8),
        ("Sprint_Loop", 0, Any, ToWalk, "RunToWalk", 0, 20, 20),

        ("RunToWalk", 0, 27, ToStand, "Run_End_[LR]", 0, 28, 10),
        ("RunToWalk", 0, 27, ToRun | ToSprint, "Run_Loop", 0, Any, 4),
        ("RunToWalk", 28, Any, ToStand, "Walk_End.*", 0, 34, 6),
        ("RunToWalk", 28, Any, ToRun | ToSprint, "Run_Start", 0, 34, 8),

        ("Run_TurnBack", 46, Any, ToStand, "Run_End_[LR]", 0, 19, 16),
        ("Run_TurnBack", 46, Any, ToWalk, "RunToWalk", 0, 20, 30),
        ("Run_TurnBack", 46, Any, ToSprint, "Sprint_Loop", 0, Any, 4),
        ("Run_TurnBack", 46, Any, ToTurnBack, "Run_TurnBack", 0, 10, 12),

        // A key let go and pressed again: they go on in their stride while they still have it, and else set off anew.
        ("Walk_End.*", 0, 34, ToWalk, "Walk_Loop", 0, Any, 0),
        ("Walk_End.*", 35, Any, ToWalk, "Walk_Start", 0, 60, 4),
        ("Walk_End.*", 0, Any, ToRun | ToSprint, "Run_Start", 0, 34, 6),
        ("Run_End_[LR]", 0, 11, ToRun | ToSprint, "Run_Loop", 0, Any, 0),
        ("Run_End_[LR]", 0, 8, ToTurnBack, "Run_TurnBack", 0, 10, 4),
        ("Run_End_[LR]", 0, 20, ToWalk, "RunToWalk", 0, 59, 4),
        ("Run_End_[LR]", 12, Any, ToRun | ToSprint, "Run_Start", 0, 34, 6),
        ("Run_End_[LR]", 21, Any, ToWalk, "Walk_Start", 0, 60, 6),
        ("Run_Start_End", 0, Any, ToRun | ToSprint, "Run_Start", 0, 34, 6),
        ("Run_Start_End", 0, Any, ToWalk, "Walk_Start", 0, 60, 6),
    };

    // The bones that are looked at to tell how alike two poses are, the balls of the feet first. The game calls them so for everybody.
    static readonly string[] watched = { "Bip001 L Toe0", "Bip001 R Toe0", "Bip001 L Foot", "Bip001 R Foot", "Bip001 L Calf", "Bip001 R Calf",
        "Bip001 L Hand", "Bip001 R Hand", "Bip001 Head" };
    static readonly string[] legs = { "Bip001 L Thigh", "Bip001 L Calf", "Bip001 L Foot", "Bip001 L Toe0",
        "Bip001 R Thigh", "Bip001 R Calf", "Bip001 R Foot", "Bip001 R Toe0" };
    const string hips = "Bip001 Pelvis";

    // ---- How they are, pose by pose ----

    static Vector3 Cross(Vector3 a, Vector3 b) => new(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X);
    static Vector3 Turned(Quaternion q, Vector3 v)
    {
        var axis = new Vector3(q.X, q.Y, q.Z);
        var across = Cross(axis, v) * 2;
        return v + across * q.W + Cross(axis, across);
    }
    static Quaternion Both(Quaternion a, Quaternion b) => new(a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y, a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
        a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W, a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z);

    sealed class DrivenClip
    {
        public Clip Clip;
        public string Name, Then;
        public int Kind, Pace, Poses;  // of one that goes round, without its last, which is its first again
        public Vector3 Round;          // how far a round of it goes
        public Vector3[][] Places, Speeds;  // of what is watched, as seen by them: about their hips, and the way they face is ahead
        public Vector3[] Goes;         // how fast their hips go
        public bool[][] Down;          // for each pose, whether each foot is on the ground and stays there
        public float LowestBall = float.MaxValue, LowestAnkle = float.MaxValue;
    }

    const float still = .3f, low = .05f;  // metres a second, metres: a foot slower than this, and with its ball lower, is on the ground

    static DrivenClip Measure(Clip clip, List<Transform> bones, int[] parents, int[] look)
    {
        var measured = new DrivenClip { Clip = clip };
        int last = (int)MathF.Round(clip.Length * clip.Rate);
        var tracks = clip.Tracks.Where(t => t.Moves < 3).ToDictionary(t => (t.Target, t.Moves), t => t.Keys);
        float[] Key(int target, int moves, int numbers, int pose, float[] built)
        {
            if (!tracks.TryGetValue((target, moves), out var keys)) return built;
            int at = keys.Length == numbers ? 0 : pose * numbers;
            return keys[at..(at + numbers)];
        }
        (Vector3 Place, Quaternion Turn) Where(int bone, int pose)
        {
            var (p, q) = (bones[bone].m_LocalPosition, bones[bone].m_LocalRotation);
            var place = Key(bone, 0, 3, pose, new[] { p.X, p.Y, p.Z });
            var turn = Key(bone, 1, 4, pose, new[] { q.X, q.Y, q.Z, q.W });
            var (own, round) = (new Vector3(place[0], place[1], place[2]), new Quaternion(turn[0], turn[1], turn[2], turn[3]));
            if (parents[bone] < 0) return (own, round);
            var on = Where(parents[bone], pose);
            return (on.Place + Turned(on.Turn, own), Both(on.Turn, round));
        }
        var turns = clip.Tracks.FirstOrDefault(t => t.Moves == 5)?.Keys;
        float TurnAt(int pose) => turns == null || turns.Length == 4 ? 0 : 2 * MathF.Atan2(turns[pose * 4 + 1], turns[pose * 4 + 3]);

        var places = Enumerable.Range(0, last + 1).Select(pose => look.Select(bone => Where(bone, pose).Place).ToArray()).ToArray();
        int middle = look.Length - 1;  // their hips
        measured.Poses = clip.GoesRound ? last : last + 1;
        measured.Round = clip.GoesRound ? places[last][middle] - places[0][middle] : Vector3.Zero;
        measured.Round.Y = 0;
        (measured.Places, measured.Speeds, measured.Goes, measured.Down) =
            (new Vector3[measured.Poses][], new Vector3[measured.Poses][], new Vector3[measured.Poses], new bool[measured.Poses][]);
        for (int pose = 0; pose < measured.Poses; pose++)
        {
            // From the pose before to the one after; a round goes on from the one before it.
            bool first = pose == 0, over = first && clip.GoesRound;
            int before = first ? (over ? last - 1 : 0) : pose - 1, after = Math.Min(pose + 1, last);
            float rate = clip.Rate / (over ? 2 : Math.Max(after - before, 1));
            float back = -TurnAt(pose);
            var facing = new Quaternion(0, MathF.Sin(back / 2), 0, MathF.Cos(back / 2));
            var speeds = Enumerable.Range(0, look.Length).Select(i =>
                (places[after][i] - places[before][i] + (over ? measured.Round : Vector3.Zero)) * rate).ToArray();
            var about = places[pose][middle];
            about.Y = 0;
            measured.Places[pose] = places[pose].Take(middle).Select(p => Turned(facing, p - about)).ToArray();
            measured.Speeds[pose] = speeds.Take(middle).Select(v => Turned(facing, v)).ToArray();
            measured.Goes[pose] = Turned(facing, speeds[middle]);
            measured.Down[pose] = new[] { 0, 1 }.Select(foot => speeds[foot].Length() < still && places[pose][foot].Y < low).ToArray();
            measured.LowestBall = MathF.Min(measured.LowestBall, MathF.Min(places[pose][0].Y, places[pose][1].Y));
            measured.LowestAnkle = MathF.Min(measured.LowestAnkle, MathF.Min(places[pose][2].Y, places[pose][3].Y));
        }
        // A foot that is only for a moment not as still as that has not been up.
        for (int foot = 0; foot < 2; foot++)
            for (int pose = 1; pose < measured.Poses; pose++)
            {
                int next = pose;
                while (next < measured.Poses && next < pose + 4 && !measured.Down[next][foot]) next++;
                if (!measured.Down[pose - 1][foot] || next == pose || next == measured.Poses || !measured.Down[next][foot]) continue;
                if (Enumerable.Range(pose, next - pose).All(p => places[p][foot].Y < low)) measured.Down[pose][foot] = true;
            }
        return measured;
    }

    // About the centimetres by which what is looked at is apart on average; a speed that differs by a metre a second counts as six. Up to ten
    // is hardly seen, thirty is another moment of a stride.
    static float Unlike(DrivenClip a, int pose, DrivenClip b, int its)
    {
        float all = 0;
        for (int i = 0; i < a.Places[pose].Length; i++)
            all += 100 * (a.Places[pose][i] - b.Places[its][i]).Length() + 6 * (a.Speeds[pose][i] - b.Speeds[its][i]).Length();
        return all / a.Places[pose].Length + 3 * (a.Goes[pose] - b.Goes[its]).Length();
    }

    // The pose of those that is most like it. Whoever is to go faster does not first go slower: then only such as go on as fast will do, if
    // there are any.
    static (int Entry, float Unlike) MostAlike(DrivenClip from, int pose, DrivenClip to, int first, int last)
    {
        var entries = Enumerable.Range(first, Math.Min(last, to.Poses - 1) - first + 1).ToList();
        var asFast = entries.Where(entry => to.Goes[entry].Z >= from.Goes[pose].Z).ToList();
        return (to.Pace > from.Pace && asFast.Count > 0 ? asFast : entries).Select(entry => (entry, Unlike(from, pose, to, entry))).MinBy(x => x.Item2);
    }

    // ---- Writing it down ----

    static void WriteNotDriven(BinaryWriter w)
    {
        for (int i = 0; i < 2 + legs.Length + 28; i++) w.Write(0);
    }

    static void WriteDriving(BinaryWriter w, string wanted, List<Clip> all, List<Transform> bones)
    {
        var parents = bones.Select(b => bones.IndexOf(Parent(b))).ToArray();
        int Bone(string name) => bones.FindIndex(b => NameOf(b) == name);
        var look = watched.Append(hips).Select(Bone).ToArray();
        var leg = legs.Select(Bone).ToArray();
        var clips = new List<DrivenClip>();
        foreach (var (name, kind, pace, then) in driven)
        {
            var clip = all.FirstOrDefault(c => c.Frames > 0 && Regex.IsMatch(c.Rest, $"^(MainCity|MC)_{name}$"));
            if (clip == null || look.Contains(-1) || leg.Contains(-1))
            {
                Console.WriteLine($"  cannot be driven: there is no {(clip == null ? $"clip {name}" : "leg or hand as expected")}");
                WriteNotDriven(w);
                return;
            }
            var measured = Measure(clip, bones, parents, look);
            (measured.Name, measured.Kind, measured.Pace, measured.Then) = (name, kind, pace, then);
            clips.Add(measured);
        }
        var crossings = new List<(int From, int At, int When, int To, int Entry, int Wait, float Unlike)>();
        foreach (var c in choices)
            foreach (var from in clips.Where(x => Regex.IsMatch(x.Name, $"^({c.From})$")))
                foreach (var to in clips.Where(x => Regex.IsMatch(x.Name, $"^({c.To})$")))
                    for (int at = c.First; at <= Math.Min(c.Last, from.Poses - 1); at++)
                    {
                        var (entry, unlike) = MostAlike(from, at, to, c.EntryFirst, c.EntryLast);
                        crossings.Add((clips.IndexOf(from), at, c.When, clips.IndexOf(to), entry, c.Wait, unlike));
                    }
        crossings = crossings.OrderBy(c => c.From).ThenBy(c => c.At).ToList();

        DrivenClip Named(string name) => clips.First(c => c.Name == name);
        float SpeedOf(string name) => Named(name).Round.Length() / Named(name).Clip.Length;
        var numbers = found.GetValueOrDefault(wanted, unsearched);
        if (!found.ContainsKey(wanted)) Console.WriteLine($"  the numbers of driving were not searched for {wanted} yet: tools/search_driving.py does it");
        var body = built.GetValueOrDefault(wanted, unbuilt);
        if (!built.ContainsKey(wanted)) Console.WriteLine($"  how far their feet and hips may go was not set for {wanted} yet: it is as for somebody of Sunna's size");
        w.Write(clips.Count);
        w.Write(crossings.Count);
        foreach (int bone in leg) w.Write(bone);
        WriteNumbers(w, numbers.TurnsQuickly);
        WriteNumbers(w, numbers.TurnsAtMost);
        WriteNumbers(w, numbers.Astray, numbers.LeftBehind, numbers.LeftFar, numbers.StepTakes, numbers.LetsGo);
        WriteNumbers(w, body.Furthest, body.FurthestTurned, low, body.NearTheGround, body.ComesDownIn, body.LowestStep, body.HighestStep, body.Deepest,
            body.AstrayAtRest, body.TurnedAtRest, body.SetsOffFor, body.TurnsBackFrom * MathF.PI / 180, body.TurnsRoundFrom * MathF.PI / 180);
        WriteNumbers(w, clips.Min(c => c.LowestBall), clips.Min(c => c.LowestAnkle));
        foreach (var clip in clips)
        {
            // What follows at its end begins where it has them as they are then.
            var then = clip.Then == "" ? null : Named(clip.Then);
            int entry = then == null || then.Kind == Stands ? 0 : MostAlike(clip, clip.Poses - 1, then, 0, Any).Entry;
            foreach (int x in new[] { all.IndexOf(clip.Clip), clip.Kind, clip.Pace, then == null ? -1 : clips.IndexOf(then), entry, clip.Poses }) w.Write(x);
            foreach (var down in clip.Down) w.Write((down[0] ? 1 : 0) | (down[1] ? 2 : 0));
        }
        foreach (var c in crossings)
        {
            foreach (int x in new[] { c.From, c.At, c.When, c.To, c.Entry, c.Wait }) w.Write(x);
            WriteNumbers(w, c.Unlike);
        }
        Console.WriteLine($"  driven by {clips.Count} clips, with {crossings.Count} places to leave one for another: walks {SpeedOf("Walk_Loop"):F2}, runs {SpeedOf("Run_Loop"):F2}, sprints {SpeedOf("Sprint_Loop"):F2} m/s");
    }
}
