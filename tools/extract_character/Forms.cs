// The other forms of a character: who else stands in their figure in the menus, and has a figure of her own there as well. Each has a skeleton, clips and controllers
// of her own, and shares nothing with the character but the outfits' names. So each is taken as a character is, into a file laid out as theirs: NAME.FORM.form, and her outfits beside
// it: NAME.FORM.OUTFIT.outfit.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

static partial class ExtractCharacter
{
    // A character, or a form of theirs, with all her outfits; nothing of it is written yet.
    sealed record Taken(string Called, string Path, Figure Figure, List<Clip> Clips, byte[] Body, List<Outfit> Outfits);

    // One that cannot be taken is left out, if there is no file of her yet. If there is, no file is changed.
    static List<Taken> FormsOf(Figure own, string path, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var all = new List<Taken>();
        foreach (var name in own.Others.Select(model => Regex.Match(model, "^(?<name>Avatar_[A-Za-z]+_Size[0-9]+_(?<wanted>[A-Za-z0-9]+))_")).Where(m => m.Success)
            .DistinctBy(m => m.Value).Where(m => index.ContainsKey(("Animator", $"{m.Groups["name"].Value}_UI"))))
        {
            var (wanted, called) = (name.Groups["wanted"].Value, Words(name.Groups["wanted"].Value));
            var file = Path.Combine(Path.GetDirectoryName(path), $"{Path.GetFileNameWithoutExtension(path)}.{called.Replace(' ', '-')}.form");
            Console.WriteLine($"The form {called}");
            try
            {
                all.Add(Take(name.Groups["name"].Value, wanted, called, file, bundles, index));
            }
            catch (InvalidDataException e) when (!File.Exists(file))
            {
                Console.WriteLine($"  left out: the whole form, as {e.Message}");
            }
        }
        return all;
    }
}
