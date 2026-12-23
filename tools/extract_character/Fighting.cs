// How a character attacks and evades by keys, for the data file: the states of their controller in a fight that they are driven by, beside
// those of town (Driving.cs), and what each key says to it. Whoever adds an attack adds its states here, and its key if it has one of its own;
// where it can be left for what else, the controller says.
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int Acts = 6;  // DrivenKind in src/character.h

    // What a key of the viewer (Press in src/character.h) says to the controller: the trigger it pulls, and what else is then so, or 1. In the game one
    // button does several of these, and its code decides which by how things stand: the special attack is the first EX special once they have the energy,
    // and the second for a while after the first. The viewer has neither energy nor enemies, so each has a key, and what it takes is so.
    // Leads: wherever its trigger leads to an attack, it leads to that one instead, from its beginning.
    sealed record PressedKey(int Press, string Pulls, string Also = null, string Leads = null)
    {
        public bool Says(string what) => what == Pulls || what == Also;
    }
    static readonly PressedKey[] keys =
    {
        new(1, "Trigger_PressAttackA"), new(2, "Trigger_PressEvade"),
        new(4, "Trigger_PressAttackB"), new(8, "Trigger_PressAttackB", "Int_BranchIndex"), new(16, "Trigger_PressAttackB", "Bool_UnLockExSp02"),
        new(32, "Trigger_PressAttackA", "Trigger_PerfectEvade", "Attack_Counter"),  // in the game out of an evade at the last moment alone
        new(64, "Trigger_PressExQTE"), new(128, "Trigger_PressExQTE", Leads: "SwitchIn_Attack"),  // in the game only as she comes in for a comrade
    };

    // What the controller asks in a fight and neither a key nor anything else in the viewer brings about: hits, comrades, a target that is near, a key
    // that is held, and what a player earns for them.
    static readonly Regex neverSo = new("^(Trigger_(Hit|PressAid|PressQTESolo|Switch_In|Switch_Out|EtherEyes|Interactive|AFK)" +
        "|Bool_(HoldAttackB|CloseToTarget|QTESolo|ForcedDodge|IsOverheat|UnLockExSp[0-9]+|[A-Za-z]+Card[0-9]+_Upgrade[0-9]+)|Int_(SwitchType_In|SwitchType_Out|AFKType|HitEffect|GroundHitIndex|HitForwardType))$");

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
            ("Attack_Special_01", Acts, Walks), ("Attack_Special_01_End", Stops, Walks), ("Attack_ExSpecial_01", Acts, Walks), ("Attack_ExSpecial_01_End", Stops, Walks),
            ("Attack_ExSpecial_02", Acts, Walks), ("Attack_ExSpecial_02_End", Stops, Walks), ("Attack_Counter", Acts, Walks), ("Attack_Counter_End", Stops, Walks),
            ("SwitchIn_Attack_Ex_Start", Acts, Walks), ("SwitchIn_Attack_Ex", Acts, Walks), ("SwitchIn_Attack_Ex_End", Stops, Walks),  // her ultimate,
            ("SwitchIn_Attack", Acts, Walks), ("SwitchIn_Attack_End", Stops, Walks),                                                 // and her chain attack
        },
    };

    // A weapon, or what else the table of that names: the game draws it in a fight alone, in the frames that a table of its own has (Zones.cs), and as large as the clip has the bones it hangs on.
    // Every one of her figures has it hidden, and the clips of a fight give it no size but at the moments when she holds it.
    static bool OnlyInFight(Part part) => !part.Shown && (part.AtTimes || Regex.IsMatch(part.Name, "_Weapon_"));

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
