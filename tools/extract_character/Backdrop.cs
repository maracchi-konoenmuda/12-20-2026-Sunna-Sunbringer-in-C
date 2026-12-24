// The background of a character's ultimate, standing still, as one picture.
//
// The game has an effect for it, Eff_NAME_Attack_ExQTE_..._BG, whose parts are flat pictures one behind the other, each a particle that
// neither moves nor changes. The whole of it rides on the camera, so it fills the view wherever that looks; what does move is
// drawn upon the pictures. Here they are laid over one another as they are one second after the beginning, by the formula of the shader the
// game draws them with (Particles_Dissolve_CustomColor_Mask), which was read from its program and written anew.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using AnimeStudio;

static partial class ExtractCharacter
{
    const uint BackdropVersion = 2;                   // src/backdrop.h
    const float Moment = 1;                           // seconds
    const int BackdropWidth = 3440, BackdropHeight = 1440;  // wide enough for the widest screens; narrower ones see the middle
    const int ParticleSystemClass = 198, ParticleRendererClass = 199;
    const string LayoutKnown = "C5A99B61";            // how particle systems lie in the files, as the game names it
    const long BuiltInSquare = 10210, BuiltInCube = 10202;                 // Unity's own mesh, 1 by 1

    // What of it glows is set by eye: from what light on, and how quickly more.
    const float GlowsFrom = .5f, GlowsMore = 2;

    // Reads the parts of an effect as they lie in the game's files. Unity's layout (2019.4) with the fields the game added to it; it has to fit to
    // the last byte, so another version is told apart rather than misread.
    sealed class Particles
    {
        readonly byte[] bytes;
        int at;
        Particles(byte[] bytes) => this.bytes = bytes;

        void Skip(int count) { if ((at += count) > bytes.Length) throw Wrong("an effect ends too early"); }
        int Whole() { Skip(4); return BitConverter.ToInt32(bytes, at - 4); }
        float Number() { Skip(4); return BitConverter.ToSingle(bytes, at - 4); }
        bool Switch() { Skip(1); return bytes[at - 1] <= 1 ? bytes[at - 1] == 1 : throw Wrong("an effect is not laid out as expected"); }
        void Switches(int count) { for (int i = 0; i < count; i++) Switch(); at = at + 3 & ~3; }
        void Many(int size) { int count = Whole(); if (count is < 0 or > 10000) throw Wrong("an effect is not laid out as expected"); Skip(count * size); at = at + 3 & ~3; }
        void References(int count) => Skip(12 * count);

        // Those that change are not for a picture that stands still: it has the highest they come to.
        float Curve()
        {
            if (Whole() is < 0 or > 3) throw Wrong("a curve of an effect is not laid out as expected");
            float most = Number();
            Skip(4);
            for (int i = 0; i < 2; i++) { Many(28); Skip(12); }
            return most;
        }
        void Curves(int count) { for (int i = 0; i < count; i++) Curve(); }

        float[] Colour()
        {
            if (Whole() is < 0 or > 4) throw Wrong("a colour of an effect is not laid out as expected");
            Skip(16);
            var colour = new[] { Number(), Number(), Number(), Number() };
            Skip(2 * 168);
            return colour;
        }

        public sealed record Sheet(float Begins, float Lasts, float Wide, float High, float[] Colour, float[] Other);

        public static Sheet ReadSystem(byte[] bytes)
        {
            var r = new Particles(bytes);
            r.References(1); r.Skip(48); r.Switches(6);
            float begins = r.Curve();
            r.Skip(24);
            r.Switches(1);  // how particles begin
            float lasts = r.Curve(); r.Curve();
            var colour = r.Colour();
            float wide = r.Curve(), high = r.Curve();
            r.Curves(4); r.Skip(8);
            bool bothWays = r.Switch(); r.Switch(); r.at = r.at + 3 & ~3;
            r.Curve();
            r.Switches(1); r.Skip(88); r.Curve(); r.References(5); r.Switches(3); r.References(1); r.Skip(12); r.Switches(3); r.Skip(12);  // where
            for (int i = 0; i < 2; i++) { r.Skip(12); r.Curve(); }
            r.Switches(1); r.Curves(2); r.Skip(4);  // how many
            for (int left = r.Whole(); left > 0; left--) { r.Skip(4); r.Curve(); r.Skip(12); }
            r.Skip(28);
            for (int i = 0; i < 2; i++) { r.Switches(1); r.Curves(3); r.Switches(1); }  // size, and turning
            r.Switches(1); r.Colour();
            r.Switches(1); r.Skip(12); r.Curves(2); r.Skip(36); r.Many(12); r.Skip(8);  // a sheet of pictures
            r.Switches(1); r.Curves(11); r.Switches(1);                                 // speed
            r.Switches(1); r.Skip(4); r.Curve();
            r.Switches(1); r.Curves(3); r.Switches(2);                                  // forces
            r.Switches(1); r.Curve(); r.Skip(8); r.Many(12);
            r.Switches(1); r.Curves(4); r.Switches(4); r.Skip(4); r.Curve();
            r.Switches(1); r.Curves(3); r.Switches(1); r.Skip(4); r.Switches(1); r.Skip(16); r.Curves(4); r.Switches(1); r.Curves(3);  // noise
            r.Switches(1); r.Curves(3); r.Skip(8); r.Switches(1);                       // by speed
            r.Switches(1); r.Curves(3); r.Switches(1); r.Skip(8);
            r.Switches(1); r.Colour(); r.Skip(8);
            r.Switches(1); r.Skip(12); r.Switches(3); r.References(6); r.Curves(3); r.Skip(28); r.Switches(3);  // what they strike
            r.Switches(1); r.References(6); r.Skip(20);
            r.Switches(1); r.Many(24);
            r.Switches(1); r.Skip(8); r.References(1); r.Switches(4); r.Curves(2); r.Skip(4);
            r.Switches(1); r.Skip(8); r.Curve(); r.Skip(16); r.Switches(8); r.Colour(); r.Curve(); r.Colour();
            r.Switches(1); r.Skip(8); r.Colour(); r.Curves(4); r.Skip(8);  // what the shader is given besides
            var other = r.Colour();
            r.Curves(4); r.Skip(68);
            if (r.at != bytes.Length) throw Wrong("an effect is not laid out as expected");
            return new(begins, lasts, wide, bothWays ? high : wide, colour, other);
        }

        public sealed record Drawn(bool On, int Order, int Mode, (int File, long Number) Material, (int File, long Number) Mesh);

        public static Drawn ReadRenderer(byte[] bytes)
        {
            var r = new Particles(bytes);
            (int, long) Reference() { r.Skip(12); return (BitConverter.ToInt32(r.bytes, r.at - 12), BitConverter.ToInt64(r.bytes, r.at - 8)); }
            r.References(1);
            bool on = r.Switch();
            r.Skip(11 + 8 + 4 + 32);
            int count = r.Whole();
            var material = count > 0 ? Reference() : default;
            if (count > 1) r.References(count - 1);
            r.Skip(4); r.References(3); r.Skip(6);
            r.Skip(2); int order = BitConverter.ToInt16(r.bytes, r.at - 2);
            r.Skip(4 + 4);
            r.Skip(2); int mode = BitConverter.ToUInt16(r.bytes, r.at - 2);
            r.Skip(6 + 32 + 4 + 24); r.Switches(4); r.Skip(12); r.Many(1);
            var mesh = Reference();
            r.References(3); r.Skip(4);
            if (bytes.Length - r.at is not (12 or 24 or 52)) throw Wrong("how an effect is drawn is not laid out as expected");
            return new(on, order, mode, material, mesh);
        }
    }

    // A texture as light, with ever smaller sizes of it. Its first row is at the bottom, as Unity has it.
    sealed class Painted
    {
        readonly List<(int Width, int Height, float[] Values)> sizes = new();

        public Painted(Texture2D t)
        {
            var bytes = new byte[t.m_Width * t.m_Height * 4];  // blue, green, red, alpha
            if (!new Texture2DConverter(t).DecodeTexture2D(bytes)) throw Wrong($"{t.m_Name} cannot be unpacked");
            bool asSeen = IsAsSeen(t);
            var light = Enumerable.Range(0, 256).Select(i => asSeen ? Light(i / 255f) : i / 255f).ToArray();
            var values = new float[bytes.Length];
            for (int i = 0; i < bytes.Length; i += 4)
                (values[i], values[i + 1], values[i + 2], values[i + 3]) = (light[bytes[i + 2]], light[bytes[i + 1]], light[bytes[i]], bytes[i + 3] / 255f);
            sizes.Add((t.m_Width, t.m_Height, values));
            while (sizes[^1] is var (width, height, larger) && Math.Min(width, height) > 1)
            {
                var (w, h) = (width / 2, height / 2);
                var half = new float[w * h * 4];
                for (int y = 0; y < h; y++)
                    for (int x = 0; x < w * 4; x++)
                    {
                        int from = (y * 2 * width + x / 4 * 2) * 4 + x % 4;
                        half[y * w * 4 + x] = (larger[from] + larger[from + 4] + larger[from + width * 4] + larger[from + width * 4 + 4]) / 4;
                    }
                sizes.Add((w, h, half));
            }
        }

        // At u and v, where a pixel covers so much of both. Beyond its edges it goes round.
        public void Sample(float u, float v, float across, float up, Span<float> seen)
        {
            float texels = MathF.Max(across * sizes[0].Width, up * sizes[0].Height);
            float size = Math.Clamp(MathF.Log2(MathF.Max(texels, 1e-6f)), 0, sizes.Count - 1);
            int first = (int)size;
            seen.Clear();
            Add(first, 1 - (size - first), u, v, seen);
            if (first + 1 < sizes.Count) Add(first + 1, size - first, u, v, seen);
        }

        void Add(int number, float much, float u, float v, Span<float> seen)
        {
            var (width, height, values) = sizes[number];
            float x = u * width - .5f, y = v * height - .5f;
            int left = (int)MathF.Floor(x), low = (int)MathF.Floor(y);
            for (int i = 0; i < 4; i++)
            {
                float share = much * (i % 2 == 0 ? 1 - (x - left) : x - left) * (i < 2 ? 1 - (y - low) : y - low);
                int from = (((low + i / 2) % height + height) % height * width + ((left + i % 2) % width + width) % width) * 4;
                for (int k = 0; k < 4; k++) seen[k] += share * values[from + k];
            }
        }
    }

    // One of the pictures: where it stands before a camera that sees along z, at a distance of 1, and what its material says.
    sealed class Layer
    {
        public string Name;
        public int Order;
        public float Depth, MiddleX, MiddleY, HalfWidth, HalfHeight;
        Painted main, bends, ramp;
        float[] mainPlace, bendsPlace, rampPlace, mainMoves, bent, colour, other;
        int colourFrom, alphaFrom;
        float brightness, bend, alpha, power;
        bool rampByPlace, added;

        public Layer(Bundles bundles, Material m, Particles.Sheet sheet)
        {
            Name = m.m_Name;
            var floats = m.m_SavedProperties.m_Floats.ToDictionary(x => x.Key, x => x.Value);
            var colours = m.m_SavedProperties.m_Colors.ToDictionary(x => x.Key, x => new[] { x.Value.R, x.Value.G, x.Value.B, x.Value.A });
            var textures = m.m_SavedProperties.m_TexEnvs.ToDictionary(x => x.Key, x => x.Value);
            float Number(string key) => floats.GetValueOrDefault(key);
            float[] Four(string key) => colours.GetValueOrDefault(key) ?? new float[4];
            (Painted, float[]) Picture(string key)
            {
                if (!textures.TryGetValue(key, out var slot) || slot.m_Texture.m_PathID == 0) return (null, null);
                var t = bundles.Follow<AnimeStudio.Texture>(m, slot.m_Texture.Cast<AnimeStudio.Texture>()) as Texture2D ?? throw Wrong($"{m.m_Name}: its texture {key} is missing");
                if (!painted.TryGetValue(t, out var it)) painted[t] = it = new Painted(t);
                return (it, new[] { slot.m_Scale.X, slot.m_Scale.Y, slot.m_Offset.X, slot.m_Offset.Y });
            }
            foreach (var unknown in new[] { "_MaskTex", "_DissolveTex" }) if (Picture(unknown).Item1 != null) throw Wrong($"{m.m_Name} has a {unknown}, which is not known here");
            foreach (var unknown in new[] { "_MainTexRotation", "_MainTexFlip", "_MainTexClampU", "_MainTexClampV", "_DistortionChannel", "_2ToneUsingVertexAlpha", "_RampTexOnlyAffectAlpha" })
                if (Number(unknown) != 0) throw Wrong($"{m.m_Name} has {unknown}, which is not known here");
            (main, mainPlace) = Picture("_MainTex");
            if (Number("_UseDistortionTexture") > .5f && Number("_DistortionIntensity") != 0) (bends, bendsPlace) = Picture("_DistortionTex");
            (ramp, rampPlace) = Picture("_RampTex");
            if (main == null) throw Wrong($"{m.m_Name} has no picture");
            (mainMoves, bent) = (Moves("_MainTexUVSpeed", "_MainTexMoveStep"), Moves("_DistortionUVSpeed", null));
            (colourFrom, alphaFrom) = ((int)Number("_ColorChannelMapping"), Math.Min(3, (int)Number("_AlphaChannelMapping")));
            (brightness, bend, alpha, power) = (Number("_LerpBrightness"), 2 * Number("_DistortionIntensity"), Number("_AlphaFade") * Number("_AlphaFade_Timeline"), Number("_PowerRGB"));
            (rampByPlace, added) = (Number("_RampTex_UseMainTexUV") < .5f, Number("_DstFactor") == 1);
            colour = Four("_MultiplyParticleColor").Zip(sheet.Colour, (a, b) => a * b).ToArray();
            other = sheet.Other;

            // How far a texture has run by now, in steps if it goes in steps.
            float[] Moves(string speed, string step)
            {
                var gone = Four(speed).Take(2).Select(x => x * Moment - MathF.Floor(x * Moment)).ToArray();
                var steps = step == null ? new float[4] : Four(step);
                for (int i = 0; i < 2; i++) if (steps[i] != 0) gone[i] = MathF.Floor(gone[i] / steps[i]) * steps[i];
                return gone;
            }
        }
        static readonly Dictionary<Texture2D, Painted> painted = new();

        // Lays this over what is there, where a pixel of that size is at x and y.
        public void Over(Span<float> there, float x, float y, float pixel)
        {
            float u = (x - MiddleX) / HalfWidth / 2 + .5f, v = (y - MiddleY) / HalfHeight / 2 + .5f;
            if (u is < 0 or > 1 || v is < 0 or > 1) return;
            float across = pixel / HalfWidth / 2, up = pixel / HalfHeight / 2, aside = 0;
            Span<float> seen = stackalloc float[4], by = stackalloc float[4], shade = stackalloc float[3];
            if (bends != null)
            {
                Sample(bends, bendsPlace, bent, 0, by);
                aside = (by[0] - .498039f) * bend;
            }
            void Sample(Painted from, float[] place, float[] moved, float shift, Span<float> to) =>
                from.Sample(u * place[0] + place[2] + moved[0] + shift, v * place[1] + place[3] + moved[1] + shift, across * MathF.Abs(place[0]), up * MathF.Abs(place[1]), to);
            Sample(main, mainPlace, mainMoves, aside, seen);

            // From one colour to another by one channel of the picture, or the picture's own colours.
            bool own = colourFrom > 3;
            float tone = Math.Clamp((own ? 1 : seen[colourFrom]) * brightness, 0, 1);
            for (int k = 0; k < 3; k++) shade[k] = (other[k] + (colour[k] - other[k]) * tone) * (own ? seen[k] : 1);
            if (ramp != null)
            {
                if (!rampByPlace) throw Wrong($"{Name} has a ramp that follows its picture, which is not known here");
                Sample(ramp, rampPlace, new float[2], 0, by);
                for (int k = 0; k < 3; k++) shade[k] *= by[k];
            }
            float much = Math.Clamp(seen[alphaFrom] * colour[3] * alpha, 0, 1);
            for (int k = 0; k < 3; k++) there[k] = there[k] * (added ? 1 : 1 - much) + much * MathF.Pow(MathF.Max(shade[k], 0), power);
        }
    }

    static byte[] BytesOf(SerializedFile file, ObjectInfo o)
    {
        file.reader.Position = o.byteStart;
        return file.reader.ReadBytes((int)o.byteSize);
    }

    // The flat pictures of an effect that are there at that moment, the furthest behind first.
    static List<Layer> LayersOf(Bundles bundles, Transform top)
    {
        var file = top.assetsFile;
        var infos = file.m_Objects.Where(o => o.classID is ParticleSystemClass or ParticleRendererClass).ToDictionary(o => o.m_PathID);
        var layers = new List<Layer>();
        foreach (var t in Tree(top))
        {
            var own = Object(t).m_Components.Where(c => infos.ContainsKey(c.m_PathID)).Select(c => infos[c.m_PathID]).ToList();
            if (own.Count != 2 || !Upwards(t).All(IsOn)) continue;
            // The same effect may be there a second time as it was made for weaker machines, long ago and by an older layout.
            if (Convert.ToHexString(own.Single(o => o.classID == ParticleSystemClass).serializedType.m_OldTypeHash)[..8] != LayoutKnown) return new();
            var drawn = Particles.ReadRenderer(BytesOf(file, own.Single(o => o.classID == ParticleRendererClass)));
            var sheet = Particles.ReadSystem(BytesOf(file, own.Single(o => o.classID == ParticleSystemClass)));
            if (!drawn.On || sheet.Begins > Moment || sheet.Begins + sheet.Lasts <= Moment) continue;
            bool square = drawn.Mode == 4 && drawn.Mesh.Number == BuiltInSquare && drawn.Mesh.File > 0 && file.m_Externals[drawn.Mesh.File - 1].fileName.StartsWith("unity default");
            if (!square || bundles.Follow(file, drawn.Material.File, drawn.Material.Number) is not Material material) { Console.WriteLine($"  left out: {NameOf(t)} of {NameOf(top)}, which is not a flat picture"); continue; }
            var (x, y, z, wide, high) = (0f, 0f, 0f, sheet.Wide, sheet.High);
            foreach (var at in Upwards(t))
            {
                var (p, q, s) = (at.m_LocalPosition, at.m_LocalRotation, at.m_LocalScale);
                if (MathF.Abs(q.W) < .9999f) throw Wrong($"{NameOf(t)} does not face the camera");
                (x, y, z, wide, high) = (x * s.X + p.X, y * s.Y + p.Y, z * s.Z + p.Z, wide * s.X, high * s.Y);
            }
            if (z <= 0) throw Wrong($"{NameOf(t)} stands behind the camera");
            layers.Add(new Layer(bundles, material, sheet) { Order = drawn.Order, Depth = z, MiddleX = x / z, MiddleY = y / z, HalfWidth = wide / z / 2, HalfHeight = high / z / 2 });
        }
        return layers.OrderBy(l => l.Order).ThenByDescending(l => l.Depth).ToList();

        IEnumerable<Transform> Upwards(Transform t)
        {
            for (; t != null; t = Parent(t)) yield return t;
        }
    }

    // Beside the folder the character's file is in. Without it the character is still whole.
    static int ExtractStage(string wanted, string called, string character, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        try
        {
            ExtractBackdrop(wanted, Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(character)), "..", "stages", $"{called}.stage")), bundles, index);
            return 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine($"The background of {called}'s ultimate was not taken out of the game, and its file was not changed: {Reason(e)}");
            return 1;
        }
    }

    static void ExtractBackdrop(string wanted, string path, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        // The index does not name effects. Those of a character lie where clips of theirs do.
        var places = index.Where(x => x.Key.Kind == "AnimationClip" && x.Key.Name.StartsWith($"Eff_{wanted}_")).SelectMany(x => x.Value).Distinct();
        var name = new Regex($"^Eff_{Regex.Escape(wanted)}_Attack_ExQTE_.*_BG$");
        var found = places.SelectMany(b => bundles.Read(b)).SelectMany(f => f.Objects).OfType<GameObject>().Where(o => name.IsMatch(o.m_Name))
            .Select(o => (o.m_Name, Layers: LayersOf(bundles, o.m_Transform))).OrderByDescending(x => x.Layers.Count).FirstOrDefault();
        if (found.Layers == null || found.Layers.Count == 0) { Console.WriteLine($"no background of an ultimate was found for {wanted}"); return; }

        // As much is shown as every one of the pictures covers from top to bottom.
        float half = found.Layers.Min(l => l.HalfHeight - MathF.Abs(l.MiddleY)), pixel = 2 * half / BackdropHeight;
        var pixels = new byte[BackdropWidth * BackdropHeight * 4];
        const int Points = 2;  // for each pixel, either way
        Parallel.For(0, BackdropHeight, row =>
        {
            Span<float> all = stackalloc float[4], here = stackalloc float[4];
            for (int column = 0; column < BackdropWidth; column++)
            {
                all.Clear();
                for (int i = 0; i < Points * Points; i++)
                {
                    float x = (column + (i % Points + .5f) / Points - BackdropWidth / 2f) * pixel, y = (BackdropHeight / 2f - row - (i / Points + .5f) / Points) * pixel;
                    here.Clear();
                    foreach (var layer in found.Layers) layer.Over(here, x, y, pixel / Points);
                    here[3] = 1 - Math.Clamp(GlowsMore * (MathF.Max(here[0], MathF.Max(here[1], here[2])) - GlowsFrom), 0, 1);
                    for (int k = 0; k < 4; k++) all[k] += Math.Clamp(here[k], 0, 1) / (Points * Points);
                }
                int at = (row * BackdropWidth + column) * 4;
                for (int k = 0; k < 4; k++) pixels[at + k] = (byte)MathF.Round(255 * (k == 3 ? all[k] : Seen(all[k])));
            }
        });

        var body = new MemoryStream();
        var w = new BinaryWriter(body);
        var sizes = Smaller(pixels, BackdropWidth, BackdropHeight);
        w.Write(half);
        WriteName(w, found.m_Name);
        foreach (int x in new[] { 29, BackdropWidth, BackdropHeight, sizes.Count, sizes.Sum(s => s.Length) }) w.Write(x);
        foreach (var size in sizes) w.Write(size);
        w.Flush();
        Replace(path, body.ToArray(), "BACKDROP", BackdropVersion);
        Console.WriteLine($"{found.m_Name}: {found.Layers.Count} pictures one behind the other, {Moment} s after it begins, in {path}");
    }

    // Light as it is seen (sRGB).
    static float Seen(float light) => light <= .0031308f ? light * 12.92f : 1.055f * MathF.Pow(light, 1 / 2.4f) - .055f;

    // The same picture and ever smaller ones, down to a single pixel.
    static List<byte[]> Smaller(byte[] pixels, int width, int height)
    {
        var sizes = new List<byte[]> { pixels };
        while (width > 1 || height > 1)
        {
            var (w, h) = (Math.Max(width / 2, 1), Math.Max(height / 2, 1));
            var (large, small) = (sizes[^1], new byte[w * h * 4]);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                    for (int k = 0; k < 4; k++)
                    {
                        float sum = 0;
                        for (int i = 0; i < 4; i++)
                        {
                            float one = large[(Math.Min(y * 2 + i / 2, height - 1) * width + Math.Min(x * 2 + i % 2, width - 1)) * 4 + k] / 255f;
                            sum += k == 3 ? one : Light(one);
                        }
                        small[(y * w + x) * 4 + k] = (byte)MathF.Round(255 * (k == 3 ? sum / 4 : Seen(sum / 4)));
                    }
            sizes.Add(small);
            (width, height) = (w, h);
        }
        return sizes;
    }
}
