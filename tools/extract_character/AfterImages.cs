// What somebody leaves behind of themselves in some clips, as src/effects_file.h describes it (AfterImages). The table of effects says from which frame to
// which, and how often; and a list that all of the game's figures share says how each of them fades.
using System;
using System.Collections.Generic;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int MostAfterImages = 10;

    sealed record Images(string State, float From, float Until, float Every, float Lasts, int Most, Key[] Shows);

    // In one state, of what begins in it.
    static IEnumerable<Images> ImagesOf(string state, List<Table> entries, EffectPlaces places, Bundles bundles, Action<string, string> leaveOut)
    {
        foreach (var begins in entries.Where(e => e.Kind.Contains("AnimatorEventBeginBlurShadowEntry")))
        {
            var (from, key) = (begins.Number("frame"), begins.Text("ConfigGhostEffectKey"));
            var ends = entries.Where(e => e.Kind.Contains("AnimatorEventStopBlurShadowEntry") && e.Number("frame") > from).Select(e => e.Number("frame")).DefaultIfEmpty(float.NaN).Min();
            if (FadesOf(key, places, bundles) is { } shows && float.IsFinite(ends) && begins.Number("MaxGhostCount") <= MostAfterImages)
                yield return new(state, from / FramesASecond, ends / FramesASecond, begins.Number("EchoTime"), begins.Number("LifeTime"), (int)begins.Number("MaxGhostCount"), shows);
            else
                leaveOut("After-images", "Some of the figure are drawn in a way that is not known here, or without an end.");
        }
    }

    // How much of one there is while it lasts, if that is all that the game changes of the figure in it. Null if there is more to it.
    static Key[] FadesOf(string key, EffectPlaces places, Bundles bundles)
    {
        var all = places.Lasting.Select(bundle => bundles.Read(bundle).SelectMany(f => f.Objects).OfType<MonoBehaviour>().FirstOrDefault(o => o.m_Name == "ConfigGhostEffects")).FirstOrDefault(o => o != null);
        var one = all == null ? null : Odin.Read(all).List("GhostEffects").FirstOrDefault(e => e.Text("$k") == key)?.Under("$v");
        if (one == null || one["GhostMaterial"] != null || one.List("MaterialColorProperties").Any() || one.List("MaterialVectorProperties").Any()) return null;
        var numbers = one.List("MaterialFloatProperties").ToList();
        if (numbers.Count != 1 || numbers[0].Text("$k") != "_DitherAlpha") return null;
        return numbers[0].Under("$v").Items.OfType<Table>().Select(k => new Key(k.Number("m_Time"), k.Number("m_Value"), k.Number("m_InTangent"), k.Number("m_OutTangent"),
            (int)k.Number("m_WeightedMode"), k.Number("m_InWeight"), k.Number("m_OutWeight"))).ToArray();
    }

    sealed partial class EffectsWriter
    {
        public void Leave(string figure, Images images, Func<string, IEnumerable<string>> played)
        {
            foreach (var name in played(images.State))
            {
                var w = afterImages.W;
                WriteName(w, figure);
                w.Write(ClipOf(name));
                WriteNumbers(w, images.From, images.Until, images.Every, images.Lasts);
                w.Write(images.Most);
                WriteCurve(w, images.Shows);
                afterImages.Count++;
            }
        }
    }
}
