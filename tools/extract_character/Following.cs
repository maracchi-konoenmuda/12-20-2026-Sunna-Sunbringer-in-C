// How her hair, skirt and wristbands go along with a dance that was carried over onto her (Borrowed.cs).
//
// In the clips that the game made for her, its animators moved all of that by hand. Its settings for what swings (Cloths.cs) are laid on top of it, and so are stiff: left to them alone, her
// skirt goes 3 to 5 degrees to and fro in a dance, and looks like cardboard. Nobody moved them by hand for a dance that is not hers. So it is worked out here and written down as keys.
//
// Each bone is drawn back to how it hangs as she stands, by the game's own clip of that, and lags behind, swings on and hangs down as she leans. How softly was found by letting it follow her
// in clips of her own, and holding how far it went against the animators' keys: walking 5 degrees (6 by hand), running 18 (19), turning back 24 (23) for Campus Lead's skirt.
// The petals at her wrists are softer than fits best: when she only walks her animators had them go 26 degrees, and what follows her arm so gently goes no further than 14.
// It keeps out of the bodies that the settings name, her thighs among them: not only at its joints, but all along each strip, and for a skirt also between one strip and the next. Where it
// lies inside one as she stands, it may lie as deep: pushed all the way out of the one round her chest, the back of her skirt stood off her in a bump from beginning to end.
// Sunbringer's skirt in Moonlit is short and tight, and her thighs carry it: where it is drawn to is taken from her own clips (LedByLegs.cs), and only what is on top of that is worked out here.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // What a thing is like. A strand is short: each piece goes on from the one above, and only its ends keep out of the bodies, but not out of her arms, which go by too fast. Of what is long each
    // piece is drawn to how all of it hangs, or it would fly up in a turn and stay there, and it keeps out all along. The strips of a skirt lie side by side all round her: they keep out between
    // one and the next as well. If it is tight they are lifted by what they lie on, and each stays about as far from the next as her animators had it. Sunbringer's long hair is long as well, but lies on her skin,
    // her clothes and her cape as they are drawn, and its ends are softer (LongHair.cs).
    enum Lies { Strand, Long, Ring, Tight, OnHer }

    // Of which settings; how fast it is drawn back (1/s) and how much of its swinging on is taken, how much the air holds it (1/s), how it is drawn down as she leans (m/s2); how it lies, and how
    // far it keeps off a body, beyond what the settings say (m). What none of these names is left to swing by its settings: it is small, or her animators hardly moved it,
    // or it is wedged in, as the straps at Sunbringer's chest are between that and her cape: those are not seen in the dance (Borrowed.cs).
    static readonly (string Settings, float Drawn, float Calmed, float Air, float Down, Lies Lies, float Off)[] follows =
    {
        ("^CampusLead_Skirt$", 15, .95f, .3f, 21, Lies.Ring, .012f),
        ("^CampusLead_Wristband", 25, .45f, .5f, 14, Lies.Strand, 0),
        ("^CampusLead_Hair[FLRTB]", 32, .95f, 1.4f, 21, Lies.Strand, 0),
        ("^Sunbringer_Cope$", 13, .7f, .7f, 21, Lies.Long, .01f),
        ("^Sunbringer_Cope2$", 9, .55f, .6f, 14, Lies.Long, .01f),
        ("^Sunbringer_(StringB2?|CopeString)$", 16, .75f, 1.5f, 22, Lies.Long, 0),
        ("^Sunbringer_CopeF$", 28, .65f, 2.7f, 25, Lies.Strand, 0),
        ("^Sunbringer(Moonlit)?_HairB$", 12.3f, .38f, .4f, 10, Lies.OnHer, .012f),
        ("^Sunbringer(Moonlit)?_HairB2$", 20.910002f, .8f, .4f, 10, Lies.OnHer, .012f),
        ("^Sunbringer_(Hair(F|Side|Side3)|Ear)$", 32, .95f, 1.4f, 21, Lies.Strand, 0),
        ("^Sunbringer_(Collar|LegStar)$", 28, .95f, 1.7f, 19, Lies.Strand, 0),
        ("^SunbringerMoonlit_Skirt$", 16, .85f, .8f, 22, Lies.Tight, .012f),
        ("^Lindverne_Skirt$", 16, .85f, .8f, 22, Lies.Ring, .012f),
        ("^Lindverne_HairD$", 15, .6f, .6f, 24, Lies.Long, 0),
        ("^Lindverne_HairU$", 13, .75f, 1.5f, 14, Lies.Long, 0),
        ("^Lindverne_Hair(F|T|SideIn|SideOut)$", 30, .95f, 1.5f, 21, Lies.Strand, 0),
        ("^Lindverne_(Flower|FootBow|SkirtFlower)$", 23, .9f, 1.3f, 21, Lies.Strand, 0),
        ("^Lindverne_Ribbon$", 13, .7f, 1.2f, 18, Lies.Long, .01f),  // the long ends of the bow at her back, which have no settings in the game
    };
    // Bones that the settings do not name, though her animators moved them by hand as they did those round them: which, by which of the settings above they go along, and out of whose bodies they
    // keep, if any.
    static readonly (string Bone, string Settings, string Bodies)[] unnamed =
    {
        ("_Cpl_F_Hair[CD]_01$", "^CampusLead_Hair[FLRTB]", ""),
        ("_Wis_(F_HairA_(07|08|10|11)|F_HairB_01|U[LR]_Hair_01)$", "^Lindverne_Hair(F|T|SideIn|SideOut)$", ""),
        ("_Wis_[LR]_Skirt_A_04$", "^Lindverne_(Flower|FootBow|SkirtFlower)$", ""),
        ("_Wis_(B_String|[LR]_String_C)_[0-9]+$", "^Lindverne_Ribbon$", "Lindverne_Skirt"),
    };
    // What lies on another, and is pushed off her as that is: the belt over the front of Sunbringer's skirt in Moonlit. Its loose end swings by the game's settings, as in her own clips.
    static readonly (string Bone, string With)[] turnsWith = { ("Skn_F_Mot_Skirt_A_01", "Skn_F_Mot_Skirt_01") };
    const float unnamedLength = .05f, unnamedFurthest = 1;  // metres, radians: as the ends of those round them; all of them lie along x, away from where they hang
    const float tightFurthest = 1;      // radians: the settings let a tight skirt go 20 degrees from where her animators have it; but here a thigh may be lifted as in none of their clips
    const float tied = .1f;             // the share by which two strips of a tight skirt get back to being as far apart as they are drawn to be, as the game's own settings have it (HSpring)
    const int stepsAFrame = 4, times = 8, rounds = 3;  // it goes round so often until each round is like the one before; the last is written
    const float slips = 1.5f, slipsLong = 3;           // frames over which what slips is evened out; and so for what is long, which her arms brush against
    const int joined = 18;                             // over so many frames the end is led to where the round began

    sealed class Hanging
    {
        public int Bone, Parent, Depth, Strip, Kind;
        public Hanging Above;                        // the piece that it hangs on, if that hangs as well
        public bool GoesOn;                          // it begins at the end of that one, and does not branch off
        public Vector3 Place, Tip, At, Speed, Goal;  // where it hangs on its parent, and its end as it sees it; that on the stage, and where it is drawn to
        public Quaternion Rest, Round, Held, Leans;  // how it is turned as she stands; how it is on the stage, and how it would be if nothing swung; how its parent is as she stands
        public float Length, Thick, Furthest;
        public float Drawn, Weight;                  // how fast it is drawn back; and how it sinks if its end is higher than it is drawn to be (m/s2), for what lies on her (LongHair.cs)
        public float Elastic;                        // the game's own number for how much it goes back to the pose
        public Vector3 Outwards, Hinge;              // for a tight skirt: which way is away from the middle of her, and the line about which it is lifted that way; as its parent sees them
        public Hanging With;                         // the one that it lies on, if it is pushed off her only as that is
        public Led Led;                              // where it is drawn to at each frame, if that is not as she stands (LedByLegs.cs)
        public Vector3 Whole;                        // where its end is if it is as large as it was built
        public List<(int Bone, Vector3 A, float ThickA, Vector3 B, float ThickB)> Bodies;
        public Hanging Copy() => (Hanging)MemberwiseClone();
    }

    // What hangs on the figure by those settings: each bone after what it hangs on.
    static (List<Hanging> All, List<Spot> Spots) HangingOn(Figure figure, Clip stands, Bundles bundles)
    {
        int BoneOf(string name) => figure.Bones.FindIndex(b => NameOf(b) == name);
        var parents = ParentsOf(figure.Bones);
        var pose = StandingIn(figure, parents, stands);

        var found = new List<Hanging>();
        int strips = 0;
        // Those that hang on what others move come after them.
        var cloths = new List<(int Kind, Cloth Cloth)>();
        var texts = new[] { figure.InTown == null ? null : Object(figure.InTown).m_Transform, figure.Top }.Where(t => t != null).SelectMany(t => SettingsOf(bundles, t));
        foreach (var text in texts.Where(text => text.m_Name.EndsWith(".cloth")))
        {
            int kind = Array.FindIndex(follows, x => Regex.IsMatch(text.m_Name.Replace(".cloth", "").Replace("_UI", ""), x.Settings));
            if (kind < 0) continue;
            var one = ReadCloth(text);
            if (one.Points.All(p => BoneOf(p.Bone) >= 0) && !cloths.Any(c => c.Cloth.Points.Any(p => !p.IsEnd && one.Points.Any(q => !q.IsEnd && q.Bone == p.Bone)))) cloths.Add((kind, one));
        }
        foreach (var (named, settings, whose) in unnamed)
        {
            // Written as the settings would have them: each bone hangs from the one it hangs on, and the last ones have an end.
            var bones = Enumerable.Range(0, figure.Bones.Count).Where(i => Regex.IsMatch(NameOf(figure.Bones[i]), named) && !cloths.Any(c => c.Cloth.Points.Any(p => !p.IsEnd && BoneOf(p.Bone) == i))).ToList();
            if (bones.Count == 0) continue;
            var one = new Cloth { Name = named, Bodies = cloths.Where(c => c.Cloth.Name.StartsWith(whose) && whose != "").SelectMany(c => c.Cloth.Bodies).ToList() };
            one.Points.AddRange(bones.Select(i => new ClothPoint { Bone = NameOf(figure.Bones[i]), HangsFrom = bones.IndexOf(parents[i]), Furthest = unnamedFurthest }));
            one.Points.AddRange(bones.Where(i => !bones.Any(other => parents[other] == i))
                .Select(i => new ClothPoint { Bone = NameOf(figure.Bones[i]), IsEnd = true, HangsFrom = bones.IndexOf(i), End = new[] { -unnamedLength, 0, 0 }, Furthest = unnamedFurthest }).ToList());
            cloths.Add((Array.FindIndex(follows, x => x.Settings == settings), one));
        }
        bool Moves(Cloth cloth, int bone) => bone >= 0 && (cloth.Points.Any(p => !p.IsEnd && BoneOf(p.Bone) == bone) || Moves(cloth, parents[bone]));
        while (cloths.Count > 0)
        {
            int first = cloths.FindIndex(c => !cloths.Any(other => other != c && c.Cloth.Points.Any(p => p.HangsFrom < 0 && Moves(other.Cloth, parents[BoneOf(p.Bone)]))));
            if (first < 0) throw Wrong("what hangs on her hangs on itself");
            var (kind, cloth) = cloths[first];
            cloths.RemoveAt(first);
            var bodies = cloth.Bodies.Where(b => BoneOf(b.Bone) >= 0 && !(follows[kind].Lies == Lies.Strand && Regex.IsMatch(b.Bone, "UpperArm|Forearm|Hand"))).Select(b => (BoneOf(b.Bone), new Vector3(b.Ends[0], b.Ends[1], b.Ends[2]), b.Ends[3], new Vector3(b.Ends[4], b.Ends[5], b.Ends[6]), b.Ends[7])).ToList();
            var of = new Dictionary<int, int>();  // by the number of a point in the settings: which of those found its bone is
            for (int i = 0; i < cloth.Points.Count; i++)
            {
                int next = cloth.Points.FindIndex(p => p.HangsFrom == i);
                if (cloth.Points[i].IsEnd || next < 0) continue;
                var (point, end, bone) = (cloth.Points[i], cloth.Points[next], BoneOf(cloth.Points[i].Bone));
                var above = found.Find(h => h.Bone == parents[bone]);
                bool within = point.HangsFrom >= 0;
                var tip = end.IsEnd ? new Vector3(end.End[0], end.End[1], end.End[2]) : pose.Place[BoneOf(end.Bone)];
                if (!end.IsEnd && parents[BoneOf(end.Bone)] != bone || within && (above == null || above != found[of[point.HangsFrom]])) throw Wrong($"{cloth.Name}: its bones do not hang from one another");
                of[i] = found.Count;
                found.Add(new()
                {
                    Bone = bone, Parent = parents[bone], Above = above, GoesOn = within && (above.Tip - pose.Place[bone]).Length() < 1e-4f, Depth = within ? above.Depth + 1 : 0, Strip = within ? above.Strip : strips++, Kind = kind,
                    Place = pose.Place[bone], Tip = tip, Whole = tip, Rest = pose.Turn[bone], Leans = parents[bone] < 0 ? new(0, 0, 0, 1) : pose.Round[parents[bone]], At = pose.At[bone] + Turned(pose.Round[bone], tip),
                    Length = tip.Length(), Thick = end.Radius, Furthest = follows[kind].Lies == Lies.Tight ? tightFurthest : end.Furthest, Bodies = bodies,
                    Drawn = follows[kind].Drawn, Elastic = end.ToPose,
                });
            }
        }
        foreach (var h in found.Where(h => follows[h.Kind].Lies == Lies.Tight))
        {
            var (away, sees) = (pose.At[h.Bone] - pose.At[RootOf(h).Parent], Back(pose.Round[h.Parent]));
            (h.Outwards, h.Hinge) = (Turned(sees, Unit(new Vector3(away.X, 0, away.Z))), Turned(sees, Unit(Cross(Turned(pose.Round[h.Bone], h.Tip), new(away.X, 0, away.Z)))));
        }
        foreach (var (name, other) in turnsWith)
            if (BoneOf(name) is var bone && found.Find(h => h.Bone == BoneOf(other)) is { } with && bone >= 0)
                found.Add(new()
                {
                    With = with, Bone = bone, Parent = parents[bone], Kind = with.Kind, Strip = strips++, Place = pose.Place[bone], Tip = new(-unnamedLength, 0, 0), Whole = new(-unnamedLength, 0, 0), Length = unnamedLength, Rest = pose.Turn[bone],
                    Leans = with.Leans, At = pose.At[bone], Bodies = new(),
                });
        return (found, SpotsOf(found, pose.At, pose.Round));
    }

    // Which strips of a skirt lie side by side, all round her: by where they hang as she stands.
    static List<(Hanging A, Hanging B)> SideBySide(List<Hanging> all, int kind)
    {
        var strips = all.Where(h => h.Kind == kind && h.With == null).GroupBy(h => h.Strip).Select(g => g.OrderBy(h => h.Depth).ToList()).ToList();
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
        public float Down;   // for a tight skirt: how far down its strips it is, as a share of their length; else 0
        public float Floor;  // how low it may come: as low as when she stands, if that is lower than its own thickness
    }

    static List<Spot> SpotsOf(List<Hanging> all, Vector3[] at, Quaternion[] round)
    {
        var spots = new List<Spot>();
        void Add(Hanging of, params (Hanging, float)[] ends) => spots.Add(new() { Of = of, Ends = ends, Deep = new float[of.Bodies.Count] });
        foreach (var h in all.Where(h => follows[h.Kind].Lies is not (Lies.Tight or Lies.OnHer)))
        {
            Add(h, (h, 1));
            if (follows[h.Kind].Lies == Lies.Strand) continue;
            foreach (float part in new[] { .33f, .67f })
                if (h.GoesOn) Add(h, (h, part), (h.Above, 1 - part));
                else Add(h, (h, part));
        }
        foreach (var (a, b) in Enumerable.Range(0, follows.Length).Where(k => follows[k].Lies == Lies.Ring).SelectMany(k => SideBySide(all, k)))
            foreach (float part in new[] { .25f, .5f, .75f })
            {
                Add(a, (a, part), (b, 1 - part));
                if (a.GoesOn && b.GoesOn) Add(a, (a, part / 2), (b, (1 - part) / 2), (a.Above, part / 2), (b.Above, (1 - part) / 2));
            }
        foreach (float down in new[] { .5f, 1 })
        {
            foreach (var h in all.Where(h => follows[h.Kind].Lies == Lies.Tight && h.With == null)) spots.Add(new() { Of = h, Ends = new[] { (h, 1f) }, Deep = new float[h.Bodies.Count], Down = down });
            foreach (var (a, b) in Enumerable.Range(0, follows.Length).Where(k => follows[k].Lies == Lies.Tight).SelectMany(k => SideBySide(all, k)))
                foreach (float part in new[] { .25f, .5f, .75f })
                    spots.Add(new() { Of = a, Ends = new[] { (a, 1 - part), (b, part) }, Deep = new float[a.Bodies.Count], Down = down });
        }
        foreach (var spot in spots) KeepOut(spot, at, round, true);
        return spots;
    }

    // Moves a spot that is too deep inside a body out of it; or, as she stands, notes how deep it is.
    static void KeepOut(Spot spot, Vector3[] at, Quaternion[] round, bool stands)
    {
        if (spot.Down > 0)
        {
            LiftOff(spot, at, round, stands);
            return;
        }
        var (of, ends, off) = (spot.Of, spot.Ends, follows[spot.Of.Kind].Off);
        float height = ends.Sum(x => x.End.At.Y * x.Share) + (1 - ends.Sum(x => x.Share) is var rest && rest > 1e-4f ? Hangs(ends[0].End, at, round).Y * rest : 0);
        if (stands) spot.Floor = MathF.Min(height, of.Thick + .01f);
        else if (height < spot.Floor)
            foreach (var (end, share) in ends) end.At += up * ((spot.Floor - height) * share / MathF.Max(ends.Sum(x => x.Share * x.Share), .15f));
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

    // The same for a tight skirt. It is lifted off about where it hangs, as a hinged flap would be, and not pushed straight away from the middle of the thigh: from there a strip at the front of her,
    // between both, would slip off to one side.
    static void LiftOff(Spot spot, Vector3[] at, Quaternion[] round, bool stands)
    {
        var (of, ends) = (spot.Of, spot.Ends);
        for (int i = 0; i < of.Bodies.Count; i++)
        {
            var (bone, a, thickA, b, thickB) = of.Bodies[i];
            var (from, to) = (at[bone] + Turned(round[bone], a), at[bone] + Turned(round[bone], b));
            var (place, together, line) = (new Vector3(0, 0, 0), new Vector3(0, 0, 0), to - from);
            var lifts = new Vector3[ends.Length];
            for (int k = 0; k < ends.Length; k++)
            {
                var (end, share) = ends[k];
                var begins = Hangs(end, at, round);
                lifts[k] = Unit(Cross(Turned(round[end.Parent], end.Hinge), end.At - begins)) * share;
                place += (begins + (end.At - begins) * spot.Down) * share;
                together += lifts[k] * (share * spot.Down);
            }
            float along = Dot(line, line) < 1e-10f ? 0 : Math.Clamp(Dot(place - from, line) / Dot(line, line), 0, 1);
            var way = place - (from + line * along);
            float far = way.Length(), need = thickA + (thickB - thickA) * along + of.Thick + follows[of.Kind].Off - spot.Deep[i];
            if (stands) spot.Deep[i] = MathF.Max(need - far, 0);
            if (stands || far >= need) continue;
            if (along > 0 && along < 1) together -= line * (Dot(together, line) / Dot(line, line));
            float p = Dot(together, together), q = Dot(way, together);
            if (p < .02f) continue;
            float by = MathF.Min((-q + MathF.Sqrt(q * q - p * (far * far - need * need))) / p, .05f);  // so far along that way it is as far off as it has to be
            for (int k = 0; k < ends.Length; k++) ends[k].End.At += lifts[k] * by;
        }
    }

    // Where a bone begins: on what it hangs on, which is where it was put if that hangs as well.
    static Vector3 Hangs(Hanging h, Vector3[] at, Quaternion[] round) => at[h.Parent] + Turned(round[h.Parent], h.Place);

    // How a bone is drawn to be turned on the stage. A strip of a skirt goes to how all of it hangs, by the game's settings: not on in the line of the piece above, or it stands out like a board
    // where her hips push that one out. A lock of hair does go on from the one above.
    static Quaternion Drawn(Hanging h, Quaternion[] round)
    {
        h.Held = Unit(Both(h.Above?.Held ?? round[h.Parent], h.Rest));
        return follows[h.Kind].Lies != Lies.Strand ? h.Held : Unit(Both(round[h.Parent], h.Rest));
    }

    // From where a bone is turned to where its end is, the shortest way. A piece of what lies on her goes on from the one above, for it may turn far; else it is from how it is drawn to be.
    static Quaternion TurnsFrom(Hanging h, Quaternion rest, Quaternion[] round) => follows[h.Kind].Lies == Lies.OnHer ? Unit(Both(round[h.Parent], h.Rest)) : rest;

    // Turns each bone to where its end was moved to, and has it end as far away as it is long.
    static void Straighten(List<Hanging> all, Vector3[] at, Quaternion[] round, bool goals)
    {
        foreach (var h in all)
        {
            var begins = Hangs(h, at, round);
            var rest = Drawn(h, round);
            if (h.With != null)
            {
                h.Round = Unit(Both(Both(h.With.Round, Back(h.With.Held)), rest));
                h.At = begins + Turned(h.Round, h.Tip);
                (at[h.Bone], round[h.Bone]) = (begins, h.Round);
                continue;
            }
            var (wanted, now) = (Turned(rest, h.Tip), h.At - begins);
            if (goals) h.Goal = begins + wanted;
            now = now.Length() < 1e-6f ? wanted : now;
            rest = TurnsFrom(h, rest, round);
            wanted = Turned(rest, h.Tip);
            float off = MathF.Acos(Math.Clamp(Dot(Unit(wanted), Unit(now)), -1, 1));
            var by = Between(wanted, now);
            if (off > h.Furthest)  // not further than the settings have it
            {
                var axis = Unit(Cross(wanted, now));
                by = new(axis.X * MathF.Sin(h.Furthest / 2), axis.Y * MathF.Sin(h.Furthest / 2), axis.Z * MathF.Sin(h.Furthest / 2), MathF.Cos(h.Furthest / 2));
            }
            h.Round = Unit(Both(by, rest));
            h.At = begins + Turned(h.Round, h.Tip);
            (at[h.Bone], round[h.Bone]) = (begins, h.Round);
        }
    }

    // How each of those bones is turned, as seen from its parent, at each frame of a clip that goes round. The figure's other bones are given: where on the stage, and how turned.
    // After so many frames as "count" says the clip is where it began; there can be another frame behind that, which is never seen.
    static Quaternion[][] Following(List<Hanging> all, List<Spot> spots, (Vector3[] At, Quaternion[] Round)[] frames, int count, float rate, KeptOff off = null, bool once = false)
    {
        int steps = off == null ? stepsAFrame : stepsOnHer;
        float step = 1 / (rate * steps);
        var ties = Enumerable.Range(0, follows.Length).Where(k => follows[k].Lies == Lies.Tight).SelectMany(k => SideBySide(all, k)).ToList();
        void Lead(int f, float share)
        {
            foreach (var h in all.Where(h => h.Led != null))
            {
                var ((place, turn, size), next) = (h.Led, Math.Min(f + 1, frames.Length - 1));
                (h.Place, h.Rest) = (place[f] + (place[next] - place[f]) * share, Mixed(turn[f], turn[next], share));
                h.Tip = h.Whole * (size[f].X + (size[next].X - size[f].X) * share);  // they lie along x
                h.Length = h.Tip.Length();
            }
        }
        Lead(0, 0);

        // As she stands, on her as she begins.
        var (first, turned) = ((Vector3[])frames[0].At.Clone(), (Quaternion[])frames[0].Round.Clone());
        foreach (var h in all)
        {
            h.Round = Drawn(h, turned);
            h.At = Hangs(h, first, turned) + Turned(h.Round, h.Tip);
            (first[h.Bone], turned[h.Bone]) = (Hangs(h, first, turned), h.Round);
        }
        Straighten(all, first, turned, true);

        // What does not go round, and begins with standing still, has come to rest by the time it moves: once is enough (Together.cs).
        int rounds = once ? 1 : ExtractCharacter.rounds;
        var written = new Quaternion[rounds][][];
        for (int r = 0; r < rounds; r++)
        {
            written[r] = new Quaternion[count + 1][];
            for (int f = 0; f <= count; f++)
            {
                written[r][f] = all.Select(h => Unit(Both(Back(h.Above?.Round ?? frames[f].Round[h.Parent]), h.Round))).ToArray();
                if (f == count) break;
                for (int s = 1; s <= steps; s++)
                {
                    float share = (float)s / steps;
                    var at = frames[f].At.Zip(frames[f + 1].At, (a, b) => a + (b - a) * share).ToArray();
                    var round = frames[f].Round.Zip(frames[f + 1].Round, (a, b) => Mixed(a, b, share)).ToArray();
                    var was = all.Select(h => h.At).ToArray();
                    Lead(f, share);
                    foreach (var h in all.Where(h => h.With == null))
                    {
                        var (drawn, (_, _, calmed, air, down, _, _)) = (h.Drawn, follows[h.Kind]);
                        var begins = Hangs(h, at, round);
                        var rest = Drawn(h, round);
                        var goal = begins + Turned(rest, h.Tip);
                        var goes = (goal - h.Goal) * (1 / step);
                        var leans = Turned(Both(round[RootOf(h).Parent], Back(RootOf(h).Leans)), new(0, -1, 0));  // where what is down as she stands has gone
                        h.Speed = (h.Speed + ((goal - h.At) * (drawn * drawn) + goes * (2 * calmed * drawn) + (new Vector3(0, -1, 0) - leans) * down - up * (h.Weight * MathF.Max(Unit(h.At - begins).Y - Unit(goal - begins).Y, 0))) * step)
                            * (1 / (1 + step * (2 * calmed * drawn + air) + step * step * drawn * drawn));
                        h.At += h.Speed * step;
                        h.Goal = goal;
                        // The next one hangs on where this one is now.
                        var now = h.At - begins;
                        var from = TurnsFrom(h, rest, round);
                        h.Round = Unit(Both(Between(off == null ? goal - begins : Turned(from, h.Tip), now), from));
                        h.At = begins + Unit(now) * h.Length;
                        (at[h.Bone], round[h.Bone]) = (begins, h.Round);
                    }
                    var free = all.Select(h => h.At).ToArray();
                    for (int time = 0; time < times; time++)
                    {
                        foreach (var spot in spots) KeepOut(spot, at, round, false);
                        if (off != null)
                        {
                            if (time % 4 == 0) off.Meet(f, f + 1, share, at, round);
                            else off.Again(at, round);
                            off.Push();
                        }
                        foreach (var (a, b) in ties)
                        {
                            var way = b.At - a.At;
                            way = way * (tied * (1 - (b.Goal - a.Goal).Length() / way.Length()) / 2);
                            (a.At, b.At) = (a.At + way, b.At - way);
                        }
                        Straighten(all, at, round, false);
                    }
                    for (int i = 0; i < all.Count; i++) all[i].Speed = off == null ? (all[i].At - was[i]) * (1 / step) : Checked((free[i] - was[i]) * (1 / step), (all[i].At - free[i]) * (1 / step));
                    if (off != null) ShareSpeed(all, step);
                }
            }
        }

        // The last round ends where it began: that is how the one before it ended.
        var (last, before) = (written[^1], written[Math.Max(rounds - 2, 0)]);
        int over = off == null ? joined : joinedOnHer;
        for (int f = count - over; f <= count; f++)
            last[f] = last[f].Zip(before[f], (a, b) => Mixed(a, b, 1 - Fading(f, count - over, count))).ToArray();
        // Where a strip slips off a leg it does so within a frame or two: evened out, nothing jumps.
        Quaternion Evened(int f, int k)
        {
            var (of, sum) = (last[f % count][k], new Quaternion(0, 0, 0, 0));
            float wide = off != null ? slipsOnHer : (follows[all[k].Kind].Lies == Lies.Long ? slipsLong : slips);
            for (int i = -(int)(2.7f * wide); i <= 2.7f * wide; i++)
            {
                var q = last[((f + i) % count + count) % count][k];
                float weight = MathF.Exp(-i * i / (2 * wide * wide)) * (of.X * q.X + of.Y * q.Y + of.Z * q.Z + of.W * q.W < 0 ? -1 : 1);
                sum = new(sum.X + q.X * weight, sum.Y + q.Y * weight, sum.Z + q.Z * weight, sum.W + q.W * weight);
            }
            return Unit(sum);
        }
        last = Enumerable.Range(0, frames.Length).Select(f => Enumerable.Range(0, all.Count).Select(k => Evened(Math.Min(f, count), k)).ToArray()).ToArray();
        if (last.Any(turns => turns.Any(q => !float.IsFinite(q.X + q.Y + q.Z + q.W)))) throw Wrong("what hangs on her was led nowhere");
        return last;
    }

    // A speed after something came in the way and pushed so fast: what goes against the push is stopped, and no more is taken on. So an arm lifts what hangs, and does not throw it.
    static Vector3 Checked(Vector3 speed, Vector3 pushed)
    {
        float far = pushed.Length();
        if (far < 1e-6f) return speed;
        var way = pushed * (1 / far);
        float along = Dot(speed, way);
        return speed + way * MathF.Max(MathF.Min(far, -along), 0);
    }

    static Hanging RootOf(Hanging h) => h.Above == null ? h : RootOf(h.Above);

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
    // In the dance of three it is otherwise: there a hand opens up towards who looks on, which it has to turn far for. Free says from 0 to 1 how much that is so at a frame; null for never.
    const float freely = 90, freelyMost = 125, freelyEvened = .7f;
    static void CalmWrist(Quaternion[][] turns, int count, Quaternion built, int hand, int upper, int lower, float[] free = null)
    {
        static float About(Quaternion q) => 2 * MathF.Atan2(q.X, q.W) * 180 / MathF.PI;
        static float Near(float angle) => angle - 360 * MathF.Round(angle / 360);
        static Quaternion By(float degrees) => new(MathF.Sin(degrees * MathF.PI / 360), 0, 0, MathF.Cos(degrees * MathF.PI / 360));
        var was = turns.Select(t => Near(About(t[hand]) - About(built))).ToArray();
        for (int f = 1; f < was.Length && free != null; f++) was[f] = was[f - 1] + Near(was[f] - was[f - 1]);  // on the same way round as a frame ago
        static float Freely(float x) => MathF.Abs(x) < freely ? x : MathF.Sign(x) * (freely + (freelyMost - freely) * MathF.Tanh((MathF.Abs(x) - freely) / (freelyMost - freely)));
        float wholeRounds = free == null ? 0 : 360 * MathF.Round(was.Average() / 360);
        var narrow = was.Select((x, f) =>
        {
            float tight = widest * MathF.Tanh((x - wholeRounds) / widest);
            return free == null ? tight : tight + (Freely(x - wholeRounds) - tight) * free[f];
        }).ToArray();
        for (int f = 0; f < was.Length; f++) was[f] -= wholeRounds;
        for (int f = 0; f < turns.Length; f++)
        {
            float sum = 0, all = 0;
            for (int k = -(int)(3 * evened); k <= 3 * evened; k++)
            {
                float over = free == null ? evened : evened + (freelyEvened - evened) * free[Math.Min(f, free.Length - 1)];
                float weight = MathF.Exp(-k * k / (2 * over * over));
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
