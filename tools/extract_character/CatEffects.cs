// What the effects of the cat's own clips go by besides the game's tables of what begins when (EventTables.cs): which of its states it gets into here and what
// it plays in each, and which bones of a figure the points are by which the tables name a place on it.
using System;
using System.Collections.Generic;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const string PointsLayout = ScriptLayout + " i Points[ t:name r:bone ]";

    // A script on the figure of a fight has them. The tables name some bones as they are, too.
    static Dictionary<string, string> PointsOf(Figure figure, Bundles bundles)
    {
        var top = Object(figure.InFight).m_Transform;
        var script = Components(top).OfType<MonoBehaviour>().FirstOrDefault(b => bundles.Follow(b, b.m_Script)?.m_ClassName == "MonoAttachPoint") ?? throw Wrong($"nothing says which bones the points of {figure.Name} are");
        string BoneOf((int File, long Number) reference) => bundles.Follow(script.assetsFile, reference.File, reference.Number) is Transform bone ? NameOf(bone) : throw Wrong($"one of the points of {figure.Name} is no bone");
        var bones = figure.Bones.Select(NameOf).ToHashSet();
        var points = bones.ToDictionary(name => name);
        foreach (var point in Held.Read(script.GetRawData(), PointsLayout).List("Points"))
            if (BoneOf(point.Reference("bone")) is var bone && bones.Contains(bone)) points[point.Text("name")] = bone;
        return points;
    }

    // The states into which it is called, and the name of the clip that it plays in each.
    static Dictionary<string, string> CalledStates(string wanted, Cat cat, Bundles bundles)
    {
        var controller = ControllerOf(cat.Figure.InFight, bundles) ?? throw Wrong("the cat has no controller");
        var machine = controller.m_Controller.m_StateMachineArray[0];
        var ways = catRules[wanted].Calls.Select(c => c.Summons).ToHashSet();
        var found = new Dictionary<string, string>();
        foreach (var t in machine.m_StateConstantArray[(int)machine.m_DefaultState].m_TransitionConstantArray)
        {
            if (t.m_ConditionConstantArray.Count != 1 || Named(controller, t.m_ConditionConstantArray[0].m_EventID) != "Int_SummonType" || !ways.Contains((int)t.m_ConditionConstantArray[0].m_EventThreshold)) continue;
            var state = machine.m_StateConstantArray[(int)t.m_DestinationState];
            var node = state.m_BlendTreeConstantArray.SelectMany(x => x.m_NodeArray).First(n => n.m_ClipID != uint.MaxValue);
            found[Named(controller, state.m_NameID)] = bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID]).m_Name;
        }
        return found;
    }
}
