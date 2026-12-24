// How much of a form is seen while one takes over from another, for the data file. In the clips that show both, the game has whoever leaves dissolve, and whoever comes
// too: its table of what begins when says at which frame a change of their materials begins and ends, and for which parts. Another table has each such change by its name,
// with how much of them is seen in the course of it. Outside of these clips it does so too, in an evade or to be lit: that is not taken.
using System;
using System.Collections.Generic;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    // Where the tables of these changes are (EventTables.cs), by whose they are.
    static readonly Dictionary<string, string> fadePlaces = new() { ["Sunbringer"] = "2452715897.blk", ["CampusLead"] = "265871900.blk" };

    // How much of those parts is seen from one frame of a clip until another. No part is all of them.
    sealed record Fade(HashSet<string> Parts, float First, float Until, Func<float, float> Seen);  // by the seconds since the first

    // Of each clip that shows two forms, by its name; none for a character without other forms in fights.
    static Dictionary<string, List<Fade>> FadesOf(Figure figure, Bundles bundles)
    {
        var ofClip = new Dictionary<string, List<Fade>>();
        if (!fadePlaces.ContainsKey(figure.Of.Wanted)) return ofClip;
        KnowByClip(ControllerOf(figure.InFight, bundles), FadesIn(figure.Of.Wanted, figure.Fighter, effectPlaces[figure.Of.Wanted].Effects, bundles), ofClip, bundles, clip => attacksOfBoth.IsMatch(RestOf(clip)));
        if (figure.OwnInFight != figure.InFight && calledIn.FirstOrDefault(c => figure.Name.EndsWith($"_{c.Form}")).Form is { } called)
            KnowByClip(ControllerOf(figure.OwnInFight, bundles), FadesIn(called, figure.Name, effectsCalledIn, bundles), ofClip, bundles, clip => calledIn.Any(c => clip == $"{figure.Name}_Ani_{c.Clip}"));
        // Whoever is a figure in an effect dissolves by that.
        foreach (var one in inEffects.Where(e => figure.Name.EndsWith($"_{e.Form}")))
            ofClip[$"{figure.Name}_Ani_{one.Clip}"] = new() { new(new(), 0, float.MaxValue, one.SeenAfter) };
        return ofClip;
    }

    // Of each state in the table of that figure.
    static Dictionary<string, List<Fade>> FadesIn(string whose, string figure, string bundle, Bundles bundles)
    {
        var tables = fadePlaces.Select(p => Odin.Read(Named<MonoBehaviour>(bundles, p.Value, $"MaterialPropertyModifier_Avatar_{p.Key}"))).ToList();
        Table Of(string list, string key) => tables.SelectMany(t => t.List(list)).FirstOrDefault(c => c.Text("$k") == key)?.Under("$v");
        var all = new Dictionary<string, List<Fade>>();
        foreach (var state in Odin.Read(Named<MonoBehaviour>(bundles, bundle, $"AnimatorEventPattern_{figure}_Effect")).List("patterns"))
        {
            var entries = state.List("entries").ToList();
            var fades = all[state.Text("name")[(whose.Length + 1)..]] = new();
            foreach (var begins in entries.Where(e => e.Text("Key") != ""))
            {
                var (key, first) = (begins.Text("Key"), begins.Number("frame"));
                var change = Of("materialPropertyModifierDict", key);
                if (change == null && key.Contains("_Dither_")) throw Wrong($"nothing says what {key} changes");
                if (change?.Under("_DitherAlpha2") is not { } share || !share.On("active")) continue;
                var (enters, keeps, exits) = (change.Number("EnterDuration"), change.Number("KeepDuration"), change.Number("ExitDuration"));
                var curve = KeysOf(Of("curveGroupDict", key)?.List("curveDict").FirstOrDefault(c => c.Text("$k") == "_DitherAlpha2:value")?.Under("$v"));
                float Changed(float seconds) => curve.Length > 0 ? ValueAt(curve, seconds) : share.Number("value");
                var lasts = keeps < 0 ? float.MaxValue : (enters + keeps + exits) * FramesASecond;
                var until = entries.Where(e => e.Text("Tag") == key && e.Number("frame") > first).Select(e => e.Number("frame")).DefaultIfEmpty(float.MaxValue).Min();
                // Who has gone for good is let go of at some frame too, long after her clip moves her no more: there she would hang in the air until the attack is over. So she stays away, unless more follows.
                if (keeps < 0 && !entries.Any(e => e.Text("Key").Contains("_Dither_") && e.Number("frame") >= until && Rendered(e).Overlaps(Rendered(begins)))) until = float.MaxValue;
                // It takes hold bit by bit, and lets go so.
                float Holds(float seconds) => enters > 0 && seconds < enters ? seconds / enters : keeps >= 0 && exits > 0 && seconds > enters + keeps ? 1 - (seconds - enters - keeps) / exits : 1;
                fades.Add(new(Rendered(begins), first, MathF.Min(until, first + lasts), seconds =>
                    1 + (Changed(MathF.Max(seconds - enters, 0)) - 1) * Holds(seconds)));
            }
        }
        return all;
    }

    // Which parts a change is of; none for all.
    static HashSet<string> Rendered(Table change) => change.On("ApplyAllRenderers") ? new() : change.List("RenderList").Select(r => r.Text("RenderPath")).ToHashSet();

    static Key[] KeysOf(Table curve) => curve == null ? Array.Empty<Key>() : curve.Items.OfType<Table>().Select(k => new Key(k.Number("m_Time"), k.Number("m_Value"), k.Number("m_InTangent"), k.Number("m_OutTangent"),
        (int)k.Number("m_WeightedMode"), k.Number("m_InWeight"), k.Number("m_OutWeight"))).ToArray();

    // Between two keys a curve goes as Unity's do, without weights. Before the first and after the last it stays.
    static float ValueAt(Key[] keys, float at)
    {
        if (keys.Any(k => k.Weighs != 0)) throw Wrong("a change of materials has weights, which are not known here");
        int next = Array.FindIndex(keys, k => k.At > at);
        if (next <= 0) return next == 0 ? keys[0].Value : keys[^1].Value;
        var (a, b) = (keys[next - 1], keys[next]);
        float between = b.At - a.At, x = (at - a.At) / between, y = 1 - x;
        return y * y * (1 + 2 * x) * a.Value + x * x * (3 - 2 * x) * b.Value + between * x * y * (y * a.After - x * b.Before);
    }

    // How much of a part there is at that frame of a clip, in steps as fine as the points that can be left out (figure.hlsl): what began last counts.
    static float ShareAt(List<Fade> fades, string part, float frame) =>
        fades?.LastOrDefault(f => f.First <= frame && frame < f.Until && (f.Parts.Count == 0 || f.Parts.Contains(part))) is { } fade ? MathF.Round(Math.Clamp(fade.Seen((frame - fade.First) / FramesASecond), 0, 1) * 16) / 16 : 1;
}
