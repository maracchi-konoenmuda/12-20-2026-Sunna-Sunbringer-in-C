// How a character attacks and evades by keys, for the data file: the states of their controller in a fight that they are driven by, beside
// those of town (Driving.cs), and which key each of its triggers is. Whoever adds an attack adds its states here, and its trigger if it has
// one of its own; where it can be left for what else, the controller says.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int Acts = 6;  // DrivenKind in src/character.h

    // The triggers that a key of the viewer pulls (Press in src/character.h).
    static readonly Dictionary<string, int> presses = new() { ["Trigger_PressAttackA"] = 1, ["Trigger_PressEvade"] = 2 };

    // What the controller asks in a fight and nothing in the viewer brings about: hits, comrades, keys that are not there yet, and what a player
    // earns for them.
    static readonly Regex neverSo = new("^(Trigger_(Hit|PressAid|PressExQTE|PressQTESolo|PressAttackB|PerfectEvade|Switch_In|Switch_Out|EtherEyes|Interactive|AFK)" +
        "|Bool_(HoldAttackB|QTESolo|ForcedDodge|IsOverheat|UnLockExSp[0-9]+|[A-Za-z]+Card[0-9]+_Upgrade[0-9]+)|Int_(BranchIndex|SwitchType_In|SwitchType_Out|AFKType|HitEffect|GroundHitIndex|HitForwardType))$");

    // How everybody moves in a fight, the one they stand in first: what they do in each and how fast. It has no sprint.
    static readonly (string State, int Kind, int Pace)[] movesInFight =
    {
        ("Idle", Stands, Walks),
        ("Walk_Start", SetsOff, Walks), ("Walk_Start_End", Stops, Walks), ("Walk_Loop", Goes, Walks), ("Walk_End", Stops, Walks),
        ("Run_Loop", Goes, Runs), ("Run_End", Stops, Runs), ("TurnBack", TurnsBack, Runs),
        ("Evade_Front", Acts, Runs), ("Evade_Back", Acts, Walks),
    };

    // And what each does besides; who is not here does not fight yet.
    static readonly Dictionary<string, (string State, int Kind, int Pace)[]> attacks = new()
    {
        ["Summer"] = new[]
        {
            ("Attack_Normal_01", Acts, Walks), ("Attack_Normal_01_End", Stops, Walks), ("Attack_Normal_02", Acts, Walks), ("Attack_Normal_02_End", Stops, Walks),
            ("Attack_Normal_03", Acts, Walks), ("Attack_Normal_03_End", Stops, Walks), ("Attack_Normal_04", Acts, Walks), ("Attack_Normal_04_End", Stops, Walks),
            ("Walk_Start_Normal03", SetsOff, Walks), ("Attack_Rush", Acts, Runs), ("Attack_Rush_End", Stops, Walks),
        },
    };

    // A weapon: the game draws it in a fight alone, as large as the clip has the bones it hangs on. No list says so: every one of her figures has it
    // hidden, and only the clips of a fight give it no size but at the moments when she holds it.
    static bool OnlyInFight(Part part) => !part.Shown && Regex.IsMatch(part.Name, "_Weapon_");

    // The two controllers know nothing of one another. Out of town a key does what it does in the state of a fight that is most like the one
    // they are in: by what they do in town and how fast.
    static string MostLike(int kind, int pace) => kind switch
    {
        SetsOff => "Walk_Start",
        Goes => pace == Walks ? "Walk_Loop" : "Run_Loop",
        TurnsBack => "TurnBack",
        _ => "Idle",
    };

    static List<Crossing> IntoFight(List<DrivenClip> clips, List<Crossing> crossings)
    {
        var into = new List<Crossing>();
        foreach (var (clip, from) in clips.Select((c, i) => (c, i)).Where(x => !x.c.Clip.Fights))
        {
            int like = clips.FindIndex(c => c.Clip.Fights && c.Name == MostLike(clip.Kind, clip.Pace));
            // Turning round where they stand they are on their way, though in a fight there is no such thing.
            into.AddRange(crossings.Where(c => c.From == like && c.Pressed != 0 && c.First == 0).Select(c => c with
            {
                From = from, Last = clip.Poses - 1, By = 0, When = (c.When & ToWalk) != 0 ? c.When | ToTurnLeft | ToTurnRight : c.When,
            }));
        }
        return into;
    }
}
