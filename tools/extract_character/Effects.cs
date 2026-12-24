// Takes the effects that a character's clips begin (light, smoke, dust) out of the game, into a file of their own beside the character's. It is
// written as src/effects_file.h describes it. When each begins is in EventTables.cs, and what they are drawn with in EffectMaterials.cs.
//
// An effect is a prefab of the game's: nodes, on some of them a particle system, a clip that moves the nodes, and scripts that say how long it
// lasts and what it goes with. What of it is not known here is left out, and the file says what and why.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const uint EffectsVersion = 7;
    const int PlayerClass = 111;
    const string OlderSystem = "887CD9A3", OlderDrawn = "59ABFCDA", NewerDrawn = "AC829B6F";  // the layouts of each, by the game's hash

    sealed partial class EffectsWriter
    {
        // Each list of the file, and how many are in it.
        sealed class Part
        {
            readonly MemoryStream bytes = new();
            public readonly BinaryWriter W;
            public int Count;
            public Part() => W = new(bytes);
            public byte[] Bytes => bytes.ToArray();
        }
        readonly Part keys = new(), colourKeys = new(), alphaKeys = new(), nodes = new(), moves = new(), bursts = new(), sources = new(), effects = new(), clips = new(), stays = new(), beginnings = new(), afterImages = new(), worn = new(), leftOut = new();

        readonly Bundles bundles;
        readonly EffectPlaces places;
        readonly EffectMaterials materials;
        readonly Dictionary<string, int> known = new();
        readonly Dictionary<string, HashSet<string>> livesIn = new();  // the states in which each effect may live; not there if in all
        readonly HashSet<(string, string)> told = new();
        const float LongestHere = 20;  // seconds: the viewer knows of none that lasts longer
        readonly HashSet<string> untilOver = new();  // the effects of which the game says no end, but for that of what they go with
        readonly HashSet<string> onNoBone = new();  // the effects that go along in a way which is known only for what hangs on none

        public EffectsWriter(Bundles bundles, EffectPlaces places)
        {
            (this.bundles, this.places) = (bundles, places);
            materials = new(bundles, LeaveOut);
        }

        public void LeaveOut(string what, string why)
        {
            if (!told.Add((what, why))) return;
            WriteName(leftOut.W, what);
            WriteWords(leftOut.W, why.Length < NoteSize ? why : why[..(NoteSize - 4)] + "...", NoteSize);
            Console.WriteLine($"  left out: {what}: {why}");
            leftOut.Count++;
        }

        // ---- What changes ----

        void WriteCurve(BinaryWriter w, Key[] curve)
        {
            w.Write(keys.Count);
            w.Write(curve.Length);
            float Slope(float x) => float.IsFinite(x) ? x : 0;
            for (int i = 0; i < curve.Length; i++)
            {
                var k = curve[i];
                bool stays = float.IsInfinity(k.After) || i + 1 < curve.Length && float.IsInfinity(curve[i + 1].Before);  // then it jumps to the next
                WriteNumbers(keys.W, k.At, k.Value, Slope(k.Before), Slope(k.After));
                keys.W.Write(k.Weighs & 3 | (stays ? 4 : 0));
                WriteNumbers(keys.W, k.WeightBefore, k.WeightAfter);
            }
            keys.Count += curve.Length;
        }

        void WriteChanging(BinaryWriter w, Changing c)
        {
            w.Write(c.By);
            WriteNumbers(w, c.Most, c.Least);
            WriteCurve(w, c.High);
            WriteCurve(w, c.Low);
        }

        void WriteShades(BinaryWriter w, Shades s, bool used)
        {
            var (colours, alphas) = used ? (s.Colours, s.Alphas) : (Array.Empty<float[]>(), Array.Empty<float[]>());
            foreach (int x in new[] { used ? s.Kind : 0, colourKeys.Count, colours.Length, alphaKeys.Count, alphas.Length }) w.Write(x);
            foreach (var c in colours) WriteNumbers(colourKeys.W, c);
            foreach (var a in alphas) WriteNumbers(alphaKeys.W, a);
            (colourKeys.Count, alphaKeys.Count) = (colourKeys.Count + colours.Length, alphaKeys.Count + alphas.Length);
        }

        void WriteTint(BinaryWriter w, Tint t)
        {
            w.Write(t.By);
            WriteNumbers(w, t.From);
            WriteNumbers(w, t.To);
            WriteShades(w, t.High, t.By is 1 or 3 or 4);
            WriteShades(w, t.Low, t.By == 3);
        }

        // ---- A particle system ----

        // Which picture of its sheet a particle shows over its life, from 0 to 1, and how many times it goes through them all.
        static (Changing Picture, float Rounds) PicturesOf(Held s)
        {
            var (picture, lasts) = (s.Changes("picture"), s.Changes("lasts"));
            const int WholeSheet = 0, RowByLot = 1, ByLife = 0, ByTheSecond = 2;
            // One of any row, and of that a picture by lot which it keeps: that is any of the sheet.
            bool any = s.Whole("rows") == 1 && s.Whole("row_by") == RowByLot && picture.By == 3 && picture.Least == 0;
            if (s.Whole("sheet_of") == 0 && s.Number("flip_u") == 0 && s.Number("flip_v") == 0 && (any || s.Whole("rows") == WholeSheet))
            {
                if (s.Whole("sheet_by") == ByLife) return (picture, s.Number("rounds"));
                if (s.Whole("sheet_by") == ByTheSecond && !any && lasts.By == 0)  // so many a second, over and over
                    return (new(1, 1, 1, new Key[] { new(0, 0, 1, 1, 0, 0, 0), new(1, 1, 1, 1, 0, 0, 0) }, Array.Empty<Key>()), lasts.Most * s.Number("pictures_a_second") / (s.Whole("across") * s.Whole("down")));
            }
            throw new NotTaken("has a sheet of pictures of another kind, which is not known here.");
        }

        static readonly float[] white = { 1, 1, 1, 1 };
        static readonly Tint plain = new(0, white, white, null, null);

        public readonly HashSet<string> WithCamera = new();  // these effects begin before the camera, and go with it

        void WriteSource(BinaryWriter w, string effect, string name, int node, SerializedFile file, Held s, Held d)
        {
            void Only(bool so, string what) { if (!so) throw new NotTaken($"{what}, which is not known here."); }
            var never = Changing.Always(0);
            var once = Changing.Always(1);
            Changing If(string module, string number, Changing otherwise = null) => s.On(module) ? s.Changes(number) : otherwise ?? never;

            Only(s.Number("speed") == 1, "does not go at the same speed");
            if (s.On("begun_before")) LeaveOut(effect, $"Its part \"{name.Trim()}\" is there in full at once in the game. Here it comes little by little.");
            Only(s.Whole("where") is 0 or 1 && s.Whole("scaled") is >= 0 and <= 2, "goes with something else");
            Only(s.Number("turned_both_ways") == 0, "turns both ways");
            foreach (var (module, what) in new[] { ("Wind", "is blown by a wind"), ("Size_by_speed", "is as large as it is fast"), ("Turns_by_speed", "turns as it is fast"),
                         ("Fades_by_speed", "is coloured as it is fast"), ("Strikes", "strikes things"), ("Triggers", "is triggered") })
                Only(!s.On(module), what);
            if (s.On("Children")) throw new NotTaken("has its particles bear others as they fly. Nothing here is born so.");
            if (s.On("Force"))
            {
                var pushes = new[] { "force_x", "force_y", "force_z" }.Select(s.Changes).ToArray();
                float strong = MathF.Sqrt(pushes.Sum(p => p.Most * p.Most)), life = s.Changes("lasts").Most;
                Only(pushes.All(p => p.By == 0) && strong * life * life / 2 < 0.05f, "is pushed by a force");
                LeaveOut(effect, $"A force pushes its part \"{name.Trim()}\" a little, by less than 5 cm in all. Here nothing does.");
            }
            bool shaped = s.On("Shape");
            int shape = s.Whole("shape");
            if (shaped)
            {
                Only(shape is 0 or 2 or 4 or 5 or 8 or 12, $"is born in a shape of number {shape}");
                Only(s.Numbers("astray").All(x => x == 0), "is born going astray");
                Only(s.Number("along_steps") == 0 && s.Number("round_steps") == 0, "is born in steps");
                Only(s.Whole("along") == 0 || shape is 12 or 4 or 5 or 8 or 0 or 2, "is born along something");
            }
            var (picture, rounds) = s.On("Sheet") ? PicturesOf(s) : (never, 1);
            if (s.On("Pushed")) Only(!s.On("pushed_on_stage") && new[] { "middle_x", "middle_y", "middle_z" }.All(m => s.Changes(m).Is(0)), "is pushed in another way");
            if (s.On("Carried"))
            {
                Only(s.Whole("carried_how") == 0, "is carried along in another way");
                if (s.Changes("carried").By != 0) throw new NotTaken("is not carried along by the same share for each particle, as it is here.");
            }
            if (s.On("Slowed")) Only(!s.On("slowed_apart") && s.Changes("drag").Is(0), "is slowed in another way");
            if (s.On("Noise")) Only(!s.On("noise_apart") && s.On("noise_damped") && !s.On("noise_mapped") && s.Changes("noise_turns").Is(0), "is blown about in another way");
            if (s.On("Ribbon"))
                Only(s.Whole("ribbon_of") == 0 && s.Number("ribbon_share") == 1 && s.Whole("ribbon_painted") == 0 && s.On("ribbon_dies") && !s.On("ribbon_on_stage") && !s.On("ribbon_by_size") &&
                    !s.On("ribbon_coloured") && !s.On("ribbon_fixed"), "has a ribbon of another kind");
            int mode = d.Whole("drawn");
            if (d.Numbers("flipped").Any(x => x != 0))
            {
                Only(mode is 0 or 4, "is flipped");
                LeaveOut(effect, $"Some particles of its part \"{name.Trim()}\" are mirrored by lot in the game. Here none is.");
            }
            Only(mode is >= 0 and <= 6, $"is drawn in a way of number {mode}");
            Only(d.Whole("sorted") is 0 or 1, "is drawn in another order");

            // Any material that cannot be had says so first.
            bool drawn = mode < 5, ribbon = s.On("Ribbon");
            int MaterialAt(int at)
            {
                var its = d.List("Materials");
                var (from, number) = at < its.Length ? its[at].Reference("it") : default;
                return bundles.Follow(file, from, number) is Material m ? materials.MaterialOf(m) : throw new NotTaken("has no material.");
            }
            int material = drawn ? MaterialAt(0) : -1, ribbonMaterial = ribbon ? MaterialAt(1) : -1;
            var meshes = new List<int>();
            if (mode == 4)
                foreach (var (from, number) in Enumerable.Range(0, 4).Select(i => d.Reference($"mesh_{i}")).Where(r => r.Number != 0))
                    meshes.Add(bundles.Follow(file, from, number) is Mesh mesh ? materials.MeshOf(mesh) : number is BuiltInSquare or BuiltInCube && from > 0 && file.m_Externals[from - 1].fileName.StartsWith("unity default")
                        ? number == BuiltInCube ? materials.MeshOfCube : materials.MeshOfSquare : throw new NotTaken($"has a mesh that is not in the game's files (number {number})."));
            var streams = d.On("own_streams") ? d.List("Streams").Select(x => x.Whole("it")).ToList() : new List<int> { 0, 1, 3, 4 };
            Only(streams.Count <= 16, "gives its program more than there is place for");

            // Where the camera was is not kept, so that nothing can stay there.
            bool stays = s.Whole("where") == 1 && !WithCamera.Contains(effect);
            if (!stays && s.Whole("where") == 1) LeaveOut(effect, $"The particles of its part \"{name.Trim()}\" stay where the camera was. Here they go with it.");

            WriteName(w, name, cut: true);
            w.Write(node);
            w.Write(s.Number("seconds"));
            var its = s.List("Bursts");
            foreach (int x in new[] { s.Whole("loops"), stays ? 1 : 0, s.Whole("scaled"), Math.Min(s.Whole("most"), 2000), s.Whole("sized_apart"), s.Whole("turned_apart"), bursts.Count, its.Length, shaped ? shape : 100 }) w.Write(x);
            WriteNumbers(w, s.Number("angle"), s.Number("length"), s.Number("radius"), s.Number("thick"), s.Number("arc"));
            w.Write(s.Whole("round"));
            w.Write(s.Whole("along"));
            foreach (var three in new[] { "shape_place", "shape_turned", "shape_scale" }) WriteNumbers(w, s.Numbers(three));
            w.Write(s.On("Carried") ? s.Changes("carried").Most : 0);
            w.Write(s.On("Slowed") ? s.Number("damp") : 0);
            w.Write(s.On("Noise") ? s.Whole("octaves") : 0);
            WriteNumbers(w, s.Number("often"), s.Number("octave_weaker"), s.Number("octave_finer"));
            foreach (int x in s.On("Sheet") ? new[] { s.Whole("across"), s.Whole("down") } : new[] { 1, 1 }) w.Write(x);
            w.Write(rounds);
            w.Write(ribbon ? 1 : 0);
            w.Write(s.Whole("ribbon_as_wide"));
            w.Write(0);  // it goes with the particle,
            w.Write(0);  // and has its picture along all of it
            w.Write(s.Number("ribbon_least"));
            foreach (var extra in new[] { "extra_0", "extra_1" }) w.Write(s.On("Extra") ? s.Whole(extra) : 0);
            foreach (int x in new[] { drawn ? mode : 5, d.Whole("sorted"), d.Whole("faces"), d.Whole("as_light"), d.Whole("order") }) w.Write(x);
            WriteNumbers(w, d.Number("by_speed"), d.Number("by_length"), d.Number("further"));
            WriteNumbers(w, d.Numbers("pivot"));
            w.Write(streams.Count);
            for (int i = 0; i < 16; i++) w.Write(i < streams.Count ? streams[i] : 0);
            w.Write(meshes.Count);
            for (int i = 0; i < 4; i++) w.Write(i < meshes.Count ? meshes[i] : 0);
            w.Write(material);
            w.Write(ribbonMaterial);

            // By SourceNumber.
            bool sizeApart = s.On("Size") && s.On("grows_apart"), turnsApart = s.On("Turns") && s.On("turns_apart"), turned = s.On("turned_apart");
            var numbers = new List<Changing>
            {
                s.Changes("after"), s.Changes("lasts"), s.Changes("goes"), s.Changes("size"), s.Changes("size_y"), s.Changes("size_z"),
                turned ? s.Changes("turn_x") : never, turned ? s.Changes("turn_y") : never, s.Changes("turn"), s.Changes("a_second"), s.Changes("a_metre"), s.Changes("round_speed"), s.Changes("along_speed"),
                s.Changes("falls"), If("Size", "grows", once), If("Size", sizeApart ? "grows_y" : "grows", once), If("Size", sizeApart ? "grows_z" : "grows", once),
                turnsApart ? s.Changes("turns_x") : never, turnsApart ? s.Changes("turns_y") : never, If("Turns", "turns"),
                If("Pushed", "push"), If("Pushed", "push_y"), If("Pushed", "push_z"), If("Pushed", "orbit"), If("Pushed", "orbit_y"), If("Pushed", "orbit_z"), If("Pushed", "away"), If("Pushed", "times", once),
                If("Slowed", "fastest"), If("Noise", "noise"), If("Noise", "noise_flows"), If("Noise", "noise_moves"), If("Noise", "noise_sizes"), picture, If("Sheet", "first_picture"),
                If("Ribbon", "ribbon"), If("Ribbon", "ribbon_width"),
            };
            for (int i = 0; i < 2; i++)
                for (int k = 0; k < 4; k++) numbers.Add(s.On("Extra") && k < s.Whole($"many_{i}") ? s.Changes($"extra_{i}_{k}") : never);
            foreach (var number in numbers) WriteChanging(w, number);
            foreach (var tint in new[] { s.Tint("colour"), s.On("Fades") ? s.Tint("fades") : plain, s.On("Extra") ? s.Tint("extra_colour_0") : plain, s.On("Extra") ? s.Tint("extra_colour_1") : plain,
                         ribbon ? s.Tint("ribbon_fades") : plain, ribbon ? s.Tint("ribbon_colour") : plain }) WriteTint(w, tint);

            foreach (var burst in its)
            {
                bursts.W.Write(burst.Number("at"));
                WriteChanging(bursts.W, burst.Changes("count"));
                bursts.W.Write(burst.Whole("times"));
                WriteNumbers(bursts.W, burst.Number("every"), burst.Number("likely"));
            }
            bursts.Count += its.Length;
        }

        // ---- What moves its nodes ----

        static float[] Three(Vector3 v) => new[] { v.X, v.Y, v.Z };
        static float[] Four(Quaternion q) => new[] { q.X, q.Y, q.Z, q.W };

        static Key[] AxisOf<T>(AnimationCurve<T> curve, Func<T, float[]> parts, int axis) where T : IYAMLExportable => curve.m_Curve.Select(k => new Key(k.time, parts(k.value)[axis],
            parts(k.inSlope)[axis], parts(k.outSlope)[axis], k.weightedMode, k.weightedMode == 0 ? 0 : parts(k.inWeight)[axis], k.weightedMode == 0 ? 0 : parts(k.outWeight)[axis])).ToArray();

        static float At(Key[] keys, float at)
        {
            int next = Array.FindIndex(keys, k => k.At > at);
            if (next <= 0) return next == 0 ? keys[0].Value : keys[^1].Value;
            var (a, b) = (keys[next - 1], keys[next]);
            float span = b.At - a.At, t = (at - a.At) / span, t2 = t * t, t3 = t2 * t;
            return (2 * t3 - 3 * t2 + 1) * a.Value + (t3 - 2 * t2 + t) * a.After * span + (3 * t2 - 2 * t3) * b.Value + (t3 - t2) * b.Before * span;
        }

        // About z first, then x, then y.
        static float[] QuaternionOf(float[] degrees)
        {
            var (sx, cx) = MathF.SinCos(degrees[0] * MathF.PI / 360);
            var (sy, cy) = MathF.SinCos(degrees[1] * MathF.PI / 360);
            var (sz, cz) = MathF.SinCos(degrees[2] * MathF.PI / 360);
            return new[] { cy * sx * cz + sy * cx * sz, sy * cx * cz - cy * sx * sz, cy * cx * sz - sy * sx * cz, cy * cx * cz + sy * sx * sz };
        }

        // The same turn can be said by two sets of degrees, and each of them any number of rounds further on: the one nearest to what it was.
        static float[] DegreesNear(float[] q, float[] was)
        {
            const float Degree = MathF.PI / 180;
            var (x, y, z, w) = (q[0], q[1], q[2], q[3]);
            var one = new[] { MathF.Asin(Math.Clamp(2 * (w * x - y * z), -1, 1)) / Degree, MathF.Atan2(2 * (x * z + w * y), 1 - 2 * (x * x + y * y)) / Degree,
                MathF.Atan2(2 * (x * y + w * z), 1 - 2 * (x * x + z * z)) / Degree };
            if (was == null) return one;
            float[] Near(float[] degrees) => degrees.Select((d, i) => d + MathF.Round((was[i] - d) / 360) * 360).ToArray();
            float Off(float[] degrees) => degrees.Select((d, i) => MathF.Abs(d - was[i])).Sum();
            var (near, other) = (Near(one), Near(new[] { 180 - one[0], one[1] + 180, one[2] + 180 }));
            return Off(near) <= Off(other) ? near : other;
        }

        // How a node is turned is a quaternion, of which each number has a curve. As degrees it is taken at every 240th of a second, and more often
        // where halfway between two of them it would be half a degree off.
        static Key[][] DegreesOf(AnimationCurve<Quaternion> curve)
        {
            const float Step = 1 / 240f, Finest = 1 / 7680f, MostOff = 0.5f;
            var axes = Enumerable.Range(0, 4).Select(i => AxisOf(curve, Four, i)).ToArray();
            if (axes.SelectMany(k => k).Any(k => k.Weighs != 0 || !float.IsFinite(k.Before) || !float.IsFinite(k.After))) throw new NotTaken("a node of it is turned in jumps, which is not known here.");
            float[] TurnedAt(float at)
            {
                var q = axes.Select(keys => At(keys, at)).ToArray();
                float length = MathF.Sqrt(q.Sum(x => x * x));
                return q.Select(x => x / length).ToArray();
            }
            float from = axes[3][0].At, to = axes[3][^1].At;
            var found = new List<(float At, float[] Degrees)> { (from, DegreesNear(TurnedAt(from), null)) };
            void GoTo(float at)
            {
                var (before, was) = found[^1];
                var next = DegreesNear(TurnedAt(at), was);
                float middle = (before + at) / 2, alike = MathF.Abs(TurnedAt(middle).Zip(QuaternionOf(next.Zip(was, (a, b) => (a + b) / 2).ToArray()), (a, b) => a * b).Sum());
                if (at - before > Finest && MathF.Acos(MathF.Min(1, alike)) * 360 / MathF.PI > MostOff)
                {
                    GoTo(middle);
                    GoTo(at);
                }
                else
                    found.Add((at, next));
            }
            int steps = Math.Max(1, (int)MathF.Ceiling((to - from) / Step));
            for (int i = 1; i <= steps; i++) GoTo(i == steps ? to : from + i * Step);
            Key[] Axis(int axis)
            {
                float Slope(int i) => i < 0 || i + 1 >= found.Count ? 0 : (found[i + 1].Degrees[axis] - found[i].Degrees[axis]) / (found[i + 1].At - found[i].At);
                return found.Select((d, i) => new Key(d.At, d.Degrees[axis], Slope(i - 1), Slope(i), 0, 0, 0)).ToArray();
            }
            return new[] { Axis(0), Axis(1), Axis(2) };
        }

        // By the path of a node below the one that plays the clip.
        void WriteMoves(AnimationClip clip, Transform player, List<Transform> its)
        {
            if (!clip.m_Legacy || clip.m_WrapMode is 2 or 4) throw new NotTaken($"its clip {clip.m_Name} goes round, or is of the newer kind, which is not known here.");
            if (clip.m_FloatCurves.Count > 0) throw new NotTaken($"its clip {clip.m_Name} moves more than nodes, which is not known here.");
            void Add(string path, int what, int axis, Key[] curve)
            {
                var node = player;
                foreach (var step in path.Split('/', StringSplitOptions.RemoveEmptyEntries)) node = node?.m_Children.Select(c => c.TryGet(out var t) ? t : null).FirstOrDefault(t => t != null && NameOf(t) == step);
                if (node == null || !its.Contains(node)) return;  // the game's clips have more than there is
                foreach (int x in new[] { its.IndexOf(node), what, axis }) moves.W.Write(x);
                WriteCurve(moves.W, curve);
                moves.Count++;
            }
            foreach (var p in clip.m_PositionCurves) for (int axis = 0; axis < 3; axis++) Add(p.path, 0, axis, AxisOf(p.curve, Three, axis));
            foreach (var p in clip.m_ScaleCurves) for (int axis = 0; axis < 3; axis++) Add(p.path, 1, axis, AxisOf(p.curve, Three, axis));
            foreach (var p in clip.m_EulerCurves) for (int axis = 0; axis < 3; axis++) Add(p.path, 2, axis, AxisOf(p.curve, Three, axis));
            foreach (var p in clip.m_RotationCurves)
            {
                var degrees = DegreesOf(p.curve);
                for (int axis = 0; axis < 3; axis++)
                    if (axis == 2 || degrees[axis].Any(k => MathF.Abs(k.Value) > 0.1f)) Add(p.path, 2, axis, degrees[axis]);
            }
        }

        // ---- An effect ----

        // What a script of the game's is called.
        string ScriptOf(MonoBehaviour b) => bundles.Follow(b, b.m_Script)?.m_ClassName ?? "";

        // What a node of an effect has of the kinds that AnimeStudio does not read.
        static byte[] Component(Transform t, int kind, out string hash)
        {
            var file = t.assetsFile;
            var numbers = Object(t).m_Components.Select(c => c.m_PathID).ToHashSet();
            var info = file.m_Objects.FirstOrDefault(o => o.classID == kind && numbers.Contains(o.m_PathID));
            hash = info == null ? "" : Convert.ToHexString(info.serializedType.m_OldTypeHash)[..8];
            return info == null ? null : BytesOf(file, info);
        }

        int EffectOf(string name)
        {
            if (known.TryGetValue(name, out int number)) return number;
            // Some lie within another effect as well, switched off there.
            var called = places.Prefabs.SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<GameObject>().Where(o => o.m_Name == name).Select(o => o.m_Transform).ToList();
            var top = called.Find(t => Parent(t) == null && IsOn(t)) ?? called.FirstOrDefault()
                ?? throw Wrong($"{name} is in none of the game's bundles {string.Join(" and ", places.Prefabs)}, where the effects were");
            var its = Tree(top).ToList();
            bool Seen(Transform t) { for (var at = t; ; at = Parent(at)) { if (!IsOn(at)) return false; if (at == top) return true; } }

            var scripts = Components(top).OfType<MonoBehaviour>().GroupBy(ScriptOf).ToDictionary(g => g.Key, g => g.First());
            Held Script(string script, string layout) => scripts.TryGetValue(script, out var s) ? Held.Read(s.GetRawData(), layout, whole: false) : null;
            var goesWith = Script("MonoEffectPluginFollow", GoesWithLayout);
            var fade = Script("MonoEffectPluginFade", FadeLayout);
            float seconds = Script("NapEffectSimulatorMgr", LastsLayout)?.Number("seconds") ?? LastsByList(name, places, bundles);
            if (scripts.TryGetValue("MonoEffectPluginDestroy", out var ends))
            {
                var states = Odin.Read(ends).List("animatorLayerStateDict").SelectMany(layer => (layer.Under("$v") ?? layer).Items.OfType<Table>()).Select(s => s.Text("$k")).Where(s => s != "").ToHashSet();
                if (states.Count > 0) livesIn[name] = states;
            }
            foreach (var t in its.Where(Seen)) TellOfUnknown(name, t);

            // All is read before any of it is written.
            var (firstNode, firstMove, firstSource) = (nodes.Count, moves.Count, sources.Count);
            for (int i = 0; i < its.Count; i++) WriteBone(nodes.W, its[i], i == 0 ? -1 : its.IndexOf(Parent(its[i])), cut: true);
            nodes.Count += its.Count;
            var borne = its.Select(t => Component(t, ParticleSystemClass, out var laidOut) is { } s ? Held.Read(s, SystemLayout, laidOut == LayoutKnown) : null).Where(s => s?.On("Children") == true)
                .SelectMany(s => s.List("Borne")).Select(b => b.Reference("borne").Number).ToHashSet();  // by the particles of others
            bool shows = false;
            foreach (var t in its.Where(Seen))
            {
                shows |= Components(t).Any(c => c.type is ClassIDType.MeshRenderer or ClassIDType.SkinnedMeshRenderer || c is MonoBehaviour m && ScriptOf(m).StartsWith("XWeaponTrail"));
                if (Component(t, PlayerClass, out _) is { } player && Held.Read(player, PlayerLayout) is var plays && plays.On("on") && plays.On("by_itself") && plays.Reference("clip") is var (from, clip) &&
                    bundles.Follow(t.assetsFile, from, clip) is AnimationClip its_clip)
                    try { WriteMoves(its_clip, t, its); }
                    catch (NotTaken e) { LeaveOut(name, e.Message); }

                if (Component(t, TrailClass, out _) is { } trail)
                    try
                    {
                        var bytes = new MemoryStream();
                        WriteTrail(new BinaryWriter(bytes), its.IndexOf(t), t, trail);
                        sources.W.Write(bytes.ToArray());
                        sources.Count++;
                    }
                    catch (NotTaken e) { LeaveOut(name, $"Its part \"{NameOf(t).Trim()}\" {e.Message}"); }

                var system = Component(t, ParticleSystemClass, out var laidOut);
                var drawing = Component(t, ParticleRendererClass, out var drawnBy);
                if (system == null || drawing == null) continue;
                try
                {
                    if (laidOut != LayoutKnown && laidOut != OlderSystem || drawnBy != NewerDrawn && drawnBy != OlderDrawn) throw Wrong($"{NameOf(t)} of {name} has a layout that is not known ({laidOut}, {drawnBy})");
                    var s = Held.Read(system, SystemLayout, laidOut == LayoutKnown);
                    var d = Held.Read(drawing, DrawnLayout, drawnBy == NewerDrawn);
                    if (s.On("Lamps")) LeaveOut(name, "A lamp in it lights the figure and the floor in the game. Here it lights nothing.");
                    if (!d.On("on") || !s.On("Many") || d.Whole("drawn") > 4 && !s.On("Ribbon")) continue;  // it is there for its nodes, or has been switched off
                    shows = true;
                    if (Object(t).m_Components.Any(c => borne.Contains(c.m_PathID))) throw new NotTaken("is born by the particles of another part as they fly. Nothing here is.");
                    var bytes = new MemoryStream();
                    WriteSource(new BinaryWriter(bytes), name, NameOf(t), its.IndexOf(t), t.assetsFile, s, d);
                    sources.W.Write(bytes.ToArray());
                    sources.Count++;
                }
                catch (NotTaken e) { LeaveOut(name, $"Its part \"{NameOf(t).Trim()}\" {e.Message}"); }
            }

            if (!ShownBeside(name) && its.Where(Seen).Any(t => Components(t).OfType<SkinnedMeshRenderer>().Any()))
                LeaveOut(name, "A figure, or something else that is moved by bones, is in it. Here it is not drawn.");

            if (sources.Count == firstSource)
            {
                LeaveOut(name, shows || scripts.ContainsKey("MonoEffectPluginScreenEffect") ? "Nothing of it can be shown here, for the reasons that are told of its parts or of the kinds of things in it."
                    : "Nothing in it that could be seen is switched on in the game's files either.");
                return known[name] = -1;
            }
            if (seconds < 0)  // until what it hangs on is over: that is by the states it lives in, or its own
            {
                (seconds, bool ownAlone) = (LongestHere - (fade != null && fade.On("goes") ? fade.Number("go_seconds") : 0), !livesIn.ContainsKey(name));
                if (ownAlone) untilOver.Add(name);
            }
            var w = effects.W;
            WriteName(w, name);
            WriteNumbers(w, seconds, fade != null && fade.On("comes") ? fade.Number("come_seconds") : 0, fade != null && fade.On("goes") ? fade.Number("go_seconds") : 0);
            WriteCurve(w, fade?.Curve("coming") ?? Array.Empty<Key>());
            WriteCurve(w, fade?.Curve("going") ?? Array.Empty<Key>());
            // Place 2: all the time, 0: only as it begins. Of a turn and a size 2 is upright, as they face, and as large as they are; and 0 as the bone has them on which it hangs: so the
            // two parts of the aura lie on the cat's eyes, whose bone is six times as large then, and its clip makes up for how that is stretched.
            int Goes(string what) => goesWith?.Whole(what) ?? 2;
            if (Goes("place") is not (0 or 2) || Goes("turn") is not (0 or 2) || Goes("size") is not (0 or 2)) throw Wrong($"{name} goes along in a way that is not known here ({Goes("place")}, {Goes("turn")}, {Goes("size")})");
            if (Goes("size") == 0 && Goes("turn") == 2) onNoBone.Add(name);  // of whoever stands somewhere both are the same
            foreach (int x in new[] { Goes("place") / 2, 1, Goes("turn") == 2 ? 0 : Goes("size") == 2 ? 2 : 1 }) w.Write(x);
            foreach (int x in new[] { firstNode, its.Count, firstMove, moves.Count - firstMove, firstSource, sources.Count - firstSource }) w.Write(x);
            Console.WriteLine($"  {name}: {seconds} s, {sources.Count - firstSource} of {its.Count} nodes bear particles, {moves.Count - firstMove} moves");
            return known[name] = effects.Count++;
        }

        // What of an effect the scripts on it do that is not done here.
        static readonly Dictionary<string, string> scriptsLeftOut = new()
        {
            ["MonoEffectPluginScreenEffect"] = "It blurs the picture outwards in the game. The values of that were not found.",
        };

        // Those that are read above, or only have the effect played; and the shadows on smoke, of which its materials tell.
        static readonly HashSet<string> scriptsKnown = new() { "NapEffectSimulatorMgr", "NapEffectSimulatorComponent", "MonoEffect", "MonoEffectPluginFollow",
            "MonoEffectPluginFade", "MonoEffectPluginDestroy", "MonoEffectPluginFollowCamera", "VfxVolumetricShadow" };
        static readonly HashSet<int> kindsKnown = new() { (int)ClassIDType.Transform, (int)ClassIDType.MonoBehaviour, PlayerClass, ParticleSystemClass, ParticleRendererClass, TrailClass };

        // Of each script, and of each other thing on a node, that nothing here knows: once for all effects that have it.
        void TellOfUnknown(string name, Transform t)
        {
            foreach (var script in Components(t).OfType<MonoBehaviour>().Select(ScriptOf).Where(s => !scriptsKnown.Contains(s)))
                if (scriptsLeftOut.TryGetValue(script, out var why)) LeaveOut(name, why);
                else LeaveOut($"Script {script}", "It is on some of these effects in the game. What it does there is not known, and nothing is done for it here.");
            var numbers = Object(t).m_Components.Select(c => c.m_PathID).ToHashSet();
            foreach (var other in t.assetsFile.m_Objects.Where(o => numbers.Contains(o.m_PathID) && !kindsKnown.Contains((int)o.classID)))
                LeaveOut($"{(ClassIDType)other.classID}", "It is on a node of some of these effects in the game. Nothing here shows it.");
        }

        // ---- When they begin ----

        readonly Dictionary<string, int> clipNumbers = new();
        int ClipOf(string name)
        {
            if (clipNumbers.TryGetValue(name, out int number)) return number;
            WriteWords(clips.W, name, NoteSize);
            return clipNumbers[name] = clips.Count++;
        }

        // Played says which clips there are for a state: an outfit may have one of its own.
        public void Begin(string figure, Start start, Func<string, IEnumerable<string>> played)
        {
            int effect = EffectOf(start.Effect);
            if (effect < 0) return;
            if (start.Bone != "" && onNoBone.Contains(start.Effect)) throw Wrong($"{start.Effect} hangs on a bone and goes along in a way that is not known here");
            int firstStay = stays.Count;
            // Some were made for another state, and still name that alone. It is let go as it leaves a state it may live in, and theirs is never left.
            bool leaves = livesIn.TryGetValue(start.Effect, out var states) && states.Contains(start.State);
            foreach (var name in (start.Lives ?? (leaves ? states : untilOver.Contains(start.Effect) ? new() { start.State } : new())).SelectMany(played))
            {
                stays.W.Write(ClipOf(name));
                stays.Count++;
            }
            foreach (var name in played(start.State))
            {
                var w = beginnings.W;
                var flight = start.Flight ?? new(new float[3], 0, 0, 0);
                WriteName(w, figure);
                WriteWords(w, start.Outfit, NameSize);
                if (start.Bone == "") w.Write(new byte[NameSize]); else WriteName(w, start.Bone);
                WriteWords(w, start.Alone ? start.State : "", NameSize);
                w.Write(start.Alone && start.First ? 1 : 0);
                w.Write(ClipOf(name));
                w.Write(start.Seconds);
                w.Write(effect);
                w.Write(start.OnCamera ? 1 : 0);
                WriteNumbers(w, flight.FromThere);
                WriteNumbers(w, flight.Ahead, flight.Slows, flight.Seconds);
                w.Write(firstStay);
                w.Write(stays.Count - firstStay);
                beginnings.Count++;
            }
        }

        // What of a figure is drawn as an effect is. The corners of a mesh lie as the vertices of its part do.
        public void Wear(string who, string outfit, ExtractCharacter.Part part)
        {
            var w = worn.W;
            foreach (var words in new[] { who, outfit, part.Name }) WriteName(w, words);
            w.Write(materials.MeshOf(part.Mesh));
            if (part.Light.Count > 4 || part.Mesh.m_SubMeshes.Count != 1) throw Wrong($"{part.Name} is made of more than is known here");
            w.Write(part.Light.Count);
            for (int i = 0; i < 4; i++) w.Write(i < part.Light.Count ? materials.MaterialOfWorn(part.Light[i]) : 0);
            worn.Count++;
            Console.WriteLine($"  {who} wears {part.Name} in {outfit}, of {part.Light.Count} materials one over the other");
        }

        public byte[] Body()
        {
            var body = new MemoryStream();
            var w = new BinaryWriter(body);
            var with = materials.Counts;
            foreach (int count in new[] { keys.Count, colourKeys.Count, alphaKeys.Count, with.Textures, with.Meshes, with.Programs, with.Passes, with.Materials, nodes.Count, moves.Count, bursts.Count, sources.Count,
                         effects.Count, clips.Count, stays.Count, beginnings.Count, afterImages.Count, worn.Count, leftOut.Count }) w.Write(count);
            foreach (var part in new[] { keys, colourKeys, alphaKeys }) w.Write(part.Bytes);
            materials.Write(w);
            foreach (var part in new[] { nodes, moves, bursts, sources, effects, clips, stays, beginnings, afterImages, worn, leftOut }) w.Write(part.Bytes);
            Console.WriteLine($"  {effects.Count} effects of {sources.Count} sources begin {beginnings.Count} times, and after-images {afterImages.Count}; {with.Materials} materials, {with.Programs} programs, {with.Textures} textures, {with.Meshes} meshes; {leftOut.Count} things left out");
            return body.ToArray();
        }
    }

    // Of those that the tables name, what would be wrong as it is drawn here.
    static readonly Dictionary<string, string> effectsLeftOut = new()
    {
        ["Eff_Summer_Attack_ExQTE_Start_09_Glow"] = "It lays a picture of the figure over the figure, which the game draws elsewhere. Without that it would be a white square.",
    };

    // What the game's settings for a fight bring about by themselves, and is not done here.
    static readonly (string Setting, string What, string Why)[] settingsLeftOut =
    {
        ("SignatureWeapon", "Glow of the weapon", "The weapon made for them glows in a fight, with three small sparkles. Here it is as any other."),
        ("CatManager", "Wind about the figure", "In the second EX special attack, while the cat strikes. What it moves is not known."),
    };

    // And what is not of one effect or setting.
    static readonly Dictionary<string, List<(string What, string Why)>> alsoLeftOut = new()
    {
        ["Sunbringer"] = new()
        {
            ("Glow of the figure", "In some attacks and a dash she and her weapon get a glowing rim or outline in the game. Here they stay as they are."),
            ("The whole picture", "The game changes its colours in her fourth attack and blurs it outwards in a dash. Here it stays as it is."),
        },
    };

    // How the clip is called that a figure plays in each state of a fight.
    static Dictionary<string, string> PlaysIn(Figure figure, Bundles bundles)
    {
        var controller = ControllerOf(figure.InFight, bundles) ?? throw Wrong($"{figure.Name} has no controller in a fight");
        return PlaysIn(controller, bundles);
    }

    static Dictionary<string, string> PlaysIn(AnimatorController controller, Bundles bundles)
    {
        var found = new Dictionary<string, string>();
        foreach (var state in controller.m_Controller.m_StateMachineArray.SelectMany(m => m.m_StateConstantArray))
        {
            var node = state.m_BlendTreeConstantArray.SelectMany(x => x.m_NodeArray).FirstOrDefault(n => n.m_ClipID != uint.MaxValue);
            if (node != null && bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID])?.m_Name is { } name && name.Contains("_Ani_"))
                found.TryAdd(Named(controller, state.m_NameID), name);
        }
        return found;
    }

    // An outfit may have one of its own instead, which is called as that is, with the outfit behind the figure's name.
    static bool IsThatOrAnOutfits(string name, string clip) => name == clip || clip.IndexOf("_Ani_") is var at && name.StartsWith(clip[..at] + "_") && name.EndsWith(clip[at..]);

    // Beside the character's file. Without it the character is still whole.
    static int ExtractEffects(string wanted, string called, string character, List<Taken> forms, Bundles bundles)
    {
        if (!effectPlaces.TryGetValue(wanted, out var places) || !fights.ContainsKey(wanted)) return 0;
        try
        {
            Console.WriteLine("Effects");
            var writer = new EffectsWriter(bundles, places);
            // The states of a form that play the same clip as another of hers, and which of them is the first.
            var sharing = new Dictionary<(string Who, string State), bool>();
            foreach (var form in forms.Where(form => fights.ContainsKey(form.Wanted)))
            {
                var plays = PlaysIn(form.Figure, bundles);
                foreach (var same in fights[form.Wanted].Select(s => s.State).Where(plays.ContainsKey).GroupBy(s => plays[s]).Where(g => g.Count() > 1))
                    foreach (var state in same) sharing[(form.Called, state)] = state == same.First();
            }
            void BeginAll(string who, List<Start> starts, List<Images> images, Func<string, IEnumerable<string>> played)
            {
                foreach (var one in images) writer.Leave(who, one, played);
                writer.WithCamera.UnionWith(starts.Where(s => s.OnCamera).Select(s => s.Effect));
                foreach (var start in starts.Where(s => s.Form == "").OrderBy(s => s.State, StringComparer.Ordinal).ThenBy(s => s.Seconds))
                    if (effectsLeftOut.TryGetValue(start.Effect, out var why)) writer.LeaveOut(start.Effect, why);
                    else writer.Begin(who, sharing.TryGetValue((who, start.State), out bool first) ? start with { Alone = true, First = first } : start, played);
            }
            var settings = bundles.Read(places.Settings).SelectMany(f => f.Objects).OfType<TextAsset>().Select(t => t.m_Name).ToHashSet();
            var drives = fights.Where(f => forms.Any(form => form.Wanted == f.Key)).SelectMany(f => f.Value).Select(s => s.State).ToHashSet();
            foreach (var form in forms.Where(form => fights.ContainsKey(form.Wanted)))
            {
                foreach (var (outfit, figure) in form.Outfits.Select(o => (o.Name, o.Figure)).Prepend(("Default", form.Figure)))
                    foreach (var part in figure.Parts.Where(p => p.Light != null && OnlyInFight(p))) writer.Wear(form.Called, outfit, part);
                var states = fights[form.Wanted].Select(s => s.State).ToHashSet();
                var images = new List<Images>();
                var points = PointsOf(form.Figure, bundles);
                var plays = PlaysIn(form.Figure, bundles);
                IEnumerable<string> PlayedBy(Taken whom, string state) => plays.TryGetValue(state, out var clip) ? whom.Clips.Select(c => c.Name).Where(name => IsThatOrAnOutfits(name, clip)) : Array.Empty<string>();
                var others = forms.Where(f => f != form && formsInFights.ContainsKey(f.Wanted)).ToList();
                bool TakesPart(string whom, string state) => forms.First(f => f.Wanted == whom).Clips.Any(c => c.Name == plays.GetValueOrDefault(state) && c.Frames > 0);
                var starts = StartsOf(new(wanted, forms[0].Figure.Name, states, points) { Others = drives, Beside = others.ToDictionary(f => f.Wanted, f => PointsOf(f.Figure, bundles)), IsBeside = TakesPart },
                    places, bundles, writer.LeaveOut, images);
                foreach (var other in others)
                    BeginAll(other.Called, starts.Where(s => s.Form == other.Wanted).Select(s => s with { Form = "" }).ToList(), new(), state => PlayedBy(other, state));
                if (settings.Contains($"{wanted}_ThemeSpaceStartEffect")) starts.AddRange(AsSpaceOpens(wanted, states, places, bundles));
                starts.AddRange(BorneThrough(wanted, states, points, places, bundles, writer.LeaveOut));
                BeginAll(form.Called, starts, images, state => PlayedBy(form, state));
                if (!formsInFights.GetValueOrDefault(form.Wanted).IsThird) continue;
                // As she is called in, she goes by a controller of her own and its table.
                var alone = PlaysIn(ControllerOf(form.Figure.OwnInFight, bundles) ?? throw Wrong($"{form.Called} has no controller of her own"), bundles);
                var into = alone.Where(s => !s.Key.EndsWith("_Prepare") && (s.Key.Contains("SwitchIn_Attack_Ex") || s.Key.Contains("CoAttack"))).Where(s => calledIn.Any(c => s.Value == $"{form.Figure.Name}_Ani_{c.Clip}")).ToDictionary(s => s.Key, s => s.Value);
                var hers = StartsOf(new(form.Wanted, form.Figure.Name, into.Keys.ToHashSet(), points) { Others = alone.Keys.ToHashSet() }, places with { Effects = effectsCalledIn }, bundles, writer.LeaveOut, new());
                BeginAll(form.Called, hers, new(), state => into.TryGetValue(state, out var clip) ? new[] { clip } : Array.Empty<string>());
            }
            if (forms[0].Cat is { } cat)
            {
                var imagesOfCat = new List<Images>();
                var plays = CalledStates(wanted, cat, bundles);
                var ofCat = StartsOf(new(CatName, cat.Figure.Name, plays.Keys.ToHashSet(), PointsOf(cat.Figure, bundles), true), places, bundles, writer.LeaveOut, imagesOfCat);
                BeginAll(CatName, ofCat, imagesOfCat, state => plays.TryGetValue(state, out var clip) ? new[] { clip } : Array.Empty<string>());
            }
            foreach (var (what, why) in alsoLeftOut.GetValueOrDefault(wanted, new())) writer.LeaveOut(what, why);
            foreach (var (setting, what, why) in settingsLeftOut)
                if (settings.Contains($"{wanted}_{setting}")) writer.LeaveOut(what, why);
            var path = Path.ChangeExtension(character, ".effects");
            Replace(path, writer.Body(), "EFFECTS!", EffectsVersion);
            Console.WriteLine($"  {new FileInfo(path).Length / 1e6:F0} MB in {path}");
            return 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine($"The effects of {called} were not taken out of the game, and their file was not changed: {Reason(e)}");
            return 1;
        }
    }
}
