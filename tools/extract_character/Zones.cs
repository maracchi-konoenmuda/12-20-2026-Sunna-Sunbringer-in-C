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

    // What the table says of each clip that the controller plays, by the clip's name, also if that is nothing; empty if there is no table.
    static Dictionary<string, List<Zone>> ZonesOf(Figure figure, string fighter, Bundles bundles)
    {
        var ofState = new Dictionary<string, List<Zone>>();
        var ofClip = new Dictionary<string, List<Zone>>();
        if (!zonePlaces.TryGetValue(figure.Of.Wanted, out var place)) return ofClip;
        foreach (var zone in Odin.Read(Named<MonoBehaviour>(bundles, place, $"AnimatorZone_{fighter}")).List("AnimatorZoneGroup").Where(z => z.Under("$v")?.Under("Paths") != null))
            foreach (var state in zone.Under("$v").List("LayerStateSegmentDict").SelectMany(layer => layer.List("$v")))
                foreach (var segment in state.List("$v"))
                    foreach (var part in zone.Under("$v").Texts("Paths"))
                    {
                        if (!figure.Parts.Any(p => p.Name == part))
                            if (formsInFights.ContainsKey(figure.Of.Wanted)) continue;  // of another form
                            else throw Wrong($"{zone.Text("$k")} is of {part}, which the figure does not have");
                        // The bodies of Sunbringer and her forms are not drawn while one takes over from another: that comes with the attacks that have both (#39).
                        if (formsInFights.ContainsKey(figure.Of.Wanted) && !OnlyInFight(figure.Parts.First(p => p.Name == part))) continue;
                        if (!ofState.TryGetValue(state.Text("$k"), out var its)) ofState[state.Text("$k")] = its = new();
                        its.Add(new(part, zone.Under("$v").On("visible"), segment.On("MaxStartFrame") ? float.MaxValue : segment.Number("StartFrame"),
                            segment.On("MaxEndFrame") ? float.MaxValue : segment.Number("EndFrame")));
                    }
        if (ofState.Count == 0 && !formsInFights.ContainsKey(figure.Of.Wanted)) throw Wrong($"the table of {fighter} says of no part when it is drawn");

        var controller = ControllerOf(figure.InFight, bundles) ?? throw Wrong("there is no controller of the figure in a fight");
        foreach (var state in controller.m_Controller.m_StateMachineArray[0].m_StateConstantArray)
        {
            var name = Named(controller, state.m_NameID);
            ofState.Remove(name, out var its);
            foreach (var node in state.m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).Where(n => n.m_ClipID != uint.MaxValue))
            {
                var clip = bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID])?.m_Name;
                // Two states may play the same one: that counts which is called as the clip is, and else the first of which the table says something.
                if (clip != null && (!ofClip.TryGetValue(clip, out var others) || its != null && (others.Count == 0 || clip.EndsWith($"_Ani_{name}")))) ofClip[clip] = its ?? new();
            }
        }
        foreach (var state in ofState.Keys) Console.WriteLine($"  the table of what is drawn has a state {state}, which the controller has not");
        return ofClip;
    }

    // Tells each clip which parts of this figure it has drawn, where that is not all the time. One that the controller does not play says it of a weapon by the sizes of its bones alone.
    static void SayWhatIsDrawn(Figure figure, List<Clip> clips, Dictionary<string, List<Zone>> zones)
    {
        var told = zones.Values.SelectMany(z => z).Select(z => z.Part).ToHashSet();
        // What the table only ever hides is drawn at all other times, whatever the figure has: so with the weapons of Sunbringer and her forms.
        var there = zones.Values.SelectMany(z => z).GroupBy(z => z.Part).Where(g => g.All(z => !z.Drawn)).Select(g => g.Key).ToHashSet();
        foreach (var part in figure.Parts.Where(p => told.Contains(p.Name) && !p.Shown && !OnlyInFight(p))) part.AtTimes = true;  // such as a phone, which clips have at its size without its being there
        foreach (var clip in clips.Where(c => c.Fights && c.Frames > 0))
            for (int number = 0; number < figure.Parts.Count; number++)
            {
                var part = figure.Parts[number];
                if (!told.Contains(part.Name) || !zones.ContainsKey(clip.Name) && !part.AtTimes) continue;
                var its = (zones.GetValueOrDefault(clip.Name) ?? new()).Where(z => z.Part == part.Name).ToList();
                var drawn = Enumerable.Range(0, clip.Frames).Select(frame => frame / clip.Rate * FramesASecond + .001f)
                    .Select(at => its.FirstOrDefault(z => z.First <= at && at < z.Until)?.Drawn ?? (part.Shown || there.Contains(part.Name))).Select(on => on ? 1f : 0).ToArray();
                if (drawn.All(x => x == drawn[0])) drawn = new[] { drawn[0] };
                if (drawn.Length > 1 || drawn[0] == 0) clip.Tracks.Add(new Track(SeenAtTimes, number, 1, drawn));
            }
    }
}
