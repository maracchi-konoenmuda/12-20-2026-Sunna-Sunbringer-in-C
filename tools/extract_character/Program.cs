// Takes one character out of the game into a data file for the viewer. Started by tools/extract_character.cmd, which says how.
//
// Nothing here is about any one character, but for four tables: the numbers by which each is driven (Driving.cs), the two clips by which
// Sunbringer and Lindverne change into one another (Forms.cs), who dances another's dance (Borrowed.cs; how hair and clothes go
// along with it is in Following.cs), and who fights by keys, by which attacks, with which effects and with which cat (Fighting.cs, Zones.cs,
// Effects.cs, Cat.cs). The figure is the one the game's menus show, and the game's own data says the rest: which mesh a part has, which textures, and whether it is seen while
// nothing uses it. With it go all its clips (Clips.cs), what swings on it (Cloths.cs), how it looks at something (Gaze.cs), and how it is
// driven by keys (Driving.cs). The effects that its clips begin have a file of their own.
// Each other outfit has a figure of its own, and is taken into a file of its own (Outfits.cs). So is each other form (Forms.cs), and their cat, if they have one (Cat.cs).
//
// Things in the game's bundles refer to one another by the file they lie in (its "cab") and a number. A bundle is read when
// something first refers to what is in it.
//
// The file is written as src/character.h describes it. All values stay as the game has them (left-handed, y up, metres).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using AnimeStudio;
using K4os.Hash.xxHash;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

static partial class ExtractCharacter
{
    const uint Version = 25;
    const uint NoMaterial = uint.MaxValue;
    const int NameSize = 64;

    static Exception Wrong(string what) => new InvalidDataException(what);

    sealed class Errors : ILogger
    {
        public void Log(LoggerEvent e, string message)
        {
            if (e == LoggerEvent.Error) Console.Error.WriteLine(message);
        }
    }

    // The game's bundles, read as they are needed.
    sealed class Bundles
    {
        public static string GamesFiles { get; private set; }  // the map and each update by name, size and time: whether the game has changed (KeptWork.cs)
        readonly string data;
        readonly Dictionary<string, string> updateOfCab = new(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, string> bundleOfCab = new(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, SerializedFile> cabs = new(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, List<SerializedFile>> read = new(StringComparer.OrdinalIgnoreCase);

        // The map is AnimeStudio's: which cab is in which bundle. An update of the game brings many cabs anew, in bundles of other names, and
        // leaves the old ones where they are. The map has each cab only once, and may have the old place; so the updates are asked themselves.
        public Bundles(string data, string map)
        {
            this.data = data;
            var updates = Path.Combine(data, "Persistent", "Blocks");
            GamesFiles = string.Join("\n", new[] { map }.Concat(Directory.Exists(updates) ? Directory.GetFiles(updates, "*.blk").Order(StringComparer.Ordinal) : Array.Empty<string>()).Select(file => $"{Path.GetFileName(file)} {Mark(file)}"));
            foreach (var bundle in Directory.Exists(updates) ? Directory.GetFiles(updates, "*.blk") : Array.Empty<string>())
            {
                var manager = new AssetsManager { Game = GameManager.GetGame("ZZZ"), Silent = true, SkipProcess = true };
                manager.LoadFiles(new[] { bundle }, false);
                foreach (var file in manager.assetsFileList) updateOfCab[file.fileName] = Path.GetFileName(bundle);
                manager.Clear();
            }
            using var reader = new BinaryReader(File.OpenRead(map));
            reader.ReadString();  // the folder it was made of
            for (int left = reader.ReadInt32(); left > 0; left--)
            {
                var cab = reader.ReadString();
                var bundle = reader.ReadString();
                bundleOfCab[cab] = updateOfCab.GetValueOrDefault(cab, bundle);
                reader.ReadInt64();  // where in the bundle
                for (int others = reader.ReadInt32(); others > 0; others--) reader.ReadString();
            }
        }

        // The game looks for a bundle among its updates first.
        string Find(string bundle)
        {
            var name = Path.GetFileName(bundle);
            return new[] { "Persistent", "StreamingAssets" }.SelectMany(d => new[] { "Blocks", @"Blocks\Data" }.Select(b => Path.Combine(data, d, b, name))).FirstOrDefault(File.Exists)
                ?? throw Wrong($"the game's data has no bundle {name}");
        }

        public bool IsUpdate(string bundle) => File.Exists(Path.Combine(data, "Persistent", "Blocks", Path.GetFileName(bundle)));

        public List<SerializedFile> Read(string bundle)
        {
            var path = Find(bundle);
            if (read.TryGetValue(path, out var files)) return files;
            var manager = new AssetsManager { Game = GameManager.GetGame("ZZZ"), Silent = true };
            manager.LoadFiles(new[] { path }, false);
            files = manager.assetsFileList.Where(f => updateOfCab.GetValueOrDefault(f.fileName, Path.GetFileName(path)) == Path.GetFileName(path)).ToList();
            foreach (var file in files) cabs.TryAdd(file.fileName, file);
            return read[path] = files;
        }

        // What a reference in that file leads to; null if it leads nowhere.
        public AnimeStudio.Object Follow(SerializedFile from, int file, long number)
        {
            if (number == 0 || file < 0 || file > from.m_Externals.Count) return null;
            if (file > 0)
            {
                var cab = from.m_Externals[file - 1].fileName;
                if (!cabs.ContainsKey(cab) && bundleOfCab.TryGetValue(cab, out var bundle)) Read(bundle);
                if (!cabs.TryGetValue(cab, out from)) return null;
            }
            return from.ObjectsDic.GetValueOrDefault(number);
        }

        public T Follow<T>(AnimeStudio.Object from, PPtr<T> to) where T : AnimeStudio.Object => Follow(from.assetsFile, to.m_FileID, to.m_PathID) as T;

        // The base alone may have a cab twice as well, once from an earlier version of the game, and the map names either. The game's list of its bundles has the
        // newest first. This gives the newest copy of a thing among the bundles that were read: read those first in which it may be.
        List<string> newestFirst;
        public T Newest<T>(T thing) where T : AnimeStudio.Object
        {
            if (newestFirst == null)
            {
                var list = new[] { Path.Combine("Persistent", "res_version_persist"), Path.Combine("StreamingAssets", "res_version") }.Select(name => Path.Combine(data, name)).FirstOrDefault(File.Exists);
                newestFirst = list == null ? new() : JObject.Parse(File.ReadAllText(list))["files"].Select(file => Path.GetFileName((string)file["remoteName"])).ToList();
            }
            var copies = read.SelectMany(r => r.Value.Select(file => (Bundle: Path.GetFileName(r.Key), File: file))).Where(x => x.File.fileName == thing.assetsFile.fileName);
            int Place(string bundle) => newestFirst.IndexOf(bundle) is var at && at < 0 ? int.MaxValue : at;
            return copies.OrderBy(x => Place(x.Bundle)).Select(x => x.File.ObjectsDic.GetValueOrDefault(thing.m_PathID)).OfType<T>().FirstOrDefault() ?? thing;
        }
    }

    // The bundles each figure, mesh and clip lies in, by its name, updates first. The index is AnimeStudio's as well.
    static Dictionary<(string Kind, string Name), List<string>> ReadIndex(string path, Bundles bundles)
    {
        var found = new Dictionary<(string, string), List<string>>();
        using var reader = new JsonTextReader(File.OpenText(path));
        string name = null, bundle = null, kind = null;
        while (reader.Read())
        {
            if (reader.TokenType == JsonToken.PropertyName)
            {
                var property = (string)reader.Value;
                var value = property is "Name" or "Source" or "Type" ? reader.ReadAsString() : null;
                if (property == "Name") name = value;
                if (property == "Source") bundle = value;
                if (property == "Type") kind = value;
            }
            else if (reader.TokenType == JsonToken.EndObject && kind is "Animator" or "Mesh" or "AnimationClip")
            {
                if (!found.TryGetValue((kind, name), out var all)) found[(kind, name)] = all = new();
                if (!all.Contains(bundle)) all.Add(bundle);
                kind = null;
            }
        }
        foreach (var key in found.Keys.ToList())
            found[key] = found[key].OrderBy(b => !bundles.IsUpdate(b)).ThenBy(b => b, StringComparer.Ordinal).ToList();
        return found;
    }

    static GameObject Object(Component c) => c.m_GameObject.TryGet(out var o) ? o : throw Wrong("a part of the figure is missing");
    static string NameOf(Transform t) => Object(t).m_Name;
    static IEnumerable<Component> Components(Transform t) => Object(t).m_Components.Select(p => p.TryGet(out var c) ? c : null).Where(c => c != null);
    static Transform Parent(Transform t) => t.m_Father.TryGet(out var parent) ? parent : null;

    static IEnumerable<Transform> Tree(Transform t)
    {
        yield return t;
        foreach (var p in t.m_Children)
            if (p.TryGet(out var child)) foreach (var below in Tree(child)) yield return below;
    }

    // AnimeStudio reads past both: whether an object is switched on is its last byte, and whether a renderer is, the first
    // after the reference to its object.
    static bool IsOn(Transform t) => Object(t).GetRawData()[^1] != 0;
    static bool IsOn(Renderer r) => r.GetRawData()[12] != 0;

    static bool Shown(Transform top, Transform t, Renderer r)
    {
        for (var at = t; at != null && at != top; at = Parent(at)) if (!IsOn(at)) return false;
        return IsOn(r);
    }

    // ---- What a part is made of ----

    sealed class Part
    {
        public string Name;
        public Transform Thing;
        public bool Shown;
        public Mesh Mesh;
        public List<Transform> Joints;
        public List<Stuff> Stuffs;  // null for what is never seen as it is
        public bool IsCat;          // the one in their own model
        public bool AtTimes;        // hidden, but for some frames of clips of a fight (Zones.cs)
        public List<Material> Light;  // its materials, if it is drawn as an effect is (WornLight.cs); else null
        public bool ShadesFace;     // and such a thing has the form of the hair's shadow on the face

        // Each is on the mesh's section of the same number. If there are more of them, the rest lie on the last section as well; if
        // there are fewer, the game does not draw the sections that are left.
        public IEnumerable<(Stuff Stuff, int First, int Count)> Sections()
        {
            for (int i = 0; i < Stuffs.Count; i++)
            {
                int section = Math.Min(i, Mesh.m_SubMeshes.Count - 1);
                yield return (Stuffs[i], (int)Mesh.m_SubMeshes.Take(section).Sum(s => s.indexCount), (int)Mesh.m_SubMeshes[section].indexCount);
            }
        }
    }

    // Texture is null for what has one colour only.
    sealed record Stuff(string Name, Texture2D Texture, bool LaidOver, bool BothSides, bool BackHasOwnUv, float[] Colour, float[] Piece, DrawnLook Look = null);

    // A part's renderer does not say which mesh it has. The game attaches it when the figure appears, by a component beside the
    // renderer that has the mesh file's path in it: "Assets/.../MODEL/NAME.mesh". Null if none has.
    static Match MeshFile(Transform t) => Components(t).OfType<MonoBehaviour>()
        .Select(b => Regex.Match(Encoding.UTF8.GetString(b.GetRawData()), @"Assets/[^\0]*?(?<model>[^/\0]+)/(?<name>[^/\0]+)\.mesh")).FirstOrDefault(m => m.Success);

    // The game has some meshes several times under one name, some of them older, with their pieces in another order than the part's materials.
    // Each file has a number in its bundle, which is made of its path.
    static Mesh FindMesh(Bundles bundles, Dictionary<(string, string), List<string>> index, Transform t, SkinnedMeshRenderer r)
    {
        if (bundles.Follow(r, r.m_Mesh) is Mesh given) return given;
        var file = MeshFile(t) ?? throw Wrong($"{NameOf(t)}: nothing says which mesh it has");
        var name = file.Groups["name"].Value;
        var number = XXH64.DigestOf(Encoding.UTF8.GetBytes(file.Value.ToLowerInvariant())).ToString();
        foreach (var bundle in index.GetValueOrDefault(("Mesh", name)) ?? throw Wrong($"{NameOf(t)}: the index has no mesh {name}"))
            foreach (var from in bundles.Read(bundle))
                foreach (var there in from.Objects.OfType<AssetBundle>().SelectMany(b => b.m_Container).Where(x => x.Key == number))
                    if (bundles.Follow(from, there.Value.asset.m_FileID, there.Value.asset.m_PathID) is Mesh mesh && mesh.m_BindPose.Length == r.m_Bones.Count) return mesh;
        throw Wrong($"{NameOf(t)}: no mesh {file.Value} fits it");
    }

    // A figure in the menus may have somebody else's in it as well, who is another character's form. What is theirs has its mesh from a model of theirs.
    static bool IsOf(string whose, Transform t) => MeshFile(t) is not { } file || file.Groups["model"].Value.StartsWith($"{whose}_");

    // A screen shows a sheet of pictures, which the component that plays them names, and behind it how many there are across and down.
    // Without such a component it is off.
    static (Texture2D Sheet, float[] Piece) FindScreen(Bundles bundles, Transform t)
    {
        foreach (var component in Components(t).OfType<MonoBehaviour>())
        {
            var raw = component.GetRawData();
            for (int at = 0; at + 20 <= raw.Length; at += 4)
            {
                if (bundles.Follow(component.assetsFile, BitConverter.ToInt32(raw, at), BitConverter.ToInt64(raw, at + 4)) is not Texture2D sheet) continue;
                float across = BitConverter.ToSingle(raw, at + 12), down = BitConverter.ToSingle(raw, at + 16);
                if (across is < 1 or > 64 || down is < 1 or > 64) throw Wrong($"{NameOf(t)}: the pictures of {sheet.m_Name} are not laid out as expected");
                return (sheet, new[] { 1 / across, 1 / down, 0, 1 - 1 / down });  // the first picture, at the upper left; v goes up
            }
        }
        return (null, null);
    }

    // A colour as it is seen (sRGB), as light.
    public static float Light(float seen) => seen <= .04045f ? seen / 12.92f : MathF.Pow((seen + .055f) / 1.055f, 2.4f);

    static Stuff StuffOf(Bundles bundles, Transform t, Material m)
    {
        var saved = m.m_SavedProperties;
        var slots = saved.m_TexEnvs.ToDictionary(x => x.Key, x => x.Value.m_Texture);
        float Value(string key) => saved.m_Floats.FirstOrDefault(x => x.Key == key).Value;
        bool Has(string slot) => slots.TryGetValue(slot, out var p) && p.m_PathID != 0;
        Texture2D Texture(string slot) => bundles.Follow<AnimeStudio.Texture>(m, slots[slot].Cast<AnimeStudio.Texture>()) as Texture2D
            ?? throw Wrong($"{m.m_Name}: its texture {slot} is missing");
        float[] plain = { 1, 1, 1, 1 }, whole = { 1, 1, 0, 0 };

        // The figures' own materials all have their light and shadow painted in _LightTex beside their colours.
        if (Has("_MainTex") && Has("_LightTex"))
        {
            var look = DrawnLook.Has(Has) ? DrawnLook.Read(m, Texture, Has, NameOf(t)) : DrawnLook.HasFace(Has) ? DrawnLook.ReadFace(m, Texture, Has, NameOf(t)) : null;
            var tint = saved.m_Colors.FirstOrDefault(x => x.Key == "_Color").Value;
            return new(m.m_Name, Texture("_MainTex"), LaidOver: Has("_EyeColorMap"),  // of those only eyes are see-through
                BothSides: saved.m_Floats.Any(x => x.Key == "_Cull" && x.Value == 0), BackHasOwnUv: Value("_DoubleSided") > .5f || DrawnLook.HasFace(Has),  // of a face they say where it is in shadow
                look == null ? plain : new[] { Light(tint.R), Light(tint.G), Light(tint.B), tint.A }, whole, look);
        }
        if (slots.ContainsKey("_ScreenMap"))
        {
            var (sheet, piece) = FindScreen(bundles, t);
            var off = saved.m_Colors.First(x => x.Key == "_BaseColor").Value;
            return sheet != null ? new(m.m_Name, sheet, false, false, false, plain, piece)
                : new(m.m_Name, null, false, false, false, new[] { Light(off.R), Light(off.G), Light(off.B), 1 }, whole);
        }
        Console.WriteLine($"  left out: {m.m_Name} on {NameOf(t)}, which only marks a place or is an effect");
        return null;
    }

    // A material is the same wherever it is, but for a screen, which shows what its part says.
    static readonly Dictionary<Material, Stuff> known = new();
    static Stuff StuffOnce(Bundles bundles, Transform t, Material m)
    {
        if (m.m_SavedProperties.m_TexEnvs.Any(x => x.Key == "_ScreenMap")) return StuffOf(bundles, t, m);
        return known.TryGetValue(m, out var stuff) ? stuff : known[m] = StuffOf(bundles, t, m);
    }

    static Part PartOf(Bundles bundles, Dictionary<(string, string), List<string>> index, Transform top, Transform t, SkinnedMeshRenderer r, Part looksAs)
    {
        var materials = r.m_Materials.Select(p => bundles.Follow(r, p) ?? throw Wrong($"{NameOf(t)}: a material is missing")).ToList();
        bool shades = materials.Count == 1 && IsShadeOfHair(materials[0]);
        var stuffs = shades ? new List<Stuff> { null } : looksAs?.Stuffs ?? materials.Select(m => StuffOnce(bundles, t, m)).ToList();
        return new Part
        {
            Name = NameOf(t),
            Thing = t,
            Shown = Shown(top, t, r) && (shades || stuffs.Any(x => x != null)),
            Mesh = FindMesh(bundles, index, t, r),
            Joints = r.m_Bones.Select(p => p.TryGet(out var bone) ? bone : throw Wrong($"{NameOf(t)}: a bone is missing")).ToList(),
            Stuffs = stuffs,
            ShadesFace = shades,
            Light = !shades && stuffs.All(x => x == null) && materials.All(m => IsAsEffect(bundles, m)) ? materials : null,
        };
    }

    // ---- Writing it down ----

    static void WriteName(BinaryWriter w, string name, bool cut = false)  // one that nothing goes by may be cut if it is too long
    {
        if (cut) name = name[..Math.Min(name.Length, NameSize - 1)];
        var bytes = Encoding.UTF8.GetBytes(name);
        if (bytes.Length is 0 or >= NameSize) throw Wrong($"the name \"{name}\" is empty or too long");
        w.Write(bytes);
        w.Write(new byte[NameSize - bytes.Length]);
    }

    static void WriteNumbers(BinaryWriter w, params float[] numbers)
    {
        foreach (float x in numbers) w.Write(x);
    }

    static void WriteBone(BinaryWriter w, Transform t, int parent, bool cut = false)
    {
        var (p, q, s) = (t.m_LocalPosition, t.m_LocalRotation, t.m_LocalScale);
        WriteName(w, NameOf(t), cut);
        w.Write(parent);
        WriteNumbers(w, p.X, p.Y, p.Z, q.X, q.Y, q.Z, q.W, s.X, s.Y, s.Z);
    }

    // AnimeStudio reads past the colour space. It is the fifth number from the end, before the image's size (0, as it is
    // streamed), its mip index, and the stream's offset, size and path.
    static bool IsAsSeen(Texture2D t)
    {
        if (string.IsNullOrEmpty(t.m_StreamData?.path)) throw Wrong($"{t.m_Name} is not streamed");
        var raw = t.GetRawData();
        int path = 4 + (Encoding.UTF8.GetByteCount(t.m_StreamData.path) + 3 & ~3);
        int Number(int fromEnd) => BitConverter.ToInt32(raw, raw.Length - path - 4 * fromEnd);
        if (Number(1) != t.m_StreamData.size || Number(4) != 0 || Number(5) is not (0 or 1)) throw Wrong($"{t.m_Name} is not laid out as expected");
        return Number(5) == 1;
    }

    // One that is not packed and has a side longer than that is written at half its size.
    static void WriteTexture(BinaryWriter w, Texture2D t, int longest = int.MaxValue)
    {
        bool asSeen = IsAsSeen(t);
        int format = asSeen ? 29 : 28, mips = t.m_MipCount;  // DXGI_FORMAT: RGBA
        byte[] bytes;
        if (t.m_TextureFormat is TextureFormat.BC7 or TextureFormat.RGBA32 || t.m_TextureFormat == TextureFormat.BC6H && !asSeen)
        {
            bytes = t.image_data.GetData();
            if (t.m_TextureFormat == TextureFormat.BC7) format = asSeen ? 99 : 98;
            if (t.m_TextureFormat == TextureFormat.BC6H) format = 95;
        }
        else if (t.m_TextureFormat == TextureFormat.RGB24)
        {
            var three = t.image_data.GetData();
            bytes = new byte[three.Length / 3 * 4];
            for (int i = 0; i < bytes.Length; i++) bytes[i] = i % 4 == 3 ? (byte)255 : three[i / 4 * 3 + i % 4];
        }
        else  // packed in some other way: the largest size of it, unpacked
        {
            bytes = new byte[t.m_Width * t.m_Height * 4];  // blue, green, red, alpha
            if (!new Texture2DConverter(t).DecodeTexture2D(bytes)) throw Wrong($"{t.m_Name} cannot be unpacked");
            for (int i = 0; i < bytes.Length; i += 4) (bytes[i], bytes[i + 2]) = (bytes[i + 2], bytes[i]);
            mips = 1;
        }
        var (width, height) = (t.m_Width, t.m_Height);
        if (format is 28 or 29 && Math.Max(width, height) > longest)
        {
            bytes = Halved(bytes, width, height, asSeen);
            (width, height, mips) = (width / 2, height / 2, 1);
        }
        WriteName(w, t.m_Name);
        foreach (int x in new[] { format, width, height, mips, bytes.Length }) w.Write(x);
        w.Write(bytes);
        w.Write(new byte[-bytes.Length & 3]);
    }

    // Four pixels become one, as light. What of them is more solid counts for more: so a clear one, whose colour nobody sees, leaves no edge.
    static byte[] Halved(byte[] bytes, int width, int height, bool asSeen)
    {
        var (w, h) = (width / 2, height / 2);
        var half = new byte[w * h * 4];
        var light = Enumerable.Range(0, 256).Select(i => asSeen ? Light(i / 255f) : i / 255f).ToArray();
        System.Threading.Tasks.Parallel.For(0, h, y =>
        {
            for (int x = 0; x < w; x++)
            {
                int first = (y * 2 * width + x * 2) * 4, below = first + width * 4, to = (y * w + x) * 4;
                int solid = bytes[first + 3] + bytes[first + 7] + bytes[below + 3] + bytes[below + 7];
                float Counts(int at) => solid > 0 ? bytes[at + 3] / (float)solid : .25f;
                var (a, b, c, d) = (Counts(first), Counts(first + 4), Counts(below), Counts(below + 4));
                for (int k = 0; k < 3; k++)
                {
                    float sum = light[bytes[first + k]] * a + light[bytes[first + 4 + k]] * b + light[bytes[below + k]] * c + light[bytes[below + 4 + k]] * d;
                    half[to + k] = (byte)MathF.Round(MathF.Min(1, asSeen ? Seen(sum) : sum) * 255);
                }
                half[to + 3] = (byte)((solid + 2) / 4);
            }
        });
        return half;
    }

    static void WriteStuff(BinaryWriter w, Stuff stuff, List<Texture2D> textures)
    {
        WriteName(w, stuff.Name);
        w.Write(textures.IndexOf(stuff.Texture));
        w.Write(stuff.LaidOver ? 1 : 0);
        w.Write(stuff.BothSides ? 1 : 0);
        WriteNumbers(w, stuff.Colour);
        WriteNumbers(w, stuff.Piece);
        DrawnLook.Write(w, stuff.Look, textures);
    }

    // A way in space, one long. Where a mesh has none, it is along the axis of that number.
    static void WriteWay(BinaryWriter w, float[] ways, int vertex, int count, int axis)
    {
        int at = ways == null ? 0 : vertex * (ways.Length / count);
        var way = ways == null ? Vector3.Zero : new Vector3(ways[at], ways[at + 1], ways[at + 2]);
        float length = way.Length();
        for (int k = 0; k < 3; k++) w.Write(length < 1e-6f ? (k == axis ? 1f : 0) : way[k] / length);
    }

    static void WritePart(BinaryWriter w, Part part, List<Transform> heads, List<Transform> bones, List<Stuff> stuffs, bool fights)
    {
        var mesh = part.Mesh;
        int count = mesh.m_VertexCount;
        if (mesh.m_Skin.Count != count || mesh.m_SubMeshes.Sum(s => s.indexCount) != mesh.m_Indices.Count) throw Wrong($"{part.Name}: its mesh is not whole");
        if (mesh.m_UV0 == null && part.Stuffs.Any(x => x?.Texture != null)) throw Wrong($"{part.Name}: its mesh does not say where its texture goes");
        var uv = mesh.m_UV0 ?? new float[count * 2];

        // Vertices that materials see from behind by another piece of the texture have it in their fourth pair of coordinates.
        var backHasOwnUv = new bool[count];
        foreach (var (stuff, first, length) in part.Sections())
            if (stuff?.BackHasOwnUv == true && mesh.m_UV3 != null)
                foreach (uint v in mesh.m_Indices.Skip(first).Take(length)) backHasOwnUv[v] = true;

        WriteName(w, part.Name);
        foreach (int x in new[] { part.Shown ? 1 : part.IsCat ? 3 : fights && OnlyInFight(part) ? part.Light != null ? 4 : 2 : 0, count, part.Joints.Count, mesh.m_Indices.Count, part.Stuffs.Count }) w.Write(x);
        WriteHead(w, part, heads, bones);
        void Some(float[] from, int vertex, int numbers)
        {
            int stride = from.Length / count;
            for (int k = 0; k < numbers; k++) w.Write(from[vertex * stride + k]);
        }
        if (part.Stuffs.Any(x => x?.Look != null) && new[] { mesh.m_Normals, mesh.m_Tangents, mesh.m_Colors, mesh.m_UV1 }.Any(x => x == null || x.Length < count * 2))
            throw Wrong($"{part.Name}: its mesh has not all that the drawn look needs");
        for (int i = 0; i < count; i++)
        {
            Some(mesh.m_Vertices, i, 3);
            Some(uv, i, 2);
            Some(backHasOwnUv[i] ? mesh.m_UV3 : uv, i, 2);
            foreach (int joint in mesh.m_Skin[i].boneIndex) w.Write((ushort)joint);
            float all = mesh.m_Skin[i].weight.Sum();
            if (MathF.Abs(all - 1) > .02f) throw Wrong($"{part.Name}: vertex {i} hangs on nothing");
            foreach (float weight in mesh.m_Skin[i].weight) w.Write(weight / all);
            WriteWay(w, mesh.m_Normals, i, count, 2);
            WriteWay(w, mesh.m_Tangents, i, count, 0);
            w.Write(mesh.m_Tangents != null && mesh.m_Tangents[i * 4 + 3] < 0 ? -1f : 1f);
            for (int k = 0; k < 4; k++) w.Write((byte)(mesh.m_Colors == null ? 0 : MathF.Round(Math.Clamp(mesh.m_Colors[i * (mesh.m_Colors.Length / count) + k], 0, 1) * 255)));
            if (mesh.m_UV1 == null) w.Write(0L); else Some(mesh.m_UV1, i, 2);
        }
        for (int i = 0; i < part.Joints.Count; i++)
        {
            w.Write(bones.IndexOf(part.Joints[i]));
            for (int k = 0; k < 12; k++) w.Write(mesh.m_BindPose[i][k]);  // row after row; the fourth is 0 0 0 1
        }
        foreach (uint index in mesh.m_Indices) w.Write(index);
        foreach (var (stuff, first, length) in part.Sections())
        {
            w.Write(first);
            w.Write(length);
            w.Write(part.ShadesFace ? ShadesFace : stuff == null ? NoMaterial : (uint)stuffs.IndexOf(stuff));
        }
    }

    // ---- Shapes ----

    sealed record Shape(string Name, uint Hash, int Part, List<BlendShapeVertex> Shifts);

    static IEnumerable<Shape> ShapesOf(Part part, int number)
    {
        if (part.Mesh.m_Shapes is not { channels.Count: > 0 } all) yield break;
        foreach (var channel in all.channels)
        {
            // A shape could be given in several stages, and its whole be at some other number than 100. The game's are not.
            if (channel.frameCount != 1 || all.fullWeights[channel.frameIndex] != 100) throw Wrong($"{part.Name}: its shape {channel.name} is not laid out as expected");
            var where = all.shapes[channel.frameIndex];
            yield return new(channel.name, channel.nameHash, number, all.vertices.GetRange((int)where.firstVertex, (int)where.vertexCount));
        }
    }

    static void WriteShape(BinaryWriter w, Shape shape)
    {
        WriteName(w, shape.Name);
        w.Write(shape.Part);
        w.Write(shape.Shifts.Count);
        foreach (var shift in shape.Shifts)
        {
            w.Write(shift.index);
            WriteNumbers(w, shift.vertex.X, shift.vertex.Y, shift.vertex.Z);
        }
    }

    static string PathOf(Transform top, Transform t) => Parent(t) == top ? NameOf(t) : $"{PathOf(top, Parent(t))}/{NameOf(t)}";

    static uint Checksum(byte[] bytes)  // CRC-32
    {
        var table = Enumerable.Range(0, 256).Select(i => Enumerable.Range(0, 8).Aggregate((uint)i, (x, _) => x >> 1 ^ ((x & 1) != 0 ? 0xEDB88320 : 0))).ToArray();
        return ~bytes.Aggregate(~0u, (sum, b) => sum >> 8 ^ table[(sum ^ b) & 255]);
    }

    // With the head that every file of ours begins with.
    static byte[] Whole(byte[] body, string kind = "CHARACTR", uint version = Version)
    {
        var file = new MemoryStream();
        var w = new BinaryWriter(file);
        w.Write(Encoding.ASCII.GetBytes(kind));
        w.Write(version);
        w.Write(20 + body.Length);
        w.Write(Checksum(body));
        w.Write(body);
        w.Flush();
        return file.ToArray();
    }

    // Beside the old file first, so that a run that fails leaves that as it was.
    static void Replace(string path, byte[] body, string kind = "CHARACTR", uint version = Version)
    {
        var unfinished = path + ".unfinished";
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
        try
        {
            File.WriteAllBytes(unfinished, Whole(body, kind, version));
            File.Move(unfinished, path, true);
        }
        finally
        {
            File.Delete(unfinished);
        }
    }

    // One of the game's figures: as the menus show it, but for the cat, which they do not have.
    sealed class Figure
    {
        public string Name;       // without "_UI"
        public Transform Top;
        public Animator InTown, InFight;  // the same in town and in a fight, where a form is in the character's own; null if there is none
        public string Outfit;        // as the game calls it; null for the default one
        public string Fighter;       // the name of the one in a fight, by which the game's tables go: in all outfits the default one's
        public Animator OwnInFight;  // of a form that of her own, which the game has for her too
        public (string Wanted, string Called) Of;  // the character whose form it is, or itself
        public IEnumerable<Transform> AllInTown;  // all copies of it, and then of the default outfit's, read as they are asked for
        public List<Part> Parts = new();
        public List<string> Others = new();  // the models of whoever else is in it
        public List<Part> InMenusAlone = new();  // of its parts those that would be seen here, and that the same in town has not
        public List<Transform> Bones;
        public List<Stuff> Stuffs;
        public List<Texture2D> Textures;
        public List<Shape> Shapes;
        public Movable Movable;   // the same, as its clips name it
    }

    // Whose it is says the name of their default figure. Where looksAs is given, it is the figure of a fight, and what has a part of the same name in that one has the look of it.
    static Figure ReadFigure(string name, string whose, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index, Figure looksAs = null)
    {
        var animator = looksAs == null ? $"{name}_UI" : name;
        var bundle = index[("Animator", animator)][0];
        Console.WriteLine($"{animator} in {Path.GetFileName(bundle)}");
        var top = Object(bundles.Read(bundle).SelectMany(f => f.Objects).OfType<Animator>().First(a => a.Name == animator)).m_Transform;
        var (p, q, s) = (top.m_LocalPosition, top.m_LocalRotation, top.m_LocalScale);
        if (new[] { p.X, p.Y, p.Z, q.X, q.Y, q.Z, s.X - 1, s.Y - 1, s.Z - 1 }.Any(x => MathF.Abs(x) > 1e-5f)) throw Wrong("the figure does not stand at the middle");
        var figure = new Figure { Name = name, Top = top };
        var renderers = Tree(top).Select(t => (Thing: t, Renderer: Components(t).OfType<SkinnedMeshRenderer>().FirstOrDefault())).Where(x => x.Renderer != null).ToList();
        foreach (var (t, renderer) in renderers.Where(x => IsOf(whose, x.Thing))) figure.Parts.Add(PartOf(bundles, index, top, t, renderer, looksAs?.Parts.FirstOrDefault(x => x.Name == NameOf(t))));
        foreach (var other in renderers.Where(x => !IsOf(whose, x.Thing)).GroupBy(x => MeshFile(x.Thing).Groups["model"].Value))
        {
            figure.Others.Add(other.Key);
            Console.WriteLine($"  left out, as it is of {other.Key}: {string.Join(", ", other.Select(x => NameOf(x.Thing)))}");
        }

        // The bones are all that carries a vertex, and what that hangs from.
        var needed = new HashSet<Transform>();
        foreach (var joint in figure.Parts.SelectMany(x => x.Joints))
            for (var at = joint; at != null && at != top && needed.Add(at); at = Parent(at)) { }
        figure.Bones = Tree(top).Where(needed.Contains).ToList();
        if (figure.Bones.Count != needed.Count) throw Wrong("a bone does not belong to the figure");
        figure.Stuffs = figure.Parts.SelectMany(x => x.Stuffs).Where(x => x != null).Distinct().ToList();
        figure.Textures = figure.Stuffs.Select(x => x.Texture).Concat(figure.Stuffs.Where(x => x.Look != null).SelectMany(x => x.Look.Textures)).Where(x => x != null).Distinct().ToList();
        figure.Shapes = figure.Parts.SelectMany(ShapesOf).ToList();
        figure.Movable = new Movable
        {
            PathOf = Tree(top).Where(t => t != top).GroupBy(t => Checksum(Encoding.UTF8.GetBytes(PathOf(top, t)))).ToDictionary(g => g.Key, g => g.First()),
            BoneOf = figure.Bones.Select((bone, i) => (bone, i)).ToDictionary(x => x.bone, x => x.i),
            Parts = figure.Parts,
            Shapes = figure.Shapes,
        };
        IEnumerable<Animator> InTown(string called) => index.GetValueOrDefault(("Animator", $"{called}_MainCity"), new()).SelectMany(bundles.Read).SelectMany(f => f.Objects)
            .OfType<Animator>().Where(a => a.Name == $"{called}_MainCity");
        figure.InTown = InTown(name).FirstOrDefault();
        figure.InFight = index.GetValueOrDefault(("Animator", name))?.Take(1).SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<Animator>().FirstOrDefault(a => a.Name == name);
        figure.AllInTown = InTown(name).Concat(InTown(whose)).Select(a => Object(a).m_Transform);

        // They stand and go about as in town. What they have in the menus alone, such as a weapon, is only there at times.
        var inTown = figure.InTown == null ? null : Tree(Object(figure.InTown).m_Transform).Where(t => Components(t).OfType<SkinnedMeshRenderer>().Any()).Select(NameOf).ToHashSet();
        foreach (var part in figure.Parts.Where(x => x.Shown && inTown?.Contains(x.Name) == false))
        {
            part.Shown = false;
            figure.InMenusAlone.Add(part);
            Console.WriteLine($"  hidden, as the figure in town has it not: {part.Name}");
        }
        return figure;
    }

    // What an outfit has from the default one: the checksum of that one's file, which of its bones, textures, shapes and clips each of the
    // outfit's is, or -1, and those clips.
    sealed record Defaults(uint Checksum, List<int> BoneOf, List<int> TextureOf, List<int> ShapeOf, List<int> ClipOf, List<Clip> Clips);

    // All of a file behind its head.
    static byte[] BodyOf(Figure figure, List<Clip> clips, string wanted, string called, string outfit, Bundles bundles, Defaults defaults = null)
    {
        var (parts, bones, textures, stuffs, shapes) = (figure.Parts, figure.Bones, figure.Textures, figure.Stuffs, figure.Shapes);
        var cloths = new MemoryStream();
        int clothCount = WriteCloths(new BinaryWriter(cloths), bundles, figure.Top, figure.InTown == null ? null : Object(figure.InTown).m_Transform, bones);

        var heads = FindHeads(parts);
        foreach (var head in heads) Console.WriteLine($"  a face turns with {NameOf(head)}");

        var body = new MemoryStream();
        var w = new BinaryWriter(body);
        WriteName(w, called);
        WriteName(w, outfit);
        w.Write(defaults?.Checksum ?? 0);
        foreach (int count in new[] { bones.Count, textures.Count, stuffs.Count, parts.Count, shapes.Count, clips.Count, clothCount }) w.Write(count);
        if (defaults != null)
            foreach (int which in defaults.BoneOf.Concat(defaults.TextureOf).Concat(defaults.ShapeOf).Concat(defaults.ClipOf)) w.Write(which);
        foreach (var bone in bones) WriteBone(w, bone, bones.IndexOf(Parent(bone)));
        foreach (var texture in textures.Where((_, i) => !(defaults?.TextureOf[i] >= 0))) WriteTexture(w, texture);
        foreach (var stuff in stuffs) WriteStuff(w, stuff, textures);
        bool isInFights = fights.ContainsKey(wanted) || called == CatName;  // by keys, or beside who does. Who does not is in the clips of a fight as in any other: without a weapon
        foreach (var part in parts)
        {
            WritePart(w, part, heads, bones, stuffs, isInFights);
            Console.WriteLine($"  {(part.ShadesFace ? "shade " : part.Shown ? "shown " : part.IsCat ? "cat   " : isInFights && OnlyInFight(part) ? part.Light != null ? "light " : "fight " : "hidden")} {part.Name}: {part.Mesh.m_VertexCount} vertices, {part.Mesh.m_Indices.Count / 3} triangles");
        }
        foreach (var shape in shapes) WriteShape(w, shape);
        for (int i = 0; i < clips.Count; i++) WriteClip(w, clips[i], clips, defaults == null ? clips[i].Tracks : OwnTracks(clips[i], i, defaults), isInFights);
        w.Write(cloths.ToArray());
        WriteGaze(w, bundles, figure.Top, figure.AllInTown, bones);
        WriteDriving(w, wanted, clips, bones, bundles, figure);
        w.Flush();
        return body.ToArray();
    }

    static void SayWhatIsIn(string whose, Figure figure, List<Clip> clips, string path) =>
        Console.WriteLine($"{whose}: {figure.Bones.Count} bones, {figure.Parts.Count} parts, {figure.Textures.Count} textures, {figure.Shapes.Count} shapes, {clips.Count} clips, {new FileInfo(path).Length / 1e6:F0} MB in {path}");

    static List<Taken> Extract(string wanted, string called, string path, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var own = Take(FigureOf(wanted, index), wanted, called, path, bundles, index);
        var all = FormsOf(own, bundles, index).Prepend(own).ToList();
        if (!string.IsNullOrEmpty(only)) return null;  // what was wanted is kept by now
        foreach (var one in all)
        {
            Replace(one.Path, one.Body);
            SayWhatIsIn(one.Called, one.Figure, one.Clips, one.Path);
            WriteOutfits(one.Outfits, one.Path);
            one.Cat?.Write(one.Path);
        }
        return all;
    }

    // All that is to be written of the character with that default figure, or of a form of somebody.
    static Taken Take(string name, string wanted, string called, string path, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index, Taken of = null)
    {
        var figure = ReadFigure(name, name, bundles, index);
        figure.Of = of == null ? (wanted, called) : (of.Wanted, of.Called);
        figure.Fighter = (of?.Figure ?? figure).Name;
        figure.OwnInFight = figure.InFight;
        if (of != null) figure.InFight = of.Figure.InFight;
        var clips = FindClips(bundles, index, figure.Name, figure.Movable, of?.Figure.Name, wanted);
        SayWhoComes(clips, figure, wanted, of);
        AddBorrowed(clips, wanted, figure, bundles, index);
        foreach (var clip in clips.Where(c => c.From.Count == 0 && c.Made != null)) clip.Tracks = clip.Made(clip.Tracks, figure, clips);
        var armed = of == null ? null : ShowAtTimes(figure, clips, new(), fights.ContainsKey(wanted));
        foreach (var group in clips.GroupBy(c => c.Group)) Console.WriteLine($"  {group.Key}: {group.Count()} clips, {group.Count(c => c.Why != "")} of them not to be played");
        var cat = CatOf(wanted, figure, clips, bundles, index);
        var zones = ZonesOf(figure, bundles);
        var fades = FadesOf(figure, bundles);
        var light = WornLightOf(figure, bundles);
        SayWhatIsDrawn(figure, clips, zones, fades, light);
        AddShots(clips, ShotsOf(wanted, figure, bundles, index));
        byte[] body;
        List<Outfit> outfits;  // all is read before any file is changed
        do
        {
            body = BodyOf(figure, clips, wanted, called, "Default", bundles);
            outfits = OutfitsOf(figure, clips, zones, fades, light, wanted, called, Checksum(body), path, bundles, index, armed);
        }
        while (SayWhatIsNotThere(clips, outfits));  // then all are made once more, as each lists the clips of the others
        return new(wanted, called, path, figure, clips, body, outfits, cat);
    }

    static object Reason(Exception e) => e is InvalidDataException or IOException or UnauthorizedAccessException ? e.Message : e;

    static int Main(string[] given)
    {
        if (given.Length != 6)
        {
            Console.Error.WriteLine("usage: extract_character NAME-IN-THE-GAME NAME OUTPUT GAME-DATA-FOLDER INDEX.json MAP.bin");
            Console.Error.WriteLine("       extract_character NAME-IN-THE-GAME --controller FIGURE GAME-DATA-FOLDER INDEX.json MAP.bin");
            return 1;
        }
        Logger.Default = new Errors();
        TypeFlags.SetTypes(new Dictionary<ClassIDType, (bool, bool)>());
        foreach (var kind in new[] { ClassIDType.Animator, ClassIDType.GameObject, ClassIDType.Transform, ClassIDType.Mesh, ClassIDType.Material,
                     ClassIDType.Texture2D, ClassIDType.SkinnedMeshRenderer, ClassIDType.MonoBehaviour, ClassIDType.MonoScript, ClassIDType.AnimationClip, ClassIDType.TextAsset, ClassIDType.AnimatorController,
                     ClassIDType.AnimatorOverrideController, ClassIDType.AssetBundle, ClassIDType.Shader })
            TypeFlags.SetType(kind, true, true);
        try
        {
            var bundles = new Bundles(given[3], given[5]);
            var index = ReadIndex(given[4], bundles);
            if (given[1] == "--controller")
            {
                PrintController(given[0], given[2], bundles, index);
                return 0;
            }
            var forms = Extract(given[0], given[1], given[2], bundles, index);
            if (forms == null) return 0;
            if (Environment.GetEnvironmentVariable("EXTRACT_EFFECTS") == "0") return 0;  // they do not hang on any dance: those that are there stay
            return ExtractEffects(given[0], given[1], given[2], forms, bundles) | ExtractStage(given[0], given[1], given[2], bundles, index);
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(given[1] == "--controller" ? $"The controller was not read: {Reason(e)}" : $"{given[1]} was not taken out of the game, and no file was changed: {Reason(e)}");
            return 1;
        }
    }
}
