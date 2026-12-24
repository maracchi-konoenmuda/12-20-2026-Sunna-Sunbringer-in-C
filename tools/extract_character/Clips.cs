// Which clips of the game belong to a character, what they are called here, what each is for and what follows it, and what each moves.
// It goes by how the game names them, which is the same for all its characters: FIGURE_Ani_TOWN-OR-BATTLE_WHAT_Start, _Loop or _End.
// A clip that cannot be played is written down all the same, with the reason, so that nothing is missing silently.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // What a clip is for (ClipUse in src/character.h).
    const int Stand = 1, Dance = 2, Mood = 3, Expression = 4, Other = 5;
    const int NoteSize = 128;

    sealed record Track(int Moves, int Target, int Numbers, float[] Keys);

    sealed class Clip
    {
        public string Name, Plain, Group, Button = "", Why = "";  // Why it cannot be picked; empty if it can. If it can be in another outfit, it has frames all the same
        public string Rest;  // its name without that of the figure
        public string Of = "";  // the outfit that it is made for, as the game calls it, if it is not to be played but with that
        public int Use = Other, Order, Frames;
        public bool GoesRound;
        public float Rate, Length;
        public List<Track> Tracks = new();
        public Dictionary<string, List<Track>> SeenInState = new();  // of a state of the controller of a fight that plays it, which parts are seen otherwise there than its own tracks say (Zones.cs)
        public List<AnimationClip> From = new();  // the game's clips that it was read from: what a later one moves as well, the first says
        public Func<List<Track>, Figure, List<Clip>, List<Track>> Made;  // what is ours of it, if anything: made of its own tracks, on that figure, and of all her clips as they are there
        public Clip Then;
        public bool Fights => Order >= Array.FindIndex(groups, g => g.Group == "Attacks") && Order < groups.Length;  // the game plays it in a fight
        public bool ShowsCat;  // the one in their own model
        public bool LeavesOutfit;  // the outfit has clips of its own, and none for this one
        public string Becomes = "";  // the form they change into by it (Forms.cs),
        public float GoneAt;         // and until when they are seen in it, in seconds
        public Clip Alike() => new() { Name = Name, Plain = Plain, Group = Group, Button = Button, Why = Why, Rest = Rest, Of = Of, Use = Use, Order = Order, Frames = Frames, GoesRound = GoesRound, Rate = Rate, Length = Length,
            Becomes = Becomes, GoneAt = GoneAt, ShowsCat = ShowsCat };
        public bool FaceOnly => Frames > 0 && Tracks.Any(t => t.Moves == 3) && Tracks.Where(t => t.Moves < 3).Select(t => t.Target).Distinct().Count() < 10;
    }

    // ---- What they are called ----

    // The groups in the order they are listed in, by how a clip's name goes on after the figure's.
    static readonly (string Group, string Pattern)[] groups =
    {
        ("Dances", "^(MainCity|MC)_Stand_Dancing"),
        ("Moods", "^Gal(game)?_(?!Facial)"),
        ("Faces", "^Gal(game)?_Facial"),
        ("In town", "^(MainCity|MC)_"),
        ("In menus", "^(UI|Gacha)_"),
        ("Attacks", "^(Attack|CoAttack|SwitchIn_Attack)"),
        ("Evades and parries", "^(Evade|ParryAid)"),
        ("Hits and falls", "^(Hit|Death|Revive)"),
        ("In battle", ""),
    };

    // The game's words that say little to who does not know them; the others are parted and kept. What is left out says nothing.
    static readonly (string Word, string Plain)[] words =
    {
        ("^(MainCity|MC|UI|Galgame|Gal)_", ""), ("Stand_Dancing0*", "Dance_"), ("Stand_Idle0*", "Idle_"), ("Surprise$", "Surprised"), ("Think$", "Thinking"),
        ("Facial_Blink_(.*)", "$1_face,_blinking"), ("Facial_(.*)", "$1_face"), ("Idle_AFK|^AFK", "Waiting"), ("CoAttack_With", "Attack_with_"),
        ("ExSpecial", "EX_special"), ("AssaultAid", "Assist"), ("ParryAid_H", "Hard_parry"), ("ParryAid_L", "Light_parry"), ("ParryAid", "Parry"), ("SwitchIn_Attack", "Coming_in,_attack"), ("SwitchIn_Normal", "Coming_in"), ("SwitchOut_Normal", "Going_out"),
        ("_Ex(?=_|$)", "_EX"), ("HitFly", "Thrown,"), ("Hit_H", "Hit_hard,"), ("Hit_L", "Hit_lightly,"), ("Hit_Shake", "Shaken"), ("RunToWalk", "Run_to_walk"),
        ("TurnBack", "Turn_back"), ("TurnAround", "Turn_around"), ("CharacterSelect", "Chosen"), ("MainPage", "Main_page"), ("DtoE", "Details_to_equipment"),
        ("DtoS", "Details_to_skills"), ("EtoD", "Equipment_to_details"), ("EtoS", "Equipment_to_skills"), ("StoD", "Skills_to_details"),
        ("StoE", "Skills_to_equipment"), ("S([12])toD", "Skills_$1_to_details"), ("S([12])toE", "Skills_$1_to_equipment"), ("CharSel", "Chosen"),
        // By what is seen in them: the numbers in these names are the other way round than in the game's controller.
        ("P1SwitchToP2", "Change_to_another_form"), ("P2SwitchToP1", "Change_back_from_another_form"),
        ("(Attack_ExSp_0[12]_Sw_0[12])_E(?=_|$)", "$1_stronger"), ("Attack_ExSp_0([12])_Sw_0([12])", "EX_special_attack_$1-$2"),
        ("Gacha", "Signal_search"), ("_0?([1-9])_0?([1-9])$", "_$1-$2"), ("(?<=[a-z])0*([1-9])", "_$1"), ("_0+([1-9])", "_$1"),
    };

    static string Words(string name) => Regex.Replace(name, "(?<=[a-z])(?=[A-Z])", " ").Replace('_', ' ');

    // "Walk_Start" is "Walk, start"; a loop is called so only where it has a beginning or an end of its own.
    static string PlainName(string rest, Func<string, bool> has)
    {
        var part = Regex.Match(rest, "^(.*)_(Start|Loop|End)(_0[0-9])?(_[LR])?$");
        var (what, which) = part.Success ? (part.Groups[1].Value + part.Groups[3].Value, part.Groups[2].Value.ToLowerInvariant()) : (rest, "");
        var side = part.Success ? part.Groups[4].Value : Regex.Match(rest, "(?<!ParryAid|Hit)_[LR]$").Value;
        if (!part.Success) what = what[..^side.Length];
        if (which == "loop" && !has(part.Groups[1].Value + "_Start") && !has(part.Groups[1].Value + "_End")) which = "";
        foreach (var (word, plain) in words) what = Regex.Replace(what, word, plain);
        bool name = false;  // whom she attacks with
        what = string.Join(' ', Words(what).Split(' ', StringSplitOptions.RemoveEmptyEntries).Select((x, i) =>
        {
            bool asItIs = x == "EX" || name;
            name |= x == "with";
            return asItIs ? x : i == 0 ? char.ToUpperInvariant(x[0]) + x[1..] : x.ToLowerInvariant();
        }));
        return what + (which == "" ? "" : $", {which}") + (side == "" ? "" : side == "_L" ? ", left" : ", right");
    }

    // The game itself has a few clips under a name that was mistyped, and its controllers play them so: what each would be called.
    static readonly Dictionary<string, string> mistyped = new()
    {
        ["le_Size02_Lindverne_Ani_Attack_Normal_03k_Normal_03"] = "Avatar_Female_Size02_Lindverne_Ani_Attack_Normal_03",
        ["le_Size02_Lindverne_Ani_Attack_Normal_03k_Normal_03_End"] = "Avatar_Female_Size02_Lindverne_Ani_Attack_Normal_03_End",
    };

    // ---- What is in them ----

    // All numbers of a clip, frame after frame. The game packs most by ACL; the small ones lie there as curves, and what does not change once.
    static (int Frames, float[] Values) Unpack(AnimationClip clip, int across)
    {
        var what = clip.m_MuscleClip.m_Clip;
        if (what.m_ACLClip.IsSet)
        {
            what.m_ACLClip.Process(GameManager.GetGame("ZZZ"), out var values, out var times);
            for (int i = 0; i < times.Length; i++) if (MathF.Abs(times[i] * clip.m_SampleRate - i) > .01f) throw Wrong("its frames are not evenly spaced");
            if (times.Length == 0 || values.Length != times.Length * across) throw Wrong("it is not laid out as expected");
            return (times.Length, values);
        }
        int curves = (int)what.m_StreamedClip.curveCount, still = what.m_ConstantClip.data.Length;
        if (what.m_DenseClip.m_CurveCount != 0 || curves + still != across) throw Wrong("it is not laid out as expected");
        int frames = (int)MathF.Round(clip.m_MuscleClip.m_StopTime * clip.m_SampleRate) + 1;
        var all = new float[frames * across];
        var keys = what.m_StreamedClip.ReadData().SelectMany(f => f.keyList.Select(k => (f.time, k))).ToLookup(x => x.k.index);
        for (int f = 0; f < frames; f++)
        {
            float time = f / clip.m_SampleRate;
            for (int c = 0; c < curves; c++)
            {
                // From each key on, the curve is a polynomial of the time since then: its coefficients, the highest first.
                var (from, key) = keys[c].Where(x => x.time <= time + 1e-5f).DefaultIfEmpty(keys[c].First()).Last();
                float t = MathF.Max(time - from, 0);
                var by = key.coeff;
                all[f * across + c] = from < -1e6f ? by[3] : ((by[0] * t + by[1]) * t + by[2]) * t + by[3];
            }
            what.m_ConstantClip.data.CopyTo(all, f * across + curves);
        }
        return (frames, all);
    }

    // What of a figure the clips move, found by what they call it.
    sealed class Movable
    {
        public Dictionary<uint, Transform> PathOf;
        public Dictionary<Transform, int> BoneOf;
        public List<Part> Parts;
        public List<Shape> Shapes;
        public SortedSet<string> LeftOut = new(StringComparer.Ordinal), Missed = new(StringComparer.Ordinal);
    }

    // A clip names what it moves by the checksum of its path below the figure, and a shape by that of its name. All its numbers stand
    // frame after frame, in the order of what they move. What is moved and is no bone carries nothing that is seen: it is left out.
    static void ReadTracks(Clip to, AnimationClip clip, Movable figure)
    {
        static int Numbers(GenericBinding b) => b.typeID != ClassIDType.Transform ? 1 : b.attribute == 2 ? 4 : 3;
        var what = clip.m_MuscleClip;
        var moved = clip.m_ClipBindingConstant.genericBindings;
        int across = moved.Sum(Numbers);
        if (what.m_StartTime != 0) throw Wrong("it does not begin at its beginning");
        var (frames, values) = Unpack(clip, across);

        // A clip of two frames is a single pose, which the game holds. The second is of no use: what is hidden is anywhere in it.
        bool pose = what.m_StopTime * clip.m_SampleRate < 1.5f;
        float[] Keys(int first, int numbers, float whole)
        {
            bool still = pose || Enumerable.Range(1, frames - 1).All(f => values.AsSpan(f * across + first, numbers).SequenceEqual(values.AsSpan(first, numbers)));
            var keys = new float[(still ? 1 : frames) * numbers];
            for (int i = 0; i < keys.Length; i++) keys[i] = values[i / numbers * across + first + i % numbers] / whole;
            return keys;
        }

        var tracks = new List<Track>();
        int at = 0, wayAt = -1, turnAt = -1;
        foreach (var b in moved)
        {
            int numbers = Numbers(b), first = at;
            at += numbers;
            if (b.typeID == ClassIDType.Animator)  // the way the figure as a whole goes, which is in its bones as well
            {
                if (b.attribute == 0) wayAt = first;
                if (b.attribute == 3) turnAt = first;
                continue;
            }
            var thing = figure.PathOf.GetValueOrDefault(b.path);
            if (thing == null)
            {
                figure.Missed.Add($"{b.path}");
                continue;
            }
            if (b.typeID == ClassIDType.Transform)
            {
                if (b.attribute is not (1 or 2 or 3)) throw Wrong($"it turns {NameOf(thing)} in a way that is not expected");
                if (figure.BoneOf.TryGetValue(thing, out int bone)) tracks.Add(new(b.attribute == 1 ? 0 : b.attribute == 2 ? 1 : 2, bone, numbers, Keys(first, numbers, 1)));
                else figure.LeftOut.Add(NameOf(thing));
            }
            else if (b.typeID == ClassIDType.SkinnedMeshRenderer && b.customType == 20)  // a shape
            {
                int shape = figure.Shapes.FindIndex(x => x.Hash == b.attribute && figure.Parts[x.Part].Thing == thing);
                if (shape >= 0) tracks.Add(new(3, shape, 1, Keys(first, 1, 100)));
            }
        }
        foreach (var (moves, first, numbers) in new[] { (4, wayAt, 3), (5, turnAt, 4) })
        {
            if (first < 0) continue;
            for (int i = 0; i < numbers; i++)  // they stand one after the other
            {
                int b = 0, sum = 0;
                while (sum < first + i) sum += Numbers(moved[b++]);
                if (moved[b].typeID != ClassIDType.Animator || moved[b].attribute != (moves == 4 ? 0 : 3) + i) throw Wrong("the way she goes is not laid out as expected");
            }
            var keys = Keys(first, numbers, 1);
            if (keys.Length > numbers || keys.Take(3).Any(x => x != 0)) tracks.Add(new(moves, 0, numbers, keys));
        }
        if (!pose && BlinksIn(tracks, figure.Shapes, frames, clip.m_SampleRate) is { } blinks) tracks.Add(new(6, 0, 1, blinks));
        (to.Frames, to.Rate, to.Length) = (pose ? 2 : frames, clip.m_SampleRate, pose ? 1 / clip.m_SampleRate : what.m_StopTime);
        (to.GoesRound, to.Tracks) = (what.m_LoopTime || pose, tracks);
        if (to.Length * to.Rate >= to.Frames) throw Wrong("it has not as many frames as it is long");
    }

    // How far her eyes are shut by a blink, frame by frame, so that she still blinks when she wears another face than the clip's. A blink
    // is over within half a second; eyes shut for longer belong to the face. Null if she does not blink.
    static float[] BlinksIn(List<Track> tracks, List<Shape> shapes, int frames, float rate)
    {
        const float shut = .6f, least = .3f, longest = .5f;  // how far they go, by how much more than before, in how many seconds
        var eyes = tracks.Where(t => t.Moves == 3 && shapes[t.Target].Name.EndsWith("_Eye_Close") && t.Keys.Length == frames).Select(t => t.Keys).FirstOrDefault();
        if (eyes == null) return null;
        var blinks = new float[frames];
        bool any = false;
        for (int f = 1; f < frames - 1; f++)
        {
            if (eyes[f] < shut || eyes[f] < eyes[f - 1] || eyes[f] < eyes[f + 1]) continue;
            int from = f, to = f;
            while (from > 0 && eyes[from - 1] <= eyes[from] && f - from <= longest * rate) from--;
            while (to < frames - 1 && eyes[to + 1] <= eyes[to] && to - f <= longest * rate) to++;
            while (from < f && eyes[from + 1] - eyes[from] < .01f) from++;  // not what lies still before and after it
            while (to > f && eyes[to - 1] - eyes[to] < .01f) to--;
            float open = MathF.Max(eyes[from], eyes[to]);
            if (eyes[f] - open < least || (to - from) / rate > longest) continue;
            for (int k = from; k <= to; k++) (blinks[k], any) = (MathF.Max(blinks[k], Math.Clamp((eyes[k] - open) / (eyes[f] - open), 0, 1)), true);
        }
        return any ? blinks : null;
    }

    // ---- All that belong to a character ----

    static bool Same(Clip a, Clip b) => a.Frames == b.Frames && a.Length == b.Length && a.Tracks.Count == b.Tracks.Count &&
        a.Tracks.OrderBy(t => (t.Moves, t.Target)).Zip(b.Tracks.OrderBy(t => (t.Moves, t.Target)))
            .All(x => (x.First.Moves, x.First.Target) == (x.Second.Moves, x.Second.Target) && x.First.Keys.AsSpan().SequenceEqual(x.Second.Keys));

    // Whether all that the one moves the other moves just so, and more besides. The game has some clips twice, and one of the two moves next to nothing of this figure. The two
    // are packed each by itself, so they may differ by a rounding.
    static bool IsPartOf(Clip one, Clip other) => one.Frames > 0 && AsLong(one, other) && one.Tracks.Count < other.Tracks.Count &&
        one.Tracks.All(t => other.Tracks.Any(x => (x.Moves, x.Target) == (t.Moves, t.Target) && x.Keys.Length == t.Keys.Length && x.Keys.Zip(t.Keys).All(k => MathF.Abs(k.First - k.Second) < 1e-6f)));

    static Clip ReadClip(string name, string rest, AnimationClip clip, Movable figure)
    {
        var read = new Clip { Name = name, Rest = rest };
        try
        {
            ReadTracks(read, clip, figure);
            read.From.Add(clip);
        }
        catch (Exception e)  // what AnimeStudio cannot unpack it says in many ways; the rest of her is whole all the same
        {
            (read.Frames, read.Tracks) = (0, new());
            read.Why = "It is packed in a way that the extractor cannot read.";
            Console.WriteLine($"  cannot be played: {name}: {e.Message}");
        }
        return read;
    }

    // The clips made for the figure itself, or for the outfit it wears; the latter have "Default" or the like after its name. Of a form also her part in those by
    // which she and another change into one another: they are made for the figure of the character, in which she stands as well.
    static List<Clip> FindClips(Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index, string figure, Movable movable, string character, string wanted, string only = ".+")
    {
        const string wears = "Default";
        var hers = changes.Where(c => character != null && (c.From == wanted || c.To == wanted)).Select(c => c.Clip).ToList();
        var changing = hers.Count == 0 ? "" : $"|{Regex.Escape(character)}(?=_Ani_(?:{string.Join('|', hers)})$)";
        var with = AttackWith(wanted, index);
        var mine = new Regex($"^(?:{Regex.Escape(figure)}{changing}{string.Concat(with.Select(other => $"|(?<other>{Regex.Escape(other)})(?=_Ani_)"))})_(?:(?<of>[A-Za-z0-9_]+?)_)?(?<kind>Ani|Cam)_(?<rest>{only})$");
        var names = index.Keys.Where(k => k.Kind == "AnimationClip").Select(k => mine.Match(mistyped.GetValueOrDefault(k.Name, k.Name))).Where(m => m.Success && (!m.Groups["other"].Success || attacksOfBoth.IsMatch(m.Groups["rest"].Value)))
            .OrderBy(m => m.Value, StringComparer.Ordinal).ToList();
        var inGame = mistyped.ToDictionary(m => m.Value, m => m.Key);
        var restsOf = names.Where(m => m.Groups["kind"].Value == "Ani" && !m.Groups["other"].Success).ToLookup(m => m.Groups["of"].Value, m => m.Groups["rest"].Value);
        var played = new Lazy<HashSet<string>>(() => ControllersOf(figure, bundles, index).SelectMany(c => c.m_AnimationClips.Select(clip => bundles.Follow<AnimationClip>(c, clip)?.m_Name)).ToHashSet());
        var all = new List<Clip>();
        foreach (var m in names)
        {
            var (name, of, rest) = (inGame.GetValueOrDefault(m.Value, m.Value), m.Groups["of"].Value, m.Groups["rest"].Value);
            var other = m.Groups["other"].Value;  // the figure that it is named after, if she only has a part in it
            var read = new List<(string Bundle, Clip Clip)>();
            if (m.Groups["kind"].Value == "Cam")
                read.Add(("", new Clip { Name = name, Rest = rest, Group = "Camera", Order = 1000, Why = "It moves the game's camera, and nobody on the stage." }));
            else if (of != "" && of != wears)
            {
                bool outfit = index.ContainsKey(("Animator", $"{figure}{of}_UI"));  // who else there is has no figure in the menus
                var whose = outfit ? $"{Words(of)} outfit" : Words(of);
                // One that the default outfit has none of can be picked with that outfit alone, unless the game plays it in the default outfit too.
                if (outfit && !restsOf[""].Contains(rest))
                    foreach (var clip in index[("AnimationClip", name)].SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<AnimationClip>().Where(c => c.m_Name == name))
                    {
                        var own = ReadClip(name, rest, clip, movable);
                        if (own.Frames > 0) (own.Of, own.Why) = (of, played.Value.Contains(name) ? "" : $"It is made for the {whose} alone: wear that, and it can be played.");
                        read.Add(("", own));
                    }
                else read.Add(("", new Clip { Name = name, Rest = rest, Group = whose, Order = outfit ? 1001 : 1002,
                    Of = outfit ? of : "", Why = outfit ? $"It is made for the {whose}: wear that, and it is in the clip of that name." : of == CatName ? "It is the cat's, and moves nobody else." : $"It is made for the {whose.ToLowerInvariant()}, which is not here yet." }));
            }
            else
                foreach (var bundle in index[("AnimationClip", name)])
                    foreach (var clip in bundles.Read(bundle).SelectMany(f => f.Objects).OfType<AnimationClip>().Where(c => c.m_Name == name))
                        read.Add((bundle, ReadClip(name, rest, clip, movable)));

            // What an outfit has of its own in a clip lies beside the rest of it, in the same bundle.
            if (of == "" && other == "" && m.Groups["kind"].Value == "Ani" && index.TryGetValue(("AnimationClip", $"{figure}_{wears}_Ani_{rest}"), out var others))
                foreach (var (bundle, clip) in read.Where(x => x.Clip.Frames > 0 && others.Contains(x.Bundle)))
                {
                    var own = new Clip();
                    clip.From.Add(bundles.Read(bundle).SelectMany(f => f.Objects).OfType<AnimationClip>().First(c => c.m_Name == $"{figure}_{wears}_Ani_{rest}"));
                    ReadTracks(own, clip.From[^1], movable);
                    if (own.Frames != clip.Frames && own.Tracks.Any(t => t.Keys.Length > t.Numbers)) throw Wrong($"{name} and what the outfit has of it do not go together");
                    clip.Tracks.AddRange(own.Tracks.Where(t => !clip.Tracks.Any(x => (x.Moves, x.Target) == (t.Moves, t.Target))));
                }
            var different = new List<Clip>();
            foreach (var (_, clip) in read) if (!different.Any(x => Same(x, clip))) different.Add(clip);
            bool faces = Regex.IsMatch(rest, "^Gal(game)?_Facial");  // which the game has without her body as well, for any clip
            different.RemoveAll(clip => different.Any(x => IsPartOf(clip, x) && (x.FaceOnly || !faces)));
            foreach (var clip in different)
            {
                clip.Plain = PlainName(rest, restsOf[of].Contains);
                if (clip.Group == null)
                {
                    clip.Order = Array.FindIndex(groups, g => Regex.IsMatch(rest, g.Pattern));
                    clip.Group = groups[clip.Order].Group;
                }
                if (of == wears)
                {
                    clip.Why = clip.Tracks.Count == 0 ? "It moves nothing that is hers." : "It moves the outfit alone, and is played as a part of the clip of that name.";
                    clip.Plain += ", outfit";
                    (clip.Frames, clip.Tracks) = (0, new());
                }
                else if (different.Any(x => x.FaceOnly) && !clip.FaceOnly) clip.Plain += ", with her body";
                else if (clip != different[0] && !clip.FaceOnly) clip.Plain += ", second version";
                if (other != "")  // so that it is not taken for the one of hers that is called just so
                {
                    clip.Plain += $", with {Words(formsInFights.Keys.First(f => FigureOf(f, index) == other))}";
                    clip.Rest = $"{other}: {rest}";
                }
                if (clip.Frames > 0 && clip.Tracks.Count == 0) (clip.Why, clip.Frames) = ("It moves nothing that is hers.", 0);
            }
            all.AddRange(different);
        }
        all = all.OrderBy(c => c.Order).ThenBy(c => c.Group, StringComparer.Ordinal).ThenBy(c => InTurn(c.Name), StringComparer.Ordinal).ThenBy(c => !c.FaceOnly).ToList();
        SayWhatFor(all);
        AddChosenFace(all, movable, wanted);
        if (movable.LeftOut.Count > 0) Console.WriteLine($"  left out of the clips, as nothing hangs on them: {string.Join(", ", movable.LeftOut)}");
        if (movable.Missed.Count > 0) Console.WriteLine($"  some clips move {movable.Missed.Count} things that the figure does not have, such as those of another outfit");
        return all;
    }

    // A face that no clip of hers holds, which the owner chose to have (docs/adr/0002-a-happy-face-with-eyes-shut.md): her own happy face,
    // with both of her own wink shapes shut. It is held until it is taken off, and listed after her faces, so that their keys stay.
    // Who is to shut her eyes as in a mood of her own (BorrowedFace.cs) has her lids as while that lasts. Her face then comes and goes by two clips, made of the frames by which that
    // mood shuts her eyes and opens them: the one that ends and is followed by the face, and the one that follows it (src/character.h, "then").
    static void AddChosenFace(List<Clip> all, Movable figure, string wanted)
    {
        var (happy, shapes) = (HappyFace(all), figure.Shapes);
        if (happy == null || !Winks(shapes).All(wink => wink >= 0)) return;
        var mood = ShutsBy(wanted, all);
        var lids = mood == null ? null : LidsOf(mood, all, figure);
        var shut = new Clip
        {
            Name = happy.Name + "_EyesShut", Rest = happy.Rest + "_EyesShut", Plain = "Happy face, eyes shut (chosen, not the game's)", Group = happy.Group,
            Order = happy.Order, Use = Expression, Button = "Happy, eyes shut", Frames = happy.Frames, Rate = happy.Rate, Length = happy.Length, GoesRound = true, From = happy.From,
            Made = (tracks, on, _) => mood == null ? WithEyesShut(tracks, on.Shapes) : WithLids(tracks, on.Shapes, LidsOf(mood, all, on.Movable).Shut),
            Tracks = mood == null ? WithEyesShut(happy.Tracks, shapes) : WithLids(happy.Tracks, shapes, lids.Shut),
        };
        int after = all.FindLastIndex(c => c.Use == Expression) + 1;
        all.Insert(after, shut);
        if (mood == null) return;

        // Of the shapes of her eyes that move on that part of the mood's way, the keys.
        Clip Way(string name, string plain, int from, int to, Func<Lids, float[][]> keys) => new()
        {
            Name = $"{shut.Name}_{name}", Rest = $"{shut.Rest}_{name}", Plain = $"Happy face, eyes shut, {plain} (chosen, not the game's)", Group = happy.Group, Order = happy.Order, Use = Expression,
            Frames = to - from + 1, Rate = lids.Rate, Length = (to - from) / lids.Rate,
            Made = (_, on, _) => keys(LidsOf(mood, all, on.Movable)) is var own ? Enumerable.Range(0, on.Shapes.Count).Where(i => IsOfEyes(on.Shapes[i]))
                .Select(i => new Track(3, i, 1, own[i][from..(to + 1)])).Where(track => track.Keys.Max() - track.Keys.Min() > atRest).ToList() : null,
        };
        var (comes, goes) = (Way("Start", "as it comes", lids.Begins, lids.Rests, own => own.In), Way("End", "as it goes", lids.Leaves, lids.Over, own => own.Out));
        (comes.Then, shut.Then) = (shut, goes);
        all.InsertRange(after + 1, new[] { comes, goes });
    }

    static int[] Winks(List<Shape> shapes) => new[] { "Fac_Eye_L_Wink", "Fac_Eye_R_Wink" }.Select(name => shapes.FindIndex(s => s.Name == name)).ToArray();

    static List<Track> WithEyesShut(List<Track> tracks, List<Shape> shapes)
    {
        var winks = Winks(shapes);
        return tracks.Where(t => t.Moves != 6 && !(t.Moves == 3 && winks.Contains(t.Target))).Concat(winks.Select(wink => new Track(3, wink, 1, new[] { 1f }))).ToList();
    }

    // The same face, with so much of each shape of her eyes.
    static List<Track> WithLids(List<Track> tracks, List<Shape> shapes, float[] lids) => tracks.Where(t => t.Moves != 6 && !(t.Moves == 3 && IsOfEyes(shapes[t.Target])))
        .Concat(Enumerable.Range(0, shapes.Count).Where(i => IsOfEyes(shapes[i])).Select(i => new Track(3, i, 1, new[] { lids[i] }))).ToList();

    // So that a beginning is listed before what it leads to, and a blink after its face.
    static string InTurn(string name) => Regex.Replace(Regex.Replace(name, "_(Start|Loop|End)(?=_|$)", m => m.Value switch { "_Start" => "_1", "_Loop" => "_2", _ => "_3" }),
        "_Blink_(.*)$", "_$1_4");

    // Which clip she stands by, which are her dances, moods and expressions, and what comes after what.
    static void SayWhatFor(List<Clip> all)
    {
        var own = all.Where(c => c.Order < groups.Length && c.Frames > 0 && c.Why == "").ToList();
        Clip Called(string rest) => own.FirstOrDefault(c => c.Rest == rest);
        var stands = own.Where(c => Regex.IsMatch(c.Rest, "^(MainCity|MC)_Idle_Loop$")).ToList();
        if (stands.Count == 0) stands = own.Where(c => c.Rest == "Idle_Loop").ToList();  // who has no clips of their own for the town
        if (stands.Count != 1) throw Wrong($"the index has {(stands.Count == 0 ? "no" : "more than one")} clip to stand by. Was it made with AnimationClip among its types?");
        (stands[0].Use, stands[0].Button) = (Stand, "Stand");
        foreach (var clip in own)
        {
            if (Regex.IsMatch(clip.Rest, "^(MainCity|MC)_Stand_Dancing[0-9]+_Loop$")) (clip.Use, clip.Button) = (Dance, clip.Plain);
            if (clip.FaceOnly)
            {
                clip.Use = Expression;
                clip.Then = own.FirstOrDefault(c => c.FaceOnly && c != clip && c.Rest == clip.Rest.Replace("_Facial_", "_Facial_Blink_"));
                if (clip.Then != null) clip.Button = clip.Plain.Replace(" face", "");
            }
            var part = Regex.Match(clip.Rest, "^(.*)_(Start|Loop)$");
            if (!part.Success) continue;
            clip.Then = Called($"{part.Groups[1].Value}_{(part.Groups[2].Value == "Start" ? "Loop" : "End")}");
            if (Regex.IsMatch(clip.Rest, "^Gal(game)?_") && clip.Then?.Rest.EndsWith("_Loop") == true) (clip.Use, clip.Button) = (Mood, clip.Plain.Replace(", start", ""));
        }
    }

    static void WriteWords(BinaryWriter w, string words, int size)  // which may be none
    {
        var bytes = Encoding.UTF8.GetBytes(words);
        if (bytes.Length >= size) throw Wrong($"\"{words}\" is too long");
        w.Write(bytes);
        w.Write(new byte[size - bytes.Length]);
    }

    static void WriteClip(BinaryWriter w, Clip clip, List<Clip> all, List<Track> tracks, bool fights)
    {
        WriteWords(w, clip.Name, NoteSize);
        WriteName(w, clip.Plain);
        WriteName(w, clip.Group);
        WriteWords(w, clip.Button, NameSize);
        WriteWords(w, clip.Why, NoteSize);
        foreach (int x in new[] { clip.Use, clip.GoesRound ? 1 : 0, clip.Then == null ? -1 : all.IndexOf(clip.Then), clip.Frames, tracks.Count }) w.Write(x);
        WriteNumbers(w, clip.Rate, clip.Length);
        w.Write(clip.LeavesOutfit ? 1 : 0);
        WriteWords(w, clip.Becomes, NameSize);
        WriteNumbers(w, clip.GoneAt);
        w.Write(fights && clip.Fights ? 1 : 0);
        w.Write(clip.ShowsCat ? 1 : 0);
        WriteTracks(w, tracks);
    }

    static void WriteTracks(BinaryWriter w, List<Track> tracks)
    {
        foreach (var track in tracks)
        {
            foreach (int x in new[] { track.Moves, track.Target, track.Keys.Length / track.Numbers }) w.Write(x);
            foreach (float x in track.Keys) w.Write(x);
        }
    }
}
