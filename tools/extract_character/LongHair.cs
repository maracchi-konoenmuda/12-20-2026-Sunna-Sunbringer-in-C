// How Sunbringer's long hair goes along with a dance that was carried over onto her (Borrowed.cs), and lies on her and on her cape.
//
// The game's settings for it name hardly any body that it keeps out of: they say that it lies on the cape (ColPrevCloth, docs/what-swings.md). In clips of her own it goes neither into her nor through the
// cape, as her animators saw to that by hand. So it is worked out here from what is drawn:
//   - It swings as all that hangs does (Following.cs), but its ends more softly than its roots, by how much softer the game's settings have them. So a turn runs down the hair.
//     And it swings on. In clips of her own, as she comes to rest after an attack, it swings to and fro with little to calm it (a tenth to a fifth of what would stop it at once), at 6 to 8 radians a second. The game's settings let no weight pull it
//     down (GravityRescale 0). So it is calmed and drawn down little here. It is drawn back twice as fast as there: any slower, and in this dance it bends more than when she runs.
//   - Its locks share their speed, or each would swing to its own rhythm. The one down the middle has shorter pieces, which the same push throws further: it is drawn back faster and calmed more.
//   - Meanwhile it is kept off her skin and her clothes, and off the side of the cape that faces away from her, all as they are drawn, with the points of its own locks: so an arm that comes up lifts it.
//   - All of it is evened out, and by that gets a little too near again. So at last what is still in her is moved off once more, coming and going over a few frames.
// Her cape is as Following.cs has it, and does not give way to the hair. Moonlit has none, and another jacket: so each outfit is worked out for itself.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using AnimeStudio;

static partial class ExtractCharacter
{
    // By their names, the bones of her on which it may lie, those that round her shoulders and those of her skirt in Moonlit among them; and of the cape the big pieces at her back.
    const string underHair = "_Chest|Spine|Neck$|Pelvis|Clavicle|(Upper|Fore)Arm|UpArm|Forearm|_Elbow_|Hand$|Finger|_Mot_Skirt_0", underHairCape = "Skn_[LR]_Cape_[CD]_|(Ctr|Skn)_B_Cape_0";
    const float hairReach = .07f;       // metres: what is further off a surface, or deeper, has nothing to do with it
    const int pointsALock = 14;         // so many points of each piece of a lock keep it off as it swings; at last all of them
    const int movedOffWide = 6;         // frames over which what is moved off at last comes and goes
    const int movedOffTries = 32;       // times that it is looked at once more
    const float hairOffAtLast = .008f;  // metres that it is off her at last
    const float hairFurthest = 1.1f;    // radians that a piece turns against the one above
    const float softerEnds = .8f;       // how much of what the game's settings have the ends softer counts: 0 for nothing, 1 for all of it
    const float hairSinks = 14;         // m/s2: how a lock comes down that an arm or a turn has lifted
    const float hairShares = 8;         // 1/s: how fast a piece takes on the speed of those beside it
    const float nearNeck = .025f;       // metres: she is open where her neck ends below her head, so deeper than that it is not to be told there what is in her
    const int joinedOnHer = 40;         // over so many frames the end is led to where the round began: it swings on for longer than the rest
    const int stepsOnHer = 6;           // of each frame
    const float slipsOnHer = 3;         // frames over which it is evened out

    // Something that hair lies on: three points of each triangle, those that are at the same spot, and which spots are at the border of it.
    sealed class Surface
    {
        public int[] Faces, Spot;
        public bool[] AtBorder, OfNeck;
        public Vector3[][] At, Out;  // at each frame: where each point is, and which way is out at each spot
    }

    // A point of a lock, and by which share it goes with the end of which piece.
    readonly record struct OfLock(int Point, int Piece, (int Piece, float Share)[] Ends);

    // Of what a surface is made, by which of the triangles are seen, at each frame.
    static Surface SurfaceOf(Skin skin, int[] faces, Vector3[] built, float[] neck, (Vector3[] At, Quaternion[] Round, Vector3[] Size)[] frames)
    {
        var used = faces.Distinct().ToArray();
        var number = used.Select((old, i) => (old, i)).ToDictionary(x => x.old, x => x.i);
        var spots = new Dictionary<(float, float, float), int>();
        var surface = new Surface
        {
            Faces = faces.Select(i => number[i]).ToArray(),
            Spot = used.Select(i => (MathF.Round(built[i].X * 1e5f), MathF.Round(built[i].Y * 1e5f), MathF.Round(built[i].Z * 1e5f)) is var at && spots.TryGetValue(at, out int there) ? there : spots[at] = spots.Count).ToArray(),
        };
        (surface.AtBorder, surface.OfNeck) = (new bool[spots.Count], new bool[spots.Count]);
        var sides = Enumerable.Range(0, faces.Length).Select(i => (A: surface.Spot[surface.Faces[i]], B: surface.Spot[surface.Faces[i % 3 == 2 ? i - 2 : i + 1]])).GroupBy(s => (Math.Min(s.A, s.B), Math.Max(s.A, s.B)));
        foreach (var side in sides.Where(g => g.Count() == 1)) surface.AtBorder[side.Key.Item1] = surface.AtBorder[side.Key.Item2] = true;
        for (int i = 0; i < used.Length; i++) if (neck[used[i]] > .3f) surface.OfNeck[surface.Spot[i]] = true;
        if (surface.OfNeck.Any(x => x)) surface.AtBorder = surface.AtBorder.Zip(surface.OfNeck, (a, b) => a && b).ToArray();  // where one piece of clothing ends lies the next: only there she is open
        (surface.At, surface.Out) = (new Vector3[frames.Length][], new Vector3[frames.Length][]);
        Parallel.For(0, frames.Length, f =>
        {
            var at = used.Select(i => skin.At(i, frames[f].At, frames[f].Round, frames[f].Size)).ToArray();
            var way = new Vector3[spots.Count];
            for (int i = 0; i < surface.Faces.Length; i += 3)
            {
                var (a, b, c) = (surface.Faces[i], surface.Faces[i + 1], surface.Faces[i + 2]);
                var flat = Cross(at[b] - at[a], at[c] - at[a]);
                foreach (int corner in new[] { a, b, c }) way[surface.Spot[corner]] += flat;
            }
            (surface.At[f], surface.Out[f]) = (at, way.Select(x => x * (1 / MathF.Max(x.Length(), 1e-12f))).ToArray());
        });
        return surface;
    }

    // Keeps the points of the locks off the surfaces. For one thread at a time.
    sealed class KeptOff
    {
        public List<Hanging> All;
        public Skin Skin;
        public Vector3[] Sizes;
        public OfLock[] Points;
        public List<Surface> Surfaces;
        public float Off;                    // metres that it is kept off
        int frame = -1, next;
        readonly Dictionary<(int, int, int), List<int>>[] near;
        readonly (Vector3 Low, Vector3 High)[][] boxes;
        readonly List<(int Point, Vector3 Place, Vector3 On, Vector3 Out)> touching = new();

        public KeptOff(List<Hanging> all, Skin skin, Vector3[] sizes, OfLock[] points, List<Surface> surfaces, float off)
        {
            (All, Skin, Sizes, Points, Surfaces, Off) = (all, skin, sizes, points, surfaces, off);
            near = surfaces.Select(_ => new Dictionary<(int, int, int), List<int>>()).ToArray();
            boxes = surfaces.Select(s => new (Vector3, Vector3)[s.Faces.Length / 3]).ToArray();
        }

        // Which triangles are in which cell, from one frame to another.
        void LookUp(int f, int to)
        {
            (frame, next) = (f, to);
            for (int s = 0; s < near.Length; s++)
            {
                var (faces, a, b) = (Surfaces[s].Faces, Surfaces[s].At[f], Surfaces[s].At[to]);
                for (int t = 0; t < boxes[s].Length; t++)
                {
                    var (i, j, k) = (faces[3 * t], faces[3 * t + 1], faces[3 * t + 2]);
                    boxes[s][t] = (Smaller(Smaller(Smaller(a[i], a[j]), a[k]), Smaller(Smaller(b[i], b[j]), b[k])), Larger(Larger(Larger(a[i], a[j]), a[k]), Larger(Larger(b[i], b[j]), b[k])));
                }
                foreach (var list in near[s].Values) list.Clear();
                for (int t = 0; t < boxes[s].Length; t++)
                {
                    var (low, high) = boxes[s][t];
                    for (int x = Cell(low.X); x <= Cell(high.X); x++)
                        for (int y = Cell(low.Y); y <= Cell(high.Y); y++)
                            for (int z = Cell(low.Z); z <= Cell(high.Z); z++)
                                (near[s].TryGetValue((x, y, z), out var there) ? there : near[s][(x, y, z)] = new()).Add(t);
                }
            }
        }

        static int Cell(float x) => (int)MathF.Floor(x / hairReach);

        // The triangles in the cells round a place.
        IEnumerable<int> Near(int s, Vector3 at)
        {
            for (int x = Cell(at.X) - 1; x <= Cell(at.X) + 1; x++)
                for (int y = Cell(at.Y) - 1; y <= Cell(at.Y) + 1; y++)
                    for (int z = Cell(at.Z) - 1; z <= Cell(at.Z) + 1; z++)
                        if (near[s].TryGetValue((x, y, z), out var those)) foreach (int t in those) yield return t;
        }

        // Finds what is too near a surface, or behind it, so far on the way from a frame to the next.
        public void Meet(int f, int to, float share, Vector3[] at, Quaternion[] round)
        {
            if (f != frame || to != next) LookUp(f, to);
            touching.Clear();
            for (int p = 0; p < Points.Length; p++)
            {
                var place = Skin.At(Points[p].Point, at, round, Sizes);
                for (int s = 0; s < near.Length; s++)
                {
                    var (surface, a, b) = (Surfaces[s], Surfaces[s].At[f], Surfaces[s].At[to]);
                    var (best, which, part) = (hairReach, -1, new Vector3(0, 0, 0));
                    Vector3 Corner(int i) => a[i] + (b[i] - a[i]) * share;
                    foreach (int triangle in Near(s, place))
                    {
                        var (from, end) = boxes[s][triangle];
                        if (place.X < from.X - best || place.Y < from.Y - best || place.Z < from.Z - best || place.X > end.X + best || place.Y > end.Y + best || place.Z > end.Z + best) continue;
                        int t = 3 * triangle;
                        var (i, j, k) = (Corner(surface.Faces[t]), Corner(surface.Faces[t + 1]), Corner(surface.Faces[t + 2]));
                        var on = NearestOn(place, i, j, k);
                        float far = (i * on.X + j * on.Y + k * on.Z - place).Length();
                        if (far < best) (best, which, part) = (far, t, on);
                    }
                    if (which < 0) continue;
                    var corners = new[] { (surface.Faces[which], part.X), (surface.Faces[which + 1], part.Y), (surface.Faces[which + 2], part.Z) };
                    var (nearest, faces, border) = (new Vector3(0, 0, 0), new Vector3(0, 0, 0), true);
                    foreach (var (i, by) in corners)
                    {
                        nearest += Corner(i) * by;
                        faces += (surface.Out[f][surface.Spot[i]] * (1 - share) + surface.Out[to][surface.Spot[i]] * share) * by;
                        if (by > 1e-5f && !surface.AtBorder[surface.Spot[i]]) border = false;
                    }
                    var way = place - nearest;
                    float side = Dot(way, faces);
                    if (border || side > 0 && best > 3 * Off || side < 0 && best > nearNeck && corners.Any(c => c.Item2 > 1e-5f && surface.OfNeck[surface.Spot[c.Item1]])) continue;  // round a border it may hang down behind
                    touching.Add((p, place, nearest, best < 1e-3f ? Unit(faces) : way * ((side < 0 ? -1 : 1) / best)));
                }
            }
        }

        // Moves the ends of the pieces so that what was found is far enough off. The pieces are as they were last straightened.
        public bool Push()
        {
            var was = All.Select(h => h.At).ToArray();
            bool any = false;
            foreach (var (p, place, on, way) in touching)
            {
                var (ends, now, square) = (Points[p].Ends, place, 0f);
                foreach (var (piece, share) in ends) (now, square) = (now + (All[piece].At - was[piece]) * share, square + share * share);
                float missing = Off - Dot(now - on, way);
                if (missing <= 0 || square < 1e-4f) continue;
                any = true;
                foreach (var (piece, share) in ends) All[piece].At += way * (missing * share / MathF.Max(square, .15f));
            }
            return any;
        }

        // As the pieces are again where they were straightened to.
        public void Again(Vector3[] at, Quaternion[] round)
        {
            for (int i = 0; i < touching.Count; i++) touching[i] = touching[i] with { Place = Skin.At(Points[touching[i].Point].Point, at, round, Sizes) };
        }
    }

    // Each point of these pieces, and how it goes with their ends: what is halfway along a piece goes by half with its end, and by half with the end of the one above.
    static OfLock[] PointsOf(List<Hanging> all, Skin skin, Vector3[] built)
    {
        var which = all.Select((h, k) => (h.Bone, k)).ToDictionary(x => x.Bone, x => x.k);
        var found = new List<OfLock>();
        var there = new HashSet<(float, float, float)>();
        for (int i = 0; i < skin.Count; i++)
        {
            var shares = new Dictionary<int, float>();
            float carried = 0;
            for (int k = 4 * i; k < 4 * i + 4; k++)
            {
                if (skin.Weights[k] <= 0 || !which.TryGetValue(skin.Bones[k], out int piece)) continue;
                carried += skin.Weights[k];
                var tip = all[piece].Tip;
                float along = Math.Clamp(Dot(skin.Seen[k], tip) / Dot(tip, tip), 0, 1.2f);
                shares[piece] = shares.GetValueOrDefault(piece) + skin.Weights[k] * along;
                if (all[piece].Above != null) shares[all.IndexOf(all[piece].Above)] = shares.GetValueOrDefault(all.IndexOf(all[piece].Above)) + skin.Weights[k] * MathF.Max(1 - along, 0);
            }
            if (carried > .5f && there.Add((MathF.Round(built[i].X * 1e5f), MathF.Round(built[i].Y * 1e5f), MathF.Round(built[i].Z * 1e5f)))) found.Add(new(i, shares.MaxBy(x => x.Value).Key, shares.Select(x => (x.Key, x.Value)).ToArray()));
        }
        return found.ToArray();
    }

    // Some of them, far from one another: so many of those that go most with each piece.
    static OfLock[] Spread(OfLock[] points, Vector3[] built) => points.GroupBy(p => p.Piece).SelectMany(g =>
    {
        var (left, taken) = (g.ToList(), new List<OfLock>());
        while (left.Count > 0 && taken.Count < pointsALock)
        {
            var next = taken.Count == 0 ? left[0] : left.MaxBy(p => taken.Min(q => (built[p.Point] - built[q.Point]).Length()));
            taken.Add(next);
            left.Remove(next);
        }
        return taken;
    }).ToArray();

    // Locks that lie side by side drag one another along: each piece takes on some of the mean speed of all that are as far down as it.
    static void ShareSpeed(List<Hanging> all, float step)
    {
        static int Down(Hanging h) => h.Above == null ? 1 : 1 + Down(h.Above);
        foreach (var beside in all.GroupBy(Down))
        {
            var mean = beside.Aggregate(new Vector3(0, 0, 0), (sum, h) => sum + h.Speed) * (1f / beside.Count());
            foreach (var h in beside) h.Speed += (mean - h.Speed) * MathF.Min(hairShares * step, 1);
        }
    }

    static List<Hanging> Copied(List<Hanging> all)
    {
        var copies = all.Select(h => h.Copy()).ToList();
        foreach (var h in copies) if (h.Above != null) h.Above = copies[all.IndexOf(h.Above)];
        return copies;
    }

    // How each piece of her long hair is turned, as seen from its parent, at each frame of the dance. All else is given, her cape as well.
    static Quaternion[][] HairOnHer(List<Hanging> all, Figure figure, int[] parents, (Vector3[] At, Quaternion[] Round, Vector3[] Size)[] frames, int count, float rate, bool once = false)
    {
        foreach (var h in all)
        {
            float soft = MathF.Log(1 - h.Elastic) / MathF.Log(1 - RootOf(h).Elastic);  // a share of the way back in one of the game's steps, as how fast that is
            (h.Drawn, h.Weight, h.Furthest) = (h.Drawn * MathF.Pow(soft, softerEnds), hairSinks, hairFurthest);
        }

        var built = new Posed(figure, parents);
        built.Follow();
        var (skin, faces) = SkinOf(figure);
        var names = figure.Bones.Select(NameOf).ToArray();
        var places = Enumerable.Range(0, skin.Count).Select(i => skin.At(i, built.At, built.Round, built.Size)).ToArray();
        int[] Of(string pattern)
        {
            var carried = CarriedBy(skin, names, pattern);
            return Enumerable.Range(0, faces.Length / 3).Select(t => new[] { faces[3 * t], faces[3 * t + 1], faces[3 * t + 2] })
                .Where(t => t.All(i => carried[i] > .5f) && Cross(places[t[1]] - places[t[0]], places[t[2]] - places[t[0]]).Length() > 1e-9f).SelectMany(t => t).ToArray();
        }
        int[] Those(int[] of, Func<int, bool> which) => Enumerable.Range(0, of.Length / 3).Where(which).SelectMany(t => of.Skip(3 * t).Take(3)).ToArray();
        var (body, cape, middle) = (Of(underHair), Of(underHairCape), built.At[Array.FindIndex(names, n => n.EndsWith(" Spine2"))]);
        var seen = SeenFromOutside(places, body);
        bool Away(int t)
        {
            var (a, b, c) = (places[cape[3 * t]], places[cape[3 * t + 1]], places[cape[3 * t + 2]]);
            var way = (a + b + c) * (1 / 3f) - middle;
            return Dot(Unit(Cross(b - a, c - a)), Unit(new Vector3(way.X, 0, way.Z)) + up * .3f) > .1f;
        }
        var neck = CarriedBy(skin, names, "Neck$");  // where her body ends below her head
        var surfaces = new List<Surface> { SurfaceOf(skin, Those(body, t => seen[t]), places, neck, frames) };
        if (cape.Length > 0) surfaces.Add(SurfaceOf(skin, Those(cape, Away), places, neck, frames));
        var sizes = Enumerable.Repeat(new Vector3(1, 1, 1), names.Length).ToArray();
        var points = PointsOf(all, skin, places);
        KeptOff Off(List<Hanging> hair, OfLock[] of, float off) => new(hair, skin, sizes, of, surfaces, off);
        var given = frames.Select(f => (f.At, f.Round)).ToArray();
        var turns = Following(all, new(), given, count, rate, Off(all, Spread(points, places), follows[all[0].Kind].Off), once);
        return MovedOff(all, turns, given, count, hair => Off(hair, points, hairOffAtLast));
    }

    // What still is in her, or too near, is moved off, a little more each time.
    static Quaternion[][] MovedOff(List<Hanging> all, Quaternion[][] turns, (Vector3[] At, Quaternion[] Round)[] frames, int count, Func<List<Hanging>, KeptOff> off)
    {
        int hung = RootOf(all[0]).Parent;  // her head: what is moved is seen from there
        var raw = Enumerable.Range(0, count).Select(_ => new Vector3[all.Count]).ToArray();
        Vector3[][] moved = null;
        var found = new Quaternion[count][];
        for (int time = 0; ; time++)
        {
            moved = Enumerable.Range(0, count).Select(f => Enumerable.Range(0, all.Count).Select(k =>
            {
                var sum = new Vector3(0, 0, 0);
                for (int i = -movedOffWide; i <= movedOffWide; i++) sum += raw[((f + i) % count + count) % count][k] * ((1 + MathF.Cos(i * MathF.PI / (movedOffWide + 1))) / (2 * movedOffWide + 2));
                return sum;
            }).ToArray()).ToArray();
            Parallel.For(0, count, () => Copied(all) is var hair ? (Hair: hair, Off: off(hair)) : default, (f, _, own) =>
            {
                var (hair, keeps) = own;
                var (at, round) = ((Vector3[])frames[f].At.Clone(), (Quaternion[])frames[f].Round.Clone());
                for (int k = 0; k < hair.Count; k++)
                {
                    var h = hair[k];
                    (at[h.Bone], round[h.Bone]) = (Hangs(h, at, round), Unit(Both(round[h.Parent], turns[f][k])));
                    h.At = at[h.Bone] + Turned(round[h.Bone], h.Tip) + Turned(round[hung], moved[f][k]);
                }
                Straighten(hair, at, round, false);
                found[f] = hair.Select(h => Unit(Both(Back(round[h.Parent]), h.Round))).ToArray();
                if (time == movedOffTries) return own;
                var was = hair.Select(h => h.At).ToArray();
                for (int again = 0; again < 4; again++)
                {
                    keeps.Meet(f, f, 0, at, round);
                    if (!keeps.Push()) break;
                    Straighten(hair, at, round, false);
                }
                for (int k = 0; k < hair.Count; k++) raw[f][k] += Turned(Back(round[hung]), hair[k].At - was[k]);
                return own;
            }, _ => { });
            if (time == movedOffTries) break;
        }
        Console.WriteLine($"  her long hair is moved off her by up to {100 * moved.Max(m => m.Max(v => v.Length())):0.0} cm more after it was evened out");
        return Enumerable.Range(0, frames.Length).Select(f => found[f % count]).ToArray();
    }
}
