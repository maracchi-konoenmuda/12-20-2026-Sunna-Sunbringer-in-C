// Takes the bands of light that hang behind a node of an effect as it moves: what Unity calls a trail. Such a band stays on the stage where the node has
// been. In the file it is the ribbon of a single particle that stays at the node and is not drawn itself (src/effects_file.h).
//
// How wide it is and how long it stays both change while the effect goes on. What the trail itself has of that is only how it was when the makers saved
// it: a script of the game's beside it (NapEffectSimulatorComponent) sets both all the time, by two curves.
using System;
using System.IO;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int TrailClass = 96;
    const string TrailLayout = @"
        r b:on b8 | i2 s2 f8 Materials[ r:it ] s2 r3 i s s:order b3 | i
        f f:wide K:width S:colour i2 i:faces i:paints f b | f:least i2 f i b b:goes_on | f";

    // Of that script, when it begins and for how long; and of what it does with a trail, behind its name, the two curves. They go from 1 to 2 in that time.
    const string SimulatesLayout = ScriptLayout + " i2 f:after f:seconds";
    const string SimulatesTrail = "ESTrailRenderer", SimulatesTrailLayout = "t4 i18 f:wide i K:width i10 f:stays i K:staying";

    sealed partial class EffectsWriter
    {
        static Changing WhileItLasts(Key[] keys, float times)
        {
            if (keys.Length == 0 || keys[0].At < 1 || keys[^1].At > 2) throw new NotTaken("is a trail that changes in a way that is not known here.");
            return new(1, times, times, keys.Select(k => k with { At = k.At - 1 }).ToArray(), Array.Empty<Key>());
        }

        void WriteTrail(BinaryWriter w, int node, Transform its, byte[] saved)
        {
            var trail = Held.Read(saved, TrailLayout);
            var script = Components(its).OfType<MonoBehaviour>().FirstOrDefault(b => ScriptOf(b) == "NapEffectSimulatorComponent")?.GetRawData();
            int at = script == null ? -1 : script.AsSpan().IndexOf(Encoding.ASCII.GetBytes(SimulatesTrail)) - 4;
            if (at < 0) throw new NotTaken("is a trail of which nothing says how long it stays.");
            var (lasts, does) = (Held.Read(script, SimulatesLayout, whole: false), Held.Read(script[at..], SimulatesTrailLayout, whole: false));
            if (trail.Whole("faces") != 0 || trail.Whole("paints") is not (0 or 1)) throw new NotTaken("is a trail of another kind.");
            var (from, number) = trail.List("Materials").FirstOrDefault()?.Reference("it") ?? default;
            int material = bundles.Follow(its.assetsFile, from, number) is Material m ? materials.MaterialOf(m) : throw new NotTaken("has no material.");
            float seconds = lasts.Number("seconds");
            var (never, once) = (Changing.Always(0), Changing.Always(1));
            var (wide, stays) = (WhileItLasts(does.Curve("width"), does.Number("wide")), WhileItLasts(does.Curve("staying"), does.Number("stays") / seconds));

            WriteName(w, NameOf(its), cut: true);
            w.Write(node);
            w.Write(seconds);
            foreach (int x in new[] { 0, 0, 0, 1, 0, 0, bursts.Count, 1, 100 }) w.Write(x);  // one, at a point
            WriteNumbers(w, 0, 0, 0, 0, 0);
            w.Write(0);
            w.Write(0);
            WriteNumbers(w, 0, 0, 0, 0, 0, 0, 1, 1, 1);
            WriteNumbers(w, 0, 0);
            w.Write(0);
            WriteNumbers(w, 1, 0, 1);
            foreach (int x in new[] { 1, 1 }) w.Write(x);
            WriteNumbers(w, 1);
            foreach (int x in new[] { 1, 1, 1, trail.Whole("paints") }) w.Write(x);  // its ribbon: as wide as it is, on the stage
            WriteNumbers(w, trail.Number("least"));
            foreach (int x in new[] { 0, 0, 5, 0, 0, 0, trail.Whole("order") }) w.Write(x);
            WriteNumbers(w, 0, 0, 0, 0, 0, 0);
            foreach (int x in Enumerable.Repeat(0, 1 + 16 + 1 + 4)) w.Write(x);
            w.Write(-1);
            w.Write(material);

            // By SourceNumber.
            foreach (var number_of in new[] { Changing.Always(lasts.Number("after")), Changing.Always(seconds), never, once, once, once }.Concat(Enumerable.Repeat(never, 8)).Concat(new[] { wide, wide, wide })
                         .Concat(Enumerable.Repeat(never, 10)).Append(once).Concat(Enumerable.Repeat(never, 7)).Append(stays)
                         .Append(new(1, 1, 1, trail.Curve("width"), Array.Empty<Key>())).Concat(Enumerable.Repeat(never, 8))) WriteChanging(w, number_of);
            foreach (var tint in new[] { plain, plain, plain, plain, plain, new(1, white, white, trail.Shades("colour"), null) }) WriteTint(w, tint);

            bursts.W.Write(0f);
            WriteChanging(bursts.W, once);
            bursts.W.Write(1);
            WriteNumbers(bursts.W, 0, 1);
            bursts.Count++;
        }
    }
}
