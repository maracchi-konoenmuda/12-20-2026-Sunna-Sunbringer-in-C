// How a character is driven by keys, for the data file: by which of their clips they stand, set off, go, stop and turn, where one of
// those can be left for another, and the numbers of it.
//
// Which clip may follow which, from which frames, into which and over how long the two are mixed is the game's: the controller of the
// figure in town says it all, and it is read from there. Which feet are down in each pose is measured here. The numbers that no clip
// gives were searched by tools/search_driving.py, for each character anew.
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
    const int ToStand = 1, ToWalk = 2, ToRun = 4, ToSprint = 8, ToTurnBack = 16, ToTurnLeft = 32, ToTurnRight = 64, ToStandHolding = 128;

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
        ["Sunbringer"] = new(new[] { 26f, 18, 17.41f, 16 }, new[] { 16.52f, 11, 11.28f, 10 }, .05982f, .06561f, .1462f, .1674f, .03746f),
        ["Lindverne"] = new(new[] { 26f, 18, 18, 16 }, new[] { 16.34f, 11, 12.77f, 8.79f }, .05899f, .1023f, .16f, .24f, .03f),
        ["CampusLead"] = new(new[] { 26f, 18, 17.72f, 16 }, new[] { 16.64f, 10.74f, 11.19f, 9.694f }, .07418f, .06643f, .1531f, .1196f, .03112f),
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
        // Her legs are a quarter longer, so her steps and her hips go so much further. The ball of her foot lies lower, so it is as far off the
        // ground as it begins to step. Her clips shift a foot that stands by up to 4 cm, so one that is 3 off at rest is not lifted for it.
        ["Sunbringer"] = new(.275f, .8f, .09f, .004f, .05f, .075f, .0625f, .03f, .1f, .3f, 135, 60),
        // Her legs are a seventh longer than Sunna's, and the ball of her foot lies as low as Sunbringer's. Coming to rest, her clips draw a foot that stands up to 7 cm
        // along the ground. The viewer has it do so too, a little later: lifted for it, her knee was off by 22 degrees.
        ["Lindverne"] = new(.25f, .8f, .09f, .004f, .046f, .069f, .057f, .07f, .1f, .3f, 135, 60),
        // Her legs are as long as Sunna's but for 3 cm. Her clips shift a foot that stands by up to 5 cm as she turns round: lifted for 1.5 at rest, her knee was off by 15 degrees.
        ["CampusLead"] = new(.22f, .8f, .09f, .004f, .04f, .06f, .05f, .03f, .1f, .3f, 135, 60),
    };

    // The states of their controller in town that they are driven by, the one they stand in first: what they do in each and how fast.
    static readonly (string State, int Kind, int Pace)[] driven =
    {
        ("Idle", Stands, Walks),
        ("Walk_Start_F", SetsOff, Walks), ("Walk_Loop", Goes, Walks),
        ("Walk_End_L", Stops, Walks), ("Walk_End_R", Stops, Walks), ("Walk_End_02_L", Stops, Walks), ("Walk_End_02_R", Stops, Walks),
        ("Run_Start_F", SetsOff, Runs), ("Run_Loop", Goes, Runs),
        ("Run_End_L", Stops, Runs), ("Run_End_R", Stops, Runs), ("Run_Start_End_L", Stops, Runs), ("Run_Start_End_R", Stops, Runs),
        ("RunToWalk", Goes, Walks), ("Run_TurnBack", TurnsBack, Runs), ("Sprint", Goes, Sprints),
        ("TurnAround_90_L", TurnsRound, Walks), ("TurnAround_90_R", TurnsRound, Walks),
    };
    // States that play the same clip as one of those, and are taken as that one: how far round they turn them the game does in its code, as
    // the viewer does. For some, such as Sunbringer, the one for turning right round is not left before the clip is over, long after it has
    // turned them. They would stand there with a key held down: so they leave it as the one for a quarter (docs/driving.md).
    static readonly Dictionary<string, string> alike = new()
    {
        ["TurnAround_45_L"] = "TurnAround_90_L", ["TurnAround_180_L"] = "TurnAround_90_L",
        ["TurnAround_45_R"] = "TurnAround_90_R", ["TurnAround_180_R"] = "TurnAround_90_R",
    };
    const int Moving = ToWalk | ToRun | ToSprint | ToTurnBack, All = Moving | ToStand | ToTurnLeft | ToTurnRight | ToStandHolding;

    // The bones that are looked at to tell where the feet are, the balls of the feet first. The game calls them so for everybody, but for another form, whose skeleton has another
    // number in its name.
    static readonly string[] watched = { "Bip001 L Toe0", "Bip001 R Toe0", "Bip001 L Foot", "Bip001 R Foot" };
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
        public string Name;            // of its state in the controller, that of town or, if the clip is of one, that of a fight
        public int Kind, Pace, Poses, Frames;  // of one that goes round, without its last, which is its first again
        public Vector3 Round;          // how far a round of it goes
        public bool[][] Down;          // for each pose, whether each foot is on the ground and stays there
        public float LowestBall = float.MaxValue, LowestAnkle = float.MaxValue;
    }

    const float still = .3f, low = .05f;  // metres a second, metres: a foot slower than this, and with its ball lower, is on the ground

    // Where a clip has those bones: for each frame of its length all of them, as seen from the middle of the figure.
    static Vector3[][] PlacesIn(Clip clip, List<Transform> bones, int[] parents, int[] look)
    {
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
        return Enumerable.Range(0, (int)MathF.Round(clip.Length * clip.Rate) + 1).Select(pose => look.Select(bone => Where(bone, pose).Place).ToArray()).ToArray();
    }

    static DrivenClip Measure(Clip clip, List<Transform> bones, int[] parents, int[] look)
    {
        var measured = new DrivenClip { Clip = clip };
        var places = PlacesIn(clip, bones, parents, look);
        int last = places.Length - 1;
        int middle = look.Length - 1;  // their hips
        measured.Poses = clip.GoesRound ? last : last + 1;
        measured.Round = clip.GoesRound ? places[last][middle] - places[0][middle] : Vector3.Zero;
        measured.Round.Y = 0;
        measured.Down = new bool[measured.Poses][];
        for (int pose = 0; pose < measured.Poses; pose++)
        {
            // From the pose before to the one after; a round goes on from the one before it.
            bool first = pose == 0, over = first && clip.GoesRound;
            int before = first ? (over ? last - 1 : 0) : pose - 1, after = Math.Min(pose + 1, last);
            float rate = clip.Rate / (over ? 2 : Math.Max(after - before, 1));
            var speeds = Enumerable.Range(0, look.Length).Select(i =>
                (places[after][i] - places[before][i] + (over ? measured.Round : Vector3.Zero)) * rate).ToArray();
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

    // ---- The controller: where one clip is left for another ----

    const int OnlyHoldingAttack = 1, OnlyNotMashing = 2;  // Only in src/character.h

    // How the game compares a number with a condition's (AnimatorConditionMode, and the game's own 9).
    const int If = 1, IfNot = 2, Greater = 3, Less = 4, Equal = 6, NotEqual = 7, AtLeast = 9;

    // What a condition of the controller asks of the one who drives them: for which wishes it holds, and from which frame of the clip they
    // are in to which, and after how many frames in it.
    sealed class Asks
    {
        public int When = All, First, Last = int.MaxValue, Played, Pressed, Only;
    }

    static void Ask(Asks asks, string what, int mode, float than, bool inFight, PressedKey key, (int Number, bool IsThird) form, bool stronger, bool holdsAlone)  // null for no key
    {
        // The key to attack is kept down, or pressed again and again. Sunna's controller asks for neither.
        if (inFight && form.Number > 0 && what is ("Bool_HoldAttackA" or "Bool_CanHoldAttackA" or "Bool_IsClicking"))
        {
            if (mode != (what == "Bool_IsClicking" ? IfNot : If)) throw Wrong($"the controller asks {what} by {mode}");
            if (what == "Bool_HoldAttackA") asks.Only |= OnlyHoldingAttack;
            else if (what == "Bool_IsClicking") asks.Only |= OnlyNotMashing;
            else if (holdsAlone) asks.When = 0;
            return;
        }
        if (inFight && (what == HersNext || strongerOutOf.Values.Any(x => x.Says == what)))
        {
            if (mode is not (If or IfNot)) throw Wrong($"the controller asks {what} by {mode}");
            bool so = what == HersNext ? form.Number == 2 && key?.Says("Bool_CanUseExQTE") == true : stronger;
            if (so != (mode == If)) asks.When = 0;
            return;
        }
        if (inFight && keys.Any(k => k.Says(what)))
        {
            bool so = key?.Says(what) ?? false;
            int number = so ? key.NumberOf(what) : 0;
            if (!(mode switch { If => so, IfNot => !so, Equal => number == than, NotEqual => number != than, _ => throw Wrong($"the controller asks {what} by {mode}") }))
                asks.When = 0;
            if (mode == If && what == key?.Pulls) asks.Pressed = key.Press;
            return;
        }
        if (inFight && neverSo.IsMatch(what))
        {
            if (mode is not (IfNot or NotEqual)) asks.When = 0;
            return;
        }
        int Unless(int wishes) => mode == If ? wishes : mode == IfNot ? All & ~wishes : throw Wrong($"the controller asks {what} by {mode}");
        int Frame() => (int)MathF.Round(than) + (mode == Greater ? 1 : 0);
        switch (what)
        {
            // To turn round where they stand is asked by the trigger for it alone.
            case "Bool_IsMoving": asks.When &= mode == IfNot ? ToStand | ToStandHolding : Unless(Moving); break;
            case "Bool_IsWalking": asks.When &= Unless(ToWalk); break;
            case "Bool_WalkToRun": asks.When &= Unless(Moving & ~ToWalk); break;
            case "Bool_HoldEvade": asks.When &= Unless(ToSprint | ToStandHolding); break;
            case "Int_P1P2": if (mode is not (Equal or NotEqual) || form.Number == than != (mode == Equal)) asks.When = 0; break;
            case "Int_CurEvadeIndex": if (mode != Equal || than != 0) asks.When = 0; break;  // Lindverne's, and always the first here
            case "Bool_P3Active": if (form.IsThird != (mode == If)) asks.When = 0; break;
            case "Trigger_TurnBack": asks.When &= Unless(ToTurnBack); break;
            case "Trigger_TurnAround": asks.When &= Unless(ToTurnLeft | ToTurnRight); break;
            // Keys go all the way, as a stick pushed far: below that it is only that they walk or stand.
            case "Float_JoyStickForce": asks.When &= mode == Less ? ToStand | ToStandHolding | ToWalk : Moving; break;
            // Which side they turn round to; how far round, the viewer does as the game's code does.
            case "Float_TargetDirY": asks.When &= mode == Less && than <= 0 ? All & ~ToTurnRight : mode == Greater && than >= 0 ? All & ~ToTurnLeft : All; break;
            // The viewer's key for sprinting is held: so they sprint in the game unless it is set to keep on sprinting once pressed.
            case "Bool_MainCityKeepRunning": asks.When &= Unless(0); break;
            case "Trigger_PressEvade": asks.When = 0; break;
            // Somebody the game moves by itself, and one who does something else once nothing was asked of them for long: the viewer has neither.
            case "Bool_AIEnabled" or "Bool_AFKActive": asks.When &= Unless(0); break;
            case "Int_MoveType": break;
            case "FrameCount":
                if (mode == Less) asks.Last = Math.Min(asks.Last, (int)MathF.Round(than) - 1);
                else if (mode is AtLeast or Greater) asks.First = Math.Max(asks.First, Frame());
                else throw Wrong($"the controller asks FrameCount by {mode}");
                break;
            case "Int_PlayedFrameCount":
                if (mode is not (AtLeast or Greater)) throw Wrong($"the controller asks Int_PlayedFrameCount by {mode}");
                asks.Played = Math.Max(asks.Played, Frame());
                break;
            default: throw Wrong($"the controller asks {what}, which the viewer does not know");
        }
    }

    // To is the driven clip; behind the last of them come the states of other forms into which one leads.
    sealed record Crossing(int From, int First, int Last, int Played, int When, int Pressed, int To, bool Exits, float Start, float By, float Blend, int Only = 0);
    sealed record OfOther(string Wanted, string State);

    // All the places where they leave one clip for another, as that controller has them, of town or of a fight: of each state those that lead to another
    // they are driven by, in the order the game tries them, where it tries what comes from any state first. That they leave from where they
    // stand in town only: there the viewer asks them to turn round, as the game's code does.
    static List<Crossing> ReadCrossings(AnimatorController controller, Func<uint, string> named, List<DrivenClip> clips, bool inFight, string wanted, List<OfOther> others, HashSet<string> strongerOut)
    {
        var form = formsInFights.GetValueOrDefault(wanted);
        var machine = controller.m_Controller.m_StateMachineArray[0];
        var states = machine.m_StateConstantArray;
        string StateName(uint state) => state < states.Count ? named(states[(int)state].m_NameID) : null;
        int DrivenOf(string state) => state == null ? -1 : clips.FindIndex(c => c.Clip.Fights == inFight && c.Name == (alike.GetValueOrDefault(state) ?? state));
        string OtherWith(string state) => !inFight || form.Number == 0 ? null : formsInFights.Keys.FirstOrDefault(f => f != wanted && fights[f].Any(s => s.State == state));
        // The same, or behind the last of the clips the state of another form that has it; -1 for neither.
        int DrivenOrOther(string state)
        {
            int own = DrivenOf(state);
            if (own >= 0 || OtherWith(state) is not { } whose) return own;
            var other = new OfOther(whose, state);
            if (!others.Contains(other)) others.Add(other);
            return clips.Count + others.IndexOf(other);
        }
        // Where the key held leads on by itself as well as to the held attack, which takes what a player earns, the viewer has it lead on: there is nothing to earn, and else those ways were never seen.
        var holdsAlone = states.Where(s => s.m_TransitionConstantArray.Select(t => t.m_ConditionConstantArray.Select(c => named(c.m_EventID)).ToList())
            .Any(asked => asked.Contains("Bool_HoldAttackA") && !asked.Contains("Bool_CanHoldAttackA") && !asked.Any(what => what != "Bool_HoldAttackA" && neverSo.IsMatch(what)))).Select(s => named(s.m_NameID)).ToHashSet();

        Asks AsksOf(IEnumerable<ConditionConstant> conditions, PressedKey key, int from)
        {
            var asks = new Asks();
            foreach (var c in conditions) Ask(asks, named(c.m_EventID), (int)c.m_ConditionMode, c.m_EventThreshold, inFight, key, form, strongerOut.Contains(clips[from].Name), holdsAlone.Contains(clips[from].Name));
            return asks;
        }
        // Where a selector (the way into or out of a group of states) takes them for that wish and that key; -1 for nowhere they are driven.
        int Selected(uint selector, int wish, PressedKey key, int from)
        {
            foreach (var t in machine.m_SelectorStateConstantArray[(int)selector - 30000].m_TransitionConstantArray)
                if (AsksOf(t.m_ConditionConstantArray, key, from) is { Only: 0 } asked && (asked.When & wish) != 0)  // none asks there for a key that is held
                    return t.m_Destination >= 30000 ? Selected(t.m_Destination, wish, key, from) : DrivenOrOther(StateName(t.m_Destination));
            return -1;
        }

        var crossings = new List<Crossing>();
        void Add(int from, TransitionConstant t)
        {
            AddFor(from, t, null);
            if (inFight) foreach (var key in keys.Where(k => !k.OfThird || form.IsThird)) AddFor(from, t, key);
        }
        void AddFor(int from, TransitionConstant t, PressedKey key)
        {
            var leaves = clips[from];
            bool goesOn = t.m_DestinationState >= 30000;
            if (!goesOn && DrivenOf(StateName(t.m_DestinationState)) < 0 && OtherWith(StateName(t.m_DestinationState)) == null) return;
            var asks = AsksOf(t.m_ConditionConstantArray, key, from);
            if (key != null && asks.Pressed == 0) return;  // it does not take that key
            asks.When &= inFight ? ToStand | ToStandHolding | Moving : ~ToStandHolding;  // in a fight they turn round where they stand by no clip
            if (t.m_UseFrameCount && t.m_TotalFramesSrc != 0 && t.m_TotalFramesSrc != leaves.Frames)
                throw Wrong($"the controller has {t.m_TotalFramesSrc} frames of {leaves.Name}, its clip {leaves.Frames}");
            int first = asks.First, last = Math.Min(asks.Last, leaves.Poses - 1);
            if (t.m_HasExitTime)
            {
                int exit = t.m_UseFrameCount ? t.m_FrameCount : (int)MathF.Round(t.m_ExitTime * leaves.Frames);
                int latest = Math.Min(asks.Last, leaves.Poses - 1 + (leaves.Clip.GoesRound ? 1 : 0));  // of one that goes round, also as it begins again
                if (exit < first || exit > latest) return;
                if (exit == leaves.Poses) asks.Played = Math.Max(asks.Played, 1);  // as the round ends, and not as they come in at its beginning
                first = last = exit % leaves.Poses;
            }
            bool exits = t.m_HasExitTime;
            if (asks.Only != 0 && (exits || asks.Pressed != 0)) throw Wrong($"{leaves.Name} is left by a key that is held in a way that is not known here");
            // Turned round, they go on from that frame on, and not only as it is passed: a key pressed later is answered at once too.
            if (exits && goesOn && leaves.Kind == TurnsRound)
                (exits, last) = (false, leaves.Poses - 1);
            if (first > last || asks.When == 0) return;
            var to = new Dictionary<int, int>();  // the driven clip for each wish
            for (int wish = 1; wish <= All; wish <<= 1)
                if ((asks.When & wish) != 0)
                {
                    int there = goesOn ? Selected(t.m_DestinationState, wish, key, from) : DrivenOrOther(StateName(t.m_DestinationState));
                    if (there >= 0 && key?.Leads != null) there = DrivenOf(key.LeadsTo(form));
                    if (there >= 0) to[wish] = there;
                }
            foreach (int there in to.Values.Distinct())
            {
                // How long a clip of another form is does not matter in what leads there.
                bool ofOther = there >= clips.Count;
                if (ofOther && (!t.m_UseFrameCount || t.m_AutoTransitionOffset || !t.m_HasFixedDuration)) throw Wrong($"{leaves.Name} leads into {others[there - clips.Count].State} by a measure of that");
                float lengthFrom = leaves.Clip.Length, lengthTo = ofOther ? 0 : clips[there].Clip.Length;
                // From the beginning, or so far in, or as far into it as they are in this one, by the game's own measure.
                float start = t.m_AutoTransitionOffset ? t.m_AutoTransitionOffsetValue * t.m_AutoTransitionOffsetRatio * lengthTo
                    : t.m_UseFrameCount ? t.m_TransitionOffsetCount / (ofOther ? FramesASecond : clips[there].Clip.Rate) : t.m_TransitionOffset * lengthTo;
                float by = t.m_AutoTransitionOffset ? t.m_AutoTransitionOffsetRatio * lengthTo / lengthFrom : 0;
                if (key?.Leads != null) start = by = 0;
                float blend = t.m_HasFixedDuration ? t.m_TransitionDuration : t.m_TransitionDuration * lengthFrom;
                int when = to.Where(x => x.Value == there).Sum(x => x.Key);
                var crossing = new Crossing(from, first, last, asks.Played, when, asks.Pressed, there, exits, start, by, blend, asks.Only);
                if (!crossings.Any(c => c with { Start = 0, By = 0, Blend = 0 } == crossing with { Start = 0, By = 0, Blend = 0 }))
                    crossings.Add(crossing);
            }
        }
        for (int from = 0; from < clips.Count; from++)
        {
            if (clips[from].Clip.Fights != inFight) continue;
            if (clips[from].Kind == Stands && !inFight)
                foreach (var t in machine.m_AnyStateTransitionConstantArray) Add(from, t);
            int state = Enumerable.Range(0, states.Count).First(s => named(states[s].m_NameID) == clips[from].Name);
            foreach (var t in states[state].m_TransitionConstantArray) Add(from, t);
            foreach (var follows in inFight && form.IsThird ? followUps.Where(f => f.State == clips[from].Name) : Array.Empty<(string State, int First)>())
                foreach (var (press, into) in followUpKeys.SelectMany(press => followUpStates.Select(into => (press, into))))
                    crossings.Add(new(from, follows.First, clips[from].Poses - 1, 0, ToStand | ToStandHolding | Moving, press, DrivenOrOther(into), false, 0, 0, 0, WhoWasBefore));
        }
        return crossings;
    }

    // ---- Writing it down ----

    static void WriteNotDriven(BinaryWriter w)
    {
        for (int i = 0; i < 4 + legs.Length + 28; i++) w.Write(0);
    }

    static int[] ParentsOf(List<Transform> bones) => bones.Select(b => bones.IndexOf(Parent(b))).ToArray();

    // The bone that is called so on a character's own skeleton; -1 if there is none.
    static int BoneCalled(string name, List<Transform> bones)
    {
        var skeleton = bones.Select(b => Regex.Match(NameOf(b), "^(Bip[0-9]+) Pelvis$")).FirstOrDefault(m => m.Success)?.Groups[1].Value;
        return bones.FindIndex(b => NameOf(b) == name.Replace("Bip001", skeleton));
    }

    static AnimatorController ControllerOf(Animator animator, Bundles bundles) =>
        animator == null ? null : bundles.Follow<AnimatorController>(animator, animator.m_Controller.Cast<AnimatorController>());

    static string Named(AnimatorController controller, uint id) => controller.m_TOS.TryGetValue(id, out var name) ? name : id.ToString();

    // The clips of those states of a controller; null if it has not all of them, which it says. An outfit's own clip that is played instead of the default
    // outfit's is in the file as the clip of that name.
    static List<DrivenClip> ClipsOf(AnimatorController controller, IEnumerable<(string State, int Kind, int Pace)> wanted, List<Clip> all, Bundles bundles,
        Func<Clip, DrivenClip> measure)
    {
        var states = controller.m_Controller.m_StateMachineArray[0].m_StateConstantArray;
        var clips = new List<DrivenClip>();
        foreach (var (name, kind, pace) in wanted)
        {
            var state = states.FirstOrDefault(s => Named(controller, s.m_NameID) == name);
            var node = state?.m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).FirstOrDefault(n => n.m_ClipID != uint.MaxValue);
            var played = node == null ? null : bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID]);
            var clip = played == null ? null : all.FirstOrDefault(c => c.Frames > 0 && c.Name == played.m_Name)
                ?? all.FirstOrDefault(c => c.Frames > 0 && played.m_Name.EndsWith($"_Ani_{c.Rest}"));
            if (clip == null)
            {
                Console.WriteLine($"  the controller {controller.m_Name} has no state {name} with a clip of theirs");
                return null;
            }
            var measured = measure(clip);
            (measured.Name, measured.Kind, measured.Pace) = (name, kind, pace);
            measured.Frames = (int)MathF.Round(clip.Length * clip.Rate);
            clips.Add(measured);
        }
        return clips;
    }

    static void WriteDriving(BinaryWriter w, string wanted, List<Clip> all, List<Transform> bones, Bundles bundles, Figure figure)
    {
        var parents = ParentsOf(bones);
        int Bone(string name) => BoneCalled(name, bones);
        var look = watched.Append(hips).Select(Bone).ToArray();
        var leg = legs.Select(Bone).ToArray();
        var controller = ControllerOf(figure.InTown, bundles);
        if (controller == null || look.Contains(-1) || leg.Contains(-1))
        {
            Console.WriteLine($"  cannot be driven: there is no {(controller == null ? "controller of the figure in town" : "leg or hand as expected")}");
            WriteNotDriven(w);
            return;
        }
        var clips = ClipsOf(controller, driven, all, bundles, clip => Measure(clip, bones, parents, look));
        if (clips == null)
        {
            Console.WriteLine("  so they cannot be driven");
            WriteNotDriven(w);
            return;
        }
        int inTown = clips.Count;
        var others = new List<OfOther>();
        var crossings = ReadCrossings(controller, id => Named(controller, id), clips, false, wanted, others, new());
        var inFight = fights.ContainsKey(wanted) ? ControllerOf(figure.InFight, bundles) : null;
        if (inFight == null) Console.WriteLine($"  cannot fight: {(fights.ContainsKey(wanted) ? "there is no controller of the figure in a fight" : "Fighting.cs has no attacks of theirs yet")}");
        else if (ClipsOf(inFight, fights[wanted], all, bundles, clip => Measure(clip, bones, parents, look)) is { } fighting)
        {
            clips.AddRange(fighting);
            var ofFight = ReadCrossings(inFight, id => Named(inFight, id), clips, true, wanted, others, StrongerOutOf(figure.Of.Wanted, bundles));
            crossings = IntoFight(clips, ofFight).Concat(crossings).OrderBy(c => c.From).Concat(ofFight).ToList();  // a key first; that keeps their order
        }

        DrivenClip Called(string name) => clips.First(c => c.Name == name);  // in town: those stand first
        float SpeedOf(string name) => Called(name).Round.Length() / Called(name).Clip.Length;
        var numbers = found.GetValueOrDefault(wanted, unsearched);
        if (!found.ContainsKey(wanted)) Console.WriteLine($"  the numbers of driving were not searched for {wanted} yet: tools/search_driving.py does it");
        var body = built.GetValueOrDefault(wanted, unbuilt);
        if (!built.ContainsKey(wanted)) Console.WriteLine($"  how far their feet and hips may go was not set for {wanted} yet: it is as for somebody of Sunna's size");
        w.Write(clips.Count);
        w.Write(crossings.Count);
        w.Write(others.Count);
        var partners = clips.SelectMany((c, i) => c.Clip.Fights ? SeenBeside(wanted, c, figure, bundles).Select(b => (Number: i, By: b)) : Array.Empty<(int Number, Partner By)>()).ToList();
        w.Write(partners.Count);
        foreach (int bone in leg) w.Write(bone);
        WriteNumbers(w, numbers.TurnsQuickly);
        WriteNumbers(w, numbers.TurnsAtMost);
        WriteNumbers(w, numbers.Astray, numbers.LeftBehind, numbers.LeftFar, numbers.StepTakes, numbers.LetsGo);
        WriteNumbers(w, body.Furthest, body.FurthestTurned, low, body.NearTheGround, body.ComesDownIn, body.LowestStep, body.HighestStep, body.Deepest,
            body.AstrayAtRest, body.TurnedAtRest, body.SetsOffFor, body.TurnsBackFrom * MathF.PI / 180, body.TurnsRoundFrom * MathF.PI / 180);
        WriteNumbers(w, clips.Take(inTown).Min(c => c.LowestBall), clips.Take(inTown).Min(c => c.LowestAnkle));
        foreach (var clip in clips)
        {
            WriteName(w, clip.Name);
            var seen = clip.Clip.Fights ? clip.Clip.SeenInState.GetValueOrDefault(clip.Name, new()) : new();
            foreach (int x in new[] { all.IndexOf(clip.Clip), clip.Kind, clip.Pace, clip.Poses, seen.Count }) w.Write(x);
            foreach (var down in clip.Down) w.Write((down[0] ? 1 : 0) | (down[1] ? 2 : 0));
            WriteTracks(w, seen);
        }
        foreach (var c in crossings)
        {
            foreach (int x in new[] { c.From, c.First, c.Last, c.Played, c.When, c.Pressed, c.To, c.Exits ? 1 : 0, c.Only }) w.Write(x);
            WriteNumbers(w, c.Start, c.By, c.Blend);
        }
        foreach (var other in others)
        {
            WriteName(w, other.Wanted == figure.Of.Wanted ? figure.Of.Called : Words(other.Wanted));
            WriteName(w, other.State);
        }
        foreach (var (number, by) in partners)
        {
            w.Write(number);
            WriteName(w, by.Form == figure.Of.Wanted ? figure.Of.Called : Words(by.Form));
            WriteWords(w, by.Clip, NoteSize);
            WriteNumbers(w, by.From, by.Until, by.Begins, by.Aside, by.Ahead);
        }
        WriteEnergy(w, wanted, figure, clips, bundles);
        if (partners.Count > 0) Console.WriteLine($"  seen beside her: {string.Join(", ", partners.Select(x => $"{Words(x.By.Form)} in {clips[x.Number].Name}"))}");
        if (others.Count > 0) Console.WriteLine($"  led into other forms: {string.Join(", ", others.Select(o => $"{o.State} of {Words(o.Wanted)}"))}");
        Console.WriteLine($"  driven by {clips.Count} clips, with {crossings.Count} places to leave one for another: walks {SpeedOf("Walk_Loop"):F2}, runs {SpeedOf("Run_Loop"):F2}, sprints {SpeedOf("Sprint"):F2} m/s");
    }
}
