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
    // Leads: wherever its trigger leads to an attack, it leads to that one instead, from its beginning. By the number of the form (formsInFights), 0 for who has none.
    sealed record PressedKey(int Press, string Pulls, string[] Also = null, Dictionary<int, string> Leads = null)
    {
        public bool OfThird;     // of no other form
        public int When = All;   // for which wishes (Driving.cs)
        public (string Of, int Is) Number;  // what is not only so but a number, other than 1
        public int NumberOf(string what) => what == Number.Of ? Number.Is : 1;
        public bool Says(string what) => what == Pulls || Also?.Contains(what) == true;
        public string LeadsTo((int Number, bool IsThird) form) => form.IsThird ? "" : Leads.GetValueOrDefault(form.Number, "");  // the third has neither counter nor chain attack
    }
    static readonly PressedKey[] keys =
    {
        new(1, "Trigger_PressAttackA"), new(2, "Trigger_PressEvade"),
        new(4, "Trigger_PressAttackB"), new(8, "Trigger_PressAttackB", new[] { "Int_BranchIndex" }),
        new(16, "Trigger_PressAttackB", new[] { "Bool_UnLockExSp02", "Bool_HasChainsawPoint", "Bool_HasLancePoint" }),
        new(32, "Trigger_PressAttackA", new[] { "Trigger_PerfectEvade" }, new() { [0] = "Attack_Counter", [1] = "Attack_Counter_01", [2] = "P2_Attack_Counter_01" }),  // in the game out of an evade at the last moment alone
        new(64, "Trigger_PressExQTE", new[] { "Bool_CanUseExQTE" }),
        new(128, "Trigger_PressExQTE", new[] { "Bool_CanUseExQTE" }, new() { [0] = "SwitchIn_Attack", [1] = "SwitchIn_Attack_P1", [2] = "SwitchIn_Attack" }),  // in the game only as she comes in for a comrade
        // The third form meets a blow: 1 is that of an ordinary enemy, 2 that of a mighty one. There is no enemy here, so the key stands for the blow, and for the second while the one to evade is kept down, or Shift.
        new(32, "Trigger_Hit", new[] { "Int_P3ParryLevel" }) { OfThird = true, When = All & ~(ToSprint | ToStandHolding) },
        new(32, "Trigger_Hit", new[] { "Int_P3ParryLevel" }) { OfThird = true, When = ToSprint | ToStandHolding, Number = ("Int_P3ParryLevel", 2) },
    };

    // After she has met one, the assist follow-up. She has it in the controller of her own by which she is a comrade (Attack_ParryAid_L and _H, the same clips as here), from which frame on it says;
    // and there the form who was there before comes in for her, whichever that was. The viewer has no comrade: so the key to attack brings the one, and the special attack the other.
    // A light blow is met in two clips here and in one there: that is as long as the first and the part of the second that is played.
    static readonly (string State, int First, int Press, string Into)[] followUps =
    {
        ("P3_Parry_L", 10, 1, "Attack_AssaultAid"), ("P3_Parry_L", 10, 4, "P2_Attack_AssaultAid"), ("P3_Parry_L_End", 0, 1, "Attack_AssaultAid"), ("P3_Parry_L_End", 0, 4, "P2_Attack_AssaultAid"),
        ("P3_Parry_H", 30, 1, "Attack_AssaultAid"), ("P3_Parry_H", 30, 4, "P2_Attack_AssaultAid"),
    };

    // What the controller asks in a fight and neither a key nor anything else in the viewer brings about: hits, comrades, a target that is near, the key for the special attack
    // that is held, and what a player earns for them. That Sunbringer's held attack takes points that only blows which land bring in is left out (Ask in Driving.cs): for Sunna the key held is never so.
    static readonly Regex neverSo = new("^(Trigger_(Hit|PressAid|PressQTESolo|Switch_In|Switch_Out|EtherEyes|Interactive|AFK|P3LightGPSuccess|SawExplode)" +
        "|Bool_(HoldAttackA|HoldAttackB|CanHoldAttackA|EnableBranchAttack|IsClicking|Has[A-Za-z]+Point|CanEnhanceSwitch|CanUseExQTE|IsEnhance|IsFrozen|Talent_[0-9]+|CloseToTarget|QTESolo|ForcedDodge|IsOverheat|UnLockExSp[0-9]+" +
        "|[A-Za-z]+Card[0-9]+_Upgrade[0-9]+)|Int_(SwitchType_In|SwitchType_Out|AFKType|HitEffect|GroundHitIndex|HitForwardType|P3ParryLevel))$");

    // Of the two ultimates of Sunbringer the game has Lindverne's first, and hers once that has struck an enemy who staggers. There is none here: each form has her own.
    const string HersNext = "Bool_HasVoidPoint";

    // In some states the special attack is the stronger one: a setting of the game says in which.
    static readonly Dictionary<string, (string Setting, string Says)> strongerOutOf = new() { ["Sunbringer"] = ("EnhanceSwitchControl", "Bool_CanEnhanceSwitch") };
    static HashSet<string> StrongerOutOf(string character, Bundles bundles) => strongerOutOf.TryGetValue(character, out var of)
        ? ReadSetting(Named<TextAsset>(bundles, effectPlaces[character].Settings, $"{character}_{of.Setting}").m_Script).List("AbilityMixins").SelectMany(m => m.List("ConfigList")).Select(c => c.Text("AnimatorStateName")).ToHashSet()
        : new();

    // Which of a character's forms fights, as their controller tells them apart. The third stands beside either of the others in the game, and does nothing here that asks beside whom.
    static readonly Dictionary<string, (int Number, bool IsThird)> formsInFights = new() { ["Lindverne"] = (1, false), ["Sunbringer"] = (2, false), ["CampusLead"] = (1, true) };

    // How most move in a fight, the one they stand in first: what they do in each and how fast. It has no sprint.
    static readonly (string State, int Kind, int Pace)[] movesInFight =
    {
        ("Idle", Stands, Walks),
        ("Walk_Start", SetsOff, Walks), ("Walk_Start_End", Stops, Walks), ("Walk_Loop", Goes, Walks), ("Walk_End", Stops, Walks),
        ("Run_Loop", Goes, Runs), ("Run_End", Stops, Runs), ("TurnBack", TurnsBack, Runs),
        ("Evade_Front", Acts, Runs), ("Evade_Back", Acts, Walks),
    };

    // All that each is driven by in a fight; who is not here does not fight yet. All of a character's forms are in one controller, the character's own, and each has states of her own there.
    // Some lead into a state of another form: there the one leaves and the other goes on at once.
    static readonly Dictionary<string, (string State, int Kind, int Pace)[]> fights = new()
    {
        ["Summer"] = movesInFight.Concat(new[]
        {
            ("Attack_Normal_01", Acts, Walks), ("Attack_Normal_01_End", Stops, Walks), ("Attack_Normal_02", Acts, Walks), ("Attack_Normal_02_End", Stops, Walks),
            ("Attack_Normal_03", Acts, Walks), ("Attack_Normal_03_End", Stops, Walks), ("Attack_Normal_04", Acts, Walks), ("Attack_Normal_04_End", Stops, Walks),
            ("Walk_Start_Normal03", SetsOff, Walks), ("Attack_Rush", Acts, Runs), ("Attack_Rush_End", Stops, Walks),
            ("Attack_Special_01", Acts, Walks), ("Attack_Special_01_End", Stops, Walks), ("Attack_ExSpecial_01", Acts, Walks), ("Attack_ExSpecial_01_End", Stops, Walks),
            ("Attack_ExSpecial_02", Acts, Walks), ("Attack_ExSpecial_02_End", Stops, Walks), ("Attack_Counter", Acts, Walks), ("Attack_Counter_End", Stops, Walks),
            ("SwitchIn_Attack_Ex_Start", Acts, Walks), ("SwitchIn_Attack_Ex", Acts, Walks), ("SwitchIn_Attack_Ex_End", Stops, Walks),  // her ultimate,
            ("SwitchIn_Attack", Acts, Walks), ("SwitchIn_Attack_End", Stops, Walks),                                                 // and her chain attack
        }).ToArray(),
        ["Sunbringer"] = new[]
        {
            ("P2_Idle", Stands, Walks),
            ("P2_Walk_Start", SetsOff, Walks), ("P2_Walk_Start_End", Stops, Walks), ("P2_Walk_Loop", Goes, Walks), ("P2_Walk_End", Stops, Walks),
            ("P2_Run_Loop", Goes, Runs), ("P2_Run_End", Stops, Runs), ("P2_TurnBack", TurnsBack, Runs),
            ("P2_Evade_Front_01", Acts, Runs), ("P2_Evade_Back_01", Acts, Walks),
            ("P2_Attack_Normal_01", Acts, Walks), ("P2_Attack_Normal_01_End", Stops, Walks), ("P2_Attack_Normal_02", Acts, Walks), ("P2_Attack_Normal_02_End", Stops, Walks),
            ("P2_Attack_Normal_03", Acts, Walks), ("P2_Attack_Normal_03_End", Stops, Walks), ("P2_Attack_Normal_04", Acts, Walks), ("P2_Attack_Normal_04_End", Stops, Walks),
            ("P2_Normal_01_To_Walk", SetsOff, Walks), ("P2_Attack_Rush_01", Acts, Runs), ("P2_Attack_Rush_01_End", Stops, Walks),
            ("Dash_Loop_Start", Goes, Sprints), ("Dash_Loop", Goes, Sprints), ("Dash_Evade", Acts, Sprints), ("Dash_Attack_01", Acts, Sprints),
            ("P2_Attack_Counter_01", Acts, Walks), ("P2_Attack_Counter_01_End", Stops, Walks),
            ("P2_Attack_Normal_Enhance", Acts, Walks), ("P2_Attack_Normal_Enhance_End", Stops, Walks),  // the key to attack held,
            ("P2_Attack_AssaultAid", Acts, Walks), ("P2_Attack_AssaultAid_End", Stops, Walks),          // and the assist follow-up
            // By these she comes in for Lindverne.
            ("P1_SwitchTo_P2", Acts, Walks), ("Attack_P1_SwitchTo_P2_01", Acts, Walks), ("Attack_P1_SwitchTo_P2_01_End", Stops, Walks),
            ("Attack_P1_SwitchTo_P2_01_Enhance", Acts, Walks), ("Attack_P1_SwitchTo_P2_01_Enhance_End", Stops, Walks), ("Attack_P1_SwitchTo_P2_02", Acts, Walks), ("Attack_P1_SwitchTo_P2_02_End", Stops, Walks),
            ("SwitchIn_Attack_Ex_Start", Acts, Walks), ("SwitchIn_Attack_Ex", Acts, Walks), ("SwitchIn_Attack_Ex_End", Stops, Walks), ("SwitchIn_Attack", Acts, Walks), ("SwitchIn_Attack_End", Stops, Walks),
        },
        ["Lindverne"] = new[]
        {
            ("Idle", Stands, Walks),
            ("Walk_Start", SetsOff, Walks), ("Walk_Start_End", Stops, Walks), ("Walk_Loop", Goes, Walks), ("Walk_End", Stops, Walks),
            ("Run_Loop", Goes, Runs), ("Run_End", Stops, Runs), ("TurnBack", TurnsBack, Runs),
            ("Evade_Front_01", Acts, Runs), ("Evade_Back_01", Acts, Walks),
            ("Attack_Normal_01", Acts, Walks), ("Attack_Normal_01_End", Stops, Walks), ("Attack_Normal_02", Acts, Walks), ("Attack_Normal_02_End", Stops, Walks),
            ("Attack_Normal_03", Acts, Walks), ("Attack_Normal_03_End", Stops, Walks), ("Attack_Normal_04", Acts, Walks), ("Attack_Normal_04_Explode", Acts, Walks), ("Attack_Normal_04_End", Stops, Walks),
            ("Normal_01_To_Walk", SetsOff, Walks), ("Normal_04_To_Walk", SetsOff, Walks), ("Attack_Rush_01", Acts, Runs), ("Attack_Rush_01_End", Stops, Walks),
            ("Attack_Counter_01", Acts, Walks), ("Attack_Counter_01_End", Stops, Walks),
            ("Attack_AssaultAid", Acts, Walks), ("Attack_AssaultAid_Explode", Acts, Walks), ("Attack_AssaultAid_End", Stops, Walks),
            // By these she comes in for Sunbringer.
            ("P2_SwitchTo_P1", Acts, Walks), ("Attack_P2_SwitchTo_P1_01", Acts, Walks), ("Attack_P2_SwitchTo_P1_01_End", Stops, Walks),
            ("Attack_P2_SwitchTo_P1_01_Enhance", Acts, Walks), ("Attack_P2_SwitchTo_P1_01_Enhance_End", Stops, Walks), ("Attack_P2_SwitchTo_P1_02", Acts, Walks), ("Attack_P2_SwitchTo_P1_02_End", Stops, Walks),
            ("SwitchIn_Attack_Ex_P2_Start", Acts, Walks), ("SwitchIn_Attack_Ex_P2", Acts, Walks), ("SwitchIn_Attack_Ex_P2_End", Stops, Walks), ("SwitchIn_Attack_P1", Acts, Walks), ("SwitchIn_Attack_P1_End", Stops, Walks),
        },
        // She has no walk in a fight, and one attack.
        ["CampusLead"] = new[]
        {
            ("P3_Idle", Stands, Walks), ("P3_Run_Start", SetsOff, Runs), ("P3_Run_Loop", Goes, Runs), ("P3_Run_End", Stops, Runs), ("P3_TurnBack", TurnsBack, Runs),
            ("P3_Evade_Front", Acts, Runs), ("P3_Evade_Back", Acts, Walks), ("P3_Attack_Light", Acts, Walks),
            ("P3_Parry_L", Acts, Walks), ("P3_Parry_L_End", Acts, Walks), ("P3_Parry_H", Acts, Walks),
        },
    };

    // A weapon, or what else the table of that names: the game draws it in a fight alone, in the frames that a table of its own has (Zones.cs), and as large as the clip has the bones it hangs on.
    // The figures of town have it hidden, and the clips of a fight give it no size but at the moments when she holds it.
    static bool OnlyInFight(Part part) => !part.Shown && (part.Light != null ? part.AtTimes : part.Stuffs.Any(x => x != null) && (part.AtTimes || Regex.IsMatch(part.Name, "_Weapon(_|$)")));

    // The two controllers know nothing of one another. Out of town a key does what it does in the state of a fight that is most like the one
    // they are in: by what they do in town and how fast.
    static int MostLike(DrivenClip clip, List<DrivenClip> clips)
    {
        int First(int kind, int pace) => clips.FindIndex(c => c.Clip.Fights && c.Kind == kind && (pace < 0 || c.Pace == pace) && (kind != Goes || c.Clip.GoesRound));
        if (clip.Kind is not (SetsOff or Goes or TurnsBack)) return First(Stands, Walks);
        // Who has no such pace in a fight has another.
        return new[] { clip.Kind == SetsOff ? -1 : clip.Pace, clip.Pace == Sprints ? Runs : -1, -1 }.Select(pace => First(clip.Kind, pace)).First(like => like >= 0);
    }

    static List<Crossing> IntoFight(List<DrivenClip> clips, List<Crossing> crossings)
    {
        var into = new List<Crossing>();
        foreach (var (clip, from) in clips.Select((c, i) => (c, i)).Where(x => !x.c.Clip.Fights))
        {
            int like = MostLike(clip, clips);
            // Turning round where they stand they are on their way, though in a fight there is no such thing.
            into.AddRange(crossings.Where(c => c.From == like && c.Pressed != 0 && c.First == 0).Select(c => c with
            {
                From = from, Last = clip.Poses - 1, By = 0, When = (c.When & ToWalk) != 0 ? c.When | ToTurnLeft | ToTurnRight : c.When,
            }));
        }
        return into;
    }
}
