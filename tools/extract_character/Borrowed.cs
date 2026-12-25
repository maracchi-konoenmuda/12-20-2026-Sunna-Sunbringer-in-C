// A dance that the owner chose for somebody whom the game has none for: another character's, carried over onto her (docs/adr/0005-campus-lead-dances-sunnas-dance.md, 0006-sunbringer-and-lindverne-dance-it-too.md).
//
// The game builds all these figures on the same skeleton: the same bones, turned about the same axes. So whatever both have turns on her just as it does in the clip, and nothing is made up. What
// differs is worked out:
//   - Her legs may be longer: then all her steps are as much larger. Her soles are not as thick, or she has heels. Her hips are as high as that makes them, and near the ground each leg is bent
//     so that the ball of her foot is where the other's is, or as much further out: so it neither floats nor slides.
//   - The other's toes are bent up all the time, which is seen on her shoes and not on theirs. Those of who is larger lie flat when the other's foot does, and on the
//     ground when it is down. For that a foot that stands is neither a little above the ground nor in it, as the other's is at times.
//   - Her shoulders and arms are others. Where the hands come near one another, the arms are bent so that they are as near as in the clip, or as much further apart as her hands are larger.
//   - Her hands turn less far about the forearm, and not as fast: on bare arms the flick of the other's hands looks as if the wrist went round (Following.cs).
//   - The other's eyes are shut in a way that does not suit every face: Lindverne shuts hers as in a mood of her own (BorrowedFace.cs).
//   - Sunbringer's two straps are taken off while she dances. The game never does that: the owner chose it.
//   - What the clip moves of the other's hair and clothes has no place on her. How her own hair, skirt and wristbands go along is worked out (Following.cs), and how Sunbringer's long hair lies on her (LongHair.cs).
//     What only another outfit of hers has is left still, and so swings by the game's settings, as it does in nearly all her clips. But Sunbringer's skirt in Moonlit goes as her animators
//     had it in clips of her own, wherever her thighs are much the same (LedByLegs.cs).
//   - The other has no such bones for her chest as Sunbringer and Lindverne. How that goes along by them is worked out; and where an arm is too deep in it, her elbow goes outwards
//     (ChestGoesAlong.cs).
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // Who dances, and what stands in the names of her bones where the other's have nothing; whose dance it is, what they are called here, and which clip; and the clip of a mood of
    // her own that has her eyes shut as they are to be in the dance and in the face that the owner chose, or nothing if they are shut as the other's (BorrowedFace.cs); and the bones that have no size in the dance, so that nothing
    // of what hangs on them is seen, if any: from Sunbringer's on hang the chain and the strap at each of the clasps at her collar, and nothing else. The clasps hang on the ones above.
    static readonly (string Wanted, string Mark, string Whose, string Called, string Clip, string ShutsAsIn, string TakenOff)[] borrowed =
    {
        ("CampusLead", "Cpl", "Summer", "Sunna", "MainCity_Stand_Dancing01_Loop", "", ""),
        ("Sunbringer", "", "Summer", "Sunna", "MainCity_Stand_Dancing01_Loop", "", "^Skn_[LR]_Cape_B_03$"),
        ("Lindverne", "Wis", "Summer", "Sunna", "MainCity_Stand_Dancing01_Loop", "Gal_Happy_Loop", ""),
    };

    const float likePlace = .08f, likeTurn = 25;    // metres, degrees: what lies under her skin and is built no further apart than this is the same thing on both
    const float footDown = .02f, footUp = .12f;     // metres: with its sole so low a foot is where the other's is; from so high on the leg is just as in the clip
    const float lies = .016f, lifted = .032f;       // so low the sole is on the ground, and the toes lie on it; from so high on it is as high as in the clip, and they are bent as there
    const float rests = .1f, rises = .35f;          // metres a second: no faster does a foot that is down go up or down
    const int wide = 5;                             // frames over which her hips come down for a foot
    const float handsMet = .15f, handsApart = .35f; // and so for the hands, by how far they are from one another
    const float atFace = .11f, offFace = .24f;      // and in the dance of three for a hand, by how far its finger is from the middle of the eyes
    const float elbowTogether = .26f;               // radians that an elbow goes out for her chest at most in that: further it is seen that the arm is not where it is in the motion

    static string FigureOf(string wanted, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var figures = index.Keys.Where(k => k.Kind == "Animator" && Regex.IsMatch(k.Name, $"^Avatar_[A-Za-z]+_Size[0-9]+_{Regex.Escape(wanted)}_UI$")).ToList();
        if (figures.Count != 1) throw Wrong($"the game has {(figures.Count == 0 ? "no" : "more than one")} figure in its menus for \"{wanted}\"");
        return figures[0].Name[..^"_UI".Length];
    }

    // Lists it first of all her clips, as her dances are.
    static void AddBorrowed(List<Clip> all, string wanted, Figure figure, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        foreach (var (_, mark, whose, called, rest, _, takenOff) in borrowed.Where(x => x.Wanted == wanted))
        {
            Console.WriteLine($"  {called}'s dance for her, which the game has not. From {called}:");
            var name = FigureOf(whose, index);
            var other = ReadFigure(name, name, bundles, index);
            other.Bones = Tree(other.Top).Where(t => t != other.Top).ToList();  // also what carries nothing on the other, and may on her
            other.Movable.BoneOf = other.Bones.Select((bone, i) => (bone, i)).ToDictionary(x => x.bone, x => x.i);
            var clips = FindClips(bundles, index, name, other.Movable, null, whose, $"{Regex.Escape(rest)}|(?:MainCity|MC)_Idle_Loop");
            var (dance, stands) = (clips.Find(c => c.Rest == rest && c.Frames > 0), clips.Find(c => c.Use == Stand));
            if (dance == null || stands == null) throw Wrong($"{called}'s dance, which she is to have, cannot be read");
            var mood = ShutsBy(wanted, all);
            var moved = MovedIn(all, figure);
            var hangs = new Dictionary<string, Led>();  // the same in all her outfits that have it, as what her own clips key is
            all.Insert(0, new Clip
            {
                Name = dance.Name, Rest = dance.Rest, Plain = $"{called}'s dance (chosen, the game has none for her)", Group = dance.Group, Button = $"{called}'s dance", Use = Dance, Order = dance.Order,
                Frames = dance.Frames, Rate = dance.Rate, Length = dance.Length, GoesRound = dance.GoesRound,
                Made = (_, on, own) => CarriedOrKept(dance, on, hangs, null, dance, () =>  // also if one stretch alone is wanted: in another outfit this is one of the clips by which her skirt and her chest go
                    Carried(dance, stands, other, own, on, mark, mood == null ? null : LidsOf(mood, all, on.Movable), takenOff, moved, hangs, bundles)),
            });
            if (TogetherOf(wanted, other) is { } stretches)
            {
                var longest = stretches.Where(x => x.Dances).MaxBy(x => x.Count).Clip;  // how her toes lie is found from this for all, or what is danced again would not be the same
                var (frames, rate) = (stretches.Sum(x => x.Count), stretches[0].Clip.Rate);
                all.Insert(1, new Clip
                {
                    Name = $"{figure.Name}_{Together}", Rest = Together, Plain = "ReDreaming Angel, together (Kei's motion)", Group = dance.Group, Order = dance.Order,
                    Frames = frames, Rate = rate, Length = (frames - 1) / rate,
                    Made = (_, on, own) => Joined(stretches.Select(one => (one, string.IsNullOrEmpty(onlyStretch) || one.Name == onlyStretch
                        ? OfTheDance(CarriedOrKept(one.Clip, on, one.Hangs, one.Free, longest, () =>
                            Carried(one.Clip, stands, other, own, on, mark, mood == null ? null : LidsOf(mood, all, on.Movable), takenOff, moved, one.Hangs, bundles, one.Free, longest)), one.Clip.Frames)
                        : new())).ToList()),
                });
            }
        }
    }

    // What moves at all in some clip: the place, the turn or the size of which bone.
    static HashSet<(int Moves, string Bone)> MovedIn(List<Clip> clips, Figure figure) => clips.SelectMany(clip => clip.Tracks)
        .Where(t => t.Moves < 3 && Enumerable.Range(t.Numbers, Math.Max(t.Keys.Length - t.Numbers, 0)).Any(i => MathF.Abs(t.Keys[i] - t.Keys[i % t.Numbers]) > 1e-3f))
        .Select(t => (t.Moves, NameOf(figure.Bones[t.Target]))).ToHashSet();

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

    // Which way is up as somebody's toes see it, of each foot, while it is flat on the ground in a clip: on the mean. The feet are given by the bones of the foot and the toes, and by how high the
    // ball is then.
    static Vector3[] FlatToes(Clip clip, Posed pose, (int Foot, int Ball)[] feet, float[] high)
    {
        var sums = new Vector3[feet.Length];
        for (int f = 0; f < clip.Frames; f++)
        {
            pose.Take(clip, f);
            pose.Follow();
            for (int side = 0; side < feet.Length; side++)
            {
                var (foot, ball) = feet[side];
                bool isFlat = pose.At[ball].Y < high[side] + lies && pose.At[foot].Y - pose.At[ball].Y < MathF.Abs(pose.Place[ball].X) + lies;
                if (isFlat) sums[side] += Turned(Back(pose.Round[ball]), up);
            }
        }
        if (sums.Any(x => x.Length() < 1)) throw Wrong("a foot is never flat on the ground in the clip, so how the toes lie then is not to be told");
        return sums.Select(Unit).ToArray();
    }

    // How much each foot is down on the ground in a clip, from 0 to 1 for wholly: it is low, and goes neither up nor down. The feet are given by the bone of the toes.
    static float[][] Down(Clip clip, Posed pose, int[] balls, Vector3[] flat, float[] high, int round)
    {
        var at = new float[balls.Length][];
        for (int side = 0; side < balls.Length; side++) at[side] = new float[clip.Frames];
        for (int f = 0; f < clip.Frames; f++)
        {
            pose.Take(clip, f);
            pose.Follow();
            for (int side = 0; side < balls.Length; side++) at[side][f] = pose.At[balls[side]].Y - Turned(pose.Round[balls[side]], flat[side]).Y * high[side];
        }
        return at.Select(heights =>
        {
            float At(int f) => heights[(f % round + round) % round];
            return Evened(heights.Select((height, f) => Fading(height, lies, lifted) * Fading(MathF.Abs(At(f + 1) - At(f - 1)) * clip.Rate / 2, rests, rises)).ToArray(), round, 3);
        }).ToArray();
    }

    // For a clip that goes round after so many frames: the most there is within a few frames of each, and the mean of those near it.
    static float[] Widest(float[] of, int round, int wide) => of.Select((_, f) => Enumerable.Range(-wide, 2 * wide + 1).Max(k => of[((f + k) % round + round) % round])).ToArray();
    static float[] Evened(float[] of, int round, int wide) => of.Select((_, f) => Enumerable.Range(-wide, 2 * wide + 1)
        .Sum(k => of[((f + k) % round + round) % round] * (1 + MathF.Cos(k * MathF.PI / (wide + 1)))) / (2 * wide + 2)).ToArray();

    // Lays the toes on the ground, by a share, and raises the heel if it is lower than the ball. A foot lies along y, away from the heel.
    static void SetDown(Posed pose, int foot, int ball, Vector3 toesUp, float share)
    {
        if (share <= 0) return;
        void Turn(int bone, Vector3 from, Vector3 to)
        {
            var round = Unit(Both(Mixed(new(0, 0, 0, 1), Between(from, to), share), pose.Round[bone]));
            pose.Turn[bone] = Unit(Both(Back(pose.Round[pose.Parents[bone]]), round));
            pose.Follow();
        }
        var ahead = Turned(pose.Round[foot], new(0, 1, 0));
        if (ahead.Y > 0) Turn(foot, ahead, new(ahead.X, 0, ahead.Z));
        Turn(ball, Turned(pose.Round[ball], toesUp), up);
    }

    // The tracks by which one figure does what the other does in the clip. How each stands says how thick their soles are; her lids are as her own clips have them, if those are given.
    static List<Track> Carried(Clip clip, Clip stands, Figure from, List<Clip> ownClips, Figure to, string mark, Lids lids, string takenOff,
        HashSet<(int Moves, string Bone)> moved, Dictionary<string, Led> hangs, Bundles bundles, float[] free = null, Clip liesAsIn = null)
    {
        var ownStands = ownClips.First(c => c.Use == Stand);
        var (fromParents, toParents) = (ParentsOf(from.Bones), ParentsOf(to.Bones));
        string Called(Transform bone) => Regex.Replace(Regex.Replace(NameOf(bone), "^Bip[0-9]+", "Bip"), $"^(Skn|Ctr)_{(mark == "" ? "(?!)" : mark)}_", "$1_");
        var (names, ownNames) = (from.Bones.Select(Called).ToList(), to.Bones.Select(Called).ToList());
        var (built, ownBuilt) = (new Posed(from, fromParents), new Posed(to, toParents));

        // Which bone of the other's each of hers is; -1 for none. What hangs on her is her own, whatever it is called.
        var (hanging, spots) = HangingOn(to, ownStands, bundles);
        var same = new int[to.Bones.Count];
        for (int i = 0; i < same.Length; i++)
        {
            int j = names.IndexOf(ownNames[i]), parent = toParents[i];
            bool onTheSame = j >= 0 && (parent < 0 ? fromParents[j] < 0 : same[parent] >= 0 && same[parent] == fromParents[j]);
            float apart = j < 0 ? 0 : 2 * MathF.Acos(MathF.Min(MathF.Abs(Both(Back(built.Turn[j]), ownBuilt.Turn[i]).W), 1)) * 180 / MathF.PI;
            bool alike = ownNames[i].StartsWith("Bip") || (built.Place[j < 0 ? 0 : j] - ownBuilt.Place[i]).Length() < likePlace && apart < likeTurn && hanging.All(h => h.Bone != i);
            same[i] = onTheSame && alike ? j : -1;
        }
        int Bone(List<string> all, string name) => all.IndexOf(name) is var at && at >= 0 ? at : throw Wrong($"there is no bone {name}, by which a dance could be carried over");
        int[] Bones(string names) => names.Split(", ").Select(name => Bone(ownNames, name)).ToArray();
        int hips = Bone(ownNames, "Bip");
        var legs = new[] { "L", "R" }.Select(x => Bones($"Bip {x} Thigh, Bip {x} Calf, Bip {x} Foot, Bip {x} Toe0")).ToArray();
        var arms = new[] { "L", "R" }.Select(x => Bones($"Bip {x} UpperArm, Bip {x} Forearm, Bip {x} Hand")).ToArray();
        if (legs.Concat(arms).SelectMany(x => x).Concat(Bones("Bip L Finger2, Bip L Finger21")).Append(hips).Any(i => same[i] < 0)) throw Wrong("the two are not built alike, so a dance cannot be carried over");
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
        // She takes steps as much longer as her legs are, so that they are bent as the other's are. Her hips are so high that this holds over a foot of her own that is flat on the ground.
        float Leg(Posed one, int[] leg) => one.Place[leg[1]].Length() + one.Place[leg[2]].Length();
        float larger = legs.Average(x => Leg(ownBuilt, x) / Leg(built, x.Select(i => same[i]).ToArray()));
        float Palm(Posed one, int knuckle, int finger) => one.Place[knuckle].Length() + one.Place[finger].Length();
        var middleFinger = Bones("Bip L Finger2, Bip L Finger21");
        float largerHands = Palm(ownBuilt, middleFinger[0], middleFinger[1]) / Palm(built, same[middleFinger[0]], same[middleFinger[1]]);
        bool asLarge = MathF.Abs(larger - 1) < .01f;  // then she is let down by what her soles are thinner, and no more
        float Ankle(Posed one, int ball) => asLarge ? 0 : MathF.Abs(one.Place[ball].X);  // over the ball of the foot: that is how a foot lies in every figure
        float higher = legs.Select((x, side) => own[side].High + Ankle(ownBuilt, x[3]) - (theirs[side].High + Ankle(built, same[x[3]])) * larger).Average();

        // Who is as large is left as the owner approved her. On the others the toes lie flat when that foot of the other's does: which way is up as the toes see it then. The other's are bent up even so.
        // Hers are flat as she was built. One foot of hers may have sunk in a little as she stands; the other says how high the ball is.
        Vector3[] flat = null;
        if (!asLarge)
        {
            flat = FlatToes(liesAsIn ?? clip, new Posed(from, fromParents), legs.Select(x => (same[x[2]], same[x[3]])).ToArray(), theirs.Select(x => x.High).ToArray());
            ownBuilt.Follow();
            own = own.Select((_, side) => (own.Max(x => x.High), Turned(Back(ownBuilt.Round[legs[side][3]]), up))).ToArray();
        }

        int round = Math.Min(clip.Frames - 1, (int)MathF.Round(clip.Length * clip.Rate));  // the frame at which it begins again
        var down = asLarge ? null : Down(clip, new Posed(from, fromParents), legs.Select(x => same[x[3]]).ToArray(), flat, theirs.Select(x => x.High).ToArray(), round);
        var frames = new (Vector3[] Place, Quaternion[] Turn, Vector3[] Size)[clip.Frames];
        var chests = ChestsOf(to, toParents, ownClips, ownStands);
        var (they, she) = (new Posed(from, fromParents), new Posed(to, toParents));
        // Where a leg is straight and that foot still is a little above the ground, her hips have to come down for it to get there. The first time round says how far.
        var tooShort = new float[clip.Frames];
        var lower = new float[clip.Frames];
        for (int time = asLarge ? 1 : 0; time < 2; time++, lower = Evened(Widest(tooShort, round, wide), round, wide))
        for (int f = 0; f < clip.Frames; f++)
        {
            they.Take(clip, f);
            they.Follow();
            for (int i = 0; i < same.Length; i++)
            {
                if (same[i] is var j && j < 0) continue;
                // The bones of the body are laid along themselves on both, so they turn alike; how long they are is her own. The rest, such as her eyes and what rounds her knees, goes as far from
                // how it was built; but what no clip of her own moves stays still.
                bool body = ownNames[i].StartsWith("Bip");
                if (chests.Any(c => c.Parent == i)) continue;  // her chest goes by the bones that hang on this one, and it turns only for an upper arm (ChestGoesAlong.cs)
                bool Moved(int moves) => moved.Contains((moves, NameOf(to.Bones[i])));
                if (body || Moved(1)) she.Turn[i] = body ? they.Turn[j] : Unit(Both(Both(they.Turn[j], Back(built.Turn[j])), ownBuilt.Turn[i]));
                if (!body && Moved(0)) she.Place[i] = ownBuilt.Place[i] + (they.Place[j] - built.Place[j]) * larger;
                if (!body && Moved(2)) she.Size[i] = new(ownBuilt.Size[i].X * they.Size[j].X / built.Size[j].X, ownBuilt.Size[i].Y * they.Size[j].Y / built.Size[j].Y, ownBuilt.Size[i].Z * they.Size[j].Z / built.Size[j].Z);
            }
            she.Place[hips] = they.Place[same[hips]] * larger + up * (higher - lower[f]);
            if (!asLarge) foreach (var (leg, side) in legs.Select((x, side) => (x, side))) she.Turn[leg[3]] = Unit(Both(she.Turn[leg[3]], Between(own[side].Up, flat[side])));
            she.Follow();
            for (int side = 0; side < 2; side++)
            {
                var (thigh, calf, foot, ball) = (legs[side][0], legs[side][1], legs[side][2], legs[side][3]);
                var sole = they.At[same[ball]] - Turned(they.Round[same[ball]], theirs[side].Up) * theirs[side].High;
                if (!asLarge)
                {
                    sole.Y = they.At[same[ball]].Y - Turned(they.Round[same[ball]], flat[side]).Y * theirs[side].High;
                    SetDown(she, foot, ball, own[side].Up, down[side][f]);
                    sole.Y *= 1 - down[side][f];
                }
                var ankle = sole * larger + Turned(she.Round[ball], own[side].Up) * own[side].High + she.At[foot] - she.At[ball];
                float near = Fading(sole.Y, footDown, footUp);
                if (near <= 0) continue;
                var aim = she.At[foot] + (ankle - she.At[foot]) * near;
                she.Bend(thigh, calf, foot, aim);
                if (time == 0 && !asLarge) tooShort[f] = MathF.Max(tooShort[f], (aim - she.At[foot]).Length() * MathF.Pow(down[side][f], 6));
            }
            var hands = arms.Select(x => they.At[same[x[2]]]).ToArray();
            float met = Fading((hands[0] - hands[1]).Length(), handsMet, handsApart);
            // Where they meet is as with the other for who is as large, and else a matter of her own arms; how far apart they are goes by how large her hands are.
            var (theirMiddle, middle) = ((hands[0] + hands[1]) * .5f, (she.At[arms[0][2]] + she.At[arms[1][2]]) * .5f);
            if (asLarge) middle = theirMiddle * larger + up * higher;
            var between = hands.Select(hand => middle + (hand - theirMiddle) * largerHands).ToArray();
            for (int side = 0; side < 2 && met > 0; side++)
                she.Bend(arms[side][0], arms[side][1], arms[side][2], she.At[arms[side][2]] + (between[side] - she.At[arms[side][2]]) * met);
            if (free != null) HandsAtHerFace(they, she, arms, same, free[f]);
            frames[f] = ((Vector3[])she.Place.Clone(), (Quaternion[])she.Turn.Clone(), (Vector3[])she.Size.Clone());
        }

        foreach (var x in new[] { "L", "R" })
        {
            var wrist = Bones($"Bip {x} Hand, Skn_{x}_ForeArm_Twist02, Skn_{x}_ForeArm_Twist03");
            CalmWrist(frames.Select(f => f.Turn).ToArray(), round, ownBuilt.Turn[wrist[0]], wrist[0], wrist[1], wrist[2], free);
        }
        if (chests.Count > 0)
            ChestGoesAlong(chests, BodyFor(to, new Posed(to, toParents), chests, legs), to, toParents, frames, arms, new[] { "L", "R" }.Select(x => Bones($"Skn_{x}_ForeArm_Twist02, Skn_{x}_ForeArm_Twist03")).ToArray(), round, clip.Rate, free == null ? elbowFurthest : elbowTogether);
        // What an outfit alone has, as Moonlit Sunbringer's skirt, is worked out for that one. What of it hangs on something that goes along already swings from there, as the tips of Lindverne's tails.
        var alone = hanging.Where(h => follows[h.Kind].Lies != Lies.OnHer && !hangs.ContainsKey(ownNames[RootOf(h).Bone])).ToList();
        if (alone.Count > 0)
        {
            var body = frames.Select(f =>
            {
                (she.Place, she.Turn) = (f.Place, f.Turn);
                she.Follow();
                return ((Vector3[])she.At.Clone(), (Quaternion[])she.Round.Clone());
            }).ToArray();
            var led = LedByLegs(alone.Where(h => follows[h.Kind].Lies == Lies.Tight).Select(h => h.Bone).ToList(), ownClips, to, toParents, legs.Select(x => x[0]).ToArray(), frames.Select(f => legs.Select(x => f.Turn[x[0]]).ToArray()).ToArray(), round);
            foreach (var h in alone) h.Led = led.GetValueOrDefault(h.Bone);
            var turns = Following(alone, spots.Where(s => alone.Contains(s.Of)).ToList(), body, round, clip.Rate, once: free != null);
            for (int k = 0; k < alone.Count; k++) hangs[ownNames[alone[k].Bone]] = new(PlacesOf(alone[k], alone, turns), turns.Select(t => t[k]).ToArray(), alone[k].Led?.Size);
        }
        // Her long hair lies on all of that.
        var hair = hanging.Where(h => follows[h.Kind].Lies == Lies.OnHer).ToList();
        if (hair.Count > 0 && !(free != null && Environment.GetEnvironmentVariable("TOGETHER_DRAFT") == "1"))  // a draft leaves out what takes longest
        {
            foreach (var h in hair) hangs.Remove(ownNames[h.Bone]);
            var all = Enumerable.Range(0, clip.Frames).Select(f =>
            {
                (she.Place, she.Turn, she.Size) = ((Vector3[])frames[f].Place.Clone(), (Quaternion[])frames[f].Turn.Clone(), (Vector3[])frames[f].Size.Clone());
                for (int i = 0; i < same.Length; i++)
                    if (hangs.TryGetValue(ownNames[i], out var its)) (she.Place[i], she.Turn[i], she.Size[i]) = (its.Place[Math.Min(f, its.Place.Length - 1)], its.Turn[f], its.Size == null ? she.Size[i] : its.Size[f]);
                she.Follow();
                return ((Vector3[])she.At.Clone(), (Quaternion[])she.Round.Clone(), she.Size);
            }).ToArray();
            var turns = HairOnHer(hair, to, toParents, all, round, clip.Rate, free != null);
            for (int k = 0; k < hair.Count; k++) hangs[ownNames[hair[k].Bone]] = new(PlacesOf(hair[k], hair, turns), turns.Select(t => t[k]).ToArray(), null);
        }

        var tracks = new List<Track>();
        // A hand that the other has at her face, before her mouth or at her brow, is at the same spot of hers: her neck and her head are of another size.
        void HandsAtHerFace(Posed they, Posed she, int[][] arms, int[] same, float share)
        {
            var (eyes, knuckles) = (Bones("Skn_L_Eye, Skn_R_Eye"), Bones("Bip L Finger21, Bip R Finger21"));
            int head = Bone(ownNames, "Bip Head");
            Vector3 Eyes(Posed one, Func<int, int> of) => (one.At[of(eyes[0])] + one.At[of(eyes[1])]) * .5f;
            var (theirs, hers) = (Eyes(they, i => Bone(names, ownNames[i])), Eyes(she, i => i));
            float largerHead = (hers - she.At[head]).Length() / (theirs - they.At[same[head]]).Length();
            for (int side = 0; side < 2; side++)
            {
                var (hand, knuckle) = (arms[side][2], knuckles[side]);
                var off = they.At[same[knuckle]] - theirs;
                float near = Fading(off.Length(), atFace, offFace) * share;
                if (near > 0) she.Bend(arms[side][0], arms[side][1], hand, she.At[hand] + (hers + off * largerHead - she.At[knuckle]) * near);
            }
        }

        void Add(int moves, int target, int numbers, Func<int, float[]> key)
        {
            var keys = Enumerable.Range(0, clip.Frames).Select(key).ToList();
            if (keys.All(k => k.Zip(keys[0]).All(x => MathF.Abs(x.First - x.Second) < 1e-6f))) keys = keys.Take(1).ToList();  // what stays still has one: so what hangs there swings
            tracks.Add(new(moves, target, numbers, keys.SelectMany(k => k).ToArray()));
        }
        foreach (int i in Enumerable.Range(0, same.Length).Where(i => same[i] >= 0 || chests.Any(c => c.Bones.Contains(i))))
        {
            Add(0, i, 3, f => new[] { frames[f].Place[i].X, frames[f].Place[i].Y, frames[f].Place[i].Z });
            Add(1, i, 4, f => new[] { frames[f].Turn[i].X, frames[f].Turn[i].Y, frames[f].Turn[i].Z, frames[f].Turn[i].W });
            Add(2, i, 3, f => new[] { frames[f].Size[i].X, frames[f].Size[i].Y, frames[f].Size[i].Z });
        }

        for (int i = 0; i < same.Length; i++)
        {
            if (!hangs.TryGetValue(ownNames[i], out var its)) continue;
            Add(0, i, 3, f => its.Place[Math.Min(f, its.Place.Length - 1)] is var p ? new[] { p.X, p.Y, p.Z } : null);
            Add(1, i, 4, f => new[] { its.Turn[f].X, its.Turn[f].Y, its.Turn[f].Z, its.Turn[f].W });
            if (its.Size != null) Add(2, i, 3, f => new[] { its.Size[f].X, its.Size[f].Y, its.Size[f].Z });
        }

        // What hangs on these goes with them. An outfit that has none of it has not the bones either.
        for (int i = 0; i < same.Length && takenOff != ""; i++)
            if (Regex.IsMatch(NameOf(to.Bones[i]), takenOff))
            {
                tracks.RemoveAll(t => t.Moves == 2 && t.Target == i);
                Add(2, i, 3, _ => new float[3]);
            }

        // The face has the same shapes, by their names.
        var missing = new List<string>();
        var face = new List<Track>();
        foreach (var track in clip.Tracks.Where(t => t.Moves == 3))
        {
            int shape = to.Shapes.FindIndex(s => s.Name == from.Shapes[track.Target].Name);
            if (shape >= 0) face.Add(track with { Target = shape });
            else if (track.Keys.Max() > .02f) missing.Add(from.Shapes[track.Target].Name);
        }
        tracks.AddRange(lids == null ? face : ShutAsIn(lids, face, to.Shapes, clip.Frames, clip.Rate));
        tracks.AddRange(clip.Tracks.Where(t => t.Moves > 3));

        Console.WriteLine($"  carried over onto {to.Name}: {same.Count(j => j >= 0)} of {same.Length} bones, {tracks.Count(t => t.Moves == 3)} shapes, {ownNames.Count(hangs.ContainsKey)} bones of hers go along, {larger:0.000} times as large, hips {higher * 100:0.0} cm higher than that" +
            $"{(missing.Count == 0 ? "" : $"; her face has not {string.Join(", ", missing)}")}");
        return tracks;
    }
}
