// Prints a controller of the game's (Unity's AnimatorController): which clip each state plays, and where one is left for another, for what,
// into which frame and over how long. It is for whoever builds on it, to be read and not kept: what it prints is the game's.
//
// The game counts in frames of its own (m_UseFrameCount). Where it does, the shares Unity has for the same are older and mean nothing, so
// only the frames are printed: the end of a clip once was taken for nine tenths of it.
using System;
using System.Collections.Generic;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    static void PrintController(string wanted, string whose, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var figures = index.Keys.Where(k => k.Kind == "Animator" && $"_{k.Name}_".Contains($"_{wanted}_")).Select(k => k.Name).Distinct().Order().ToList();
        var figure = figures.FirstOrDefault(name => name == whose) ?? figures.FirstOrDefault(name => name.EndsWith($"_{wanted}_{whose}"));
        if (figure == null) throw Wrong($"the game has no figure \"{whose}\" of {wanted}. It has: {string.Join(", ", figures)}");
        var animator = bundles.Read(index[("Animator", figure)][0]).SelectMany(f => f.Objects).OfType<Animator>().First(a => a.Name == figure);
        var its = bundles.Follow(animator.assetsFile, animator.m_Controller.m_FileID, animator.m_Controller.m_PathID);
        var instead = new Dictionary<string, string>();
        if (its is AnimatorOverrideController over)
        {
            foreach (var clip in over.m_Clips)
                if (bundles.Follow(over, clip.m_OriginalClip) is { } was && bundles.Follow(over, clip.m_OverrideClip) is { } now) instead[was.m_Name] = now.m_Name;
            its = bundles.Follow(over.assetsFile, over.m_Controller.m_FileID, over.m_Controller.m_PathID);
        }
        if (its is not AnimatorController controller) throw Wrong($"{figure} has no controller");

        string Named(uint id) => controller.m_TOS.TryGetValue(id, out var name) ? name : $"#{id}";
        string ClipOf(uint number)
        {
            var clip = number < controller.m_AnimationClips.Count ? bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)number]) : null;
            return clip == null ? $"clip {number}, which was not found" : instead.GetValueOrDefault(clip.m_Name, clip.m_Name);
        }
        string Asked(IEnumerable<ConditionConstant> conditions) => string.Join(" and ", conditions.Select(c => (int)c.m_ConditionMode switch
        {
            1 => Named(c.m_EventID), 2 => $"not {Named(c.m_EventID)}",
            3 => $"{Named(c.m_EventID)} > {c.m_EventThreshold}", 4 => $"{Named(c.m_EventID)} < {c.m_EventThreshold}",
            6 => $"{Named(c.m_EventID)} = {c.m_EventThreshold}", 7 => $"{Named(c.m_EventID)} != {c.m_EventThreshold}",
            9 => $"{Named(c.m_EventID)} >= {c.m_EventThreshold}",
            var mode => $"{Named(c.m_EventID)} by mode {mode} {c.m_EventThreshold}",
        }));

        Console.WriteLine($"{controller.m_Name}, of {figure}");
        foreach (var machine in controller.m_Controller.m_StateMachineArray)
        {
            string There(uint state) => state >= 30000 ? $"way {state - 30000}" : state < machine.m_StateConstantArray.Count ? Named(machine.m_StateConstantArray[(int)state].m_NameID) : $"#{state}";
            void Print(TransitionConstant t)
            {
                var words = new List<string> { $"  to {There(t.m_DestinationState)}" };
                if (t.m_HasExitTime) words.Add(t.m_UseFrameCount ? $"as frame {t.m_FrameCount} of {t.m_TotalFramesSrc} is passed" : $"as {t.m_ExitTime:0.####} of it is passed");
                if (t.m_ConditionConstantArray.Count > 0) words.Add($"if {Asked(t.m_ConditionConstantArray)}");
                words.Add(t.m_AutoTransitionOffset ? $"into (share played {t.m_AutoTransitionOffsetValue:+0.####;-0.####;+0}) x {t.m_AutoTransitionOffsetRatio:0.####} of it"
                    : t.m_UseFrameCount ? $"into frame {t.m_TransitionOffsetCount}" : $"into {t.m_TransitionOffset:0.####} of it");
                words.Add($"mixed over {t.m_TransitionDuration:0.###}{(t.m_HasFixedDuration ? " s" : " of the clip left")}");
                Console.WriteLine(string.Join(", ", words));
            }

            Console.WriteLine($"\nStates, beginning with {There(machine.m_DefaultState)}. The first way that may be taken is; those from any state come before a state's own.");
            foreach (var state in machine.m_StateConstantArray)
            {
                var clips = state.m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).Where(n => n.m_ClipID != uint.MaxValue).Select(n => ClipOf(n.m_ClipID));
                Console.WriteLine($"{Named(state.m_NameID)} plays {string.Join(" + ", clips.DefaultIfEmpty("nothing"))}{(state.m_Speed == 1 ? "" : $" at {state.m_Speed} times its speed")}" +
                    $"{(state.m_Loop ? ", round and round" : "")}{(state.m_IKOnFeet ? ", its feet held" : "")}{(state.m_TagID == 0 ? "" : $", tagged {Named(state.m_TagID)}")}");
                foreach (var t in state.m_TransitionConstantArray) Print(t);
            }
            if (machine.m_AnyStateTransitionConstantArray.Count > 0) Console.WriteLine("From any state");
            foreach (var t in machine.m_AnyStateTransitionConstantArray) Print(t);
            for (int i = 0; i < machine.m_SelectorStateConstantArray.Count; i++)
            {
                var way = machine.m_SelectorStateConstantArray[i];
                Console.WriteLine($"Way {i}, {(way.m_isEntry ? "into" : "out of")} a group of states");
                foreach (var t in way.m_TransitionConstantArray)
                    Console.WriteLine($"  to {There(t.m_Destination)}{(t.m_ConditionConstantArray.Count > 0 ? $", if {Asked(t.m_ConditionConstantArray)}" : "")}");
            }
        }
    }
}
