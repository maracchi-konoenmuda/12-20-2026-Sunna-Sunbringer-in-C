// A dance that the owner chose for somebody whom the game has none for: another character's, carried over onto her (docs/adr/0005-campus-lead-dances-sunnas-dance.md).
//
// The game builds all figures of one size on the same skeleton: the same bones, turned about the same axes, legs and back of the same lengths. So whatever both have turns on her just as it does
// in the clip, and nothing is made up. What differs is worked out:
//   - Her soles are not as thick. She is let down by that, and near the ground each leg is bent so that the ball of her foot is where the other's is: so it neither floats nor slides.
//   - Her shoulders are wider and her arms shorter, by millimetres. Where the hands come near one another, the arms are bent so that they are as near as in the clip.
//   - Her hands turn less far about the forearm, and not as fast: on bare arms the flick of the other's hands looks as if the wrist went round (Following.cs).
//   - What the clip moves of the other's hair and clothes has no place on her. How her own hair, skirt and wristbands go along is worked out (Following.cs).
//     What only another outfit of hers has is left still, and so swings by the game's settings, as it does in nearly all her clips.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // Who dances, and what stands in the names of her bones where the other's have nothing; whose dance it is, what they are called here, and which clip.
    static readonly (string Wanted, string Mark, string Whose, string Called, string Clip)[] borrowed = { ("CampusLead", "Cpl", "Summer", "Sunna", "MainCity_Stand_Dancing01_Loop") };

    const float likePlace = .03f, likeTurn = 5;     // metres, degrees: what is built no further apart than this is the same thing on both
    const float footDown = .02f, footUp = .12f;     // metres: with its sole so low a foot is where the other's is; from so high on the leg is just as in the clip
    const float handsMet = .15f, handsApart = .35f; // and so for the hands, by how far they are from one another

    static string FigureOf(string wanted, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var figures = index.Keys.Where(k => k.Kind == "Animator" && Regex.IsMatch(k.Name, $"^Avatar_[A-Za-z]+_Size[0-9]+_{Regex.Escape(wanted)}_UI$")).ToList();
        if (figures.Count != 1) throw Wrong($"the game has {(figures.Count == 0 ? "no" : "more than one")} figure in its menus for \"{wanted}\"");
        return figures[0].Name[..^"_UI".Length];
    }

    // Lists it first of all her clips, as her dances are.
    static void AddBorrowed(List<Clip> all, string wanted, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        foreach (var (_, mark, whose, called, rest) in borrowed.Where(x => x.Wanted == wanted))
        {
            Console.WriteLine($"  {called}'s dance for her, which the game has not. From {called}:");
            var name = FigureOf(whose, index);
            var other = ReadFigure(name, name, bundles, index);
            other.Bones = Tree(other.Top).Where(t => t != other.Top).ToList();  // also what carries nothing on the other, and may on her
            other.Movable.BoneOf = other.Bones.Select((bone, i) => (bone, i)).ToDictionary(x => x.bone, x => x.i);
            var clips = FindClips(bundles, index, name, other.Movable, null, whose, $"{Regex.Escape(rest)}|(?:MainCity|MC)_Idle_Loop");
            var (dance, stands) = (clips.Find(c => c.Rest == rest && c.Frames > 0), clips.Find(c => c.Use == Stand));
            if (dance == null || stands == null) throw Wrong($"{called}'s dance, which she is to have, cannot be read");
            var hers = all.First(c => c.Use == Stand);
            var hangs = new Dictionary<string, (Vector3 Place, Quaternion[] Turns)>();  // the same in all her outfits, as what her own clips key is
            all.Insert(0, new Clip
            {
                Name = dance.Name, Rest = dance.Rest, Plain = $"{called}'s dance (chosen, the game has none for her)", Group = dance.Group, Button = $"{called}'s dance", Use = Dance, Order = dance.Order,
                Frames = dance.Frames, Rate = dance.Rate, Length = dance.Length, GoesRound = dance.GoesRound,
                Made = (_, on) => Carried(dance, stands, other, Read(hers.From[0], on), on, mark, hangs, bundles),
            });
        }
    }

    // ---- How somebody is at a frame ----

    static readonly Vector3 up = new(0, 1, 0);
    static float Dot(Vector3 a, Vector3 b) => a.X * b.X + a.Y * b.Y + a.Z * b.Z;
    static Vector3 Unit(Vector3 v) => v * (1 / v.Length());
    static Quaternion Back(Quaternion q) => new(-q.X, -q.Y, -q.Z, q.W);
    static Quaternion Unit(Quaternion q)
    {
        float length = MathF.Sqrt(q.X * q.X + q.Y * q.Y + q.Z * q.Z + q.W * q.W);
        return new(q.X / length, q.Y / length, q.Z / length, q.W / length);
    }

    // The shortest turn from one way to another.
    static Quaternion Between(Vector3 from, Vector3 to)
    {
        var (a, b) = (Unit(from), Unit(to));
        var across = Cross(a, b);
        return Unit(new Quaternion(across.X, across.Y, across.Z, 1 + Dot(a, b)));
    }

    // From 1 up to the first to 0 from the second on, without a corner.
    static float Fading(float x, float from, float to)
    {
        float t = Math.Clamp((x - from) / (to - from), 0, 1);
        return 1 - t * t * (3 - 2 * t);
    }

    sealed class Posed
    {
        public int[] Parents;
        public Vector3[] Place, Size, At;    // as seen from the parent; as seen from the middle of the figure
        public Quaternion[] Turn, Round;     // the same

        public Posed(Figure figure, int[] parents)
        {
            Parents = parents;
            Place = figure.Bones.Select(b => b.m_LocalPosition).ToArray();
            Size = figure.Bones.Select(b => b.m_LocalScale).ToArray();
            Turn = figure.Bones.Select(b => Unit(b.m_LocalRotation)).ToArray();
            (At, Round) = (new Vector3[Place.Length], new Quaternion[Place.Length]);
        }

        public void Take(Clip clip, int frame)
        {
            foreach (var track in clip.Tracks.Where(t => t.Moves < 3))
            {
                var k = track.Keys.AsSpan(track.Keys.Length == track.Numbers ? 0 : frame * track.Numbers, track.Numbers);
                if (track.Moves == 0) Place[track.Target] = new(k[0], k[1], k[2]);
                if (track.Moves == 1) Turn[track.Target] = Unit(new Quaternion(k[0], k[1], k[2], k[3]));
                if (track.Moves == 2) Size[track.Target] = new(k[0], k[1], k[2]);
            }
        }

        // A parent comes before its children. The bones that this is asked of have no size but their own.
        public void Follow()
        {
            for (int i = 0; i < Place.Length; i++)
                (At[i], Round[i]) = Parents[i] < 0 ? (Place[i], Turn[i]) : (At[Parents[i]] + Turned(Round[Parents[i]], Place[i]), Unit(Both(Round[Parents[i]], Turn[i])));
        }

        // Bends a limb of two bones so that its end comes to a place, or as near as it reaches; the end stays turned as it was. The bend keeps to the side it is on. Where there is next to none
        // that side is not to be told by where the joint is, but by the axis it turns about. The straighter it is in the clip, the less it is drawn out further: it never snaps straight.
        public void Bend(int first, int second, int end, Vector3 to)
        {
            var (whole, a, b) = (At[end] - At[first], At[second] - At[first], At[end] - At[second]);
            float la = a.Length(), lb = b.Length(), had = whole.Length(), far = (to - At[first]).Length(), left = MathF.Max(la + lb - had, 1e-6f);
            if (far > had) far = la + lb - left * left / (left + far - had);
            var (was, way) = (Unit(whole), Unit(to - At[first]));
            var axis = Cross(Turned(Round[second], new(0, 0, 1)), was);
            var side = a - was * Dot(a, was);
            side = side + axis * (Dot(axis, side) < 0 ? -.001f : .001f);
            side = Turned(Between(was, way), Unit(side - was * Dot(side, was)));
            float along = (la * la + far * far - lb * lb) / (2 * far), aside = MathF.Sqrt(MathF.Max(la * la - along * along, 0));
            var (joint, last) = (At[first] + way * along + side * aside, At[first] + way * far);
            var kept = Round[end];
            Round[first] = Unit(Both(Between(a, joint - At[first]), Round[first]));
            Round[second] = Unit(Both(Between(b, last - joint), Round[second]));
            Turn[first] = Unit(Both(Back(Round[Parents[first]]), Round[first]));
            Turn[second] = Unit(Both(Back(Round[first]), Round[second]));
            Turn[end] = Unit(Both(Back(Round[second]), kept));
            Follow();
        }
    }

    // ---- Carrying it over ----

    // The tracks by which one figure does what the other does in the clip. How each stands says how thick their soles are.
    static List<Track> Carried(Clip clip, Clip stands, Figure from, Clip ownStands, Figure to, string mark,
        Dictionary<string, (Vector3 Place, Quaternion[] Turns)> hangs, Bundles bundles)
    {
        var (fromParents, toParents) = (ParentsOf(from.Bones), ParentsOf(to.Bones));
        string Called(Transform bone) => Regex.Replace(Regex.Replace(NameOf(bone), "^Bip[0-9]+", "Bip"), $"^(Skn|Ctr)_{mark}_", "$1_");
        var (names, ownNames) = (from.Bones.Select(Called).ToList(), to.Bones.Select(Called).ToList());
        var (built, ownBuilt) = (new Posed(from, fromParents), new Posed(to, toParents));

        // Which bone of the other's each of hers is; -1 for none.
        var same = new int[to.Bones.Count];
        for (int i = 0; i < same.Length; i++)
        {
            int j = names.IndexOf(ownNames[i]), parent = toParents[i];
            bool onTheSame = j >= 0 && (parent < 0 ? fromParents[j] < 0 : same[parent] >= 0 && same[parent] == fromParents[j]);
            float apart = j < 0 ? 0 : 2 * MathF.Acos(MathF.Min(MathF.Abs(Both(Back(built.Turn[j]), ownBuilt.Turn[i]).W), 1)) * 180 / MathF.PI;
            same[i] = onTheSame && (built.Place[j] - ownBuilt.Place[i]).Length() < likePlace && apart < likeTurn ? j : -1;
        }
        int Bone(List<string> all, string name) => all.IndexOf(name) is var at && at >= 0 ? at : throw Wrong($"there is no bone {name}, by which a dance could be carried over");
        int[] Bones(string names) => names.Split(", ").Select(name => Bone(ownNames, name)).ToArray();
        int hips = Bone(ownNames, "Bip");
        var legs = new[] { "L", "R" }.Select(x => Bones($"Bip {x} Thigh, Bip {x} Calf, Bip {x} Foot, Bip {x} Toe0")).ToArray();
        var arms = new[] { "L", "R" }.Select(x => Bones($"Bip {x} UpperArm, Bip {x} Forearm, Bip {x} Hand")).ToArray();
        if (legs.Concat(arms).SelectMany(x => x).Append(hips).Any(i => same[i] < 0)) throw Wrong("the two are not built alike, so a dance cannot be carried over");
        if (toParents[hips] is var root && root >= 0 && (toParents[root] >= 0 || ownBuilt.Place[root].Length() > 1e-4f || MathF.Abs(ownBuilt.Turn[root].W) < 1 - 1e-6f)) throw Wrong("her hips do not hang on the middle of the figure");

        // As they stand, both feet are flat on the ground: how high the ball of each is then, and which way is up as it sees it.
        (float High, Vector3 Up)[] Balls(Figure figure, int[] parents, Clip clip, IEnumerable<int> balls)
        {
            var pose = new Posed(figure, parents);
            pose.Take(clip, 0);
            pose.Follow();
            return balls.Select(ball => (pose.At[ball].Y, Turned(Back(pose.Round[ball]), up))).ToArray();
        }
        var (theirs, own) = (Balls(from, fromParents, stands, legs.Select(x => same[x[3]])), Balls(to, toParents, ownStands, legs.Select(x => x[3])));
        float lower = theirs.Zip(own, (a, b) => a.High - b.High).Average();

        var frames = new (Vector3[] Place, Quaternion[] Turn, Vector3[] Size)[clip.Frames];
        var (they, she) = (new Posed(from, fromParents), new Posed(to, toParents));
        for (int f = 0; f < clip.Frames; f++)
        {
            they.Take(clip, f);
            they.Follow();
            for (int i = 0; i < same.Length; i++)
            {
                if (same[i] is var j && j < 0) continue;
                // The bones of the body are laid along themselves on both, so they turn alike; how long they are is her own. The rest, such as her eyes and what rounds her knees, goes as far from
                // how it was built.
                bool body = ownNames[i].StartsWith("Bip");
                she.Turn[i] = body ? they.Turn[j] : Unit(Both(Both(they.Turn[j], Back(built.Turn[j])), ownBuilt.Turn[i]));
                if (!body) she.Place[i] = ownBuilt.Place[i] + they.Place[j] - built.Place[j];
                if (!body) she.Size[i] = new(ownBuilt.Size[i].X * they.Size[j].X / built.Size[j].X, ownBuilt.Size[i].Y * they.Size[j].Y / built.Size[j].Y, ownBuilt.Size[i].Z * they.Size[j].Z / built.Size[j].Z);
            }
            she.Place[hips] = they.Place[same[hips]] - up * lower;
            she.Follow();
            for (int side = 0; side < 2; side++)
            {
                var (thigh, calf, foot, ball) = (legs[side][0], legs[side][1], legs[side][2], legs[side][3]);
                var sole = they.At[same[ball]] - Turned(they.Round[same[ball]], theirs[side].Up) * theirs[side].High;
                var ankle = sole + Turned(she.Round[ball], own[side].Up) * own[side].High + she.At[foot] - she.At[ball];
                float near = Fading(sole.Y, footDown, footUp);
                if (near > 0) she.Bend(thigh, calf, foot, she.At[foot] + (ankle - she.At[foot]) * near);
            }
            var hands = arms.Select(x => they.At[same[x[2]]]).ToArray();
            float met = Fading((hands[0] - hands[1]).Length(), handsMet, handsApart);
            for (int side = 0; side < 2 && met > 0; side++)
                she.Bend(arms[side][0], arms[side][1], arms[side][2], she.At[arms[side][2]] + (hands[side] - up * lower - she.At[arms[side][2]]) * met);
            frames[f] = ((Vector3[])she.Place.Clone(), (Quaternion[])she.Turn.Clone(), (Vector3[])she.Size.Clone());
        }

        int round = Math.Min(clip.Frames - 1, (int)MathF.Round(clip.Length * clip.Rate));  // the frame at which it begins again
        foreach (var x in new[] { "L", "R" })
        {
            var wrist = Bones($"Bip {x} Hand, Skn_{x}_ForeArm_Twist02, Skn_{x}_ForeArm_Twist03");
            CalmWrist(frames.Select(f => f.Turn).ToArray(), round, ownBuilt.Turn[wrist[0]], wrist[0], wrist[1], wrist[2]);
        }
        if (hangs.Count == 0)
        {
            var (hanging, spots) = HangingOn(to, ownStands, bundles);
            var body = frames.Select(f =>
            {
                (she.Place, she.Turn) = (f.Place, f.Turn);
                she.Follow();
                return ((Vector3[])she.At.Clone(), (Quaternion[])she.Round.Clone());
            }).ToArray();
            var turns = Following(hanging, spots, body, round, clip.Rate);
            for (int k = 0; k < hanging.Count; k++) hangs[ownNames[hanging[k].Bone]] = (hanging[k].Place, turns.Select(t => t[k]).ToArray());
        }

        var tracks = new List<Track>();
        void Add(int moves, int target, int numbers, Func<int, float[]> key)
        {
            var keys = Enumerable.Range(0, clip.Frames).Select(key).ToList();
            if (keys.All(k => k.Zip(keys[0]).All(x => MathF.Abs(x.First - x.Second) < 1e-6f))) keys = keys.Take(1).ToList();  // what stays still has one: so what hangs there swings
            tracks.Add(new(moves, target, numbers, keys.SelectMany(k => k).ToArray()));
        }
        foreach (int i in Enumerable.Range(0, same.Length).Where(i => same[i] >= 0))
        {
            Add(0, i, 3, f => new[] { frames[f].Place[i].X, frames[f].Place[i].Y, frames[f].Place[i].Z });
            Add(1, i, 4, f => new[] { frames[f].Turn[i].X, frames[f].Turn[i].Y, frames[f].Turn[i].Z, frames[f].Turn[i].W });
            Add(2, i, 3, f => new[] { frames[f].Size[i].X, frames[f].Size[i].Y, frames[f].Size[i].Z });
        }

        for (int i = 0; i < same.Length; i++)
        {
            if (!hangs.TryGetValue(ownNames[i], out var its)) continue;
            Add(0, i, 3, _ => new[] { its.Place.X, its.Place.Y, its.Place.Z });
            Add(1, i, 4, f => new[] { its.Turns[f].X, its.Turns[f].Y, its.Turns[f].Z, its.Turns[f].W });
        }

        // The face has the same shapes, by their names.
        var missing = new List<string>();
        foreach (var track in clip.Tracks.Where(t => t.Moves == 3))
        {
            int shape = to.Shapes.FindIndex(s => s.Name == from.Shapes[track.Target].Name);
            if (shape >= 0) tracks.Add(track with { Target = shape });
            else if (track.Keys.Max() > .02f) missing.Add(from.Shapes[track.Target].Name);
        }
        tracks.AddRange(clip.Tracks.Where(t => t.Moves > 3));

        Console.WriteLine($"  carried over onto {to.Name}: {same.Count(j => j >= 0)} of {same.Length} bones, {tracks.Count(t => t.Moves == 3)} shapes, {hangs.Count} bones of hers go along, let down by {lower * 100:0.0} cm" +
            $"{(missing.Count == 0 ? "" : $"; her face has not {string.Join(", ", missing)}")}");
        return tracks;
    }
}
