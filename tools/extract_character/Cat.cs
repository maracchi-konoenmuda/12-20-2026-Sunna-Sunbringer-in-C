// The cat that a character calls by their attacks, with a figure and clips of its own, for a file of its own (src/cat_file.h).
//
// The game has it twice: as that figure, and in the character's own model, where its parts are switched off. The running game switches them on in some
// clips, and has the other come in others. Its battle settings (Summer_CatManager) say when, but the extractor cannot read those: what they
// say is written down here. How the cat's own clips are entered and left, its controller says.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const string CatName = "Cat";  // as the game's figures and clips have it after the character's name
    const uint CatVersion = 1;

    // A clip that has it come: at that frame, or, where AfterIt, so many seconds after it if there is none by then. Of one that is there already
    // nothing is seen from that frame on. Then it is so far to their right and ahead of them, in metres, and turned as they are.
    // Summons is what the game calls the way it comes (Int_SummonType), by which its controller finds the first clip.
    sealed record CallOfCat(string Clip, bool AfterIt, float Moment, float UnseenFrom, float Right, float Ahead, int Summons);

    // Shows: the clips in which the cat in their own model is seen. The menus and the signal search show it in those that pose it; others leave it lying
    // where it was built, or beneath the ground.
    sealed record CatRules(CallOfCat[] Calls, float Fades, string[] Shows);

    static readonly Dictionary<string, CatRules> catRules = new()
    {
        ["Summer"] = new(new CallOfCat[]
        {
            new("Attack_Special_01", false, 7, 5, 0, .79f, 0),
            new("Attack_ExSpecial_01", false, 9, 7, 0, 1.24f, 1), new("Attack_ExSpecial_01_02", false, 9, 7, 0, 1.24f, 1),
            new("Attack_ExSpecial_02", false, 25, 23, 0, 1.24f, 2),
            new("SwitchIn_Attack", true, 1, 0, .3f, .3f, 10), new("SwitchIn_Attack_Ex_Start", true, 1, 0, .3f, .3f, 10), new("SwitchIn_Attack_Ex", true, 1, 0, .3f, .3f, 10),
        }, .5f, new[]
        {
            "UI_CharacterSelect_Start", "UI_CharacterSelect_Loop", "UI_MainPage_02", "UI_Equipment", "UI_DtoE", "UI_StoE", "UI_EtoD", "UI_EtoS",
            "Gacha_Start", "Gacha_Loop", "Gacha_Loop_02", "QuestStart", "SwitchIn_Attack_Ex_Start", "SwitchIn_Attack_Ex", "SwitchIn_Attack",
        }),
    };

    sealed record Cat(Figure Figure, List<Clip> Clips, byte[] Body)
    {
        public void Write(string character)
        {
            var folder = Path.GetDirectoryName(Path.GetFullPath(character));
            var path = Path.GetFullPath(Path.Combine(folder, "..", "cats", $"{Path.GetFileNameWithoutExtension(character)}.cat"));
            Replace(path, Body, "CAT FILE", CatVersion);
            SayWhatIsIn("The cat", Figure, Clips, path);
        }
    }

    // Null if they have none. It marks what of them is the cat in their own model, and which clips show it.
    static Cat CatOf(string wanted, Figure figure, List<Clip> clips, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var name = $"{figure.Name}_{CatName}";
        if (!index.ContainsKey(("Animator", name))) return null;
        if (!catRules.TryGetValue(wanted, out var rules)) throw Wrong("nothing says when their cat comes: catRules in Cat.cs");
        var cat = ReadFigure(name, bundles, index, figure);  // only the menus' materials say how all of the drawn look is
        var own = FindClips(bundles, index, name, cat.Movable);

        Clip Theirs(string rest) => clips.FirstOrDefault(c => c.Rest == rest && c.Frames > 0) ?? throw Wrong($"they have no clip {rest}, which Cat.cs has");
        foreach (var part in figure.Parts) part.IsCat = cat.Parts.Any(p => p.Name == part.Name);
        foreach (var rest in rules.Shows) Theirs(rest).ShowsCat = true;

        var body = new MemoryStream();
        var w = new BinaryWriter(body);
        var (enters, leaves) = WaysOf(ControllerOf(cat.InFight, bundles) ?? throw Wrong("the cat has no controller"), own, bundles);
        w.Write(rules.Calls.Length);
        w.Write(leaves.Count);
        WriteNumbers(w, rules.Fades);
        foreach (var call in rules.Calls)
        {
            var (does, into) = enters[call.Summons];
            WriteWords(w, Theirs(call.Clip).Name, NoteSize);
            w.Write(call.AfterIt ? 1 : 0);
            WriteNumbers(w, call.Moment, call.UnseenFrom, call.Right, call.Ahead, 0);
            w.Write(own.IndexOf(does));
            WriteNumbers(w, into);
            Console.WriteLine($"  the cat comes {(call.AfterIt ? $"{call.Moment} s after" : $"at frame {call.Moment} of")} {call.Clip}, {into:0.###} s into {does.Rest}");
        }
        foreach (var (from, at, to, blend) in leaves)
        {
            w.Write(own.IndexOf(from));
            WriteNumbers(w, at);
            w.Write(own.IndexOf(to));
            WriteNumbers(w, blend);
            Console.WriteLine($"  the cat leaves {from.Rest} at {at:0.###} s for {to.Rest}, mixed over {blend} s");
        }
        w.Write(Whole(BodyOf(cat, own, name, CatName, "Default", bundles)));
        w.Flush();
        return new(cat, own, body.ToArray());
    }

    // How the cat's controller goes into a clip for each way of being called, by its number, and where each of those is left when nothing asks for anything else.
    static (Dictionary<int, (Clip Does, float Into)> Enters, List<(Clip From, float At, Clip To, float Blend)> Leaves) WaysOf(AnimatorController controller, List<Clip> own, Bundles bundles)
    {
        var machine = controller.m_Controller.m_StateMachineArray[0];
        var states = machine.m_StateConstantArray;
        Clip ClipOf(uint state)
        {
            var node = states[(int)state].m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).First(n => n.m_ClipID != uint.MaxValue);
            var played = bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID]);
            return own.FirstOrDefault(c => c.Frames > 0 && c.Name == played?.m_Name) ?? throw Wrong($"the cat has no clip for its state {Named(controller, states[(int)state].m_NameID)}");
        }
        var (enters, leaves) = (new Dictionary<int, (Clip, float)>(), new List<(Clip, float, Clip, float)>());
        foreach (var t in states[(int)machine.m_DefaultState].m_TransitionConstantArray)
        {
            if (t.m_ConditionConstantArray.Count != 1 || Named(controller, t.m_ConditionConstantArray[0].m_EventID) != "Int_SummonType") continue;
            if (!t.m_UseFrameCount) throw Wrong("the cat's controller does not count in frames where it comes");
            var does = ClipOf(t.m_DestinationState);
            enters[(int)t.m_ConditionConstantArray[0].m_EventThreshold] = (does, t.m_TransitionOffsetCount / does.Rate);
            var ends = states[(int)t.m_DestinationState].m_TransitionConstantArray.FirstOrDefault(x => x.m_HasExitTime && x.m_ConditionConstantArray.Count == 0);
            if (ends == null || !ends.m_UseFrameCount || !ends.m_HasFixedDuration) throw Wrong($"the cat's controller does not say in frames where {does.Rest} ends");
            leaves.Add((does, MathF.Min(ends.m_FrameCount / does.Rate, does.Length), ClipOf(ends.m_DestinationState), ends.m_TransitionDuration));
        }
        return (enters, leaves);
    }
}
