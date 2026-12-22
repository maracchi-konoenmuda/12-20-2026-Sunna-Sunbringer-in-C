// What swings on a figure, for the data file: hair, clothes, wings and what dangles.
//
// A component of the figure (MdbComponent) names the game's settings for that: text files that end in .cloth, each for a few lines of
// bones, and one that ends in .human, for the figure as a whole. In these a # begins a note, and a usual value that is not given stands behind one.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    const uint NoBone = uint.MaxValue;

    sealed class ClothPoint
    {
        public string Bone;
        public bool IsEnd;
        public int HangsFrom = -1;
        public float[] End = { 0, 0, 0 }, Facing;
        public float Radius, Mass, Drop, Slowing, Follows, ToPose, Straight, Flat, TurnBack;
        public float Furthest = MathF.PI;
    }

    sealed class Cloth
    {
        public string Name;
        public float Weight = 1, Sideways, Up, Turning;
        public List<ClothPoint> Points = new();
        public List<(string Bone, float[] Ends)> Bodies = new();
        public List<(int A, int B, float Stretched, float Squeezed)> Springs = new();
        public List<(int Point, float Seconds, float[] Up, float[] Sideways, float UpStarts, float SideStarts)> Sways = new();
        public SortedSet<string> NotUsed = new(StringComparer.Ordinal);
    }

    // The words of each line. What stands before a colon comes first, with the colon.
    static string[][] Words(TextAsset file)
    {
        static IEnumerable<string> WordsOf(string line)
        {
            int colon = line.IndexOf(':');
            if (colon >= 0) yield return line[..colon].Trim() + ":";
            foreach (var word in line[(colon + 1)..].Split(',')) if (word.Trim() != "") yield return word.Trim();
        }
        return Encoding.UTF8.GetString(file.m_Script).Split('\n').Select(line => WordsOf(line.Split('#')[0]).ToArray()).Where(words => words.Length > 0).ToArray();
    }

    static float Number(string word) => float.TryParse(word, NumberStyles.Float, CultureInfo.InvariantCulture, out float x) && float.IsFinite(x)
        ? x : throw Wrong($"\"{word}\" is no number");

    // Shares of the whole of something, below it: what went all the way at once would not swing.
    static float Share(string word) => Math.Clamp(Number(word), 0, .999f);

    static Cloth ReadCloth(TextAsset file)
    {
        var lines = Words(file);
        int i = 0;
        try
        {
            return ReadCloth(file, lines, ref i);
        }
        catch (Exception e) when (e is IndexOutOfRangeException or ArgumentOutOfRangeException or FormatException or KeyNotFoundException)
        {
            throw Wrong($"{file.m_Name} is not laid out as expected at \"{string.Join(", ", lines[Math.Min(i, lines.Length - 1)])}\"");
        }
    }

    static Cloth ReadCloth(TextAsset file, string[][] lines, ref int i)
    {
        var cloth = new Cloth { Name = file.m_Name.Replace(".cloth", "") };
        var ends = new Dictionary<string, (string Bone, float[] At)>();
        string section = "";
        var sways = new List<(string Bone, float Seconds, float[] Angles, float UpStarts, float SideStarts)>();
        for (; i < lines.Length; i++)
        {
            var line = lines[i];
            float[] Numbers(string[] row, int first, int count) => row.Skip(first).Take(count).Select(Number).ToArray();
            string[][] Rows(string[] many, ref int at)
            {
                int count = int.Parse(many[1]), first = at + 1;
                at += count;
                return lines[first..(at + 1)];
            }
            switch (line[0])
            {
                case "ParticleData" or "Chain" or "Elastic" or "Rigid" or "Angle" or "Planar" or "HSpring" when line.Length == 1:
                    section = line[0];
                    break;
                case "HSmooth" or "VSmooth" or "ShearSpring" or "Tension" or "Bend" or "CurvLimit" or "DyAngle" or "Volume" or "TopoMesh" or "Resample"
                    or "AntiFlip" or "BackStop" or "LocalRange" or "PlaneCollider" or "ColWithScene" or "ColPrevCloth:" or "State:":
                    section = "";
                    cloth.NotUsed.Add(line[0].TrimEnd(':'));
                    break;
                case "GravityRescale:":
                    cloth.Weight = Number(line[1]);
                    break;
                case "TransferMotion:":
                    (cloth.Sideways, cloth.Up, cloth.Turning) = (Number(line[1]), Number(line[2]), Number(line[3]));
                    if (Number(line[4]) != 0) cloth.NotUsed.Add("Enlarge");
                    break;
                case "DragLift:":
                    if (Number(line[1]) != 0) cloth.NotUsed.Add("Drag");
                    if (Number(line[2]) != 0) cloth.NotUsed.Add("Lift");
                    break;
                // Strength, seconds, where in it the two ways begin, how unlike the bones are in that and in how they go, and two for when it dies away.
                // Then for each bone two angles up and two sideways, the furthest first.
                case "AnimBoneSet:":
                    var set = Numbers(line, 1, line.Length - 1 > 8 ? 8 : line.Length - 1);
                    if (set[5] != 0) cloth.NotUsed.Add("WaveNoisy");
                    if (set.Length > 6) cloth.NotUsed.Add("DecayBeg, DecayEnd");
                    for (int n = 0; lines[i + 1][0] == "AnimBone:"; n++, i += 3)
                    {
                        if (lines[i + 2][0] != "RotDegree:" || lines[i + 3][0] != "End") throw new FormatException();
                        if (lines[i + 1].Length < 2) continue;
                        var angles = Numbers(lines[i + 2], 1, 4).Select(degrees => degrees * set[0] * MathF.PI / 180).ToArray();
                        float later = set[4] * (.618f * n % 1);  // it says only how far apart they are to begin: by the golden ratio no two are near
                        sways.Add((lines[i + 1][1], set[1], angles, set[2] + later, set[3] + later));
                    }
                    break;
                case "CapsuleCollider":
                    while (lines[i + 1].Length >= 9) cloth.Bodies.Add((lines[++i][0], Numbers(lines[i], 1, 8)));
                    break;
                case "DccVirtTail:" or "DummyVirtTail:":
                    foreach (var row in Rows(line, ref i)) ends[row[9]] = (row[8], Numbers(row, 5, 3));
                    break;
                case "Particle:" when section == "Chain":
                    var chain = line.Skip(1).Select(int.Parse).ToArray();
                    for (int k = 1; k < chain.Length; k++) cloth.Points[chain[k]].HangsFrom = chain[k - 1];
                    break;
                case "Data:":
                    if (section is "" or "Chain") break;
                    foreach (var row in Rows(line, ref i))
                    {
                        if (section == "ParticleData")  // kind, name, where its flat side faces, radius, mass, friction, drop, damping, inertia, two more
                        {
                            bool isEnd = row[0] == "VirtTail";
                            if (isEnd && !ends.ContainsKey(row[1])) throw Wrong($"{file.m_Name}: nothing says where {row[1]} is");
                            cloth.Points.Add(new()
                            {
                                Bone = isEnd ? ends[row[1]].Bone : row[1],
                                IsEnd = isEnd,
                                End = isEnd ? ends[row[1]].At : new float[3],
                                Facing = Numbers(row, 2, 3),
                                Radius = Number(row[5]), Mass = Number(row[6]), Drop = Number(row[8]), Slowing = Share(row[9]), Follows = Number(row[10]),
                            });
                        }
                        else if (section == "HSpring") cloth.Springs.Add((int.Parse(row[0]), int.Parse(row[1]), Share(row[2]), Share(row[3])));
                        else if (section == "Elastic") cloth.Points[int.Parse(row[1])].ToPose = Share(row[2]);
                        else if (section == "Rigid") cloth.Points[int.Parse(row[2])].Straight = Share(row[3]);
                        else if (section == "Planar") cloth.Points[int.Parse(row[1])].Flat = Share(row[2]);
                        else (cloth.Points[int.Parse(row[1])].TurnBack, cloth.Points[int.Parse(row[1])].Furthest) = (Share(row[2]), Number(row[3]));
                    }
                    break;
            }
        }
        foreach (var sway in sways)
        {
            int point = cloth.Points.FindIndex(p => p.Bone == sway.Bone && !p.IsEnd);
            if (point < 0) throw Wrong($"{file.m_Name}: {sway.Bone} is to sway and does not belong to it");
            cloth.Sways.Add((point, sway.Seconds, new[] { sway.Angles[1], sway.Angles[0] }, new[] { sway.Angles[3], sway.Angles[2] }, sway.UpStarts, sway.SideStarts));
        }
        if (cloth.Points.Count == 0 || cloth.Points.All(p => p.HangsFrom < 0)) throw Wrong($"{file.m_Name} is not laid out as expected");
        return cloth;
    }

    static bool HangsBelow(Transform bone, Transform above)
    {
        for (bone = Parent(bone); bone != null && bone != above; bone = Parent(bone)) { }
        return bone != null;
    }

    static List<TextAsset> SettingsOf(Bundles bundles, Transform top)
    {
        foreach (var component in top.assetsFile.Objects.Where(o => o.type == ClassIDType.MdbComponent))
        {
            var raw = component.GetRawData();  // the object it is on, whether it is enabled, the figure's settings, and how many cloths there are and each
            if (BitConverter.ToInt64(raw, 4) != top.m_GameObject.m_PathID) continue;
            int count = BitConverter.ToInt32(raw, 28);
            if (count < 0 || 32 + 12 * count > raw.Length) throw Wrong("what swings on the figure is not laid out as expected");
            return Enumerable.Range(0, count).Select(i => 32 + 12 * i).Prepend(16)
                .Select(at => bundles.Follow(component.assetsFile, BitConverter.ToInt32(raw, at), BitConverter.ToInt64(raw, at + 4)) as TextAsset)
                .Where(text => text != null).ToList();
        }
        return new();
    }

    // The clips are those of the figure in town, and so are the settings. That figure leaves out some small things that the one in the
    // menus, which is the one taken, has settings for: these come after.
    // Gives how many cloths there are.
    static int WriteCloths(BinaryWriter w, Bundles bundles, Transform top, Transform inTown, List<Transform> bones)
    {
        var all = new[] { inTown, top }.Where(t => t != null).SelectMany(t => SettingsOf(bundles, t)).ToList();
        int BoneOf(string name) => bones.FindIndex(b => NameOf(b) == name);

        var limit = all.Where(text => text.m_Name.EndsWith(".human")).SelectMany(Words).FirstOrDefault(line => line[0] == "MotionLimit:" && line.Length == 5);  // how far, how many degrees, and of which bone
        w.Write(limit == null ? NoBone : (uint)BoneOf(limit[4]));
        WriteNumbers(w, limit == null ? 0 : Number(limit[1]), limit == null ? 0 : Number(limit[2]) * MathF.PI / 180);

        var swinging = new HashSet<string>();
        var cloths = new List<Cloth>();
        foreach (var text in all.Where(text => text.m_Name.EndsWith(".cloth")))
        {
            var cloth = ReadCloth(text);
            int First(int point) => cloth.Points[point].HangsFrom < 0 ? point : First(cloth.Points[point].HangsFrom);
            var lines = Enumerable.Range(0, cloth.Points.Count).GroupBy(First).ToList();
            foreach (var line in lines.Where(line => line.Any(i => BoneOf(cloth.Points[i].Bone) < 0)))
                Console.WriteLine($"  left out: what swings from {cloth.Points[line.Key].Bone}, as the figure has not all its bones");
            // A few are of bones that lie side by side, such as a tail's: to swing they would have to be moved as well as turned.
            bool OneFromAnother(ClothPoint point) => point.IsEnd || point.HangsFrom < 0 || HangsBelow(bones[BoneOf(point.Bone)], bones[BoneOf(cloth.Points[point.HangsFrom].Bone)]);
            var whole = lines.Where(line => line.All(i => BoneOf(cloth.Points[i].Bone) >= 0)).ToList();
            foreach (var line in whole.Where(line => !line.All(i => OneFromAnother(cloth.Points[i]))))
                Console.WriteLine($"  left out: what swings from {cloth.Points[line.Key].Bone}, as its bones do not hang from one another");
            var kept = whole.Where(line => line.All(i => OneFromAnother(cloth.Points[i]) && !swinging.Contains(cloth.Points[i].Bone)))
                .SelectMany(line => line).Order().ToList();
            if (kept.Count == 0) continue;
            var points = kept.Select(i => cloth.Points[i]).ToList();
            foreach (var point in points.Where(p => p.HangsFrom >= 0)) point.HangsFrom = kept.IndexOf(point.HangsFrom);
            cloth.Points = points;
            cloth.Springs = cloth.Springs.Select(s => s with { A = kept.IndexOf(s.A), B = kept.IndexOf(s.B) }).Where(s => s.A >= 0 && s.B >= 0).ToList();
            cloth.Sways = cloth.Sways.Select(s => s with { Point = kept.IndexOf(s.Point) }).Where(s => s.Point >= 0).ToList();
            swinging.UnionWith(points.Select(p => p.Bone));
            cloths.Add(cloth);
        }

        foreach (var cloth in cloths)
        {
            var missing = cloth.Bodies.Where(b => BoneOf(b.Bone) < 0).Select(b => b.Bone).ToList();
            cloth.Bodies.RemoveAll(b => missing.Contains(b.Bone));
            WriteName(w, cloth.Name);
            w.Write(cloth.Points.Count);
            w.Write(cloth.Bodies.Count);
            w.Write(cloth.Springs.Count);
            w.Write(cloth.Sways.Count);
            WriteNumbers(w, cloth.Weight, cloth.Sideways, cloth.Up, cloth.Turning);
            foreach (var p in cloth.Points)
            {
                w.Write(BoneOf(p.Bone));
                w.Write(p.HangsFrom);
                w.Write(p.IsEnd ? 1 : 0);
                WriteNumbers(w, p.End);
                WriteNumbers(w, p.Facing);
                WriteNumbers(w, p.Radius, p.Mass, p.Drop, p.Slowing, p.Follows, p.ToPose, p.Straight, p.Flat, p.Furthest, p.TurnBack);
            }
            foreach (var (bone, ends) in cloth.Bodies)
            {
                w.Write(BoneOf(bone));
                WriteNumbers(w, ends);
            }
            foreach (var s in cloth.Springs)
            {
                w.Write(s.A);
                w.Write(s.B);
                WriteNumbers(w, s.Stretched, s.Squeezed);
            }
            foreach (var s in cloth.Sways)
            {
                w.Write(s.Point);
                WriteNumbers(w, s.Seconds, s.Up[0], s.Up[1], s.Sideways[0], s.Sideways[1], s.UpStarts, s.SideStarts);
            }
            Console.WriteLine($"  swings: {cloth.Name}, {cloth.Points.Count(p => !p.IsEnd)} bones" + (cloth.Springs.Count == 0 ? "" : $", {cloth.Springs.Count} tied together") + (cloth.Sways.Count == 0 ? "" : $", {cloth.Sways.Count} sway by themselves") + (cloth.NotUsed.Count == 0 ? "" : $"; not used of it: {string.Join(", ", cloth.NotUsed)}")
                + (missing.Count == 0 ? "" : $"; it does not keep out of {string.Join(", ", missing)}, which the figure has not"));
        }
        return cloths.Count;
    }
}
