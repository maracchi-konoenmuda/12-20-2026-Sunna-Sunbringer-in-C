// What effects are drawn with: textures, meshes, and the game's own compiled programs, as they are. A program of the game asks for many
// numbers by their names. Here is filled in what the material says, and what the game's weather and scenes would say if nothing were the matter; what is
// another in every picture gets a kind (MovingKind in src/effects_file.h), so that the viewer knows none of the names.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    // Why a part of an effect is not taken.
    sealed class NotTaken : Exception { public NotTaken(string why) : base(why) { } }

    // The passes that are drawn, and what becomes of them (PassKind).
    static readonly Dictionary<string, int> passes = new() { ["TransparentFullRes"] = 0, ["ForwardLit"] = 0, ["Forward"] = 0, ["Distortion"] = 1 };

    // The game can draw a material at the full size of the picture, or at half of it. The two do the same, but only the second fades what is
    // near the camera. So it is taken for each material that asks for that, and is drawn at the full size here.
    const string AtFullSize = "TransparentFullRes", AtHalfSize = "TransparentHalfRes";

    // By MovingKind, with how many bytes into the number it stands and how many numbers it is; 0 for all.
    static readonly Dictionary<string, (int Kind, int[] Into, int Numbers)> moving = new()
    {
        ["unity_MatrixV"] = (0, new[] { 0 }, 0), ["_PrevViewMatrix"] = (0, new[] { 0 }, 0),
        ["glstate_matrix_projection"] = (1, new[] { 0 }, 0), ["_NonJitteredProjMatrix"] = (1, new[] { 0 }, 0), ["_PrevProjMatrix"] = (1, new[] { 0 }, 0), ["unity_CameraProjection"] = (1, new[] { 0 }, 0),
        ["unity_MatrixVP"] = (2, new[] { 0 }, 0), ["_NonJitteredViewProjMatrix"] = (2, new[] { 0 }, 0), ["_PrevViewProjMatrix"] = (2, new[] { 0 }, 0),
        ["_InvViewProjMatrix"] = (3, new[] { 0 }, 0),
        ["_WorldSpaceCameraPos"] = (4, new[] { 0 }, 3), ["_ScreenSize"] = (5, new[] { 0 }, 4), ["_ScreenParams"] = (6, new[] { 0 }, 4), ["_ZBufferParams"] = (7, new[] { 0 }, 4),
        ["_ProjectionParams"] = (8, new[] { 0 }, 4),
        ["_GlobalTimeParamsA"] = (9, new[] { 16 }, 1), ["_GlobalTimeParamsB"] = (9, new[] { 4, 20, 36, 52 }, 1),
        ["_OpaquenessFadeByScript"] = (10, new[] { 0 }, 1),
    };

    // All else of the weather and the scenes is 0. Corners are on the stage already, so what takes them there changes nothing.
    // Of what a figure wears (WornLight.cs) the viewer says how far it has gone. Of an effect the material does.
    const int Gone = 11;

    static readonly float[] same = { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1 };
    static readonly Dictionary<string, float[]> neutral = new()
    {
        ["unity_ObjectToWorld"] = same, ["unity_WorldToObject"] = same, ["unity_MatrixPreviousM"] = same,
        ["_MainLightColor"] = new[] { 1f, 1, 1, 1 }, ["_AvatarMainLightColor"] = new[] { 1f, 1, 1, 1 }, ["_ExposureParams"] = new[] { 1f, 1, 1, 1 }, ["_MainLightPosition"] = new[] { 0f, 1, 0, 0 },
        ["_SceneWeatherParamsPart1"] = new[] { 0f, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1 },              // how much colour there is
        ["_SceneWeatherParamsPart6"] = new[] { 0f, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1e5f },    // no effect is seen below this height
        ["_NapEffectBrightnessParams4"] = new[] { 1, 0, 1, 1e9f }, ["_NapEffectBrightnessExtraParams"] = new[] { 1e9f },
        // By kind of effect: how opaque it is in the light, how much it takes on the light's colour there, and both again for in the shadow.
        ["_VfxShadowInfoMatrix"] = new[] { 1f, 1, 1, 1, 0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 0 },
        ["unity_WorldTransformParams"] = new[] { 0f, 0, 0, 1 }, ["_AvatarPosition0"] = new[] { 0f, -1000, 0, 0 },
    };

    static readonly Dictionary<string, byte[]> plainTextures = new()
    {
        ["white"] = new byte[] { 255, 255, 255, 255 }, ["black"] = new byte[4], ["gray"] = new byte[] { 128, 128, 128, 128 }, ["grey"] = new byte[] { 128, 128, 128, 128 },
        ["bump"] = new byte[] { 128, 128, 255, 255 }, ["red"] = new byte[] { 255, 0, 0, 0 },
    };

    // Unity's numbers for how a picture is laid over another, and for how a texture goes on beyond its edges, as Direct3D's.
    static readonly int[] blends = { 1, 2, 9, 3, 10, 5, 4, 7, 8, 11, 6 };
    static readonly int[] edges = { 1, 3, 2, 5 };

    sealed class EffectMaterials
    {
        readonly Bundles bundles;
        readonly Action<string, string> leaveOut;
        readonly List<object> textures = new();  // a Texture2D, or the name of a plain one
        readonly List<object> meshes = new();    // a Mesh, or the name of the square
        readonly List<byte[]> programs = new();
        readonly Dictionary<Material, int> known = new();
        readonly HashSet<Material> worn = new();
        readonly Dictionary<Material, string> refused = new();
        readonly Dictionary<Shader, ShaderSubProgram[][]> compiled = new();
        readonly MemoryStream passBytes = new(), materialBytes = new();
        readonly BinaryWriter pass, material;
        int passCount;

        public EffectMaterials(Bundles bundles, Action<string, string> leaveOut)
        {
            (this.bundles, this.leaveOut) = (bundles, leaveOut);
            (pass, material) = (new(passBytes), new(materialBytes));
        }

        static int PlaceOf<T>(List<T> all, T one, Func<T, bool> same = null)
        {
            int at = same == null ? all.IndexOf(one) : all.FindIndex(x => same(x));
            if (at < 0) { at = all.Count; all.Add(one); }
            return at;
        }

        // Twelve pictures lie unpacked in the game, up to 4000 pixels wide: the writing about her as her ultimate begins, and behind her. Whole they would be 0.5 GB.
        // At half the size the edges of the largest writing are a little softer in a picture of 3840 x 2160, if one looks for it.
        const int LongestSide = 2048;

        const string Square = "Square", Cube = "Cube";  // those that Unity has built in: they are not in the game's files
        public int MeshOf(Mesh mesh) => PlaceOf(meshes, mesh);
        public int MeshOfSquare => PlaceOf(meshes, Square);
        public int MeshOfCube => PlaceOf(meshes, Cube);

        // ---- A material ----

        public int MaterialOfWorn(Material m)
        {
            if (known.ContainsKey(m) && !worn.Contains(m)) throw Wrong($"{m.m_Name} is on an effect and on a figure");
            worn.Add(m);
            return MaterialOf(m);
        }

        public int MaterialOf(Material m)
        {
            if (refused.TryGetValue(m, out var why)) throw new NotTaken(why);
            if (known.TryGetValue(m, out int number)) return number;
            try { return known[m] = Add(m); }
            catch (NotTaken e) { refused[m] = e.Message; throw; }
        }

        int Add(Material m)
        {
            var held = Held.Read(m.GetRawData(), MaterialLayout, whole: false);
            var shader = bundles.Follow(m, m.m_Shader) ?? throw Wrong($"{m.m_Name}: its shader is missing");
            var off = held.List("Off").Select(x => x.Text("it")).ToHashSet();
            var its = shader.m_ParsedForm.m_SubShaders.SelectMany(s => s.m_Passes).Where(p => !off.Contains(p.m_State.m_Name)).ToList();
            var asked = held.Text("keywords").Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet();
            var atHalfSize = its.Find(p => p.m_State.m_Name == AtHalfSize);
            var drawn = its.Where(p => passes.ContainsKey(p.m_State.m_Name))
                .Select(p => p.m_State.m_Name == AtFullSize && atHalfSize != null && Answers(atHalfSize) > Answers(p) ? atHalfSize : p).ToList();
            int Answers(SerializedPass p) { Best(p.progFragment, shader, asked, out _, out int fits); return fits; }
            if (drawn.Count == 0)
                throw new NotTaken(its.Any(p => p.m_State.m_Name.Contains("Decal")) ? "is a crack in the floor. The game's program for it needs all of the game's lit scene."
                    : $"is drawn by a program for which there is no place here ({shader.Name.Split('/')[^1]}).");
            if (asked.Contains("_VFX_VOLUMETRIC_SHADOW")) leaveOut("Shadows on smoke", "Some smoke is darker or thinner in the shadow. How much, the game's scenes set, which is not known. Here it is as in the light.");

            var values = ValuesOf(m, shader);
            int first = passCount;
            var bytes = new MemoryStream();
            var w = new BinaryWriter(bytes);
            foreach (var p in drawn) WritePass(w, m, shader, p, asked, values);
            pass.Write(bytes.ToArray());  // only if all went well
            passCount += drawn.Count;
            WriteName(material, m.m_Name, cut: true);
            material.Write(held.Whole("queue") > 0 ? held.Whole("queue") : 3000);
            material.Write(first);
            material.Write(drawn.Count);
            return known.Count;
        }

        // What the material says for each of the shader's settings, or else the shader.
        static Dictionary<string, float[]> ValuesOf(Material m, Shader shader)
        {
            var floats = m.m_SavedProperties.m_Floats.GroupBy(x => x.Key).ToDictionary(g => g.Key, g => g.First().Value);
            var colours = m.m_SavedProperties.m_Colors.GroupBy(x => x.Key).ToDictionary(g => g.Key, g => g.First().Value);
            var pictures = m.m_SavedProperties.m_TexEnvs.GroupBy(x => x.Key).ToDictionary(g => g.Key, g => g.First().Value);
            const int Colour = 0, Four = 1, Picture = 4, AsLight = 16, AsSeen = 32;  // kinds, and flags: HDR, Gamma
            var values = new Dictionary<string, float[]>();
            foreach (var p in shader.m_ParsedForm.m_PropInfo.m_Props)
            {
                int kind = (int)p.m_Type, flags = (int)p.m_Flags;
                if (kind == Picture)
                    values[p.m_Name + "_ST"] = pictures.TryGetValue(p.m_Name, out var of) ? new[] { of.m_Scale.X, of.m_Scale.Y, of.m_Offset.X, of.m_Offset.Y } : new[] { 1f, 1, 0, 0 };
                else if (kind is Colour or Four)
                {
                    var v = colours.TryGetValue(p.m_Name, out var c) ? new[] { c.R, c.G, c.B, c.A } : p.m_DefValue.ToArray();
                    values[p.m_Name] = kind == Colour && (flags & AsLight) == 0 ? new[] { Light(v[0]), Light(v[1]), Light(v[2]), v[3] } : v;
                }
                else
                {
                    float v = floats.TryGetValue(p.m_Name, out var f) ? f : p.m_DefValue[0];
                    values[p.m_Name] = new[] { (flags & AsSeen) != 0 ? Light(v) : v };
                }
            }
            return values;
        }

        void WritePass(BinaryWriter w, Material m, Shader shader, SerializedPass p, HashSet<string> asked, Dictionary<string, float[]> values)
        {
            float Number(SerializedShaderFloatValue v) => v.name is null or "" or "<noninit>" ? v.val : values.TryGetValue(v.name, out var set) ? set[0] : 1;
            int Whole(SerializedShaderFloatValue v) => (int)Number(v);
            var blend = p.m_State.rtBlend[0];
            int mask = Whole(blend.colMask);
            w.Write(passes[p.m_State.m_Name == AtHalfSize ? AtFullSize : p.m_State.m_Name]);
            w.Write(blends[Whole(blend.srcBlend)]);
            w.Write(blends[Whole(blend.destBlend)]);
            w.Write(Whole(blend.blendOp) + 1);
            w.Write((mask >> 3 & 1) | (mask >> 1 & 2) | (mask << 1 & 4) | (mask << 3 & 8));
            w.Write(Whole(p.m_State.zTest));
            w.Write(Whole(p.m_State.zWrite) != 0 ? 1 : 0);
            WriteNumbers(w, Number(p.m_State.offsetFactor), Number(p.m_State.offsetUnits));
            w.Write(Whole(p.m_State.culling) + 1);

            var names = p.m_NameIndices.ToDictionary(x => x.Value, x => x.Key);
            var uses = new MemoryStream();
            foreach (var of in new[] { p.progVertex, p.progFragment })
            {
                var best = Best(of, shader, asked, out var code, out _);
                var slots = best.m_ConstantBufferBindings.ToDictionary(b => b.m_NameIndex, b => b.m_Index);
                var buffers = best.m_ConstantBuffers.Where(b => slots.ContainsKey(b.m_NameIndex)).ToList();
                w.Write(PlaceOf(programs, code, x => x.AsSpan().SequenceEqual(code)));
                w.Write(buffers.Count);
                w.Write(best.m_TextureParams.Count);
                var use = new BinaryWriter(uses);
                foreach (var buffer in buffers) WriteBuffer(use, buffer, slots[buffer.m_NameIndex], names, values, worn.Contains(m));
                foreach (var t in best.m_TextureParams)
                {
                    // The two that are the engine's own have none that is called after them, but the only one that is by itself.
                    int texture = TextureOf(m, shader, names[t.m_NameIndex]);
                    use.Write(t.m_Index);
                    use.Write(texture < 0 && t.m_SamplerIndex < 0 && best.m_Samplers.Count > 0 ? best.m_Samplers[0].bindPoint : t.m_SamplerIndex);
                    use.Write(texture);
                }
            }
            w.Write(uses.ToArray());
        }

        // Of the variants of a program the one that Unity takes: which has most of the material's keywords, and none that it does not ask for.
        byte[] CodeOf(ShaderSubProgram c)  // Unity puts bytes of its own before what Direct3D takes. Each is there twice, the second as DXIL
        {
            int at = c.m_ProgramCode.AsSpan().IndexOf("DXBC"u8);
            return at < 0 || c.m_ProgramCode.AsSpan(at).IndexOf("DXIL"u8) >= 0 ? null : c.m_ProgramCode[at..];
        }

        SerializedSubProgram Best(SerializedProgram of, Shader shader, HashSet<string> asked, out byte[] code, out int most)
        {
            if (!compiled.TryGetValue(shader, out var all)) compiled[shader] = all = Enumerable.Range(0, shader.platforms.Length).Select(i => ProgramsOf(shader, i)).ToArray();
            SerializedSubProgram best = null;
            ShaderSubProgram its = null;
            most = int.MinValue;
            foreach (var one in of.m_SubPrograms)
                foreach (var platform in all)
                {
                    if (one.m_BlobIndex >= platform.Length || platform[one.m_BlobIndex] is not { } c || c.m_ProgramType != one.m_GpuProgramType || CodeOf(c) == null) continue;
                    int fits = c.m_Keywords.Concat(c.m_LocalKeywords ?? Array.Empty<string>()).Sum(k => asked.Contains(k) ? 1 : -16);
                    if (fits > most) (most, best, its) = (fits, one, c);
                }
            code = its == null ? throw Wrong($"{shader.Name} has no program for Direct3D 11") : CodeOf(its);
            return best;
        }

        // The programs of each platform are packed in pieces, of which the first begins with a list of them all.
        static ShaderSubProgram[] ProgramsOf(Shader s, int platform)
        {
            ShaderProgram all = null;
            for (int i = 0; i < s.offsets[platform].Length; i++)
            {
                var piece = new byte[s.decompressedLengths[platform][i]];
                if (LZ4.Instance.Decompress(s.compressedBlob.AsSpan((int)s.offsets[platform][i], (int)s.compressedLengths[platform][i]), piece) != piece.Length) throw Wrong($"{s.Name} cannot be unpacked");
                using var r = new EndianBinaryReader(new MemoryStream(piece), EndianType.LittleEndian);
                all ??= new ShaderProgram(r, s);
                all.Read(r, i);
            }
            return all.m_SubPrograms;
        }

        static void WriteBuffer(BinaryWriter w, ConstantBuffer buffer, int slot, Dictionary<int, string> names, Dictionary<string, float[]> values, bool isWorn)
        {
            var bytes = new byte[buffer.m_Size + 15 & ~15];
            var moves = new List<(int Kind, int At, int Numbers)>();
            void Put(string name, int at, int count, bool whole)
            {
                if (isWorn && name == HowFarGone)
                {
                    moves.Add((Gone, at, 1));
                    return;
                }
                if (moving.TryGetValue(name, out var how))
                {
                    foreach (int into in how.Into) moves.Add((how.Kind, at + into, how.Numbers == 0 ? count : how.Numbers));
                    return;
                }
                var its = values.GetValueOrDefault(name) ?? neutral.GetValueOrDefault(name) ?? Array.Empty<float>();
                for (int i = 0; i < Math.Min(count, its.Length); i++) (whole ? BitConverter.GetBytes((int)its[i]) : BitConverter.GetBytes(its[i])).CopyTo(bytes, at + i * 4);
            }
            foreach (var p in buffer.m_VectorParams) Put(names[p.m_NameIndex], p.m_Index, p.m_ArraySize > 1 ? 4 * p.m_ArraySize : p.m_Dim, p.m_Type != 0);
            foreach (var p in buffer.m_MatrixParams) Put(names[p.m_NameIndex], p.m_Index, 4 * p.m_RowCount * Math.Max(1, p.m_ArraySize), p.m_Type != 0);
            foreach (int x in new[] { slot, bytes.Length, moves.Count }) w.Write(x);
            w.Write(bytes);
            foreach (var (kind, at, numbers) in moves) foreach (int x in new[] { kind, at, numbers }) w.Write(x);
        }

        int TextureOf(Material m, Shader shader, string name)
        {
            if (name is "_CameraDepthTexture" or "_DepthMipChain") return -1;
            if (name == "_MainLightShadowmapTexture") return -2;
            if (name.Contains("SceneColor") || name.Contains("OpaqueTexture") || name == "_GrabTexture") throw new NotTaken("shows what is behind it by itself, which is not known here.");
            var slot = m.m_SavedProperties.m_TexEnvs.FirstOrDefault(x => x.Key == name).Value;
            if (slot != null && slot.m_Texture.m_PathID != 0 && name.Contains("Cube")) throw new NotTaken("mirrors a picture of all that is around it, for which there is no place here.");
            if (slot != null && slot.m_Texture.m_PathID != 0)
                return PlaceOf(textures, bundles.Follow<AnimeStudio.Texture>(m, slot.m_Texture.Cast<AnimeStudio.Texture>()) as Texture2D ?? throw Wrong($"{m.m_Name}: its texture {name} is missing"));
            var plain = shader.m_ParsedForm.m_PropInfo.m_Props.FirstOrDefault(p => p.m_Name == name)?.m_DefTexture.m_DefaultName ?? "";
            return PlaceOf(textures, plainTextures.ContainsKey(plain) ? plain : "white");
        }

        // ---- Writing it down ----

        public (int Textures, int Meshes, int Programs, int Passes, int Materials) Counts => (textures.Count, meshes.Count, programs.Count, passCount, known.Count);

        public void Write(BinaryWriter w)
        {
            foreach (var texture in textures)
            {
                if (texture is Texture2D t)
                {
                    var (across, down, smooth) = EdgesOf(t);
                    foreach (int x in new[] { edges[across], edges[down], smooth }) w.Write(x);
                    WriteTexture(w, t, LongestSide);
                    continue;
                }
                foreach (int x in new[] { 1, 1, 1 }) w.Write(x);
                WriteName(w, (string)texture);
                foreach (int x in new[] { 28, 1, 1, 1, 4 }) w.Write(x);
                w.Write(plainTextures[(string)texture]);
            }
            foreach (var mesh in meshes)
                if (mesh is Mesh m) WriteMesh(w, m);
                else if ((string)mesh == Cube) WriteCube(w);
                else WriteSquare(w);
            foreach (var program in programs)
            {
                w.Write(program.Length);
                w.Write(program);
                w.Write(new byte[-program.Length & 3]);
            }
            w.Write(passBytes.ToArray());
            w.Write(materialBytes.ToArray());
        }

        // AnimeStudio reads how it goes on across, and past how it does so down, which comes next.
        static (int Across, int Down, int Smooth) EdgesOf(Texture2D t)
        {
            var g = t.m_TextureSettings;
            var raw = t.GetRawData();
            var known = new[] { BitConverter.GetBytes(g.m_FilterMode), BitConverter.GetBytes(g.m_Aniso), BitConverter.GetBytes(g.m_MipBias), BitConverter.GetBytes(g.m_WrapMode) }.SelectMany(x => x).ToArray();
            int at = raw.AsSpan(0, Math.Min(raw.Length, 512)).IndexOf(known);
            int down = at < 0 ? -1 : BitConverter.ToInt32(raw, at + 16);
            return down is >= 0 and <= 3 ? (g.m_WrapMode, down, g.m_FilterMode != 0 ? 1 : 0) : throw Wrong($"{t.m_Name} is not laid out as expected");
        }

        // 1 by 1, seen from where -z is.
        static void WriteSquare(BinaryWriter w)
        {
            WriteName(w, Square);
            w.Write(4);
            w.Write(6);
            WriteNumbers(w, 1, 1, 0);
            foreach (var (u, v) in new[] { (0f, 0f), (1f, 0f), (0f, 1f), (1f, 1f) }) WriteNumbers(w, u - .5f, v - .5f, 0, 0, 0, -1, 1, 0, 0, -1, 1, 1, 1, 1, u, v, u, v);
            foreach (int i in new[] { 0, 3, 1, 3, 0, 2 }) w.Write(i);
        }

        // 1 by 1 by 1, each of its sides with the whole picture.
        static void WriteCube(BinaryWriter w)
        {
            WriteName(w, Cube);
            w.Write(24);
            w.Write(36);
            WriteNumbers(w, 1, 1, 1);
            var sides = new[] { (new[] { 0f, 0, 1 }, new[] { -1f, 0, 0 }), (new[] { 0f, 0, -1 }, new[] { 1f, 0, 0 }), (new[] { 1f, 0, 0 }, new[] { 0f, 0, 1 }),
                (new[] { -1f, 0, 0 }, new[] { 0f, 0, -1 }), (new[] { 0f, 1, 0 }, new[] { 1f, 0, 0 }), (new[] { 0f, -1, 0 }, new[] { 1f, 0, 0 }) };
            foreach (var (out_, right) in sides)
            {
                var up = new[] { right[1] * out_[2] - right[2] * out_[1], right[2] * out_[0] - right[0] * out_[2], right[0] * out_[1] - right[1] * out_[0] };
                foreach (var (u, v) in new[] { (0f, 0f), (1f, 0f), (0f, 1f), (1f, 1f) })
                {
                    WriteNumbers(w, Enumerable.Range(0, 3).Select(i => out_[i] / 2 - right[i] * (u - .5f) - up[i] * (v - .5f)).ToArray());
                    WriteNumbers(w, out_);
                    WriteNumbers(w, right);
                    WriteNumbers(w, -1, 1, 1, 1, 1, u, v, u, v);
                }
            }
            for (int side = 0; side < 6; side++) foreach (int i in new[] { 0, 3, 1, 3, 0, 2 }) w.Write(side * 4 + i);
        }

        static void WriteMesh(BinaryWriter w, Mesh m)
        {
            int count = m.m_VertexCount;
            void Some(float[] from, int i, int many, float missing)
            {
                int stride = from == null ? 0 : from.Length / count;
                for (int k = 0; k < many; k++) w.Write(k < stride ? from[i * stride + k] : missing);
            }
            WriteName(w, m.m_Name, cut: true);
            w.Write(count);
            w.Write(m.m_Indices.Count);
            for (int axis = 0; axis < 3; axis++)
            {
                var along = Enumerable.Range(0, count).Select(i => m.m_Vertices[i * (m.m_Vertices.Length / count) + axis]);
                w.Write(along.Max() - along.Min());
            }
            for (int i = 0; i < count; i++)
            {
                Some(m.m_Vertices, i, 3, 0); Some(m.m_Normals, i, 3, 0); Some(m.m_Tangents, i, 4, 0); Some(m.m_Colors, i, 4, 1);
                Some(m.m_UV0, i, 2, 0); Some(m.m_UV1, i, 2, 0);
            }
            foreach (uint i in m.m_Indices) w.Write(i);
        }
    }
}
