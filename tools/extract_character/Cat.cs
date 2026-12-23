// The cat that a character calls by their attacks, with a figure and clips of its own, for a file of its own (src/cat_file.h).
//
// The game has it twice: as that figure, and in the character's own model, where its parts are switched off. The running game switches them on in some
// clips, and has the other come in others. Its battle settings (Summer_CatManager) say when, and its behaviour tree (Behavior_Avatar_Summer_Cat) how
// it goes along with them, but the extractor cannot read those: what they say is written down here. How the cat's own clips are entered and left, its
// controller says, and in which of their states they move, theirs does.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const string CatName = "Cat";  // as the game's figures and clips have it after the character's name
    const uint CatVersion = 2;

    // A clip that has it come: at that frame, or, where AfterIt, so many seconds after it if there is none by then. Of one that is there already
    // nothing is seen from that frame on. Then it is so far to their right and ahead of them, in metres, and turned as they are.
    // Summons is what the game calls the way it comes (Int_SummonType), by which its controller finds the first clip.
    sealed record CallOfCat(string Clip, bool AfterIt, float Moment, float UnseenFrom, float Right, float Ahead, int Summons);

    // How it goes along with them (CatFollows in src/cat_file.h has what each is), but for how it comes round and gives way. All of these numbers are those of
    // the tree, in the part for when there is no enemy. A curve is one of AnimationCurveLibrary: pairs of a place and what it gives there.
    // The tree calls the two AsideHorizontalCurveKey and AsideVerticalCurveKey: the one says how much of its way goes to the side, the other how much goes on. What they
    // go by it does not say. That it is how far the cat is to their side and how far ahead of them is concluded: the pair for whoever walks beside one in town
    // (Avatar_Date_Aside_X/Y_Curve) has another for where there is little room (..._Obstacle), and that one brings the first to nothing within 0.8 m, so that
    // they walk one behind the other, and the second at 6 m. From which way the angle of wandering counts is not said either: here it is the way they face.
    sealed record FollowsAsInGame(float AsideAfter, float AroundAfter, float AroundFrom, float RunsFrom, float StandsTo, float WalksFrom, float WalksTo, float UpTo,
        float AsideRunsFrom, (float At, float Gives)[] Sidewards, (float At, float Gives)[] Onwards, float AroundLeast, float AroundMost, float AroundDegrees,
        float WalksLeast, float WalksMost, float WaitsLeast, float WaitsMost, float TooFar, float TooFarFor, float NotAgainFor, float Right, float Ahead, float Fades);

    // What the game does not say, and is ours: how quickly it comes round to where it is to go, as the share of the way to a second, and in degrees to the second at
    // most; how far it keeps from them; how many seconds it looks ahead for that; and how fast it gives way at most, in metres to the second.
    sealed record FollowsAsWeHaveIt(float Quickly, float DegreesAtMost, float Clear, float LooksAhead, float AsideAtMost);

    static readonly FollowsAsWeHaveIt catFollowsAsWeHaveIt = new(10, 360, .8f, .5f, 9);

    // Body: the bone in the middle of it, which keeps clear of them. Shows: the clips in which the cat in their own model is seen. The menus and the signal search show it in those that pose it; others leave it lying
    // where it was built, or beneath the ground.
    sealed record CatRules(CallOfCat[] Calls, float Fades, string[] Shows, string Body, FollowsAsInGame Follows);

    static readonly Dictionary<string, CatRules> catRules = new()
    {
        ["Summer"] = new(new CallOfCat[]
        {
            new("Attack_Special_01", false, 7, 5, 0, .79f, 0),
            new("Attack_ExSpecial_01", false, 9, 7, 0, 1.24f, 1), new("Attack_ExSpecial_01_02", false, 9, 7, 0, 1.24f, 1),
            new("Attack_ExSpecial_02", false, 25, 23, 0, 1.24f, 2),
            new("SwitchIn_Attack", true, 1, 0, .3f, .3f, 10), new("SwitchIn_Attack_Ex_Start", true, 1, 0, .3f, .3f, 10), new("SwitchIn_Attack_Ex", true, 1, 0, .3f, .3f, 10),
        }, .5f, new[]
        {
            "UI_CharacterSelect_Start", "UI_CharacterSelect_Loop", "UI_MainPage_02", "UI_Equipment", "UI_DtoE", "UI_StoE", "UI_EtoD", "UI_EtoS",
            "Gacha_Start", "Gacha_Loop", "Gacha_Loop_02", "QuestStart", "SwitchIn_Attack_Ex_Start", "SwitchIn_Attack_Ex", "SwitchIn_Attack",
        }, "Skn_Elf_Body_01", new(AsideAfter: .25f, AroundAfter: .5f, AroundFrom: 5, RunsFrom: 4.5f, StandsTo: 3, WalksFrom: 2, WalksTo: 5.5f, UpTo: 2, AsideRunsFrom: 3.5f,
            Sidewards: new[] { (0f, 1f), (2, 0), (4, -1), (6, -2) }, Onwards: new[] { (0f, 1.75f), (1, 1.75f), (4, -1.75f) }, AroundLeast: 1, AroundMost: 3, AroundDegrees: 100,
            WalksLeast: 1, WalksMost: 1.5f, WaitsLeast: 1, WaitsMost: 1.5f, TooFar: 25, TooFarFor: 1, NotAgainFor: 1, Right: -1, Ahead: -1, Fades: .1f)),
    };

    sealed record Cat(Figure Figure, List<Clip> Clips, byte[] Body)
    {
        public void Write(string character)
        {
            var folder = Path.GetDirectoryName(Path.GetFullPath(character));
            var path = Path.GetFullPath(Path.Combine(folder, "..", "cats", $"{Path.GetFileNameWithoutExtension(character)}.cat"));
            Replace(path, Body, "CAT FILE", CatVersion);
            SayWhatIsIn("The cat", Figure, Clips, path);
        }
    }

    // Null if they have none. It marks what of them is the cat in their own model, and which clips show it.
    static Cat CatOf(string wanted, Figure figure, List<Clip> clips, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var name = $"{figure.Name}_{CatName}";
        if (!index.ContainsKey(("Animator", name))) return null;
        if (!catRules.TryGetValue(wanted, out var rules)) throw Wrong("nothing says when their cat comes: catRules in Cat.cs");
        var cat = ReadFigure(name, name, bundles, index, figure);  // only the menus' materials say how all of the drawn look is
        var own = FindClips(bundles, index, name, cat.Movable, null, name);

        Clip Theirs(string rest) => clips.FirstOrDefault(c => c.Rest == rest && c.Frames > 0) ?? throw Wrong($"they have no clip {rest}, which Cat.cs has");
        foreach (var part in figure.Parts) part.IsCat = cat.Parts.Any(p => p.Name == part.Name);
        foreach (var rest in rules.Shows) Theirs(rest).ShowsCat = true;

        var body = new MemoryStream();
        var w = new BinaryWriter(body);
        var (states, enters, ways) = WaysOf(ControllerOf(cat.InFight, bundles) ?? throw Wrong("the cat has no controller"), own, bundles);
        var moves = StatesTagged("Move", ControllerOf(figure.InFight, bundles) ?? throw Wrong("they have no controller of a fight"));
        foreach (int count in new[] { rules.Calls.Length, states.Count, ways.Count, moves.Count }) w.Write(count);
        WriteNumbers(w, rules.Fades);
        w.Write(cat.Bones.FindIndex(b => NameOf(b) == rules.Body) is >= 0 and var middle ? middle : throw Wrong($"the cat has no bone {rules.Body}, which Cat.cs has"));
        WriteFollows(w, rules.Follows, catFollowsAsWeHaveIt);
        foreach (var call in rules.Calls)
        {
            var (state, into) = enters[call.Summons];
            WriteWords(w, Theirs(call.Clip).Name, NoteSize);
            w.Write(call.AfterIt ? 1 : 0);
            WriteNumbers(w, call.Moment, call.UnseenFrom, call.Right, call.Ahead, 0);
            w.Write(state);
            WriteNumbers(w, into);
            Console.WriteLine($"  the cat comes {(call.AfterIt ? $"{call.Moment} s after" : $"at frame {call.Moment} of")} {call.Clip}, {into:0.###} s into {states[state].Name}");
        }
        foreach (var state in states)
        {
            WriteWords(w, state.Name, NameSize);
            w.Write(own.IndexOf(state.Does));
        }
        foreach (var way in ways)
        {
            foreach (int x in new[] { way.From, way.To, (int)way.When }) w.Write(x);
            WriteNumbers(w, way.At, way.Into);
            w.Write(way.InStep ? 1 : 0);
            WriteNumbers(w, way.Blend);
            w.Write(way.With ? 1 : 0);
            Console.WriteLine($"  the cat leaves {states[way.From].Name} {(way.When == WayWhen.At ? $"at {way.At:0.###} s" : $"when it {WayWords[(int)way.When]}")} for {states[way.To].Name}, " +
                $"{(way.InStep ? "in step" : $"{way.Into:0.###} s into it")}, mixed over {way.Blend} s{(way.With ? ", and is with them" : "")}");
        }
        foreach (var state in moves) WriteWords(w, state, NameSize);
        Console.WriteLine($"  the cat goes along in {string.Join(", ", moves)}");
        w.Write(Whole(BodyOf(cat, own, name, CatName, "Default", bundles)));
        w.Flush();
        return new(cat, own, body.ToArray());
    }

    static void WriteFollows(BinaryWriter w, FollowsAsInGame game, FollowsAsWeHaveIt ours)
    {
        void Curve((float At, float Gives)[] points)  // what is not needed repeats the last
        {
            var all = Enumerable.Range(0, 4).Select(i => points[Math.Min(i, points.Length - 1)]).ToList();
            WriteNumbers(w, all.Select(p => p.At).Concat(all.Select(p => p.Gives)).ToArray());
        }
        WriteNumbers(w, game.AsideAfter, game.AroundAfter, game.AroundFrom, game.RunsFrom, game.StandsTo, game.WalksFrom, game.WalksTo, game.UpTo, game.AsideRunsFrom);
        Curve(game.Sidewards);
        Curve(game.Onwards);
        WriteNumbers(w, game.AroundLeast, game.AroundMost, Radians(game.AroundDegrees), game.WalksLeast, game.WalksMost, game.WaitsLeast, game.WaitsMost,
            game.TooFar, game.TooFarFor, game.NotAgainFor, game.Right, game.Ahead, game.Fades);
        WriteNumbers(w, ours.Quickly, Radians(ours.DegreesAtMost), ours.Clear, ours.LooksAhead, ours.AsideAtMost);
    }

    static float Radians(float degrees) => degrees * MathF.PI / 180;

    // The states of a controller that the game marks with that word; by "Move" its behaviour trees know that somebody gets somewhere.
    static List<string> StatesTagged(string tag, AnimatorController controller) =>
        controller.m_Controller.m_StateMachineArray[0].m_StateConstantArray.Where(s => Named(controller, s.m_TagID) == tag).Select(s => Named(controller, s.m_NameID)).ToList();

    enum WayWhen { At, Walks, Runs, Stands, TooFar }  // as in src/cat_file.h
    static readonly string[] WayWords = { "", "walks", "runs", "stands", "is too far away" };
    sealed record WayOfCat(int From, int To, WayWhen When, float At, float Into, bool InStep, float Blend, bool With);

    // It comes in by this clip at their side, also after an attack. Where that is, one of the game's settings has (Summer_Cat_Teleport: -1, 0, -1); that it holds after an
    // attack too, as its controller goes from AttackEnd into SwitchIn, is concluded: the clip lets the cat grow out of nothing.
    const string ComesInBy = "SwitchIn";

    // How the cat's controller goes into a state for each way of being called, by its number; and from there on from state to state, for as long as nobody has it attack.
    static (List<(string Name, Clip Does)> States, Dictionary<int, (int State, float Into)> Enters, List<WayOfCat> Ways) WaysOf(AnimatorController controller, List<Clip> own, Bundles bundles)
    {
        var machine = controller.m_Controller.m_StateMachineArray[0];
        var all = machine.m_StateConstantArray;
        var (states, enters, ways, numbers) = (new List<(string Name, Clip Does)>(), new Dictionary<int, (int, float)>(), new List<WayOfCat>(), new List<uint>());
        int StateOf(uint number)  // one that is new comes behind the others
        {
            if (numbers.IndexOf(number) is >= 0 and var known) return known;
            var name = Named(controller, all[(int)number].m_NameID);
            var node = all[(int)number].m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).First(n => n.m_ClipID != uint.MaxValue);
            var played = bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID]);
            numbers.Add(number);
            states.Add((name, own.FirstOrDefault(c => c.Frames > 0 && c.Name == played?.m_Name) ?? throw Wrong($"the cat has no clip for its state {name}")));
            return numbers.Count - 1;
        }
        float IntoOf(TransitionConstant t, int to) =>
            t.m_UseFrameCount ? t.m_TransitionOffsetCount / states[to].Does.Rate : throw Wrong($"the cat's controller does not count in frames where it goes into {states[to].Name}");
        foreach (var t in all[(int)machine.m_DefaultState].m_TransitionConstantArray)
        {
            if (t.m_ConditionConstantArray.Count != 1 || Named(controller, t.m_ConditionConstantArray[0].m_EventID) != "Int_SummonType") continue;
            var to = StateOf(t.m_DestinationState);
            enters[(int)t.m_ConditionConstantArray[0].m_EventThreshold] = (to, IntoOf(t, to));
        }
        for (int from = 0; from < states.Count; from++)
            foreach (var t in all[(int)numbers[from]].m_TransitionConstantArray)
            {
                var asked = t.m_ConditionConstantArray.Select(c => ((int)c.m_ConditionMode, Named(controller, c.m_EventID), c.m_EventThreshold)).ToHashSet();
                bool Asks(params (int, string, float)[] wanted) => asked.Count == wanted.Length && wanted.All(asked.Contains);
                WayWhen when;
                if (t.m_HasExitTime && asked.Count == 0) when = WayWhen.At;
                else if (t.m_HasExitTime) continue;
                else if (Asks((1, "Bool_IsMoving", 0), (6, "Int_MoveType", 0))) when = WayWhen.Walks;
                else if (Asks((1, "Bool_IsMoving", 0), (6, "Int_MoveType", 1))) when = WayWhen.Runs;
                else if (Asks((2, "Bool_IsMoving", 0))) when = WayWhen.Stands;
                else if (Asks((1, "Trigger_Teleport", 0))) when = WayWhen.TooFar;
                else continue;  // an attack, which it does only while there is an enemy
                if (ways.Any(w => w.From == from && w.When == when)) continue;  // the first that may be taken is
                if (!t.m_HasFixedDuration || when == WayWhen.At && !t.m_UseFrameCount) throw Wrong($"the cat's controller does not say in frames and seconds where {states[from].Name} ends");
                var to = StateOf(t.m_DestinationState);
                var does = states[from].Does;
                ways.Add(new(from, to, when, when == WayWhen.At ? MathF.Min(t.m_FrameCount / does.Rate, does.Length) : 0, t.m_AutoTransitionOffset ? 0 : IntoOf(t, to), t.m_AutoTransitionOffset,
                    t.m_TransitionDuration, states[to].Does.Rest == ComesInBy));
            }
        return (states, enters, ways);
    }
}
