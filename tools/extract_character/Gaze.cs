// How a figure looks at something, for the data file. A component of the figure has the game's settings for that: LookAtIK, of the library
// Final IK, which turns neck, head and eyes. A component's fields stand one after the other, without names; what they are is told by that
// library's own inspector, and checked here against the bones they name.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    sealed class Gaze
    {
        public string Neck, Head;
        public string[] Eyes;
        public float[] Shares, Clamps;  // of neck, head and eyes
    }

    static Gaze ReadGaze(Bundles bundles, MonoBehaviour component)
    {
        using var r = new BinaryReader(new MemoryStream(component.GetRawData()));
        string Bone()
        {
            int file = r.ReadInt32();
            return bundles.Follow(component.assetsFile, file, r.ReadInt64()) is Transform bone ? NameOf(bone) : null;
        }
        void Pass(int numbers) => r.BaseStream.Position += 4 * numbers;
        string[] Bones(int count) => Enumerable.Range(0, count).Select(_ =>
        {
            var bone = Bone();
            Pass(20);  // its weight, which the solver does not use, and where it was when the figure was last seen in the editor
            return bone;
        }).ToArray();
        int Count() => r.ReadInt32() is >= 0 and <= 8 and var count ? count : throw Wrong("there are too many of them");

        Pass(7);  // the object it is on, whether it is enabled, its script
        if (r.ReadInt32() != 0) throw Wrong("it has a name");
        Pass(2 + 3 + 1 + 3 + 3 + 1);  // what is set while the game runs: where to look, how much of it there is, the figure and what it looks at
        var neck = Bones(Count());  // one for each bone of the spine that takes part: those of the game have the neck alone
        var head = Bones(1);
        var eyes = Bones(Count());
        float[] Three() => new[] { r.ReadSingle(), r.ReadSingle(), r.ReadSingle() };
        var gaze = new Gaze { Neck = neck.FirstOrDefault(), Head = head[0], Eyes = eyes, Shares = Three(), Clamps = Three() };
        if (neck.Length != 1 || eyes.Length != 2) throw Wrong("it is not for one neck, a head and two eyes");
        if (gaze.Shares.Concat(gaze.Clamps).Any(x => !(x >= 0 && x < 1))) throw Wrong("its settings are no shares");
        return gaze;
    }

    // The figure in the menus may have the component without a bone in it: then those are as in town, where the same figure has one of its own. Of that the game may have several copies, each
    // for some scene, and not all of them name all the bones. How far she looks is as in the menus: for a scene it may be set otherwise.
    static void WriteGaze(BinaryWriter w, Bundles bundles, Transform top, IEnumerable<Transform> inTown, List<Transform> bones)
    {
        Gaze gaze = null, first = null;
        string why = null;
        foreach (var figure in inTown.Prepend(top))
        {
            var component = Components(figure).OfType<MonoBehaviour>().FirstOrDefault(m => (bundles.Follow(m.assetsFile, m.m_Script.m_FileID, m.m_Script.m_PathID) as MonoScript)?.m_ClassName == "LookAtIK");
            try
            {
                var read = component != null ? ReadGaze(bundles, component) : throw Wrong("it has no settings for it");
                first ??= read;
                if (read.Eyes.Append(read.Neck).Append(read.Head).Contains(null)) throw Wrong("no figure of hers names all the bones for it");
                gaze = read;
                (gaze.Shares, gaze.Clamps) = (first.Shares, first.Clamps);
                break;
            }
            catch (Exception e) when (e is InvalidDataException or EndOfStreamException)
            {
                why ??= e.Message;
            }
        }
        int BoneOf(string name) => bones.FindIndex(b => NameOf(b) == name);
        var turned = gaze == null ? new[] { -1, -1, -1, -1 } : gaze.Eyes.Prepend(gaze.Head).Prepend(gaze.Neck).Select(BoneOf).ToArray();
        if (gaze != null && turned.Contains(-1)) (gaze, why) = (null, "the figure has not all its bones");
        Console.WriteLine(gaze == null ? $"  left out: looking at something, as {why}" : $"  looks with {gaze.Neck}, {gaze.Head}, {string.Join(" and ", gaze.Eyes)}");
        foreach (int bone in turned) w.Write(gaze == null ? NoBone : (uint)bone);
        WriteNumbers(w, gaze?.Shares ?? new float[3]);
        WriteNumbers(w, gaze?.Clamps ?? new float[3]);
    }
}
