// What a character's special attacks cost, and what earns it, for the data file: Sunna's Energy, and what the game calls Sharpness with Sunbringer and her forms. While there is enough the key
// for the special attack brings the first EX special attack, and once that or a held attack has opened it the second.
//
// How much there can be, how fast it comes back and what each attack earns is in the game's tables of numbers. They are FlatBuffers (Google, open source) without their schema, so a column
// has a number here and no name; which one is which was found by comparing all characters. What it takes and costs is in the settings and in the tables of what begins when (EventTables.cs).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    // The game's tables of numbers, by the names their files have: of each character, and of each skill.
    const string numbersOf = "2500353094.blk", ofCharacters = "1397479047159434901", ofSkills = "12615449732325789568";

    // Whose it is: their number in the game; the columns with the most there can be and with what comes back in a hundred seconds, and that of a skill with ten thousandths of what it earns;
    // the setting from which value on there is enough, and the one with what they have at once as they come into a fight, and after how many seconds again.
    sealed record EnergyOf(string Called, int Number, int Most, int Back, int Earns, string Enough, string AtFirst, string Gives, string Again);
    static readonly Dictionary<string, EnergyOf> energies = new()
    {
        // In the game Sunna has it at first only if somebody fitting is in her team. There is no team here, so it is as if there were.
        ["Summer"] = new("Energy", 1491, 35, 36, 8, "SpecialSkill", "MathSkill", "AS_RecoverSP", "AS_RecoverSPCD"),
        ["Sunbringer"] = new("Sharpness", 1601, 88, 89, 32, "SpecialSkill", "UniqueSkill", "AS_RecoverEP_Initial", "AS_RecoverEPCD"),
    };

    // Which skill of that table each attack is, for each form. One of two states goes on in the second. What is not here earns nothing there either.
    static readonly Dictionary<string, (int Skill, string[] States)[]> earning = new()
    {
        ["Summer"] = new[]
        {
            (1491001, new[] { "Attack_Normal_01" }), (1491002, new[] { "Attack_Normal_02" }), (1491003, new[] { "Attack_Normal_03" }), (1491004, new[] { "Attack_Normal_04" }),
            (1491009, new[] { "Attack_Rush" }), (1491010, new[] { "Attack_Counter" }),
        },
        ["Sunbringer"] = new[]
        {
            (1601001, new[] { "P2_Attack_Normal_01" }), (1601002, new[] { "P2_Attack_Normal_02" }), (1601003, new[] { "P2_Attack_Normal_03" }), (1601004, new[] { "P2_Attack_Normal_04" }),
            (1601008, new[] { "P2_Attack_Rush_01" }), (1601009, new[] { "P2_Attack_Counter_01" }), (1601014, new[] { "Dash_Attack_01" }), (1601015, new[] { "P2_Attack_Normal_Enhance" }),
        },
        ["Lindverne"] = new[]
        {
            (1601101, new[] { "Attack_Normal_01" }), (1601102, new[] { "Attack_Normal_02" }), (1601103, new[] { "Attack_Normal_03" }), (1601104, new[] { "Attack_Normal_04", "Attack_Normal_04_Explode" }),
            (1601108, new[] { "Attack_Rush_01" }), (1601109, new[] { "Attack_Counter_01" }),
        },
        ["CampusLead"] = new[] { (1601209, new[] { "P3_Attack_Light" }) },
    };

    // What opens the second EX special attack, and what it ends by. Sunna's is open for some seconds from the first one on. Sunbringer's held attack opens hers and Lindverne's, each once and for
    // as long as it takes: 1 and 2 (Bool_HasLancePoint is Lindverne's, Bool_HasChainsawPoint Sunbringer's). Frame -1 is where the skill starts by the table of the fight.
    const int HersOpen = 1, LindvernesOpen = 2;
    static int OpenFor(string form) => form is "Lindverne" or "CampusLead" ? LindvernesOpen : HersOpen;
    static readonly (string State, int Frame, int Opens, int Closes, string Seconds)[] opening =
    {
        ("Attack_ExSpecial_01", -1, HersOpen, 0, "UniqueSkill.AS_SummerBuffDuration"), ("Attack_ExSpecial_02", -1, 0, HersOpen, null),
        ("P2_Attack_Normal_Enhance", 46, HersOpen | LindvernesOpen, 0, null),  // the setting EnhanceControl
        ("Attack_P2_SwitchTo_P1_02", -1, 0, HersOpen, null), ("Attack_P1_SwitchTo_P2_02", -1, 0, LindvernesOpen, null),
    };

    // A FlatBuffers table: its columns by their numbers.
    readonly struct FlatRow
    {
        readonly byte[] bytes;
        readonly int at, columns;
        FlatRow(byte[] bytes, int at) => (this.bytes, this.at, columns) = (bytes, at, at - BitConverter.ToInt32(bytes, at));
        int Place(int column) => 4 + 2 * column < BitConverter.ToUInt16(bytes, columns) && BitConverter.ToUInt16(bytes, columns + 4 + 2 * column) is > 0 and var off ? at + off : 0;
        public int Whole(int column) => Place(column) is > 0 and var place ? BitConverter.ToInt32(bytes, place) : 0;  // one that is 0 is left out of the file

        // Of a table that has nothing but rows.
        public static List<FlatRow> Read(byte[] bytes)
        {
            var root = new FlatRow(bytes, BitConverter.ToInt32(bytes, 0));
            int list = Enumerable.Range(0, 8).Select(root.Place).FirstOrDefault(place => place > 0);
            if (list == 0) throw Wrong("a table of numbers has no rows");
            list += BitConverter.ToInt32(bytes, list);
            return Enumerable.Range(0, BitConverter.ToInt32(bytes, list)).Select(i => list + 4 + 4 * i).Select(place => new FlatRow(bytes, place + BitConverter.ToInt32(bytes, place))).ToList();
        }
    }

    // At that moment of a state there is so much more or less of it, and the second EX special attack is opened or closed.
    sealed record EnergyChange(int Driven, float Seconds, float By, int Opens = 0, int Closes = 0, float For = 0);

    static void WriteEnergy(BinaryWriter w, string form, Figure figure, List<DrivenClip> clips, Bundles bundles)
    {
        var character = figure.Of.Wanted;
        if (!energies.TryGetValue(character, out var of) || !clips.Any(c => c.Clip.Fights))
        {
            WriteName(w, "");
            foreach (int _ in Enumerable.Range(0, 7)) w.Write(0);
            return;
        }
        FlatRow Row(string table, int number) => FlatRow.Read(Named<TextAsset>(bundles, numbersOf, table).m_Script).Single(row => row.Whole(0) == number);
        Table Setting(string name) => ReadSetting(Named<TextAsset>(bundles, effectPlaces[character].Settings, $"{character}_{name}").m_Script);
        float Special(Table setting, string name) => setting.Under("AbilitySpecials")?.Under(name) is { } special ? special.Number("Value") : throw Wrong($"no setting says {name}");

        var its = Row(ofCharacters, of.Number);
        var enough = Setting(of.Enough);
        var from = enough.List("AbilityMixins").SelectMany(m => m.List("PropertyActions")).SelectMany(a => a.List("ValueRangeActions"))
            .First(v => v.List("LowToValueActions").Any(a => a.Text("ParamName") == "Int_BranchIndex"));
        float needs = from.Text("Val") is { Length: > 0 } named ? Special(enough, named.TrimStart('%')) : from.Number("Val");
        var first = Setting(of.AtFirst);

        // The hits of each state, where its skill starts, and what it takes.
        var states = Odin.Read(Named<MonoBehaviour>(bundles, effectPlaces[character].Fight, $"AnimatorEventPattern_{figure.Fighter}_Battle")).List("patterns")
            .ToDictionary(state => state.Text("name")[(character.Length + 1)..], state => state.List("entries").ToList());
        List<Table> In(string state) => states.GetValueOrDefault(state) ?? throw Wrong($"the table of the fight has nothing for {state}");
        float[] Hits(string state) => In(state).Where(e => e.Text("AnimEventID").Contains("_AttackProperty") && !e.Text("AnimEventID").Contains("_Talent")).Select(e => e.Number("frame")).ToArray();
        int DrivenBy(string state) => clips.FindIndex(c => c.Clip.Fights && c.Name == state);

        var changes = new List<EnergyChange>();
        foreach (var (skill, attack) in earning[form])
        {
            // How it is shared out among the hits of an attack was not found: here each has the same.
            float all = Row(ofSkills, skill).Whole(of.Earns) / 10000f, each = all / attack.Sum(state => Hits(state).Length);
            if (all == 0) throw Wrong($"{attack[0]} earns nothing in the game's table");
            foreach (var state in attack)
                foreach (float frame in Hits(state)) changes.Add(new(DrivenBy(state), frame / FramesASecond, each));
        }
        foreach (var clip in clips.Where(c => c.Clip.Fights && states.ContainsKey(c.Name)))
            foreach (var taken in In(clip.Name).Where(e => e.Kind.Contains("DecreaseSpEntry") || e.Kind.Contains("DecreaseEpEntry")))
                changes.Add(new(DrivenBy(clip.Name), taken.Number("frame") / FramesASecond, -taken.Number("Amount")));
        foreach (var (state, frame, opens, closes, seconds) in opening.Where(o => DrivenBy(o.State) >= 0))
        {
            float at = frame >= 0 ? frame : In(state).First(e => e.Text("StartedSkillName") != "").Number("frame");
            changes.Add(new(DrivenBy(state), at / FramesASecond, 0, opens, closes, seconds == null ? 0 : Special(Setting(seconds.Split('.')[0]), seconds.Split('.')[1])));
        }
        if (changes.Any(c => c.Driven < 0)) throw Wrong("she earns energy by an attack that she does not have");
        if (!changes.Any(c => c.By < 0)) Console.WriteLine($"  no attack of theirs costs {of.Called}");

        WriteName(w, of.Called);
        w.Write(changes.Count);
        w.Write(OpenFor(form));
        WriteNumbers(w, its.Whole(of.Most), its.Whole(of.Back) / 100f, needs, Special(first, of.Gives), Special(first, of.Again));
        foreach (var c in changes.OrderBy(c => c.Driven).ThenBy(c => c.Seconds))
        {
            w.Write(c.Driven);
            w.Write(c.Opens);
            w.Write(c.Closes);
            WriteNumbers(w, c.Seconds, c.By, c.For);
        }
        Console.WriteLine($"  {of.Called}: {its.Whole(of.Most)} at most, {its.Whole(of.Back) / 100f} a second, {needs} for the EX special attack, {Special(first, of.Gives)} at first; " +
            string.Join(", ", changes.GroupBy(c => clips[c.Driven].Name).Select(g => $"{g.Key} {g.Sum(c => c.By):+0.###;-0.###;opens or closes}")));
    }
}
