// What of a material belongs to the way the game draws faces and eyes, and which head a part belongs to.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

sealed partial class DrawnLook
{
    const int StuffsOfAFace = 3;

    uint way = 1;                           // Look in src/character.h: drawn, a face or eyes
    Texture2D faceMap, eyeColours;
    readonly float[] noseLine = new float[2];
    uint fades, showsThrough;

    // What is drawn as a face or as eyes has the face's map of shadow beside its colours, and nothing that says what it is made of.
    public static bool HasFace(Func<string, bool> hasTexture) => hasTexture("_LightTex") && !hasTexture("_OtherDataTex");

    // The game's shader for what lies in the eyes has no second and third stuff, no nose and no outline.
    public static DrawnLook ReadFace(Material m, Func<string, Texture2D> texture, Func<string, bool> hasTexture, string on)
    {
        var values = new Values(m);
        bool eyes = hasTexture("_EyeColorMap");
        var look = new DrawnLook { way = eyes ? 3u : 2, skin = Stuffs, faceMap = texture("_LightTex"), whole = new float[6] };
        used.UnionWith(new[] { "_LightTex", "_EyeColorMap" });
        if (eyes) look.eyeColours = texture("_EyeColorMap");
        else
        {
            look.whole[4] = values.Number("_Outline") >= .5f ? values.Number("_OutlineWidth") * values.Number("_OutlineWidthUIAdjustment") : 0;
            look.whole[5] = values.Number("_MaxOutlineZOffset");
            look.noseLine[0] = values.Number("_NoseLineLkDnDisp");
            look.noseLine[1] = values.Number("_NoseLineHoriDisp");
            // The game marks in its stencil what is to be seen through bangs: the material of brows, lashes and the white of the eyes.
            look.showsThrough = ((int)values.Number("_StencilRef") & 16) != 0 ? 1u : 0;
        }
        for (int i = 0; i < Stuffs; i++)
        {
            var row = new MemoryStream();
            var w = new BinaryWriter(row);
            if (i < (eyes ? 1 : StuffsOfAFace))
            {
                foreach (float x in values.Colour(Nth("_ShallowColor", i), false)) w.Write(x);
                w.Write(values.Number(Nth("_AlbedoSmoothness", i)));
                foreach (float x in values.Colour(Nth("_ShadowColor", i), false)) w.Write(x);
                w.Write(new byte[9 * 4]);
                if (!eyes) foreach (float x in values.Colour(Nth("_OutlineColor", i), true)) w.Write(x);
            }
            look.stuffs.Add(row.ToArray().Concat(new byte[32 * 4 - row.Length]).ToArray());
        }
        NameWhatIsMissed(m, on);
        return look;
    }

    // A material's values by name. Each that is asked for counts as used.
    sealed class Values
    {
        readonly string name;
        readonly Dictionary<string, float> floats;
        readonly Dictionary<string, AnimeStudio.Color> colours;

        public Values(Material m)
        {
            name = m.m_Name;
            floats = m.m_SavedProperties.m_Floats.ToDictionary(x => x.Key, x => x.Value);
            colours = m.m_SavedProperties.m_Colors.ToDictionary(x => x.Key, x => x.Value);
        }

        public float Number(string key)
        {
            used.Add(key);
            return floats.TryGetValue(key, out float x) ? x : throw new InvalidDataException($"{name}: it has no {key}");
        }

        public float Value(string key) => floats.GetValueOrDefault(key);  // 0 if it has none

        // The game's shader takes these as they are seen (sRGB), and those that may be brighter than white as light.
        public float[] Colour(string key, bool asLight)
        {
            used.Add(key);
            if (!colours.TryGetValue(key, out var c)) throw new InvalidDataException($"{name}: it has no {key}");
            return new[] { c.R, c.G, c.B }.Select(x => asLight ? x : ExtractCharacter.Light(x)).ToArray();
        }
    }
}

static partial class ExtractCharacter
{
    const uint ShadesFace = uint.MaxValue - 1;

    // The game's shader for what casts the hair's shadow on the face is the only one with this value. What has it is never seen itself.
    static bool IsShadeOfHair(Material m) => m.m_SavedProperties.m_Floats.Any(x => x.Key == "_XOffsetEnter");

    // The bones that faces turn with: each is what carries most of a part that is drawn as a face. One that hangs from another is a piece of that face.
    static List<Transform> FindHeads(List<Part> parts)
    {
        var heads = parts.Where(x => x.Stuffs.Any(s => s?.Look?.IsFace == true)).Select(x => Carried(x).MaxBy(c => c.Weight).Bone).Distinct().ToList();
        return heads.Where(x => !heads.Any(other => other != x && IsBelow(x, other))).ToList();
    }

    static IEnumerable<(Transform Bone, float Weight)> Carried(Part part)
    {
        var carried = new float[part.Joints.Count];
        foreach (var skin in part.Mesh.m_Skin) for (int k = 0; k < 4; k++) carried[skin.boneIndex[k]] += skin.weight[k];
        return part.Joints.Zip(carried);
    }

    static bool IsBelow(Transform t, Transform above)
    {
        for (var at = t; at != null; at = Parent(at)) if (at == above) return true;
        return false;
    }

    // Behind the numbers of a part: the bone its face turns with, and which way that face looks and its top is, as the bone has them.
    // As she was built she stands upright and faces +z.
    static void WriteHead(BinaryWriter w, Part part, List<Transform> heads, List<Transform> bones)
    {
        var head = heads.FirstOrDefault(x => part.Joints.Any(joint => IsBelow(joint, x)));
        w.Write(head == null ? NoBone : (uint)bones.IndexOf(head));
        var turn = new Quaternion(0, 0, 0, 1);
        for (var at = head; at != null; at = Parent(at)) turn = Times(at.m_LocalRotation, turn);
        foreach (var way in new[] { (0f, 0f, 1f), (0f, 1f, 0f) }) WriteNumbers(w, TurnedBack(turn, way));
    }

    static Quaternion Times(Quaternion a, Quaternion b) => new(
        a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y, a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
        a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W, a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z);

    // What becomes of a way when that turn is undone: the rows of its matrix times the way become its columns.
    static float[] TurnedBack(Quaternion q, (float X, float Y, float Z) v)
    {
        float length = MathF.Sqrt(q.X * q.X + q.Y * q.Y + q.Z * q.Z + q.W * q.W);
        var (x, y, z, w) = (q.X / length, q.Y / length, q.Z / length, q.W / length);
        return new[]
        {
            (1 - 2 * (y * y + z * z)) * v.X + 2 * (x * y + z * w) * v.Y + 2 * (x * z - y * w) * v.Z,
            2 * (x * y - z * w) * v.X + (1 - 2 * (x * x + z * z)) * v.Y + 2 * (y * z + x * w) * v.Z,
            2 * (x * z + y * w) * v.X + 2 * (y * z - x * w) * v.Y + (1 - 2 * (x * x + y * y)) * v.Z,
        };
    }
}
