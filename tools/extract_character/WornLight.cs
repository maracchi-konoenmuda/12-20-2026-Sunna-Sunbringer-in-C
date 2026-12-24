// What of a figure is drawn as an effect is: Sunbringer's flag, a cloth of light on her lance. In the character's file is its form, which her bones move, and in which frames of a clip how
// much of it is seen. What it is drawn with is in the file of the effects.
//
// When it is drawn at all says the table of that (Zones.cs). How much of it is there says its material, by one number: how far it has gone. A setting of the game has that number come
// down as she comes to rest, over a while. Where the setting is silent, as in a dash, it is as the material has it.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const string HowFarGone = "_TransitionCompletion";  // 1: nothing is left of it

    static bool IsAsEffect(Bundles bundles, Material m) => bundles.Follow(m, m.m_Shader) is { } shader && shader.Name.StartsWith("miHoYo/Particles/");

    static float GoneByItself(Material m) => m.m_SavedProperties.m_Floats.First(x => x.Key == HowFarGone).Value;

    // Of each state of a fight, from which frame on so much of what is worn is seen, by the seconds since then: by the settings that change that number.
    static Dictionary<string, List<Fade>> WornLightOf(Figure figure, Bundles bundles)
    {
        var ofClip = new Dictionary<string, List<Fade>>();
        var whose = figure.Of.Wanted;
        if (!borneBySetting.TryGetValue(whose, out var name) || !figure.Parts.Any(p => p.Light != null)) return ofClip;
        var changes = Odin.Read(Named<MonoBehaviour>(bundles, fadePlaces[whose], $"MaterialPropertyModifier_Avatar_{whose}")).List("materialPropertyModifierDict").ToDictionary(c => c.Text("$k"), c => c.Under("$v"));
        var setting = ReadSetting(Named<TextAsset>(bundles, effectPlaces[whose].Settings, $"{whose}_{name}").m_Script);
        var ofState = new Dictionary<string, List<Fade>>();
        foreach (var span in setting.List("AbilityMixins").SelectMany(m => m.List("ConfigList")).Where(c => c.Under("ModifierNameList") != null))
            foreach (var act in span.Texts("ModifierNameList").Select(m => setting.Under("Modifiers").Under(m)).Where(m => m != null).SelectMany(m => m.List("OnAdded")))
            {
                if (act.Text("$type") != "ModifyMaterialPropertyAction" || changes.GetValueOrDefault(act.Text("key")) is not { } change || change.Under(HowFarGone) is not { } gone || !gone.On("active")) continue;
                if (change.Number("KeepDuration") >= 0) throw Wrong($"{act.Text("key")} is over after a while, which is not known here");
                var parts = act.List("RendererList").Select(r => r.Text("RenderPath")).ToHashSet();
                var enters = KeysOf(change.Under("enterCurve"));
                float seconds = change.Number("EnterDuration"), from = change.Number(HowFarGone + "Default"), to = gone.Number("value");
                if (!ofState.TryGetValue(span.Text("AnimatorStateName"), out var its)) ofState[span.Text("AnimatorStateName")] = its = new();
                // It goes on as she goes over from one such state into the next: so what begins with it has it in full.
                float first = span.Number("FrameCountLow");
                its.Add(new(parts, first, float.MaxValue, at => 1 - (from + (to - from) * (first == 0 || at >= seconds ? 1 : Math.Clamp(ValueAt(enters, at / seconds), 0, 1)))));
            }
        KnowByClip(ControllerOf(figure.InFight, bundles), ofState, ofClip, bundles, _ => true);
        return ofClip;
    }

    static float ShareOfLight(List<Fade> changes, Part part, float frame) =>
        changes?.LastOrDefault(f => f.First <= frame && f.Parts.Contains(part.Name)) is { } change ? Math.Clamp(change.Seen((frame - change.First) / FramesASecond), 0, 1) : 1 - part.Light.Max(GoneByItself);
}
