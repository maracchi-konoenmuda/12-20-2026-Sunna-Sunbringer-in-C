// The other forms of a character: who else stands in their figure in the menus or in the one they fight in, and has a figure of her own in the menus as well. Each has a skeleton, clips and controllers
// of her own, and shares nothing with the character but the outfits' names. So each is taken as a character is, into a file laid out as theirs: NAME.FORM.form, and her outfits beside
// it: NAME.FORM.OUTFIT.outfit.
//
// What of her is there in the menus and in fights and not in town, such as a weapon, is seen in the clips that show it.
//
// Where the game has a clip in which one form leaves while the other comes, on the spot, they change by that. It moves both in the character's own figure, so each has her part of it in
// her own file, under the same name.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

static partial class ExtractCharacter
{
    // The clips by which one form leaves and the other comes, as the game calls all of them. The menus go from page to page by these. Those of the fights are not for the spot: whoever
    // leaves in them runs some 9 m away.
    static readonly (string Clip, string From, string To)[] changes = { ("UI_EtoS2", "Sunbringer", "Lindverne"), ("UI_S2toD", "Lindverne", "Sunbringer") };

    // A character, or a form of theirs, with all her outfits; nothing of it is written yet.
    sealed record Taken(string Wanted, string Called, string Path, Figure Figure, List<Clip> Clips, byte[] Body, List<Outfit> Outfits, Cat Cat);

    // One that cannot be taken is left out, if there is no file of her yet. If there is, no file is changed.
    static List<Taken> FormsOf(Taken own, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var all = new List<Taken>();
        foreach (var name in own.Figure.Others.Concat(OthersInFights(own.Figure.Name, bundles, index)).Select(model => Regex.Match(model, "^(?<name>Avatar_[A-Za-z]+_Size[0-9]+_(?<wanted>[A-Za-z0-9]+))_"))
            .Where(m => m.Success).DistinctBy(m => m.Value).Where(m => index.ContainsKey(("Animator", $"{m.Groups["name"].Value}_UI"))))
        {
            var (wanted, called) = (name.Groups["wanted"].Value, Words(name.Groups["wanted"].Value));
            var file = Path.Combine(Path.GetDirectoryName(own.Path), $"{Path.GetFileNameWithoutExtension(own.Path)}.{called.Replace(' ', '-')}.form");
            Console.WriteLine($"The form {called}");
            try
            {
                all.Add(Take(name.Groups["name"].Value, wanted, called, file, bundles, index, own));
            }
            catch (InvalidDataException e) when (!File.Exists(file))
            {
                Console.WriteLine($"  left out: the whole form, as {e.Message}");
            }
        }
        return all;
    }

    // The models of whoever else is in the figure they fight in: there all forms are, also one who has no place in their figure in the menus.
    static List<string> OthersInFights(string name, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        if (!index.TryGetValue(("Animator", name), out var all)) return new();
        var top = Object(bundles.Read(all[0]).SelectMany(f => f.Objects).OfType<Animator>().First(a => a.Name == name)).m_Transform;
        return Tree(top).Where(t => !IsOf(name, t)).Select(t => MeshFile(t).Groups["model"].Value).Distinct().ToList();
    }

    // Marks the clips by which this one leaves for another form. Whoever has left is no longer in the picture there, and is put under the floor until the clip is over:
    // so they are gone from the frame before that on.
    static void SayWhoComes(List<Clip> clips, Figure figure, string wanted, Taken of)
    {
        foreach (var (clip, change) in clips.Where(c => c.Frames > 0 && c.Why == "").SelectMany(c => changes.Where(x => x.From == wanted && x.Clip == c.Rest).Select(x => (c, x))))
        {
            var high = PlacesIn(clip, figure.Bones, ParentsOf(figure.Bones), new[] { BoneCalled(hips, figure.Bones) }).Select(at => at[0].Y).ToList();
            int gone = high.FindLastIndex(y => y > 0);
            if (gone < 1) throw Wrong($"in {clip.Name} nobody is seen to leave");
            clip.Becomes = change.To == of?.Wanted ? of.Called : Words(change.To);
            clip.GoneAt = MathF.Min(gone / clip.Rate, clip.Length);
            Console.WriteLine($"  by {clip.Name} they change into {clip.Becomes}, and are gone after {clip.GoneAt:0.00} s");
        }
    }

    // What a form has in the menus and not in town, such as her weapon, the game leaves on in the menus all the time, and has it under the floor in those clips in which it is not to be
    // seen. Here it is seen in the others alone: so its bones are built without size, are as large as in the game in those clips, and are left alone by all the rest, where they
    // would only make each passage longer. In the clips of a fight it is seen wherever they have it above the floor. Sunbringer's own lance is seen in a fight alone, as Sunna's weapons are.
    // Gives the numbers of the clips that show it. An outfit's clip that does not, where the default outfit's does, has to say so: it has from that one what it is silent about.
    static List<int> ShowAtTimes(Figure figure, List<Clip> clips, List<int> inDefault, bool fights)
    {
        if (figure.InMenusAlone.Count == 0) return new();
        var needed = new HashSet<Transform>();
        foreach (var joint in figure.Parts.Where(x => x.Shown).SelectMany(x => x.Joints))
            for (var at = joint; at != null && needed.Add(at); at = Parent(at)) { }
        var own = Enumerable.Range(0, figure.Bones.Count).Where(i => !needed.Contains(figure.Bones[i])).ToHashSet();
        var first = own.Where(i => !own.Contains(figure.Bones.IndexOf(Parent(figure.Bones[i])))).ToList();
        if (figure.InMenusAlone.Any(part => !part.Joints.All(joint => own.Contains(figure.Bones.IndexOf(joint))))) throw Wrong("something that is always seen hangs on what she has in the menus alone");
        var parents = ParentsOf(figure.Bones);
        var look = figure.InMenusAlone.SelectMany(x => x.Joints).Select(joint => figure.Bones.IndexOf(joint)).Distinct().ToArray();
        var seen = Enumerable.Range(0, clips.Count).Where(c => (clips[c].Group == "In menus" || fights && clips[c].Fights) && clips[c].Frames > 0 && PlacesIn(clips[c], figure.Bones, parents, look).Any(pose => pose.Any(at => at.Y > 0))).ToList();
        foreach (int c in seen)
            clips[c].Tracks.AddRange(first.Where(i => !clips[c].Tracks.Any(t => (t.Moves, t.Target) == (2, i))).Select(i => new Track(2, i, 3, new[] { 1f, 1, 1 })).ToList());
        foreach (int i in first) figure.Bones[i].m_LocalScale = Vector3.Zero;
        for (int c = 0; c < clips.Count; c++)
        {
            if (clips[c].Frames == 0 || seen.Contains(c)) continue;
            clips[c].Tracks.RemoveAll(t => t.Moves < 3 && own.Contains(t.Target));
            if (inDefault.Contains(c)) clips[c].Tracks.AddRange(own.Order().SelectMany(i => new[] { (0, 3), (1, 4), (2, 3) }.Select(x => AtRest(new Track(x.Item1, i, x.Item2, null), figure))));
        }
        foreach (var part in figure.InMenusAlone) part.Shown = true;
        Console.WriteLine($"  seen in some clips of the menus and of fights alone: {string.Join(", ", figure.InMenusAlone.Select(x => x.Name))}, in {string.Join(", ", seen.Select(c => clips[c].Rest))}");
        return seen;
    }
}
