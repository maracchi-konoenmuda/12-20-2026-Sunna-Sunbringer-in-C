// How her chest goes along with a dance that was carried over onto her (Borrowed.cs), and how an arm that comes against it gets out of its way.
//
// Sunbringer and Lindverne have four bones on each side for it, whose animators moved them by hand in nearly all their clips; Sunna has none of them. So it is worked out here, in four steps:
//   - It lags behind the body, swings on and comes to rest. How softly was found by letting it follow them in clips of their own and holding that against the animators' keys. In those clips the
//     first bone of each side turns, and where the other three are and how they are turned goes with that, always by the same measure, which is read from the same clips.
//   - Where an arm comes against it, it keeps its shape, as in their own clips: there it is as it ever is, and an upper arm is a little in its side. So an upper arm may be in it here, as deep
//     as there. To a forearm or a hand that lies across it, as theirs hardly ever do, a side gives way as one piece: all four bones are set back by the same, hardly sideways, and by no more than
//     their own clips have them from where they are as she stands with an arm against her.
//   - For an upper arm that is more than a centimetre in it a side turns inwards as one piece, by the bone its four bones hang on, about a line that stands upright in her. That is ours: no clip
//     of Sunbringer's own moves that bone. The owner chose it, live, over a chest that did nothing for an upper arm.
//   - What of an arm is too deep even so is mended by the arm, where that can be: it turns about the line from the shoulder to the hand, so that the elbow goes outwards and the hand stays just
//     as it is.
// Until #60 an arm pressed her chest in: each bone that carries the spot was pushed out of its way by itself, by up to 7 cm, and made narrower. Where both upper arms squeeze it, nearly straight,
// the elbows have nowhere to go, and all of it fell to her chest: that was pressed flat and creased, which the owner saw. A side that gave way by the turn of the first of its four bones was tried
// too: 11 degrees of it took a third of a centimetre off how deep the arm was.
// How deep an arm is in her is seen from the skins as they are drawn, clothes and all: so each outfit is worked out for itself.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using AnimeStudio;

static partial class ExtractCharacter
{
    // How fast it is drawn back (1/s), how much of its swinging on is taken, how much the air holds it (1/s), how it is drawn down as she leans (m/s2); how far from its bone what lags behind is (m),
    // and how far it turns at most (radians): it gets there ever more slowly. The mean way from the middle, by hand and by this, in degrees: Sunbringer walking 6.0 and 3.9, running 9.1 and 7.8,
    // sprinting 10.3 and 8.5; Lindverne 3.9 and 4.5, 9.0 and 9.7, 6.0 and 10.4.
    const float chestDrawn = 9, chestCalmed = .4f, chestAir = 1, chestDown = 14, chestLong = .2f, chestFurthest = .24f;
    const float mayTouch = .005f;       // metres that an arm may be in her: skin on skin
    const float mayTouchSide = .017f;   // and so for the upper arm where hardly any of what it is in is her chest, near where it hangs on her: as she stands it is up to 2 cm in there
    const float hardlyAny = .3f;        // of what is there
    const float chestLeaves = .001f;    // how much more is left as it is before the elbow goes out
    const float mayBeIn = .03f;         // and so for the upper arm in her chest itself: in their own clips one is up to 3 cm in there, and her chest as it ever is
    const float chestGives = .02f;      // metres that a side is set back at most for a forearm: with an arm against it, no bone of it is further from where it is as she stands in their own clips
    const float fromTheSide = .5f;      // of 1: what comes more from the side than that, it does not give way to, or the two sides would be pushed into one another
    const float turnsFree = .025f, turnsFreeUpper = .05f;  // metres for each radian: where the elbow going out gets less than that out of her, it is left as it is; for the upper arm more is asked
    const float elbowAtOnce = .1f, elbowFurthest = .7f;  // radians that the elbow goes out in one try, and in all
    const float elbowGoesOver = .015f;  // metres: nearer than that to the line from shoulder to hand an elbow goes out less
    const int chestEvened = 5, elbowWide = 4, elbowEvened = 7;  // frames over which that comes and goes
    const int elbowTries = 12, chestTries = 4, chestTriesAtLast = 20, pressTries = 4;
    // A side turns inwards as one piece for an upper arm, by the bone its four bones hang on.
    const float chestTurns = 15 * MathF.PI / 180;  // radians that it turns at most
    const float mayPress = .01f;                   // metres that an upper arm may be in a side that can still turn
    const float turnGains = .02f, turnAtOnce = .08f;  // metres for each radian below which it is not asked to, and radians in one try
    const int turnEvened = 9;                      // frames over which that comes and goes

    sealed class Chest
    {
        public int Parent;
        public int[] Bones;                 // the first turns, and the others go with it
        public Vector3[] Place;             // as she was built, and so on
        public Quaternion[] Turn;
        public Quaternion Rest, Leans;      // how the first is turned as she stands, and how its parent is then
        public Vector3 Base;                // where what they hang on is as she was built, and how turned
        public Quaternion BaseTurn;
        public Vector3[,] MovesBy, TurnsBy; // by which measure each goes with how far the first is turned about its y and its z
        public Vector3[] LowPlace, HighPlace, LowTurn, HighTurn, LowSize, HighSize;  // how far each goes in any clip of hers
    }

    // How somebody's bones are turned as they stand, on the mean of the game's own clip of that.
    static Posed StandingIn(Figure figure, int[] parents, Clip stands)
    {
        var pose = new Posed(figure, parents);
        var sums = new Quaternion[figure.Bones.Count];
        for (int f = 0; f < stands.Frames; f++)
        {
            pose.Take(stands, f);
            for (int i = 0; i < sums.Length; i++)
            {
                var (was, q) = (sums[i], pose.Turn[i]);
                float sign = was.X * q.X + was.Y * q.Y + was.Z * q.Z + was.W * q.W < 0 ? -1 : 1;
                sums[i] = new(was.X + sign * q.X, was.Y + sign * q.Y, was.Z + sign * q.Z, was.W + sign * q.W);
            }
        }
        pose.Turn = sums.Select(Unit).ToArray();
        pose.Follow();
        return pose;
    }

    // A turn as the line it is about, as long as it is far (radians); and back.
    static Vector3 LineOf(Quaternion q)
    {
        float sign = q.W < 0 ? -1 : 1, sine = MathF.Sqrt(q.X * q.X + q.Y * q.Y + q.Z * q.Z);
        return sine < 1e-7f ? new(0, 0, 0) : new Vector3(q.X, q.Y, q.Z) * (sign * 2 * MathF.Atan2(sine, MathF.Abs(q.W)) / sine);
    }
    static Quaternion TurnBy(Vector3 line)
    {
        float far = line.Length();
        if (far < 1e-7f) return new(0, 0, 0, 1);
        var axis = line * (MathF.Sin(far / 2) / far);
        return new(axis.X, axis.Y, axis.Z, MathF.Cos(far / 2));
    }

    static Vector3 Smaller(Vector3 a, Vector3 b) => new(MathF.Min(a.X, b.X), MathF.Min(a.Y, b.Y), MathF.Min(a.Z, b.Z));
    static Vector3 Larger(Vector3 a, Vector3 b) => new(MathF.Max(a.X, b.X), MathF.Max(a.Y, b.Y), MathF.Max(a.Z, b.Z));

    // Both sides of her chest, if she has bones for it that clips of her own move.
    static List<Chest> ChestsOf(Figure figure, int[] parents, List<Clip> own, Clip stands)
    {
        var all = new List<Chest>();
        var standing = StandingIn(figure, parents, stands);
        foreach (var side in new[] { "L", "R" })
        {
            var bones = Enumerable.Range(1, 4).Select(k => figure.Bones.FindIndex(b => Regex.IsMatch(NameOf(b), $"_{side}_Chest_Cj_0{k}$"))).ToArray();
            if (bones.Any(b => b < 0)) continue;
            if (bones.Any(b => parents[b] != parents[bones[0]])) throw Wrong("the bones of her chest do not lie side by side");
            var chest = new Chest
            {
                Parent = parents[bones[0]], Bones = bones, Rest = standing.Turn[bones[0]], Leans = standing.Round[parents[bones[0]]],
                Base = figure.Bones[parents[bones[0]]].m_LocalPosition, BaseTurn = Unit(figure.Bones[parents[bones[0]]].m_LocalRotation),
                Place = bones.Select(b => figure.Bones[b].m_LocalPosition).ToArray(), Turn = bones.Select(b => Unit(figure.Bones[b].m_LocalRotation)).ToArray(),
                MovesBy = new Vector3[4, 2], TurnsBy = new Vector3[4, 2],
                LowPlace = new Vector3[4], HighPlace = new Vector3[4], LowTurn = new Vector3[4], HighTurn = new Vector3[4], LowSize = Enumerable.Repeat(new Vector3(1, 1, 1), 4).ToArray(), HighSize = Enumerable.Repeat(new Vector3(1, 1, 1), 4).ToArray(),
            };
            float yy = 0, yz = 0, zz = 0;
            var (moves, turns) = (new Vector3[4, 2], new Vector3[4, 2]);
            foreach (var clip in own.Where(c => c.Frames > 1 && c.Made == null))
            {
                Track Of(int k, int what) => clip.Tracks.Find(t => t.Moves == what && t.Target == bones[k]);
                var tracks = Enumerable.Range(0, 4).Select(k => (Place: Of(k, 0), Turn: Of(k, 1), Size: Of(k, 2))).ToArray();
                if (tracks[0].Turn is not { } first || first.Keys.Length == first.Numbers) continue;
                for (int f = 0; f < clip.Frames; f++)
                {
                    float[] Key(Track t) => t?.Keys.AsSpan(t.Keys.Length == t.Numbers ? 0 : f * t.Numbers, t.Numbers).ToArray();
                    float y = 0, z = 0;
                    for (int k = 0; k < 4; k++)
                    {
                        var place = Key(tracks[k].Place) is { } p ? new Vector3(p[0], p[1], p[2]) - chest.Place[k] : new(0, 0, 0);
                        var turn = Key(tracks[k].Turn) is { } q ? LineOf(Both(Back(chest.Turn[k]), Unit(new Quaternion(q[0], q[1], q[2], q[3])))) : new(0, 0, 0);
                        var size = Key(tracks[k].Size) is { } s ? new Vector3(s[0], s[1], s[2]) : new(1, 1, 1);
                        (chest.LowPlace[k], chest.HighPlace[k]) = (Smaller(chest.LowPlace[k], place), Larger(chest.HighPlace[k], place));
                        (chest.LowTurn[k], chest.HighTurn[k]) = (Smaller(chest.LowTurn[k], turn), Larger(chest.HighTurn[k], turn));
                        (chest.LowSize[k], chest.HighSize[k]) = (Smaller(chest.LowSize[k], size), Larger(chest.HighSize[k], size));
                        if (k == 0) (y, z) = (turn.Y, turn.Z);
                        (moves[k, 0], moves[k, 1]) = (moves[k, 0] + place * y, moves[k, 1] + place * z);
                        (turns[k, 0], turns[k, 1]) = (turns[k, 0] + turn * y, turns[k, 1] + turn * z);
                    }
                    (yy, yz, zz) = (yy + y * y, yz + y * z, zz + z * z);
                }
            }
            float whole = yy * zz - yz * yz;
            if (whole <= 0) continue;
            for (int k = 0; k < 4; k++)
            {
                (chest.MovesBy[k, 0], chest.MovesBy[k, 1]) = ((moves[k, 0] * zz - moves[k, 1] * yz) * (1 / whole), (moves[k, 1] * yy - moves[k, 0] * yz) * (1 / whole));
                (chest.TurnsBy[k, 0], chest.TurnsBy[k, 1]) = ((turns[k, 0] * zz - turns[k, 1] * yz) * (1 / whole), (turns[k, 1] * yy - turns[k, 0] * yz) * (1 / whole));
            }
            all.Add(chest);
        }
        return all;
    }

    // How far the first bone of a side is turned about its y and its z at each frame, as it follows her. Her other bones are given; after so many frames it begins again.
    static (float Y, float Z)[] LagsBehind(Chest chest, (Vector3[] At, Quaternion[] Round)[] frames, int round, float rate)
    {
        float step = 1 / (rate * stepsAFrame);
        var tip = new Vector3(-chestLong, 0, 0);
        (Vector3 Begins, Quaternion Parent) Hung(int f, float share)
        {
            var (a, b) = (frames[f], frames[Math.Min(f + 1, frames.Length - 1)]);
            var turn = Mixed(a.Round[chest.Parent], b.Round[chest.Parent], share);
            return (a.At[chest.Parent] + (b.At[chest.Parent] - a.At[chest.Parent]) * share + Turned(turn, chest.Place[0]), turn);
        }
        Vector3 Goal((Vector3 Begins, Quaternion Parent) hung) => hung.Begins + Turned(Both(hung.Parent, chest.Rest), tip);
        var (at, goal, speed) = (Goal(Hung(0, 0)), Goal(Hung(0, 0)), new Vector3(0, 0, 0));
        var rest = Unit(Turned(chest.Rest, tip));
        var found = new (float Y, float Z)[round];
        for (int time = 0; time < rounds; time++)
            for (int f = 0; f < round; f++)
            {
                var way = Unit(Turned(Back(Hung(f, 0).Parent), at - Hung(f, 0).Begins));  // as its parent sees it
                float off = MathF.Acos(Math.Clamp(Dot(way, rest), -1, 1));
                var turn = Mixed(new(0, 0, 0, 1), Between(rest, way), off < 1e-5f ? 1 : chestFurthest * MathF.Tanh(off / chestFurthest) / off);
                var line = LineOf(Both(Back(chest.Turn[0]), Both(turn, chest.Rest)));
                found[f] = (line.Y, line.Z);
                for (int s = 1; s <= stepsAFrame; s++)
                {
                    var hung = Hung(f, (float)s / stepsAFrame);
                    var (now, was) = (Goal(hung), at);
                    var leans = Turned(Both(hung.Parent, Back(chest.Leans)), new(0, -1, 0));
                    speed = (speed + ((now - at) * (chestDrawn * chestDrawn) + (now - goal) * (2 * chestCalmed * chestDrawn / step) + (new Vector3(0, -1, 0) - leans) * chestDown) * step)
                        * (1 / (1 + step * (2 * chestCalmed * chestDrawn + chestAir) + step * step * chestDrawn * chestDrawn));
                    at += speed * step;
                    at = hung.Begins + Unit(at - hung.Begins) * chestLong;
                    speed = (at - was) * (1 / step);
                    goal = now;
                }
            }
        return found;
    }

    // ---- Her skin, where an arm can come against it ----

    sealed class Skin
    {
        public int[] Bones;       // four of each point
        public float[] Weights;
        public Vector3[] Seen;    // and where it is as each of them sees it
        public int Count;

        public Vector3 At(int point, Vector3[] at, Quaternion[] round, Vector3[] size)
        {
            var place = new Vector3(0, 0, 0);
            for (int k = 4 * point; k < 4 * point + 4; k++)
                if (Weights[k] > 0)
                {
                    var (bone, seen) = (Bones[k], Seen[k]);
                    place += (at[bone] + Turned(round[bone], new Vector3(seen.X * size[bone].X, seen.Y * size[bone].Y, seen.Z * size[bone].Z))) * Weights[k];
                }
            return place;
        }
    }

    sealed class Body
    {
        public Skin Skin;
        public int[] Torso;          // three points of each triangle
        public bool[] Outer;         // whether it is seen from outside, and does not lie under another
        public int[][] Arms;         // the points of each arm
        public bool[] IsUpper;       // of each point, whether it is of an upper arm
        public float[] OfChest;      // of each triangle, how much of it the bones of her chest carry
        public int Spine;            // the bone they hang on
        public Vector3 Ahead, Aside, Up;  // as that sees it
        public int Points;           // how many of the points are those of the triangles; those of the arms come after them
        public bool[] Stays;         // of each point, whether it goes along with no bone of her chest
    }

    // An arm's point that is in her: how deep, which way is out, and at which triangle, by a share of its corners.
    readonly record struct Within(int Arm, int Point, Vector3 Place, float Deep, Vector3 Out, int Triangle, Vector3 Share);

    // All that is seen of a figure, and three points of each triangle.
    static (Skin Skin, int[] Faces) SkinOf(Figure figure)
    {
        var (bones, weights, seen, faces) = (new List<int>(), new List<float>(), new List<Vector3>(), new List<int>());
        foreach (var part in figure.Parts.Where(p => p.Shown))
        {
            var mesh = part.Mesh;
            int first = bones.Count / 4, stride = mesh.m_Vertices.Length / mesh.m_VertexCount;
            var joints = part.Joints.Select(j => figure.Bones.IndexOf(j)).ToArray();
            for (int i = 0; i < mesh.m_VertexCount; i++)
            {
                var (x, y, z, skin) = (mesh.m_Vertices[i * stride], mesh.m_Vertices[i * stride + 1], mesh.m_Vertices[i * stride + 2], mesh.m_Skin[i]);
                float all = skin.weight.Sum();
                for (int k = 0; k < 4; k++)
                {
                    var m = mesh.m_BindPose[skin.boneIndex[k]];
                    bones.Add(joints[skin.boneIndex[k]]);
                    weights.Add(skin.weight[k] / all);
                    seen.Add(new(m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7], m[8] * x + m[9] * y + m[10] * z + m[11]));
                }
            }
            faces.AddRange(mesh.m_Indices.Select(i => first + (int)i));
        }
        return (new() { Bones = bones.ToArray(), Weights = weights.ToArray(), Seen = seen.ToArray(), Count = bones.Count / 4 }, faces.ToArray());
    }

    // How much of each point the bones carry whose names are of that kind.
    static float[] CarriedBy(Skin skin, string[] names, string pattern)
    {
        var those = names.Select(n => Regex.IsMatch(n, pattern)).ToArray();
        return Enumerable.Range(0, skin.Count).Select(i => Enumerable.Range(4 * i, 4).Sum(k => those[skin.Bones[k]] ? skin.Weights[k] : 0)).ToArray();
    }

    static Body BodyFor(Figure figure, Posed built, List<Chest> chests, int[][] legs)
    {
        var (whole, faces) = SkinOf(figure);
        var body = new Body { Skin = whole };
        var names = figure.Bones.Select(NameOf).ToArray();
        float[] CarriedBy(string pattern) => ExtractCharacter.CarriedBy(whole, names, pattern);
        var (torso, chest) = (CarriedBy("_Chest|Spine|Neck$|_Pelvis|Pelvis$"), CarriedBy("_Chest_Cj_"));
        built.Follow();
        var places = Enumerable.Range(0, body.Skin.Count).Select(i => body.Skin.At(i, built.At, built.Round, built.Size)).ToArray();
        body.Torso = Enumerable.Range(0, faces.Length / 3).Select(t => new[] { faces[3 * t], faces[3 * t + 1], faces[3 * t + 2] })
            .Where(t => t.All(i => torso[i] > .5f) && Cross(places[t[1]] - places[t[0]], places[t[2]] - places[t[0]]).Length() > 1e-9f).SelectMany(t => t).ToArray();
        body.OfChest = Enumerable.Range(0, body.Torso.Length / 3).Select(t => (chest[body.Torso[3 * t]] + chest[body.Torso[3 * t + 1]] + chest[body.Torso[3 * t + 2]]) / 3).ToArray();

        body.Outer = SeenFromOutside(places, body.Torso);

        var arms = new[] { "L", "R" }.Select(x => CarriedBy($"^Bip[0-9]+ {x} (UpperArm|Forearm|Hand|Finger)|_{x}_(UpArm|ForeArm|Forearm|Elbow)")).ToArray();
        var upper = CarriedBy("UpperArm$|_UpArm");
        body.IsUpper = upper.Select(w => w > .5f).ToArray();
        body.Arms = arms.Select(w => Enumerable.Range(0, w.Length).Where(i => w[i] > .98f).GroupBy(i => (MathF.Round(places[i].X * 1e5f), MathF.Round(places[i].Y * 1e5f), MathF.Round(places[i].Z * 1e5f))).Select(g => g.First()).ToArray()).ToArray();
        body.Spine = built.Parents[chests[0].Parent];
        KeepOnly(body, chest);
        var ahead = legs.Aggregate(new Vector3(0, 0, 0), (sum, leg) => sum + built.At[leg[3]] - built.At[leg[2]]);
        ahead = Unit(new Vector3(ahead.X, 0, ahead.Z));
        var sees = Back(built.Round[body.Spine]);
        (body.Ahead, body.Aside, body.Up) = (Turned(sees, ahead), Turned(sees, Cross(up, ahead)), Turned(sees, up));
        return body;
    }

    // Which triangles of a surface are seen from outside, and do not lie under others: what is a little outside of one is outside of her, by how far all the others go round it, and what is a little inside is not.
    static bool[] SeenFromOutside(Vector3[] places, int[] faces)
    {
        var outer = new bool[faces.Length / 3];
        Parallel.For(0, outer.Length, t =>
        {
            var (a, b, c) = (places[faces[3 * t]], places[faces[3 * t + 1]], places[faces[3 * t + 2]]);
            var (middle, off) = ((a + b + c) * (1 / 3f), Unit(Cross(b - a, c - a)) * .004f);
            outer[t] = GoesRound(middle + off, places, faces) < .5f && GoesRound(middle - off, places, faces) > .5f;
        });
        return outer;
    }

    // Leaves out what is neither her torso nor an arm.
    static void KeepOnly(Body body, float[] chest)
    {
        var torso = body.Torso.Distinct().ToList();
        var kept = torso.Concat(body.Arms.SelectMany(x => x)).ToList();
        var now = kept.Select((old, i) => (old, i)).ToDictionary(x => x.old, x => x.i);
        (body.Points, body.Stays, body.IsUpper) = (torso.Count, kept.Select(i => chest[i] == 0).ToArray(), kept.Select(i => body.IsUpper[i]).ToArray());
        body.Torso = body.Torso.Select(i => now[i]).ToArray();
        body.Arms = body.Arms.Select(arm => arm.Select(i => now[i]).ToArray()).ToArray();
        T[] Four<T>(T[] of) => kept.SelectMany(i => of.Skip(4 * i).Take(4)).ToArray();
        body.Skin = new() { Bones = Four(body.Skin.Bones), Weights = Four(body.Skin.Weights), Seen = Four(body.Skin.Seen), Count = kept.Count };
    }

    // How often a surface goes round a place: 1 inside of it, 0 outside, and something between where it is open.
    static float GoesRound(Vector3 place, Vector3[] at, int[] triangles)
    {
        double sum = 0;
        for (int t = 0; t < triangles.Length; t += 3)
        {
            var (a, b, c) = (at[triangles[t]] - place, at[triangles[t + 1]] - place, at[triangles[t + 2]] - place);
            float la = a.Length(), lb = b.Length(), lc = c.Length();
            sum += MathF.Atan2(Dot(a, Cross(b, c)), la * lb * lc + Dot(a, b) * lc + Dot(b, c) * la + Dot(c, a) * lb);
        }
        return (float)(sum / (2 * Math.PI));
    }

    // The place on a triangle that is nearest, by a share of its corners.
    static Vector3 NearestOn(Vector3 p, Vector3 a, Vector3 b, Vector3 c)
    {
        var (ab, ac, ap, bp, cp) = (b - a, c - a, p - a, p - b, p - c);
        float d1 = Dot(ab, ap), d2 = Dot(ac, ap), d3 = Dot(ab, bp), d4 = Dot(ac, bp), d5 = Dot(ab, cp), d6 = Dot(ac, cp);
        if (d1 <= 0 && d2 <= 0) return new(1, 0, 0);
        if (d3 >= 0 && d4 <= d3) return new(0, 1, 0);
        if (d6 >= 0 && d5 <= d6) return new(0, 0, 1);
        float va = d3 * d6 - d5 * d4, vb = d5 * d2 - d1 * d6, vc = d1 * d4 - d3 * d2;
        if (vc <= 0 && d1 >= 0 && d3 <= 0) return new(1 - d1 / (d1 - d3), d1 / (d1 - d3), 0);
        if (vb <= 0 && d2 >= 0 && d6 <= 0) return new(1 - d2 / (d2 - d6), 0, d2 / (d2 - d6));
        if (va <= 0 && d4 >= d3 && d5 >= d6) return (d4 - d3) / (d4 - d3 + d5 - d6) is var w ? new(0, 1 - w, w) : default;
        return new(va / (va + vb + vc), vb / (va + vb + vc), vc / (va + vb + vc));
    }

    // Of all points of her arms those that are in her. A line straight ahead from there comes out of her once more often than it goes in. Straight back it would not do: where her arms begin she is open. The places of all points are kept from one time to
    // the next: unless the arms were moved, only what goes along with her chest is somewhere else.
    static List<Within> In(Body body, Posed pose, Vector3[] places, ref bool moved)
    {
        var turn = pose.Round[body.Spine];
        var (ahead, aside, high) = (Turned(turn, body.Ahead), Turned(turn, body.Aside), Turned(turn, body.Up));
        var middle = pose.At[body.Spine];
        Vector3 Flat(Vector3 place) => place - middle is var way ? new(Dot(way, aside), Dot(way, high), Dot(way, ahead)) : default;
        for (int i = 0; i < places.Length; i++) if (moved || !body.Stays[i]) places[i] = body.Skin.At(i, pose.At, pose.Round, pose.Size);
        moved = false;
        var flat = new Vector3[body.Points];
        var (low, top) = (new Vector3(9, 9, 9), new Vector3(-9, -9, -9));
        for (int i = 0; i < flat.Length; i++)
        {
            flat[i] = Flat(places[i]);
            (low, top) = (Smaller(low, flat[i]), Larger(top, flat[i]));
        }
        const float cell = .02f;
        int wide = (int)((top.X - low.X) / cell) + 1;
        Dictionary<int, List<int>> near = null;
        var found = new List<Within>();
        for (int arm = 0; arm < body.Arms.Length; arm++)
            foreach (int i in body.Arms[arm])
            {
                var place = places[i];
                var p = Flat(place);
                if (p.X <= low.X || p.Y <= low.Y || p.Z <= low.Z || p.X >= top.X || p.Y >= top.Y || p.Z >= top.Z) continue;
                if (near == null)
                {
                    near = new();
                    for (int t = 0; t < body.Torso.Length; t += 3)
                    {
                        var (a, b, c) = (flat[body.Torso[t]], flat[body.Torso[t + 1]], flat[body.Torso[t + 2]]);
                        var (from, to) = (Smaller(Smaller(a, b), c) - low, Larger(Larger(a, b), c) - low);
                        for (int y = (int)(from.Y / cell); y <= (int)(to.Y / cell); y++)
                            for (int x = (int)(from.X / cell); x <= (int)(to.X / cell); x++)
                                (near.TryGetValue(y * wide + x, out var there) ? there : near[y * wide + x] = new()).Add(t);
                    }
                }
                if (!near.TryGetValue((int)((p.Y - low.Y) / cell) * wide + (int)((p.X - low.X) / cell), out var those)) continue;
                int comesOut = 0;
                foreach (int t in those)
                {
                    var (a, b, c) = (flat[body.Torso[t]] - p, flat[body.Torso[t + 1]] - p, flat[body.Torso[t + 2]] - p);
                    float u = b.X * c.Y - b.Y * c.X, v = c.X * a.Y - c.Y * a.X, w = a.X * b.Y - a.Y * b.X, whole = u + v + w;
                    bool hits = u >= 0 && v >= 0 && w >= 0 || u <= 0 && v <= 0 && w <= 0;
                    if (hits && whole != 0 && (u * a.Z + v * b.Z + w * c.Z) / whole > 0) comesOut += whole > 0 ? 1 : -1;
                }
                if (comesOut <= 0) continue;

                var (best, which, share) = (.07f, -1, new Vector3(0, 0, 0));
                for (int t = 0; t < body.Outer.Length; t++)
                {
                    if (!body.Outer[t]) continue;
                    var (a, b, c) = (places[body.Torso[3 * t]], places[body.Torso[3 * t + 1]], places[body.Torso[3 * t + 2]]);
                    if (MathF.Abs(a.X - place.X) > best + .05f || MathF.Abs(a.Y - place.Y) > best + .05f || MathF.Abs(a.Z - place.Z) > best + .05f) continue;
                    var s = NearestOn(place, a, b, c);
                    float far = (a * s.X + b * s.Y + c * s.Z - place).Length();
                    if (far < best) (best, which, share) = (far, t, s);
                }
                if (which < 0 || best < 1e-5f) continue;
                var nearest = places[body.Torso[3 * which]] * share.X + places[body.Torso[3 * which + 1]] * share.Y + places[body.Torso[3 * which + 2]] * share.Z;
                found.Add(new(arm, i, place, best, (nearest - place) * (1 / best), which, share));
            }
        return found;
    }

    static float TooDeep(Body body, Within p) => p.Deep - (!body.IsUpper[p.Point] ? mayTouch : body.OfChest[p.Triangle] < hardlyAny ? mayTouchSide : mayBeIn);

    // ---- All of it ----

    // Moves the bones of her chest in the poses of a dance that goes round after so many frames, and her elbows where they have to.
    static void ChestGoesAlong(List<Chest> chests, Body body, Figure figure, int[] parents, (Vector3[] Place, Quaternion[] Turn, Vector3[] Size)[] frames, int[][] arms, int[][] twists, int round, float rate, float furthest = elbowFurthest)
    {
        var poses = frames.Select(f =>
        {
            var pose = new Posed(figure, parents) { Place = f.Place, Turn = f.Turn, Size = f.Size };
            pose.Follow();
            return pose;
        }).ToArray();
        var lags = chests.Select(c => LagsBehind(c, poses.Select(p => (p.At, p.Round)).ToArray(), round, rate)).ToArray();
        var inwards = chests.Select(c => Dot(c.Base, body.Aside) < 0 ? 1f : -1f).ToArray();  // which way about that line is inwards

        static float Along(Vector3 v, int axis) => axis == 0 ? v.X : axis == 1 ? v.Y : v.Z;

        // Her chest at a frame: each side by how far it lags behind, and set back as one piece by how far it gives way. It is as wide as ever. "gives" is made as far as that may go: no further
        // than leaves each of its bones where some clip of hers has it, by the same share for all four, so that none goes against another.
        void Set(int f, Vector3[] gives)
        {
            var pose = poses[f];
            for (int c = 0; c < chests.Count; c++)
            {
                var (chest, (y, z)) = (chests[c], lags[c][f % round]);
                // What the four hang on turns inwards about a line that stands upright in her, and they with it.
                float turn = Math.Clamp(gives[chests.Count + c].X, 0, chestTurns);
                gives[chests.Count + c] = new(turn, 0, 0);
                int hangsOn = parents[chest.Parent];
                var about = TurnBy(body.Up * (turn * inwards[c]));
                pose.Place[chest.Parent] = chest.Base;
                pose.Turn[chest.Parent] = Unit(Both(about, chest.BaseTurn));
                pose.At[chest.Parent] = pose.At[hangsOn] + Turned(pose.Round[hangsOn], pose.Place[chest.Parent]);
                pose.Round[chest.Parent] = Unit(Both(pose.Round[hangsOn], pose.Turn[chest.Parent]));
                (y, z) = (Math.Clamp(y, chest.LowTurn[0].Y, chest.HighTurn[0].Y), Math.Clamp(z, chest.LowTurn[0].Z, chest.HighTurn[0].Z));
                var goes = Enumerable.Range(0, 4).Select(k => Larger(chest.LowPlace[k], Smaller(chest.HighPlace[k], chest.MovesBy[k, 0] * y + chest.MovesBy[k, 1] * z))).ToArray();
                var back = gives[c] * MathF.Min(1, chestGives / MathF.Max(gives[c].Length(), 1e-6f));
                float share = 1;
                for (int k = 0; k < 4; k++)
                    for (int axis = 0; axis < 3; axis++)
                        if (Along(back, axis) is var far && MathF.Abs(far) > 1e-7f)
                            share = MathF.Min(share, (Along(far > 0 ? chest.HighPlace[k] : chest.LowPlace[k], axis) - Along(goes[k], axis)) / far);
                gives[c] = back *= MathF.Max(share, 0);
                for (int k = 0; k < 4; k++)
                {
                    int bone = chest.Bones[k];
                    var line = k == 0 ? new Vector3(0, y, z) : chest.TurnsBy[k, 0] * y + chest.TurnsBy[k, 1] * z;
                    pose.Place[bone] = chest.Place[k] + goes[k] + back;
                    pose.Turn[bone] = Unit(Both(chest.Turn[k], TurnBy(Larger(chest.LowTurn[k], Smaller(chest.HighTurn[k], line)))));
                    pose.Size[bone] = new(1, 1, 1);
                    pose.At[bone] = pose.At[chest.Parent] + Turned(pose.Round[chest.Parent], pose.Place[bone]);
                    pose.Round[bone] = Unit(Both(pose.Round[chest.Parent], pose.Turn[bone]));
                }
            }
        }
        var places = poses.Select(_ => new Vector3[body.Skin.Count]).ToArray();
        var moved = poses.Select(_ => true).ToArray();
        var sideOf = Enumerable.Repeat(-1, figure.Bones.Count).ToArray();
        for (int c = 0; c < chests.Count; c++) foreach (int bone in chests[c].Bones) sideOf[bone] = c;

        // Has each side give way at one frame. To a forearm or a hand that is too deep in it: the spot of her skin that it is nearest to is to go inwards by as much, but not sideways. And to an
        // upper arm, by its turn. Whether anything gave.
        bool Press(int f, Vector3[] gives)
        {
            bool any = false;
            for (int time = 0; time < pressTries; time++)
            {
                Set(f, gives);
                var pose = poses[f];
                var aside = Turned(pose.Round[body.Spine], body.Aside);
                int sides = chests.Count;
                var (sums, counts, more) = (new Vector3[sides], new float[sides], new float[sides]);
                foreach (var p in In(body, pose, places[f], ref moved[f]))
                {
                    bool upper = body.IsUpper[p.Point];
                    float much = upper ? p.Deep - mayPress : TooDeep(body, p), sideways = Dot(p.Out, aside), left = 1 - sideways * sideways;
                    if (much <= 0 || body.OfChest[p.Triangle] < .05f || !upper && left < fromTheSide) continue;
                    var by = new float[sides];
                    for (int corner = 0; corner < 3; corner++)
                        for (int k = 4 * body.Torso[3 * p.Triangle + corner]; k < 4 * body.Torso[3 * p.Triangle + corner] + 4; k++)
                            if (sideOf[body.Skin.Bones[k]] is var side && side >= 0) by[side] += body.Skin.Weights[k] * (corner == 0 ? p.Share.X : corner == 1 ? p.Share.Y : p.Share.Z);
                    if (upper)
                    {
                        // The spot of her skin that the upper arm is nearest to is to come to it: how far that spot goes that way for each radian the side turns.
                        var spot = p.Place + p.Out * p.Deep;
                        for (int side = 0; side < sides; side++)
                        {
                            if (by[side] <= 0 || gives[sides + side].X >= chestTurns) continue;
                            int hangsOn = parents[chests[side].Parent];
                            var from = spot - (pose.At[hangsOn] + Turned(pose.Round[hangsOn], chests[side].Base));
                            float gains = -Dot(Cross(Turned(pose.Round[hangsOn], body.Up) * inwards[side], from), p.Out) * by[side];
                            if (gains > turnGains) more[side] = MathF.Max(more[side], MathF.Min(much / gains, turnAtOnce));
                        }
                        continue;
                    }
                    float square = MathF.Max(by.Sum(x => x * x), .1f);
                    var way = (p.Out - aside * sideways) * (-much / left);
                    for (int side = 0; side < by.Length; side++)
                    {
                        if (by[side] <= 0) continue;
                        sums[side] += way * (by[side] / square * much * by[side]);
                        counts[side] += much * by[side];
                    }
                }
                if (counts.Max() <= 0 && more.Max() <= 0) break;
                any = true;
                for (int side = 0; side < sides; side++)
                {
                    if (counts[side] > 0) gives[side] += Turned(Back(pose.Round[chests[side].Parent]), sums[side] * (1 / counts[side]));
                    gives[sides + side] += new Vector3(more[side], 0, 0);
                }
            }
            return any;
        }

        // How far it gives comes and goes over a few frames. Evened out it is less than it has to be, so it is asked again.
        Vector3[][] pressed = null;
        void PressAll(int tries)
        {
            var raw = poses.Select(_ => new Vector3[2 * chests.Count]).ToArray();  // of each side how far it is set back, and after those how far each turns inwards
            for (int time = 0; ; time++)
            {
                pressed = Enumerable.Range(0, round).Select(f => Enumerable.Range(0, 2 * chests.Count).Select(k =>
                {
                    int wide = k < chests.Count ? chestEvened : turnEvened;
                    var sum = new Vector3(0, 0, 0);
                    for (int i = -wide; i <= wide; i++) sum += raw[((f + i) % round + round) % round][k] * ((1 + MathF.Cos(i * MathF.PI / (wide + 1))) / (2 * wide + 2));
                    return sum;
                }).ToArray()).ToArray();
                if (time == tries) break;
                Parallel.For(0, round, f =>
                {
                    var gives = (Vector3[])pressed[f].Clone();
                    if (Press(f, gives)) raw[f] = raw[f].Zip(pressed[f].Zip(gives, (was, now) => now - was), (all, more) => all + more).ToArray();
                });
            }
            Parallel.For(0, poses.Length, f => Set(f, (Vector3[])pressed[f % round].Clone()));
        }

        // The elbow goes out as far as what is left asks for.
        var upright = poses.Select(p => (Quaternion[])p.Turn.Clone()).ToArray();
        var needs = arms.Select(_ => new float[round]).ToArray();
        var goesOut = arms.Select(_ => new float[round]).ToArray();
        for (int time = 0; ; time++)
        {
            PressAll(time == elbowTries ? chestTriesAtLast : chestTries);
            if (time == elbowTries) break;
            Parallel.For(0, round, f =>
            {
                var pose = poses[f];
                var more = new float[arms.Length];
                foreach (var p in In(body, pose, places[f], ref moved[f]))
                {
                    float much = TooDeep(body, p) - chestLeaves;
                    if (much <= 0) continue;
                    var (shoulder, hand) = (pose.At[arms[p.Arm][0]], pose.At[arms[p.Arm][2]]);
                    float gains = Dot(Cross(Outwards(pose, p.Arm), p.Place - shoulder), p.Out);  // metres for each radian
                    if (gains > (body.IsUpper[p.Point] ? turnsFreeUpper : turnsFree)) more[p.Arm] = MathF.Max(more[p.Arm], MathF.Min(much / gains, elbowAtOnce));
                }
                for (int a = 0; a < arms.Length; a++) if (more[a] > 0) needs[a][f] = MathF.Max(needs[a][f], MathF.Min(goesOut[a][f] + more[a], furthest));
            });
            for (int a = 0; a < arms.Length; a++) goesOut[a] = Evened(Widest(needs[a], round, elbowWide), round, elbowEvened);
            Parallel.For(0, poses.Length, f => { for (int a = 0; a < arms.Length; a++) TurnOut(f, a, goesOut[a][f % round]); });
        }

        // The line from the shoulder to the hand, so that turned about it the elbow goes away from her middle.
        Vector3 Outwards(Posed pose, int a)
        {
            var (shoulder, hand) = (pose.At[arms[a][0]], pose.At[arms[a][2]]);
            var aside = shoulder - pose.At[arms[1 - a][0]];
            var line = Unit(hand - shoulder);
            float side = Dot(Cross(line, pose.At[arms[a][1]] - shoulder), Unit(aside));  // metres
            // Where the elbow goes over from one side of that line to the other it would leap by twice as far as it goes out: in the dance of three it does so less and less towards there.
            return line * (furthest == elbowFurthest ? side < 0 ? -1 : 1 : MathF.Tanh(side / elbowGoesOver));
        }
        void TurnOut(int f, int a, float far)
        {
            moved[f] = true;
            var (pose, (upper, fore, end), was) = (poses[f], (arms[a][0], arms[a][1], arms[a][2]), upright[f]);
            foreach (int i in arms[a].Concat(twists[a])) pose.Turn[i] = was[i];
            pose.Follow();
            if (far < 1e-5f) return;
            var (by, kept) = (TurnBy(Outwards(pose, a) * far), pose.Round[end]);
            pose.Turn[upper] = Unit(Both(Back(pose.Round[parents[upper]]), Both(by, pose.Round[upper])));
            pose.Follow();
            pose.Turn[end] = Unit(Both(Back(pose.Round[fore]), kept));
            // The two bones in the forearm go along with how the hand is turned about it, as everywhere (Following.cs).
            static float About(Quaternion q) => 2 * MathF.Atan2(q.X, q.W);
            float further = MathF.IEEERemainder(About(pose.Turn[end]) - About(was[end]), 2 * MathF.PI);
            foreach (var (bone, share) in twists[a].Zip(new[] { upperShare, lowerShare })) pose.Turn[bone] = Unit(Both(TurnBy(new(further * share, 0, 0)), pose.Turn[bone]));
            pose.Follow();
        }

        Console.WriteLine($"  her chest goes along, and gives way to a forearm by up to {100 * MathF.Min(chestGives, pressed.Max(p => p.Take(chests.Count).Max(v => v.Length()))):0.0} cm as one piece and turns inwards for an upper arm by up to {string.Join(" and ", Enumerable.Range(0, chests.Count).Select(c => $"{MathF.Min(chestTurns, pressed.Max(p => p[chests.Count + c].X)) * 180 / MathF.PI:0}"))} degrees; her elbows go out by up to {string.Join(" and ", goesOut.Select(g => $"{g.Max() * 180 / MathF.PI:0}"))} degrees");
    }
}
