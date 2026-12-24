// The other outfits of a character: each has a figure of its own in the game, and a data file of its own beside the character's. In it is all
// that is its own: bones, look, what of its textures the default outfit has not, shapes, what swings on it and how. Its clips are the default outfit's; of those only
// what they move on this figure and not on the other is written down, as the rest lies in the default outfit's file already.
//
// An outfit may have clips of its own besides, named after the default outfit's. Its controllers play both: the default outfit's, and over it, by a second
// layer that goes along with the first, its own for the bones that only this outfit has. Where an outfit's own clip moves her body as well,
// they play that one instead. Both are taken so here, and held against what the controllers say. What is laid over goes by the first layer's time: it is
// stretched to its length. What is played instead goes by its own.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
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

    // One that cannot be taken is left out, if there is no file of it yet. If there is, it would no longer go with the default outfit's:
    // then no file is changed.
    static List<Outfit> OutfitsOf(Figure defaults, List<Clip> clips, Dictionary<string, List<Zone>> zones, Dictionary<string, List<Fade>> fades, Dictionary<string, List<Fade>> light, string wanted, string called, uint checksum, string path, Bundles bundles,
        Dictionary<(string Kind, string Name), List<string>> index, List<int> armed)  // in which clips a form has what she has in the menus alone; null for no form
    {
        var all = new List<Outfit>();
        foreach (var name in OutfitNames(defaults.Name, index))
        {
            var words = Words(name);
            Console.WriteLine($"{words} outfit");
            try
            {
                var figure = ReadFigure(defaults.Name + name, defaults.Name, bundles, index);
                figure.Of = defaults.Of;
                figure.Fighter = defaults.Fighter;
                figure.Outfit = name;
                if (armed != null) figure.InFight = defaults.InFight;
                foreach (var part in figure.Parts) part.IsCat = defaults.Parts.Any(p => p.IsCat && p.Name == part.Name);
                var own = WornIn(clips, figure, defaults, name, bundles, index);
                SayWhatIsDrawn(figure, own, zones, fades, light);
                if (armed != null) ShowAtTimes(figure, own, armed, fights.ContainsKey(wanted));
                all.Add(OutfitOf(words, figure, defaults, clips, own, wanted, called, checksum, bundles));
            }
            catch (InvalidDataException e) when (!File.Exists(OutfitPath(path, words)))
            {
                Console.WriteLine($"  left out: the whole outfit, as {e.Message}");
            }
        }
        return all;
    }

    // A clip made for an outfit that was left out does not say to wear that, and nobody goes along in it. Whether that is news.
    static bool SayWhatIsNotThere(List<Clip> clips, List<Outfit> outfits)
    {
        var leftOut = clips.Where(c => c.Of != "" && c.Why != "" && !outfits.Any(o => o.Name == Words(c.Of))).ToList();
        foreach (var clip in leftOut)
        {
            clip.Why = $"It is made for the {Words(clip.Of)} outfit, which could not be taken out of the game.";
            clip.Of = "";
            (clip.Frames, clip.GoesRound, clip.Rate, clip.Length) = (0, false, 0, 0);
            clip.Tracks = [];
        }
        return leftOut.Count > 0;
    }

    static Outfit OutfitOf(string name, Figure figure, Figure defaults, List<Clip> clips, List<Clip> own, string wanted, string called, uint checksum, Bundles bundles)
    {
        // The same thing is what the clips call the same: a bone by its path, a shape by its part's path and its own name.
        var bonesOf = defaults.Bones.Select((b, i) => (Path: PathOf(defaults.Top, b), i)).ToDictionary(x => x.Path, x => x.i);
        string ShapeName(Figure f, Shape s) => $"{PathOf(f.Top, f.Parts[s.Part].Thing)}/{s.Name}";
        var shapesOf = defaults.Shapes.Select((s, i) => (Path: ShapeName(defaults, s), i)).ToDictionary(x => x.Path, x => x.i);
        var bones = figure.Bones.Select(b => bonesOf.GetValueOrDefault(PathOf(figure.Top, b), -1)).ToList();
        var shapes = figure.Shapes.Select(s => shapesOf.GetValueOrDefault(ShapeName(figure, s), -1)).ToList();

        var textures = figure.Textures.Select(t => defaults.Textures.IndexOf(t)).ToList();  // a bundle is read once, so the same one is the same thing

        foreach (var (clip, was) in own.Zip(clips)) clip.Then = was.Then == null ? null : own[clips.IndexOf(was.Then)];
        var body = BodyOf(figure, own, wanted, called, name, bundles, new(checksum, bones, textures, shapes, Enumerable.Range(0, clips.Count).ToList(), clips));
        return new(name, figure, own, body);
    }

    // ---- Its clips ----

    // Those the outfit has of its own, by their names without the figure's.
    static Dictionary<string, List<AnimationClip>> OwnClips(Figure defaults, string outfit, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var start = $"{defaults.Name}_{outfit}_Ani_";
        return index.Where(k => k.Key.Kind == "AnimationClip" && k.Key.Name.StartsWith(start)).ToDictionary(k => k.Key.Name[start.Length..],
            k => k.Value.SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<AnimationClip>().Where(c => c.m_Name == k.Key.Name).ToList());
    }

    static List<Clip> WornIn(List<Clip> clips, Figure figure, Figure defaults, string outfit, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        // Whether the default outfit has what a track moves: a bone also if nothing of that outfit hangs on it, as on her shoulders.
        var shapes = defaults.Shapes.Select(s => (defaults.Parts[s.Part].Name, s.Name)).ToHashSet();
        var paths = figure.Bones.Select(b => defaults.Movable.PathOf.ContainsKey(Checksum(Encoding.UTF8.GetBytes(PathOf(figure.Top, b))))).ToList();
        bool Shared(Track t) => t.Moves == 3 ? shapes.Contains((figure.Parts[figure.Shapes[t.Target].Part].Name, figure.Shapes[t.Target].Name)) : t.Moves > 3 || paths[t.Target];

        var ownClips = OwnClips(defaults, outfit, bundles, index);
        // What she wears in the attacks of another form goes by that one's clips for this outfit, as far as they move anything of hers.
        var withOthers = clips.Where(c => attacksOfBoth.IsMatch(RestOf($"_Ani_{c.Rest.Split(": ")[^1]}")) && c.Rest.Contains(": ") && c.Frames > 0).Select(c => (Clip: c, Name: c.Name.Replace("_Ani_", $"_{outfit}_Ani_")))
            .Where(x => index.ContainsKey(("AnimationClip", x.Name))).ToDictionary(x => x.Clip.Rest, x => index[("AnimationClip", x.Name)].SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<AnimationClip>().Where(c => c.m_Name == x.Name).ToList());
        var laidOver = new HashSet<string>();
        var instead = new HashSet<string>();
        var alone = new HashSet<string>();      // of those, such as the default outfit has none of
        var stretched = new HashSet<string>();  // and of those that are laid over, such as are longer or shorter
        var worn = new List<Clip>();
        // What is made of the others comes after them.
        foreach (var clip in clips) worn.Add(clip.Alike());
        foreach (var (clip, one) in clips.Zip(worn).OrderBy(x => x.First.Made != null && x.First.From.Count == 0))
        {
            if (clip.Frames == 0) continue;
            foreach (var from in clip.From) Add(one, Read(from, figure));
            if (clip.Made != null) one.Tracks = clip.Made(one.Tracks, figure, worn);
            if (OwnOf(clip) is { } own)
            {
                bool whole = own.Tracks.Any(Shared);
                (whole ? instead : laidOver).Add(clip.Rest);
                if (clip.Of == outfit) alone.Add(clip.Rest);
                if (whole && own.GoesRound != clip.GoesRound) throw Wrong($"{clip.Name} and what the outfit {outfit} has of that name do not go together");
                if (whole) (one.Frames, one.Rate, one.Length) = (own.Frames, own.Rate, own.Length);
                else if (!AsLong(own, clip))
                {
                    stretched.Add(clip.Rest);
                    Console.WriteLine($"  what is laid over {clip.Name} is stretched from {own.Length:0.00} to {clip.Length:0.00} s");
                    own.Tracks = own.Tracks.Select(t => Stretched(t, own, clip)).ToList();
                }
                var others = one.Tracks;
                one.Tracks = own.Tracks;
                // Taken whole, it leaves what it does not move as it was built, whatever the default outfit's does there.
                var left = others.Where(t => !Has(one, t)).ToList();
                one.Tracks.AddRange(whole ? left.Select(t => AtRest(t, figure)) : left);
                if (whole && left.Count > 0) Console.WriteLine($"  {outfit}'s {clip.Rest} leaves {left.Count} things as built that the default outfit's moves");
            }
            else if (ownClips.Count > 0 && clip.Use != Expression) one.LeavesOutfit = !one.Tracks.Any(t => !Shared(t));
        }
        foreach (var one in worn.Where(c => c.Of == outfit))
            one.Why = one.Frames > 0 ? "" : instead.Contains(one.Rest) ? "In this outfit it is played instead of the default outfit's, as the clip of that name."
                : laidOver.Contains(one.Rest) ? "It moves this outfit alone, and is played as a part of the clip of that name."
                : throw Wrong($"{one.Name} goes with no clip of the default outfit");
        CheckLayers(figure, defaults, outfit, laidOver, instead, alone, stretched, bundles, index);
        if (ownClips.Count > 0)
            Console.WriteLine($"  of its own {ownClips.Count} clips, {laidOver.Count} are laid over the default outfit's, and {instead.Count - alone.Count} are played instead: " +
                $"{string.Join(", ", instead.Except(alone).Order())}{(alone.Count == 0 ? "" : $"; the default outfit has none of {string.Join(", ", alone.Order())}")}");
        return worn;

        // What the outfit has of its own for a clip; null for nothing. If there are two versions of the clip, it goes with the one that is as long.
        Clip OwnOf(Clip clip)
        {
            bool ofOther = withOthers.TryGetValue(clip.Rest, out var many);
            if (!ofOther && !ownClips.TryGetValue(clip.Rest, out many)) return null;
            var all = many.Select(c => Read(c, figure)).Where(c => !ofOther || c.Tracks.Any(t => t.Moves < 4)).ToList();
            if (all.Count == 0) return null;
            return all.FirstOrDefault(own => AsLong(own, clip)) ?? (clips.Any(c => c.Rest == clip.Rest && c.Frames > 0 && all.Any(own => AsLong(own, c))) ? null : all[0]);
        }
    }

    static Clip Read(AnimationClip from, Figure figure)
    {
        var read = new Clip();
        ReadTracks(read, from, figure.Movable);
        return read;
    }

    static bool AsLong(Clip a, Clip b) => (a.Frames, a.Rate, a.Length, a.GoesRound) == (b.Frames, b.Rate, b.Length, b.GoesRound);

    // The same from a clip's beginning to its end in the frames of another.
    static Track Stretched(Track track, Clip from, Clip to)
    {
        int n = track.Numbers;
        if (track.Keys.Length == n) return track;
        var keys = new float[to.Frames * n];
        for (int f = 0; f < to.Frames; f++)
        {
            float at = MathF.Min(f / (to.Length * to.Rate), 1) * from.Length * from.Rate;
            int before = Math.Min((int)at, from.Frames - 1), after = Math.Min(before + 1, from.Frames - 1);
            var (a, b) = (track.Keys.AsSpan(before * n, n).ToArray(), track.Keys.AsSpan(after * n, n).ToArray());
            float near = n == 4 && a.Zip(b, (x, y) => x * y).Sum() < 0 ? -1 : 1;  // a rotation and its negative are the same
            var key = a.Zip(b, (x, y) => x + (at - before) * (near * y - x)).ToArray();
            float whole = n == 4 ? MathF.Sqrt(key.Sum(x => x * x)) : 1;
            for (int i = 0; i < n; i++) keys[f * n + i] = key[i] / whole;
        }
        return track with { Keys = keys };
    }

    static bool Has(Clip clip, Track track) => clip.Tracks.Any(t => (t.Moves, t.Target) == (track.Moves, track.Target));
    static void Add(Clip to, Clip from) => to.Tracks.AddRange(from.Tracks.Where(t => !Has(to, t)).ToList());

    static Track AtRest(Track track, Figure figure)
    {
        var bone = track.Moves < 3 ? figure.Bones[track.Target] : null;
        var (p, q, s) = bone == null ? default : (bone.m_LocalPosition, bone.m_LocalRotation, bone.m_LocalScale);
        return track with { Keys = track.Moves switch
        {
            0 => new[] { p.X, p.Y, p.Z }, 1 => new[] { q.X, q.Y, q.Z, q.W }, 2 => new[] { s.X, s.Y, s.Z }, 5 => new[] { 0f, 0, 0, 1 }, _ => new float[track.Numbers],
        } };
    }

    // Holds what was taken for laid over, or for played instead, against each state of the outfit's controllers: which clip its first layer
    // plays, and which the layer that goes along with that one. Where one plays otherwise, nothing is written: the files that are there stay as they are.
    static void CheckLayers(Figure figure, Figure defaults, string outfit, HashSet<string> laidOver, HashSet<string> instead, HashSet<string> alone, HashSet<string> stretched, Bundles bundles,
        Dictionary<(string Kind, string Name), List<string>> index)
    {
        int states = 0, otherwise = 0;
        var controllers = ControllersOf(figure.Name, bundles, index);
        foreach (var controller in controllers)
        {
            if (stretched.Count > 0 && controller.m_Controller.m_LayerArray.Any(layer => layer.m_SyncedLayerAffectsTiming))
                throw Wrong($"in {controller.m_Name} what is laid over a clip changes its time");
            foreach (var state in controller.m_Controller.m_StateMachineArray[0].m_StateConstantArray)
            {
                // The clips of a layer's tree, each as whether it is the outfit's own, and its name without the figure's.
                List<(bool Own, string Name)> Played(int layer)
                {
                    int tree = layer < state.m_BlendTreeConstantIndexArray.Length ? state.m_BlendTreeConstantIndexArray[layer] : -1;
                    return tree < 0 ? new() : state.m_BlendTreeConstantArray[tree].m_NodeArray.Where(n => n.m_ClipID != uint.MaxValue)
                        .Select(n => bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)n.m_ClipID])).Where(c => c != null)
                        .Select(c => Regex.Match(c.m_Name, $"^{Regex.Escape(defaults.Name)}_(?<own>{Regex.Escape(outfit)}_)?Ani_(?<rest>.+)$")).Where(m => m.Success)
                        .Select(m => (m.Groups["own"].Success, m.Groups["rest"].Value)).ToList();
                }
                var (first, second) = (Played(0), Played(1));
                states++;
                var asTaken = first.Select(c => (instead.Contains(c.Name), c.Name)).ToList();
                var over = first.Where(c => (instead.Contains(c.Name) || laidOver.Contains(c.Name)) && !alone.Contains(c.Name)).Select(c => (true, c.Name)).ToList();
                if (first.SequenceEqual(asTaken) && second.Where(c => !alone.Contains(c.Name)).SequenceEqual(over)) continue;
                otherwise++;
                Console.WriteLine($"  {controller.m_Name} plays otherwise in {(controller.m_TOS.TryGetValue(state.m_NameID, out var called) ? called : state.m_NameID)}: {string.Join(" + ", first)}, and over it {string.Join(" + ", second)}");
            }
        }
        if (otherwise > 0) throw Wrong($"the outfit {outfit} is played otherwise in {otherwise} of {states} states of its controllers than its clips were taken here");
        if (states == 0 && laidOver.Count + instead.Count > 0) throw Wrong($"the outfit {outfit} has clips of its own, and no controller says how they are played");
        Console.WriteLine($"  held against {states} states of {controllers.Count} controllers of the outfit");
    }

    // The controllers of a figure in town, in the menus, standing about and in battle.
    static List<AnimatorController> ControllersOf(string figure, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index) =>
        new[] { "_MainCity", "_UI", "_NPC", "" }.Select(which => figure + which).Where(name => index.ContainsKey(("Animator", name)))
            .Select(name => bundles.Read(index[("Animator", name)][0]).SelectMany(f => f.Objects).OfType<Animator>().First(a => a.Name == name))
            .Select(animator => bundles.Follow<AnimatorController>(animator, animator.m_Controller.Cast<AnimatorController>())).Where(controller => controller != null)
            .Select(bundles.Newest).Distinct().ToList();

    // What a clip moves on this figure and the default outfit's file does not have of it, and all it says of its parts, which go by their numbers here.
    static List<Track> OwnTracks(Clip clip, int number, Defaults defaults)
    {
        int InDefault(Track t) => t.Moves == 3 ? defaults.ShapeOf[t.Target] : t.Moves < 3 ? defaults.BoneOf[t.Target] : 0;
        var was = defaults.Clips[defaults.ClipOf[number]];
        var there = was.Tracks.ToDictionary(t => (t.Moves, t.Target), t => t.Keys);
        // What is made here for each outfit by itself, a borrowed dance and the face with its eyes shut, differs by rounding, which is no difference.
        bool Same(float[] a, float[] b) => was.Made == null ? a.AsSpan().SequenceEqual(b) : a.Length == b.Length && a.Zip(b).All(x => MathF.Abs(x.First - x.Second) < 5e-4f);
        return clip.Tracks.Where(t => t.Moves == SeenAtTimes || !there.TryGetValue((t.Moves, InDefault(t)), out var keys) || !Same(keys, t.Keys)).ToList();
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
