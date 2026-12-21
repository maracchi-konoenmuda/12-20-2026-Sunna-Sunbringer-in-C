// The other outfits of a character: each has a figure of its own in the game, and a data file of its own beside the character's. In it is all
// that is its own: bones, look, what of its textures the default outfit has not, shapes, what swings on it and how. Its clips are the default outfit's, by the same controller; of those only
// what they move on this figure and not on the other is written down, as the rest lies in the default outfit's file already.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    sealed record Outfit(string Name, Figure Figure, List<Clip> Clips, byte[] Body);

    // The game calls the figure in its menus after the character and the outfit, and has the outfit's model by the two apart: so nobody else
    // whose name begins alike is taken for one.
    static List<string> OutfitNames(string figure, Dictionary<(string Kind, string Name), List<string>> index) =>
        index.Keys.Where(k => k.Kind == "Animator").Select(k => Regex.Match(k.Name, $"^{Regex.Escape(figure)}(?<outfit>[A-Z][A-Za-z0-9]*)_UI$"))
            .Where(m => m.Success).Select(m => m.Groups["outfit"].Value).Where(name => index.ContainsKey(("Animator", $"{figure}_{name}_Model")))
            .Order(StringComparer.Ordinal).ToList();

    static AnimatorController ControllerOf(Bundles bundles, Figure figure) =>
        figure.InTown == null ? null : bundles.Follow<AnimatorController>(figure.InTown, figure.InTown.m_Controller.Cast<AnimatorController>());

    static List<Outfit> OutfitsOf(Figure defaults, List<Clip> clips, string wanted, string called, uint checksum, Bundles bundles,
        Dictionary<(string Kind, string Name), List<string>> index)
    {
        var all = new List<Outfit>();
        foreach (var name in OutfitNames(defaults.Name, index))
        {
            var words = Words(name);
            Console.WriteLine($"{words} outfit");
            var figure = ReadFigure(defaults.Name + name, bundles, index);
            if (ControllerOf(bundles, figure) != ControllerOf(bundles, defaults))
            {
                Console.WriteLine($"  left out: the {words} outfit, as it has a controller and clips of its own, which are not taken yet");
                continue;
            }
            all.Add(OutfitOf(words, figure, defaults, clips, wanted, called, checksum, bundles));
        }
        return all;
    }

    static Outfit OutfitOf(string name, Figure figure, Figure defaults, List<Clip> clips, string wanted, string called, uint checksum, Bundles bundles)
    {
        // The same thing is what the clips call the same: a bone by its path, a shape by its part's path and its own name.
        var bonesOf = defaults.Bones.Select((b, i) => (Path: PathOf(defaults.Top, b), i)).ToDictionary(x => x.Path, x => x.i);
        string ShapeName(Figure f, Shape s) => $"{PathOf(f.Top, f.Parts[s.Part].Thing)}/{s.Name}";
        var shapesOf = defaults.Shapes.Select((s, i) => (Path: ShapeName(defaults, s), i)).ToDictionary(x => x.Path, x => x.i);
        var bones = figure.Bones.Select(b => bonesOf.GetValueOrDefault(PathOf(figure.Top, b), -1)).ToList();
        var shapes = figure.Shapes.Select(s => shapesOf.GetValueOrDefault(ShapeName(figure, s), -1)).ToList();

        var textures = figure.Textures.Select(t => defaults.Textures.IndexOf(t)).ToList();  // a bundle is read once, so the same one is the same thing

        var own = clips.Select(clip => WornIn(clip, figure)).ToList();
        foreach (var (clip, was) in own.Zip(clips)) clip.Then = was.Then == null ? null : own[clips.IndexOf(was.Then)];
        var body = BodyOf(figure, own, wanted, called, name, bundles, new(checksum, bones, textures, shapes, Enumerable.Range(0, clips.Count).ToList(), clips));
        return new(name, figure, own, body);
    }

    static Clip WornIn(Clip clip, Figure figure)
    {
        var worn = clip.Alike();
        if (clip.Why != "") return worn;
        foreach (var from in clip.From)
        {
            var read = new Clip();
            ReadTracks(read, from, figure.Movable);
            worn.Tracks.AddRange(read.Tracks.Where(t => !worn.Tracks.Any(x => (x.Moves, x.Target) == (t.Moves, t.Target))));
        }
        if (clip.Made != null) worn.Tracks = clip.Made(worn.Tracks, figure.Shapes);
        return worn;
    }

    // What a clip moves on this figure and the default outfit's file does not have of it.
    static List<Track> OwnTracks(Clip clip, int number, Defaults defaults)
    {
        int InDefault(Track t) => t.Moves == 3 ? defaults.ShapeOf[t.Target] : t.Moves < 3 ? defaults.BoneOf[t.Target] : 0;
        var there = defaults.Clips[defaults.ClipOf[number]].Tracks.ToDictionary(t => (t.Moves, t.Target), t => t.Keys);
        return clip.Tracks.Where(t => !there.TryGetValue((t.Moves, InDefault(t)), out var keys) || !keys.AsSpan().SequenceEqual(t.Keys)).ToList();
    }

    static string OutfitPath(string path, string name) => Path.Combine(Path.GetDirectoryName(path), $"{Path.GetFileNameWithoutExtension(path)}.{name.Replace(' ', '-')}.outfit");

    static void WriteOutfits(List<Outfit> outfits, string path)
    {
        foreach (var outfit in outfits)
        {
            var file = OutfitPath(path, outfit.Name);
            Replace(file, outfit.Body);
            SayWhatIsIn($"{outfit.Name} outfit", outfit.Figure, outfit.Clips, file);
        }
    }
}
