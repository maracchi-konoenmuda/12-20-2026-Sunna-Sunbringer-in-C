// How her hair, skirt and wristbands go along with a dance that was carried over onto her (Borrowed.cs).
//
// In the clips that the game made for her, its animators moved all of that by hand. Its settings for what swings (Cloths.cs) are laid on top of it, and so are stiff: left to them alone, her
// skirt goes 3 to 5 degrees to and fro in a dance, and looks like cardboard. Nobody moved them by hand for a dance that is not hers. So it is worked out here and written down as keys.
//
// Each bone is drawn back to how it hangs as she stands, by the game's own clip of that, and lags behind, swings on and hangs down as she leans. How softly was found by letting it follow her
// in clips of her own, and holding how far it went against the animators' keys: walking 5 degrees (6 by hand), running 18 (19), turning back 24 (23) for the skirt.
// The petals at her wrists are softer than fits best: when she only walks her animators had them go 26 degrees, and what follows her arm so gently goes no further than 14.
// It keeps out of the bodies that the settings name, her thighs among them: not only at its joints, but all along each strip, and for a skirt also between one strip and the next. Where it
// lies inside one as she stands, it may lie as deep: pushed all the way out of the one round her chest, the back of her skirt stood off her in a bump from beginning to end.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // Of which settings; how fast it is drawn back (1/s) and how much of its swinging on is taken, how much the air holds it (1/s), how it is drawn down as she leans (m/s2); whether its strips
    // lie side by side all round her, and how far it keeps off a body, beyond what the settings say (m).
    static readonly (string Settings, float Drawn, float Calmed, float Air, float Down, bool Round, float Off)[] follows =
    {
        ("_Skirt$", 15, .95f, .3f, 21, true, .012f),
        ("_Wristband", 25, .45f, .5f, 14, false, 0),
        ("_Hair[FLRTB]", 32, .95f, 1.4f, 21, false, 0),
    };
    // Bones that the settings do not name, though her animators moved them by hand as they did those round them: which, and by which of the settings above they go along.
    static readonly (string Bone, string Settings)[] unnamed = { ("_Cpl_F_Hair[CD]_01$", "_Hair[FLRTB]") };
    const float unnamedLength = .05f;                  // metres, as long as the ends of those round them; all of them lie along x, away from where they hang
    const int stepsAFrame = 4, times = 8, rounds = 3;  // it goes round so often until each round is like the one before; the last is written
    const float slips = 1.5f;                          // frames over which what slips is evened out
    const int joined = 18;                             // over so many frames the end is led to where the round began

    sealed class Hanging
    {
        public int Bone, Parent, Above = -1, Depth, Strip, Kind;
        public Vector3 Place, Tip, At, Speed, Goal;  // where it hangs on its parent, and its end as it sees it; that on the stage, and where it is drawn to
        public Quaternion Rest, Round, Held, Leans;  // how it is turned as she stands; how it is on the stage, and how it would be if nothing swung; how its parent is as she stands
        public float Length, Thick, Furthest;
        public List<(int Bone, Vector3 A, float ThickA, Vector3 B, float ThickB)> Bodies;
    }

    // What hangs on the figure by those settings: each bone after what it hangs on.
    static (List<Hanging> All, List<Spot> Spots) HangingOn(Figure figure, Clip stands, Bundles bundles)
    {
        int BoneOf(string name) => figure.Bones.FindIndex(b => NameOf(b) == name);
        var parents = ParentsOf(figure.Bones);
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

        var found = new List<Hanging>();
        int strips = 0;
        var texts = new[] { figure.InTown == null ? null : Object(figure.InTown).m_Transform, figure.Top }.Where(t => t != null).SelectMany(t => SettingsOf(bundles, t));
        foreach (var text in texts.Where(text => text.m_Name.EndsWith(".cloth")))
        {
            int kind = Array.FindIndex(follows, x => Regex.IsMatch(text.m_Name.Replace(".cloth", "").Replace("_UI", ""), x.Settings));
            if (kind < 0) continue;
            var cloth = ReadCloth(text);
            if (cloth.Points.Any(p => BoneOf(p.Bone) < 0) || cloth.Points.Any(p => !p.IsEnd && found.Any(h => h.Bone == BoneOf(p.Bone)))) continue;
            var bodies = cloth.Bodies.Where(b => BoneOf(b.Bone) >= 0).Select(b => (BoneOf(b.Bone), new Vector3(b.Ends[0], b.Ends[1], b.Ends[2]), b.Ends[3], new Vector3(b.Ends[4], b.Ends[5], b.Ends[6]), b.Ends[7])).ToList();
            var of = new Dictionary<int, int>();  // by the number of a point in the settings: which of those found its bone is
            for (int i = 0; i < cloth.Points.Count; i++)
            {
                int next = cloth.Points.FindIndex(p => p.HangsFrom == i);
                if (cloth.Points[i].IsEnd || next < 0) continue;
                var (point, end, bone) = (cloth.Points[i], cloth.Points[next], BoneOf(cloth.Points[i].Bone));
                int above = point.HangsFrom >= 0 ? of[point.HangsFrom] : -1;
                var tip = end.IsEnd ? new Vector3(end.End[0], end.End[1], end.End[2]) : pose.Place[BoneOf(end.Bone)];
                if (!end.IsEnd && parents[BoneOf(end.Bone)] != bone || above >= 0 && parents[bone] != found[above].Bone) throw Wrong($"{cloth.Name}: its bones do not hang from one another");
                of[i] = found.Count;
                found.Add(new()
                {
                    Bone = bone, Parent = parents[bone], Above = above, Depth = above < 0 ? 0 : found[above].Depth + 1, Strip = above < 0 ? strips++ : found[above].Strip, Kind = kind,
                    Place = pose.Place[bone], Tip = tip, Rest = pose.Turn[bone], Leans = parents[bone] < 0 ? new(0, 0, 0, 1) : pose.Round[parents[bone]], At = pose.At[bone] + Turned(pose.Round[bone], tip),
                    Length = tip.Length(), Thick = end.Radius, Furthest = end.Furthest, Bodies = bodies,
                });
            }
        }
        for (int bone = 0; bone < figure.Bones.Count; bone++)
        {
            int which = Array.FindIndex(unnamed, x => Regex.IsMatch(NameOf(figure.Bones[bone]), x.Bone)), parent = parents[bone];
            if (which < 0 || found.Any(h => h.Bone == bone)) continue;
            int kind = Array.FindIndex(follows, x => x.Settings == unnamed[which].Settings), above = found.FindIndex(h => h.Bone == parent);
            var (tip, like) = (new Vector3(-unnamedLength, 0, 0), found.Where(h => h.Kind == kind).ToList());
            found.Add(new()
            {
                Bone = bone, Parent = parent, Above = above, Strip = strips++, Kind = kind, Place = pose.Place[bone], Tip = tip, Rest = pose.Turn[bone], Leans = pose.Round[parent],
                At = pose.At[bone] + Turned(pose.Round[bone], tip), Length = unnamedLength, Furthest = like.Select(h => h.Furthest).Where(far => far < MathF.PI).DefaultIfEmpty(1).Average(), Bodies = new(),
            });
        }
        return (found, SpotsOf(found, pose.At, pose.Round));
    }

    // Which strips of a skirt lie side by side, all round her: by where they hang as she stands.
    static List<(Hanging A, Hanging B)> SideBySide(List<Hanging> all, int kind)
    {
        var strips = all.Where(h => h.Kind == kind).GroupBy(h => h.Strip).Select(g => g.OrderBy(h => h.Depth).ToList()).ToList();
        if (strips.Count < 3) return new();
        var middle = strips.Aggregate(new Vector3(0, 0, 0), (sum, s) => sum + s[0].At) * (1f / strips.Count);
        var round = strips.OrderBy(s => MathF.Atan2(s[0].At.X - middle.X, s[0].At.Z - middle.Z)).ToList();
        return round.SelectMany((s, i) => s.Zip(round[(i + 1) % round.Count])).ToList();
    }

    // A place on what hangs, which keeps out of the bodies: it lies between some ends, by a share of each. How deep it is in each body as she stands, it may always be.
    sealed class Spot
    {
        public Hanging Of;
        public (Hanging End, float Share)[] Ends;
        public float[] Deep;
    }

    static List<Spot> SpotsOf(List<Hanging> all, Vector3[] at, Quaternion[] round)
    {
        aboveOf.Clear();
        foreach (var h in all.Where(h => h.Above >= 0)) aboveOf[h] = all[h.Above];
        var spots = new List<Spot>();
        void Add(Hanging of, params (Hanging, float)[] ends) => spots.Add(new() { Of = of, Ends = ends, Deep = new float[of.Bodies.Count] });
        foreach (var h in all)
        {
            Add(h, (h, 1));
            if (!follows[h.Kind].Round) continue;
            foreach (float part in new[] { .33f, .67f })
                if (h.Above >= 0) Add(h, (h, part), (all[h.Above], 1 - part));
                else Add(h, (h, part));
        }
        foreach (var (a, b) in Enumerable.Range(0, follows.Length).Where(k => follows[k].Round).SelectMany(k => SideBySide(all, k)))
            foreach (float part in new[] { .25f, .5f, .75f })
            {
                Add(a, (a, part), (b, 1 - part));
                if (a.Above >= 0 && b.Above >= 0) Add(a, (a, part / 2), (b, (1 - part) / 2), (all[a.Above], part / 2), (all[b.Above], (1 - part) / 2));
            }
        foreach (var spot in spots) KeepOut(spot, at, round, true);
        return spots;
    }

    // Moves a spot that is too deep inside a body out of it; or, as she stands, notes how deep it is.
    static void KeepOut(Spot spot, Vector3[] at, Quaternion[] round, bool stands)
    {
        var (of, ends, off) = (spot.Of, spot.Ends, follows[spot.Of.Kind].Off);
        for (int i = 0; i < of.Bodies.Count; i++)
        {
            var (bone, a, thickA, b, thickB) = of.Bodies[i];
            var place = new Vector3(0, 0, 0);
            float left = 1, square = 0;
            foreach (var (end, share) in ends)
            {
                place += end.At * share;
                left -= share;
                square += share * share;
            }
            if (left > 1e-4f) place += Hangs(ends[0].End, at, round) * left;
            var (from, to) = (at[bone] + Turned(round[bone], a), at[bone] + Turned(round[bone], b));
            var axis = to - from;
            float along = Dot(axis, axis) < 1e-10f ? 0 : Math.Clamp(Dot(place - from, axis) / Dot(axis, axis), 0, 1);
            var way = place - (from + axis * along);
            float far = way.Length(), missing = thickA + (thickB - thickA) * along + of.Thick + off - far - spot.Deep[i];
            if (stands) spot.Deep[i] = MathF.Max(missing, 0);
            if (stands) continue;
            if (missing <= 0 || far < 1e-6f || square < 1e-4f) continue;
            foreach (var (end, share) in ends) end.At += way * (missing / far * share / MathF.Max(square, .15f));
        }
    }

    // Where a bone begins: on what it hangs on. That is the end of the one above, but for one that branches off.
    static Vector3 Hangs(Hanging h, Vector3[] at, Quaternion[] round) =>
        !aboveOf.TryGetValue(h, out var above) ? at[h.Parent] + Turned(round[h.Parent], h.Place) : (above.Tip - h.Place).Length() < 1e-4f ? above.At : Hangs(above, at, round) + Turned(above.Round, h.Place);
    static readonly Dictionary<Hanging, Hanging> aboveOf = new();

    // How a bone is drawn to be turned on the stage. A strip of a skirt goes to how all of it hangs, by the game's settings: not on in the line of the piece above, or it stands out like a board
    // where her hips push that one out. A lock of hair does go on from the one above.
    static Quaternion Drawn(Hanging h, Quaternion[] round)
    {
        aboveOf.TryGetValue(h, out var above);
        h.Held = Unit(Both(above?.Held ?? round[h.Parent], h.Rest));
        return follows[h.Kind].Round ? h.Held : Unit(Both(above?.Round ?? round[h.Parent], h.Rest));
    }

    // Turns each bone to where its end was moved to, and has it end as far away as it is long.
    static void Straighten(List<Hanging> all, Vector3[] at, Quaternion[] round, bool goals)
    {
        foreach (var h in all)
        {
            var begins = Hangs(h, at, round);
            var rest = Drawn(h, round);
            var (wanted, now) = (Turned(rest, h.Tip), h.At - begins);
            if (goals) h.Goal = begins + wanted;
            now = now.Length() < 1e-6f ? wanted : now;
            float off = MathF.Acos(Math.Clamp(Dot(Unit(wanted), Unit(now)), -1, 1));
            var by = Between(wanted, now);
            if (off > h.Furthest)  // not further than the settings have it
            {
                var axis = Unit(Cross(wanted, now));
                by = new(axis.X * MathF.Sin(h.Furthest / 2), axis.Y * MathF.Sin(h.Furthest / 2), axis.Z * MathF.Sin(h.Furthest / 2), MathF.Cos(h.Furthest / 2));
            }
            h.Round = Unit(Both(by, rest));
            h.At = begins + Turned(h.Round, h.Tip);
        }
    }

    // How each of those bones is turned, as seen from its parent, at each frame of a clip that goes round. The figure's other bones are given: where on the stage, and how turned.
    // After so many frames as "count" says the clip is where it began; there can be another frame behind that, which is never seen.
    static Quaternion[][] Following(List<Hanging> all, List<Spot> spots, (Vector3[] At, Quaternion[] Round)[] frames, int count, float rate)
    {
        float step = 1 / (rate * stepsAFrame);

        // As she stands, on her as she begins.
        foreach (var h in all)
        {
            h.Round = Drawn(h, frames[0].Round);
            h.At = Hangs(h, frames[0].At, frames[0].Round) + Turned(h.Round, h.Tip);
        }
        Straighten(all, frames[0].At, frames[0].Round, true);

        var written = new Quaternion[rounds][][];
        for (int r = 0; r < rounds; r++)
        {
            written[r] = new Quaternion[count + 1][];
            for (int f = 0; f <= count; f++)
            {
                written[r][f] = all.Select(h => Unit(Both(Back(h.Above < 0 ? frames[f].Round[h.Parent] : all[h.Above].Round), h.Round))).ToArray();
                if (f == count) break;
                for (int s = 1; s <= stepsAFrame; s++)
                {
                    float share = (float)s / stepsAFrame;
                    var at = frames[f].At.Zip(frames[f + 1].At, (a, b) => a + (b - a) * share).ToArray();
                    var round = frames[f].Round.Zip(frames[f + 1].Round, (a, b) => Mixed(a, b, share)).ToArray();
                    var was = all.Select(h => h.At).ToArray();
                    foreach (var h in all)
                    {
                        var (_, drawn, calmed, air, down, _, _) = follows[h.Kind];
                        var begins = Hangs(h, at, round);
                        var rest = Drawn(h, round);
                        var goal = begins + Turned(rest, h.Tip);
                        var goes = (goal - h.Goal) * (1 / step);
                        var leans = Turned(Both(round[RootOf(all, h).Parent], Back(RootOf(all, h).Leans)), new(0, -1, 0));  // where what is down as she stands has gone
                        h.Speed = (h.Speed + ((goal - h.At) * (drawn * drawn) + goes * (2 * calmed * drawn) + (new Vector3(0, -1, 0) - leans) * down) * step)
                            * (1 / (1 + step * (2 * calmed * drawn + air) + step * step * drawn * drawn));
                        h.At += h.Speed * step;
                        h.Goal = goal;
                        // The next one hangs on where this one is now.
                        var now = h.At - begins;
                        h.Round = Unit(Both(Between(goal - begins, now), rest));
                        h.At = begins + Unit(now) * h.Length;
                    }
                    for (int time = 0; time < times; time++)
                    {
                        foreach (var spot in spots) KeepOut(spot, at, round, false);
                        Straighten(all, at, round, false);
                    }
                    for (int i = 0; i < all.Count; i++) all[i].Speed = (all[i].At - was[i]) * (1 / step);
                }
            }
        }

        // The last round ends where it began: that is how the one before it ended.
        var (last, before) = (written[^1], written[^2]);
        for (int f = count - joined; f <= count; f++)
            last[f] = last[f].Zip(before[f], (a, b) => Mixed(a, b, 1 - Fading(f, count - joined, count))).ToArray();
        // Where a strip slips off a leg it does so within a frame or two: evened out, nothing jumps.
        Quaternion Evened(int f, int k)
        {
            var (of, sum) = (last[f % count][k], new Quaternion(0, 0, 0, 0));
            for (int i = -4; i <= 4; i++)
            {
                var q = last[((f + i) % count + count) % count][k];
                float weight = MathF.Exp(-i * i / (2 * slips * slips)) * (of.X * q.X + of.Y * q.Y + of.Z * q.Z + of.W * q.W < 0 ? -1 : 1);
                sum = new(sum.X + q.X * weight, sum.Y + q.Y * weight, sum.Z + q.Z * weight, sum.W + q.W * weight);
            }
            return Unit(sum);
        }
        last = Enumerable.Range(0, frames.Length).Select(f => Enumerable.Range(0, all.Count).Select(k => Evened(Math.Min(f, count), k)).ToArray()).ToArray();
        if (last.Any(turns => turns.Any(q => !float.IsFinite(q.X + q.Y + q.Z + q.W)))) throw Wrong("what hangs on her was led nowhere");
        return last;
    }

    static Hanging RootOf(List<Hanging> all, Hanging h) => h.Above < 0 ? h : RootOf(all, all[h.Above]);

    static Quaternion Mixed(Quaternion a, Quaternion b, float share)
    {
        float sign = a.X * b.X + a.Y * b.Y + a.Z * b.Z + a.W * b.W < 0 ? -1 : 1, left = 1 - share;
        share *= sign;
        return Unit(new Quaternion(a.X * left + b.X * share, a.Y * left + b.Y * share, a.Z * left + b.Z * share, a.W * left + b.W * share));
    }

    // ---- Her wrists ----

    const float widest = 35;                    // degrees that a hand turns about the forearm, to either side of how it is built
    const float evened = 3;                     // frames over which the turn is evened out
    const float upperShare = .24f, lowerShare = .49f;  // how much of it the two bones in the forearm go along, as in all her clips

    // The hands of the one who dances flick over within a quarter of a second, under long sleeves. On bare arms with a wristband that looks as if the wrist went round: so what is wide of it is
    // made narrower and all of it a little slower. A hand stays where it is; only how it is turned about the forearm is changed. The bones lie along x.
    static void CalmWrist(Quaternion[][] turns, int count, Quaternion built, int hand, int upper, int lower)
    {
        static float About(Quaternion q) => 2 * MathF.Atan2(q.X, q.W) * 180 / MathF.PI;
        static float Near(float angle) => angle - 360 * MathF.Round(angle / 360);
        static Quaternion By(float degrees) => new(MathF.Sin(degrees * MathF.PI / 360), 0, 0, MathF.Cos(degrees * MathF.PI / 360));
        var was = turns.Select(t => Near(About(t[hand]) - About(built))).ToArray();
        var narrow = was.Select(x => widest * MathF.Tanh(x / widest)).ToArray();
        for (int f = 0; f < turns.Length; f++)
        {
            float sum = 0, all = 0;
            for (int k = -(int)(3 * evened); k <= 3 * evened; k++)
            {
                float weight = MathF.Exp(-k * k / (2 * evened * evened));
                sum += weight * narrow[((Math.Min(f, count) + k) % count + count) % count];
                all += weight;
            }
            float by = sum / all - was[f];
            turns[f][hand] = Unit(Both(By(by), turns[f][hand]));
            turns[f][upper] = Unit(Both(By(by * upperShare), turns[f][upper]));
            turns[f][lower] = Unit(Both(By(by * lowerShare), turns[f][lower]));
        }
    }
}
