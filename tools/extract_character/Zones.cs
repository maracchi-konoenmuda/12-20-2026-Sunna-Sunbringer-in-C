// When a part of a character is drawn at all, for the data file. The game has a table of what is so for a while in a state of the controller of a fight, from
// frame to frame of its clip, and some of that is which of their parts are drawn: a weapon while it is in their hands, and what hangs on them in its place while it
// is not. How large a clip has the bones of a weapon comes on top of that. In every other state the figure is as it was made.
using System;
using System.Collections.Generic;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int SeenAtTimes = 7;  // TrackMoves in src/character.h

    // In which bundle the table is, as nothing that can be read says it (EventTables.cs). A character's has all their forms.
    static readonly Dictionary<string, string> zonePlaces = new() { ["Summer"] = "470210144.blk", ["Sunbringer"] = "2990442776.blk" };

    // From one frame of a clip until another a part is drawn, or is not.
    sealed record Zone(string Part, bool Drawn, float First, float Until);

    // All of a table, state by state. What is of all parts names them "".
    static readonly Dictionary<string, List<(string State, Zone Zone)>> zonesIn = new();
    static List<(string State, Zone Zone)> ZonesIn(string table, string place, Bundles bundles)
    {
        if (zonesIn.TryGetValue(table, out var all)) return all;
        all = new();
        foreach (var zone in Odin.Read(Named<MonoBehaviour>(bundles, place, table)).List("AnimatorZoneGroup").Select(z => z.Under("$v")).Where(z => z != null && (z.Under("Paths") != null || z.On("ApplyAllRenderers"))))
            foreach (var state in zone.List("LayerStateSegmentDict").SelectMany(layer => layer.List("$v")))
                foreach (var segment in state.List("$v"))
                    foreach (var part in zone.On("ApplyAllRenderers") ? new[] { "" } : zone.Texts("Paths"))
                        all.Add((state.Text("$k"), new(part, zone.On("visible"), segment.On("MaxStartFrame") ? float.MaxValue : segment.Number("StartFrame"), segment.On("MaxEndFrame") ? float.MaxValue : segment.Number("EndFrame"))));
        return zonesIn[table] = all;
    }

    // What the table says of each clip that the controller plays, by the clip's name, also if that is nothing; empty if there is no table. And by InState, what it says of it in each state.
    static Dictionary<string, List<Zone>> ZonesOf(Figure figure, Bundles bundles)
    {
        var ofState = new Dictionary<string, List<Zone>>();
        var ofClip = new Dictionary<string, List<Zone>>();
        if (!zonePlaces.TryGetValue(figure.Of.Wanted, out var place)) return ofClip;
        foreach (var (state, zone) in ZonesIn($"AnimatorZone_{figure.Fighter}", place, bundles))
        {
            if (zone.Part == "") throw Wrong($"in {state} all parts are drawn at times, which is not known here");
            if (!figure.Parts.Any(p => p.Name == zone.Part))
                if (formsInFights.ContainsKey(figure.Of.Wanted)) continue;  // of another form
                else throw Wrong($"in {state} there is something of {zone.Part}, which the figure does not have");
            else if (formsInFights.ContainsKey(figure.Of.Wanted) && figure.Parts.First(p => p.Name == zone.Part) is { Shown: false, Light: null } never && !OnlyInFight(never)) continue;  // it is hidden at all times
            if (!ofState.TryGetValue(state, out var its)) ofState[state] = its = new();
            its.Add(zone);
        }
        if (ofState.Count == 0 && !formsInFights.ContainsKey(figure.Of.Wanted)) throw Wrong($"the table of {figure.Fighter} says of no part when it is drawn");

        KnowByClip(ControllerOf(figure.InFight, bundles) ?? throw Wrong("there is no controller of the figure in a fight"), ofState, ofClip, bundles, _ => true);
        foreach (var state in ofState.Keys) Console.WriteLine($"  the table of what is drawn has a state {state}, which the controller has not");

        // Whoever is called in beside another has a controller and a table of her own for that.
        if (figure.OwnInFight != null && figure.OwnInFight != figure.InFight && calledIn.Any(c => figure.Name.EndsWith($"_{c.Form}")))
        {
            var own = ZonesIn($"AnimatorZone_{figure.Name}", place, bundles).GroupBy(z => z.State).ToDictionary(g => g.Key,
                g => g.SelectMany(z => z.Zone.Part == "" ? figure.Parts.Where(p => p.Shown || OnlyInFight(p)).Select(p => z.Zone with { Part = p.Name }) : new[] { z.Zone }).Where(z => figure.Parts.Any(p => p.Name == z.Part)).ToList());
            KnowByClip(ControllerOf(figure.OwnInFight, bundles), own, ofClip, bundles, clip => calledIn.Any(c => clip == $"{figure.Name}_Ani_{c.Clip}"));
        }
        return ofClip;
    }

    static string InState(string clip, string state) => $"{clip} in {state}";

    // From what is so in each state of a controller to what is so in each clip that it plays, and in each clip in that state. What it has is taken out of the states.
    static void KnowByClip<T>(AnimatorController controller, Dictionary<string, List<T>> ofState, Dictionary<string, List<T>> ofClip, Bundles bundles, Func<string, bool> counts)
    {
        foreach (var state in controller.m_Controller.m_StateMachineArray[0].m_StateConstantArray)
        {
            var name = Named(controller, state.m_NameID);
            ofState.Remove(name, out var its);
            foreach (var node in state.m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).Where(n => n.m_ClipID != uint.MaxValue))
            {
                var clip = bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID])?.m_Name;
                // Two states may play the same one: that counts which is called as the clip is, and else the first of which the table says something.
                if (clip != null && counts(clip)) ofClip.TryAdd(InState(clip, name), its ?? new());
                if (clip != null && counts(clip) && (!ofClip.TryGetValue(clip, out var others) || its != null && (others.Count == 0 || clip.EndsWith($"_Ani_{name}")))) ofClip[clip] = its ?? new();
            }
        }
    }

    // Tells each clip which parts of this figure it has drawn, where that is not all the time. One that the controller does not play says it of a weapon by the sizes of its bones alone.
    static void SayWhatIsDrawn(Figure figure, List<Clip> clips, Dictionary<string, List<Zone>> zones, Dictionary<string, List<Fade>> fades, Dictionary<string, List<Fade>> light)
    {
        var told = zones.Values.SelectMany(z => z).Select(z => z.Part).ToHashSet();
        var fading = fades.Values.SelectMany(f => f).SelectMany(f => f.Parts).ToHashSet();
        // The table names the parts of the default outfit alone. One that another has instead is called as that is, with the outfit's name in it.
        string InTable(Part part) => figure.Outfit == null || told.Contains(part.Name) || fading.Contains(part.Name) ? part.Name : part.Name.Replace($"_{figure.Outfit}_", "_");
        // What the table only ever hides is drawn at all other times, whatever the figure has: so with the weapons of Sunbringer and her forms.
        var there = zones.Values.SelectMany(z => z).GroupBy(z => z.Part).Where(g => g.All(z => !z.Drawn)).Select(g => g.Key).ToHashSet();
        foreach (var part in figure.Parts.Where(p => told.Contains(InTable(p)) && !p.Shown && !OnlyInFight(p))) part.AtTimes = true;  // such as a phone, which clips have at its size without its being there
        // How much of a part is seen in each frame of a clip, or in all of them, by what is said under that name; null if nothing is said of it.
        float[] Drawn(Clip clip, Part part, string by)
        {
            bool isTold = told.Contains(InTable(part)) && (zones.ContainsKey(by) || part.AtTimes);
            if (!isTold && !(fades.ContainsKey(by) && (part.Shown || OnlyInFight(part)))) return null;
            var its = (zones.GetValueOrDefault(by) ?? new()).Where(z => z.Part == InTable(part)).ToList();
            var drawn = Enumerable.Range(0, clip.Frames).Select(frame => frame / clip.Rate * FramesASecond + .001f)
                .Select(at => !isTold || (its.FirstOrDefault(z => z.First <= at && at < z.Until)?.Drawn ?? (part.Shown || there.Contains(InTable(part))))
                    ? part.Light != null ? ShareOfLight(light.GetValueOrDefault(by), part, at) : ShareAt(fades.GetValueOrDefault(by), InTable(part), at) : 0).ToArray();
            return drawn.All(x => x == drawn[0]) ? new[] { drawn[0] } : drawn;
        }
        foreach (var clip in clips.Where(c => c.Fights && c.Frames > 0))
            for (int number = 0; number < figure.Parts.Count; number++)
            {
                var all = Drawn(clip, figure.Parts[number], clip.Name) ?? new[] { 1f };
                if (all.Length > 1 || all[0] < 1) clip.Tracks.Add(new Track(SeenAtTimes, number, 1, all));
                // Another state may play the same clip, and have it otherwise.
                foreach (var state in zones.Keys.Where(by => by.StartsWith(InState(clip.Name, ""))).Select(by => by[InState(clip.Name, "").Length..]))
                {
                    var inState = Drawn(clip, figure.Parts[number], InState(clip.Name, state)) ?? new[] { 1f };
                    if (inState.SequenceEqual(all)) continue;
                    if (!clip.SeenInState.TryGetValue(state, out var its)) clip.SeenInState[state] = its = new();
                    its.Add(new Track(SeenAtTimes, number, 1, inState));
                    Console.WriteLine($"  in {state} {figure.Parts[number].Name} is seen otherwise than its clip {clip.Rest} has it in another state");
                }
            }
    }
}
