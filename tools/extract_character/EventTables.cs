// The game's own tables of what begins when in a clip. For each state of a controller they have the moments at which something begins, by the
// frame of its clip, and the game counts 60 a second. One table has the effects. What a blow sends out by itself stands in the table for the fight, as the
// name of a setting, and the setting has the effect.
//
// The tables are written by Odin Serializer (Sirenix, open source) in its binary form, and the settings are FlexBuffers (Google, open source).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    const float FramesASecond = 60;

    // Where they are. The game finds each by a number that it makes of its path, so nothing that can be read says in which bundle it lies.
    // Effects lie in more bundles than these: the others have them with fewer particles, for weaker machines.
    // Of the two with how long each lasts the first is from an update of the game, and has some lists anew: those are no longer read from the other.
    sealed record EffectPlaces(string Effects, string Fight, string Settings, string[] Lasting, string[] Prefabs);
    static readonly Dictionary<string, EffectPlaces> effectPlaces = new()
    {
        ["Summer"] = new("1845155442.blk", "134424642.blk", "1019970734.blk", new[] { "2452715897.blk", "3971726631.blk" }, new[] { "275915939.blk", "3368814285.blk" }),
        ["Sunbringer"] = new("2247166866.blk", "2247166866.blk", "1019970734.blk", new[] { "2452715897.blk", "3971726631.blk" },
            new[]
            {
                "2806631021.blk", "207060918.blk", "1631505582.blk", "2189645167.blk", "2346970563.blk", "262220451.blk", "3781080480.blk",  // those of an update, which count before the others
                "1388128577.blk", "1846341017.blk", "239870828.blk", "161386493.blk", "891675306.blk", "380576939.blk", "3053768431.blk", "2001872879.blk",
                "2033408015.blk", "2166614606.blk", "1761006834.blk", "833160033.blk", "1145729361.blk", "4196345916.blk", "3368814285.blk",
            }),
    };

    // ---- Odin ----

    // What has fields, or a list, or both.
    sealed class Table
    {
        public readonly Dictionary<string, object> Fields = new();
        public readonly List<object> Items = new();
        public string Kind = "";  // what the game calls it, if the table says so

        public object this[string field] => Fields.GetValueOrDefault(field);
        public string Text(string field) => this[field] as string ?? "";
        public float Number(string field) => this[field] is IConvertible x and not string ? Convert.ToSingle(x) : 0;
        public bool On(string field) => this[field] is true;
        public Table Under(string field) => this[field] as Table;
        public IEnumerable<Table> List(string field) => Under(field)?.Items.OfType<Table>() ?? Array.Empty<Table>();
        public IEnumerable<string> Texts(string field) => Under(field)?.Items.OfType<string>() ?? Array.Empty<string>();
    }

    sealed class Odin
    {
        enum Ends { Node, List, All }
        readonly Raw raw;
        readonly Dictionary<int, string> kinds = new();
        readonly Dictionary<int, Table> nodes = new();
        Odin(byte[] bytes) => raw = new(bytes);

        // Of a script of the game's: behind what every script begins with, the form it is in (0 for binary), and how many bytes.
        public static Table Read(MonoBehaviour script)
        {
            var raw = new Raw(script.GetRawData());
            raw.Some(28);
            raw.Text();
            if (raw.Whole() != 0) throw Wrong("a table is not in Odin's binary form");
            var odin = new Odin(raw.Some(raw.Count()));
            var table = new Table();
            while (!odin.raw.Ends && odin.Next() is var (name, value) && value is not Ends.All) Put(table, name, value);
            return table;
        }

        static void Put(Table table, string name, object value)
        {
            if (name != null) table.Fields[name] = value;
            else if (value is Table { Fields.Count: 0 } list) table.Items.AddRange(list.Items);
            else table.Items.Add(value);
        }

        string Text()
        {
            bool wide = raw.Byte() != 0;
            int size = raw.Count();
            return wide ? Encoding.Unicode.GetString(raw.Some(size * 2)) : Encoding.Latin1.GetString(raw.Some(size));
        }

        string Kind()
        {
            int entry = raw.Byte();
            if (entry == 46) return "";
            int number = raw.Whole();
            if (entry == 47) kinds[number] = Text();
            else if (entry != 48) throw Wrong("a table has a node of no kind");
            return kinds[number];
        }

        Table Node(Table node)
        {
            while (Next() is var (name, value) && value is not Ends.Node) Put(node, name, value);
            return node;
        }

        Table List()
        {
            var list = new Table();
            raw.Long();
            while (Next() is var (_, value) && value is not Ends.List) list.Items.Add(value);
            return list;
        }

        Table Numbers()
        {
            int many = raw.Count(), each = raw.Whole();
            var list = new Table();
            for (int i = 0; i < many; i++) list.Items.Add(raw.Some(each));
            return list;
        }

        // An odd kind of entry has a name before it, and the next number is the same without one.
        (string Name, object Value) Next()
        {
            int entry = raw.Byte();
            if (entry is 5 or 7 or 49) return (null, entry == 5 ? Ends.Node : entry == 7 ? Ends.List : Ends.All);
            if (entry is 6 or 8) return (null, entry == 6 ? List() : Numbers());
            bool named = entry < 47 ? entry % 2 == 1 : entry == 50;
            var name = named ? Text() : null;
            return (name, Value(named ? entry : entry - 1));
        }

        object Value(int entry)
        {
            switch (entry)
            {
                case 1: var kind = Kind(); var node = nodes[raw.Whole()] = new Table { Kind = kind }; return Node(node);
                case 3: return Node(new Table { Kind = Kind() });
                case 9: return nodes.GetValueOrDefault(raw.Whole());
                case 11: return raw.Whole();
                case 13 or 35 or 41: return raw.Some(16);
                case 15 or 17: return (int)raw.Byte();
                case 19 or 21 or 37: return (int)raw.Short();
                case 23 or 25: return raw.Whole();
                case 27 or 29: return raw.Long();
                case 31: return raw.Number();
                case 33: return BitConverter.Int64BitsToDouble(raw.Long());
                case 39 or 50: return Text();
                case 43: return raw.Byte() != 0;
                case 45: return null;
                default: throw Wrong($"a table has an entry that is not known ({entry})");
            }
        }
    }

    // ---- FlexBuffers ----

    // Read from its end. Only what the settings have: whole and broken numbers, texts, maps and lists.
    static Table ReadSetting(byte[] bytes)
    {
        long Whole(int at, int width) => width switch { 1 => (sbyte)bytes[at], 2 => BitConverter.ToInt16(bytes, at), 4 => BitConverter.ToInt32(bytes, at), _ => BitConverter.ToInt64(bytes, at) };
        int Size(int at, int width) => width switch { 1 => bytes[at], 2 => BitConverter.ToUInt16(bytes, at), _ => BitConverter.ToInt32(bytes, at) };
        double Broken(int at, int width) => width switch { 2 => (double)BitConverter.ToHalf(bytes, at), 4 => BitConverter.ToSingle(bytes, at), _ => BitConverter.ToDouble(bytes, at) };
        string Key(int at) => Encoding.UTF8.GetString(bytes, at, Array.IndexOf(bytes, (byte)0, at) - at);

        object Value(int at, int parent, int packed)
        {
            int kind = packed >> 2, width = 1 << (packed & 3);
            if (kind == 0) return null;
            if (kind is 1 or 2) return Whole(at, parent);
            if (kind == 3) return Broken(at, parent);
            if (kind == 26) return Size(at, parent) != 0;
            int to = at - Size(at, parent);
            if (kind == 4) return Key(to);
            if (kind is 6 or 7) return Whole(to, width);
            if (kind == 8) return Broken(to, width);
            int many = Size(to - width, width);
            if (kind == 5) return Encoding.UTF8.GetString(bytes, to, many);
            var table = new Table();
            if (kind == 9)
            {
                int keysWidth = Size(to - 2 * width, width), keys = to - 3 * width - Size(to - 3 * width, width);
                for (int i = 0; i < many; i++)
                    table.Fields[Key(keys + i * keysWidth - Size(keys + i * keysWidth, keysWidth))] = Value(to + i * width, width, bytes[to + many * width + i]);
            }
            else if (kind == 10)
                for (int i = 0; i < many; i++) table.Items.Add(Value(to + i * width, width, bytes[to + many * width + i]));
            return table;
        }
        int root = bytes[^1];
        return Value(bytes.Length - 2 - root, root, bytes[^2]) as Table ?? throw Wrong("a setting is no map");
    }

    // ---- What begins when ----

    // The tables of what begins call some states otherwise than the controller does: by its name there, theirs.
    static readonly Dictionary<string, string> calledInTables = new() { ["SwitchIn_Attack"] = "Attack_SwitchIn_Attack", ["SwitchIn_Attack_End"] = "Attack_SwitchIn_Attack_End" };

    // Of each state in that table: its name in the controller, and what begins in it.
    static IEnumerable<(string State, List<Table> Entries)> EventsOf(string table, string bundle, Whose whose, Bundles bundles)
    {
        var found = Odin.Read(Named<MonoBehaviour>(bundles, bundle, table)).List("patterns")
            .ToDictionary(state => state.Text("name")[(whose.Before.Length + 1)..], state => state.List("entries").ToList());
        var ours = calledInTables.Where(c => whose.States.Contains(c.Key) && found.ContainsKey(c.Value)).ToDictionary(c => c.Value, c => c.Key);
        var none = whose.States.Where(s => found.GetValueOrDefault(calledInTables.GetValueOrDefault(s, s)) is null or { Count: 0 }).ToList();
        if (none.Count > 0) Console.WriteLine($"  {table} has nothing for {string.Join(", ", none)}");
        return found.Select(f => (ours.GetValueOrDefault(f.Key, f.Key), f.Value));
    }

    // What flies does so by itself, from a place before whoever sends it out: so fast ahead, slower by so much each second, and for so long.
    sealed record Flight(float[] FromThere, float Ahead, float Slows, float Seconds);
    sealed record Start(string State, float Seconds, string Effect, Flight Flight, string Bone = "", bool OnCamera = false, HashSet<string> Lives = null, string Outfit = "", string Form = "",
        bool Alone = false, bool First = false);  // on that bone of theirs, or where they stand; or on the camera. It goes on in those states alone, if they are named; begins in that outfit alone, if one is; and hangs on that other form, who is beside them, if one is. If another state plays the same clip it begins in this one alone, or, of the first, also when the clip is picked

    // Whose events: their states, which the tables name with that before each, and which of their bones the points are that the tables name.
    sealed record Whose(string Before, string Figure, HashSet<string> States, Dictionary<string, string> Points, bool IsCat = false)
    {
        public HashSet<string> Others = new();  // the states of all of their forms, if one table has them all
        public Dictionary<string, Dictionary<string, string>> Beside = new();  // the points of each other form
        public Func<string, string, bool> IsBeside = (_, _) => false;          // and whether that form is beside them in that state
    }

    static T Named<T>(Bundles bundles, string bundle, string name) where T : AnimeStudio.Object =>
        bundles.Read(bundle).SelectMany(f => f.Objects).OfType<T>().FirstOrDefault(o => o.Name == name) ?? throw Wrong($"{name} is not in the game's bundle {bundle}, where it was");

    // By which tag of a figure in a fight the tables have something begin in one outfit alone.
    static readonly Dictionary<string, string> outfitByTag = new() { ["DefaultSkin"] = "Default", ["SunbringerMoonlit"] = "Moonlit" };

    // Whether something begins just where the camera is, turned as that is. The game says so by numbers here, and in its settings by words.
    static bool IsOnCamera(Table place)
    {
        if (place?.Under("TargetOption") is not { } target || place.Under("Offset") is not { } offset) return false;
        bool There(string field, int number, string word) => (field == "CoordsOption" ? place : target) is var of && (of.Text(field) == word || of.Number(field) == number);
        bool None(string field) => offset.Under(field) is not { } by || by.Fields.Values.Concat(by.Items).All(x => Convert.ToSingle(x) == 0);
        return There("OffsetReferTarget", 14, "Camera") && There("CoordsOption", 7, "ReferTarget") && !place.On("NeedRaycastGround") && offset.On("IsUseRotationXZ") && offset.On("IsUseRotationY") &&
            new[] { "PositionOffset", "AngleOffset", "RandomPositionRange", "RandomAngleRange" }.All(None);
    }

    static List<Start> StartsOf(Whose whose, EffectPlaces places, Bundles bundles, Action<string, string> leaveOut, List<Images> images)
    {
        var starts = new List<Start>();
        var (figure, states, points) = (whose.Figure, whose.States, whose.Points);
        int others = 0, changed = 0;
        foreach (var (its, entries) in EventsOf($"AnimatorEventPattern_{figure}_Effect", places.Effects, whose, bundles))
        {
            if (states.Contains(its)) images.AddRange(ImagesOf(its, entries, places, bundles, leaveOut));
            if (states.Contains(its)) changed += entries.Count(e => e.Text("EffectPatternName") == "" && e.Text("Key") != "");
            foreach (var entry in entries.Where(e => e.Text("EffectPatternName") != ""))
            {
                var effect = entry.Text("EffectPatternName");
                if (!states.Contains(its)) { others += whose.Others.Contains(its) ? 0 : 1; continue; }
                var (point, place) = (entry.Text("AttachPointName"), entry.Under("EffectConfigPosRot"));
                // One that hangs on whoever is beside them goes along with her.
                var form = point == "" || points.ContainsKey(point) ? "" : whose.Beside.FirstOrDefault(b => b.Value.ContainsKey(point) && whose.IsBeside(b.Key, its)).Key ?? "";
                var tags = entry.Texts("AnimatorZoneTagsV2").Where(t => t != "Default").ToList();
                var outfit = tags.Count == 1 ? outfitByTag.GetValueOrDefault(tags[0], "") : "";
                if (point == "FX_Root" && ShownBeside(effect)) continue;  // nothing is in it but the figure, who is a partner here (Forms.cs)
                if (entry.On("maxFrame") || point != "" && form == "" && !points.ContainsKey(point) || place != null && (point != "" || !IsOnCamera(place)) || new[] { "X", "Y", "Z" }.Any(a => entry.Number("OverrideScale" + a) != 1) ||
                    tags.Count > 0 && outfit == "" || entry.Texts("AnimateStateTagsV2").Any(t => t != "Default"))
                    leaveOut(effect, "It begins at a place, size or condition that is not known yet.");
                else
                    starts.Add(new(its, entry.Number("frame") / FramesASecond, effect, null, form == "" ? points.GetValueOrDefault(point, "") : whose.Beside[form][point], place != null, null, outfit, form));
            }
        }
        if (others > 0 && !whose.IsCat) leaveOut("Effects of what she is not driven by yet", $"There are {others} beginnings in clips for which there is no key. They come with it.");
        if (others > 0 && whose.IsCat) leaveOut("Effects of what the cat does not do yet", $"There are {others} beginnings in what it is not called for here. They come with it.");
        if (changed > 0 && !whose.IsCat) leaveOut("Materials of the figure", $"In {changed} of these clips the game changes them for a time, or marks them for its effects.");
        if (changed > 0 && whose.IsCat) leaveOut("Materials of the cat", $"In {changed} of its clips a part of it fades for a time in the game. How much is not known.");

        var ofCamera = new HashSet<string>();
        foreach (var (its, entries) in EventsOf($"AnimatorEventPattern_{figure}_Battle", whose.IsCat ? places.Effects : places.Fight, whose, bundles))
        {
            if (!states.Contains(its)) continue;
            foreach (var entry in entries)
            {
                if (entry.Text("CameraShakeKey") + entry.Text("CameraStretchKey") + entry.Text("CameraZoomKey") != "") ofCamera.Add(its);
                if (entry.Text("AbilityName") is not ("" or null) and var ability) starts.AddRange(SentOut(ability, places, bundles).Select(s => s with { State = its, Seconds = entry.Number("frame") / FramesASecond }));
            }
        }
        if (ofCamera.Count > 0) leaveOut(whose.IsCat ? "Camera, by the cat" : "Camera", $"It shakes, comes closer or goes back in the game in {ofCamera.Count} of these clips.");
        return starts;
    }

    // What begins on the camera as a space of theirs opens. That is when some frames of a state are over: one setting says which, and another what begins.
    static IEnumerable<Start> AsSpaceOpens(string wanted, HashSet<string> states, EffectPlaces places, Bundles bundles)
    {
        Table Setting(string name) => ReadSetting(Named<TextAsset>(bundles, places.Settings, $"{wanted}_{name}").m_Script);
        var manager = Setting("SpaceManager");
        var opens = manager.Under("Modifiers").Fields.Where(m => (m.Value as Table).List("OnRemoved").Any(a => a.Text("AbilityName").StartsWith("Player_ThemeSpace"))).Select(m => m.Key).ToHashSet();
        foreach (var frames in manager.List("AbilityMixins").SelectMany(m => m.List("ConfigList")).Where(c => c.Texts("ModifierNameList").Any(opens.Contains) && states.Contains(c.Text("AnimatorStateName"))))
            foreach (var begun in Setting("ThemeSpaceStartEffect").Under("DefaultModifier").List("OnThemeSpaceStartByCaster").Where(a => a.Text("EffectPattern") != ""))
                yield return IsOnCamera(begun.Under("FireEffectPosRot")) ? new(frames.Text("AnimatorStateName"), frames.Number("FrameCountHigh") / FramesASecond, begun.Text("EffectPattern"), null, "", true)
                    : throw Wrong($"{begun.Text("EffectPattern")} begins in a way that is not known here");
    }

    // What a setting has them bear through some of their states, from a frame of each on: one state after the other, it goes on. So it begins in those alone that come to it in their midst.
    static readonly Dictionary<string, string> borneBySetting = new() { ["Sunbringer"] = "P2NormalAttackEffect" };
    static IEnumerable<Start> BorneThrough(string wanted, HashSet<string> states, Dictionary<string, string> points, EffectPlaces places, Bundles bundles, Action<string, string> leaveOut)
    {
        if (!borneBySetting.TryGetValue(wanted, out var name)) yield break;
        var setting = ReadSetting(Named<TextAsset>(bundles, places.Settings, $"{wanted}_{name}").m_Script);
        var spans = setting.List("AbilityMixins").SelectMany(m => m.List("ConfigList")).Where(c => c.Under("ModifierNameList") != null).ToList();
        foreach (var (modifier, its) in setting.Under("Modifiers").Fields.Select(m => (m.Key, m.Value as Table)))
        {
            var here = spans.Where(s => s.Texts("ModifierNameList").Contains(modifier) && states.Contains(s.Text("AnimatorStateName"))).ToList();
            if (here.Count == 0) continue;
            var lives = here.Select(s => s.Text("AnimatorStateName")).ToHashSet();
            foreach (var act in its.List("OnAdded").Where(a => a.Text("EffectPattern") != ""))
            {
                var effect = act.Text("EffectPattern");
                if (act.Under("Predicates") != null) { leaveOut(effect, "It is seen as one form changes into another by a key that is held. Here she changes without it."); continue; }
                if (!points.TryGetValue(act.Text("AttachPointName"), out var bone)) throw Wrong($"{effect} hangs on {act.Text("AttachPointName")}, which is not known here");
                foreach (var span in here.Where(s => s.Number("FrameCountLow") > 0))
                    yield return new(span.Text("AnimatorStateName"), span.Number("FrameCountLow") / FramesASecond, effect, null, bone, false, act.Text("$type") == "AttachEffect" ? lives : null);
            }
            foreach (var act in its.List("OnRemoved").Where(a => a.Text("EffectPattern") != ""))
                leaveOut(act.Text("EffectPattern"), "It is let off as what hung on the weapon before it ends. Here that only ends.");
        }
    }

    // The effects of what a setting sends out.
    static IEnumerable<Start> SentOut(string ability, EffectPlaces places, Bundles bundles)
    {
        foreach (var sent in ReadSetting(Named<TextAsset>(bundles, places.Settings, ability).m_Script).List("AbilityMixins"))
        {
            var effect = sent.Under("BulletEffect")?.Text("EffectPattern") ?? "";
            if (effect == "") continue;
            float[] Three(Table of) => new[] { of.Number("x"), of.Number("y"), of.Number("z") };
            var (begins, moves) = (sent.Under("BulletInitPosRot"), sent.Under("MovementConfig"));
            var offset = begins.Under("Offset");
            var (from, turned, speed, gains) = (Three(offset.Under("PositionOffset")), Three(offset.Under("AngleOffset")), Three(moves.Under("InitVelocity")), Three(moves.Under("Acceleration")));
            if (begins.Text("CoordsOption") != "Caster" || turned.Any(x => x != 0) || moves.Text("CoordinateType") != "Local" || moves.Number("Gravity") != 0 || new[] { speed[0], speed[1], gains[0], gains[1] }.Any(x => x != 0))
                throw Wrong($"{ability} sends out {effect} in a way that is not known here");
            yield return new("", 0, effect, new(from, speed[2], -gains[2], sent.Number("AliveDuration")));
        }
    }

    // How long an effect lasts, where its prefab does not say: from a list that has all names first and then a row of numbers for each, of which the third is
    // milliseconds.
    static float LastsByList(string effect, EffectPlaces places, Bundles bundles)
    {
        foreach (var list in places.Lasting.SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<MonoBehaviour>().Where(o => o.m_Name.StartsWith("EffectPatternInfoConfig_")))
        {
            var raw = new Raw(list.GetRawData());
            raw.Some(28);
            raw.Text();
            int many;
            while ((many = raw.Whole()) == 0) { }
            var names = Enumerable.Range(0, many).Select(_ => raw.Text()).ToList();
            if (raw.Whole() != many) throw Wrong($"{list.m_Name} is not laid out as expected");
            raw.Some(4);
            if (names.IndexOf(effect) is >= 0 and var row)
            {
                raw.Some(row * 56 + 8);
                return raw.Whole() / 1000f;
            }
        }
        throw Wrong($"nothing says how long {effect} lasts");
    }
}
