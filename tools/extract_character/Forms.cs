// The other forms of a character: who else stands in their figure in the menus, and has a figure of her own there as well. Each has a skeleton, clips and controllers
// of her own, and shares nothing with the character but the outfits' names. So each is taken as a character is, into a file laid out as theirs: NAME.FORM.form, and her outfits beside
// it: NAME.FORM.OUTFIT.outfit.
//
// Where the game has a clip in which one form leaves while the other comes, on the spot, they change by that. It moves both in the character's own figure, so each has her part of it in
// her own file, under the same name.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

static partial class ExtractCharacter
{
    // The clips by which one form leaves and the other comes, as the game calls all of them. The menus go from page to page by these. Those of the fights are not for the spot: whoever
    // leaves in them runs some 9 m away.
    static readonly (string Clip, string From, string To)[] changes = { ("UI_EtoS2", "Sunbringer", "Lindverne"), ("UI_S2toD", "Lindverne", "Sunbringer") };

    // A character, or a form of theirs, with all her outfits; nothing of it is written yet.
    sealed record Taken(string Wanted, string Called, string Path, Figure Figure, List<Clip> Clips, byte[] Body, List<Outfit> Outfits);

    // One that cannot be taken is left out, if there is no file of her yet. If there is, no file is changed.
    static List<Taken> FormsOf(Taken own, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var all = new List<Taken>();
        foreach (var name in own.Figure.Others.Select(model => Regex.Match(model, "^(?<name>Avatar_[A-Za-z]+_Size[0-9]+_(?<wanted>[A-Za-z0-9]+))_")).Where(m => m.Success)
            .DistinctBy(m => m.Value).Where(m => index.ContainsKey(("Animator", $"{m.Groups["name"].Value}_UI"))))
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
}
