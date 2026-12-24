// Reads those of the game's objects that AnimeStudio does not: by a layout, which names what is in them one after the other. A layout is words:
//     f a number, i a whole one, s a short one, n one of a byte, b a switch, t a text, r what it refers to, | up to the next multiple of 4 bytes;
//     C a number that changes, K a curve alone, G a colour that changes, S how it does so along a line alone;
//     f3 three of them, f:length one that is asked for by that name, All[ ... ] a list.
// The game has some things in two layouts: a word with + before it is only in the newer one, with - only in the older one.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;

static partial class ExtractCharacter
{
    // ---- What changes ----

    sealed record Key(float At, float Value, float Before, float After, int Weighs, float WeightBefore, float WeightAfter);

    // By is ChangesBy in src/effects_file.h, which has Unity's numbers.
    sealed record Changing(int By, float Most, float Least, Key[] High, Key[] Low)
    {
        public static Changing Always(float x) => new(0, x, x, Array.Empty<Key>(), Array.Empty<Key>());
        public bool Is(float x) => By switch
        {
            0 => Most == x, 3 => Most == x && Least == x,
            1 => High.All(k => k.Value * Most == x), _ => High.Concat(Low).All(k => k.Value * Most == x),
        };
    }

    sealed record Shades(int Kind, float[][] Colours, float[][] Alphas);  // the time and what it is then
    sealed record Tint(int By, float[] From, float[] To, Shades High, Shades Low);

    // ---- The bytes ----

    sealed class Raw
    {
        readonly byte[] bytes;
        public int At;
        public Raw(byte[] bytes) => this.bytes = bytes;
        public bool Ends => At == bytes.Length;

        int Go(int count) => (At += count) <= bytes.Length && count >= 0 ? At - count : throw Wrong("it ends too early");
        public byte Byte() => bytes[Go(1)];
        public short Short() => BitConverter.ToInt16(bytes, Go(2));
        public int Whole() => BitConverter.ToInt32(bytes, Go(4));
        public long Long() => BitConverter.ToInt64(bytes, Go(8));
        public float Number() => BitConverter.ToSingle(bytes, Go(4));
        public byte[] Some(int count) => bytes.AsSpan(Go(count), count).ToArray();
        public void Align() => At = At + 3 & ~3;
        public (int File, long Number) Reference() => (Whole(), Long());
        public float[] Numbers(int count) => Enumerable.Range(0, count).Select(_ => Number()).ToArray();
        public int Count() => Whole() is >= 0 and < 10000000 and var count ? count : throw Wrong("a list in it has no length that can be");

        public string Text()
        {
            var text = Encoding.UTF8.GetString(Some(Count()));
            Align();
            return text;
        }

        public Key[] Curve()
        {
            var keys = new Key[Count()];
            for (int i = 0; i < keys.Length; i++) keys[i] = new(Number(), Number(), Number(), Number(), Whole(), Number(), Number());
            Go(12);  // what it does before and after its keys: here it stays as it is there
            return keys;
        }

        public Changing Changes()
        {
            int by = Whole() & 0xffff;
            var (most, least, high, low) = (Number(), Number(), Curve(), Curve());
            // Between two curves both are as many times as large. The lesser number then means nothing.
            return by is >= 0 and <= 3 ? new(by, most, by == 3 ? least : most, by is 1 or 2 ? high : Array.Empty<Key>(), by == 2 ? low : Array.Empty<Key>()) : throw Wrong("a number in it changes in no way that is known");
        }

        public Shades Gradient()
        {
            var colours = Enumerable.Range(0, 8).Select(_ => Numbers(4)).ToArray();
            var times = Enumerable.Range(0, 16).Select(_ => (ushort)Short() / 65535f).ToArray();
            int kind = Whole(), many = Byte(), alphas = Byte();
            Align();
            if (kind is < 0 or > 2 || many > 8 || alphas > 8) throw Wrong("a colour in it changes in no way that is known");
            return new(kind, colours.Take(many).Select((c, i) => new[] { times[i], c[0], c[1], c[2] }).ToArray(), colours.Take(alphas).Select((c, i) => new[] { times[8 + i], c[3] }).ToArray());
        }

        public Tint Tints()
        {
            int by = Whole() & 0xffff;
            var (least, most, high, low) = (Numbers(4), Numbers(4), Gradient(), Gradient());
            return by is >= 0 and <= 4 ? new(by, by == 0 ? most : least, most, high, low) : throw Wrong("a colour in it changes in no way that is known");
        }
    }

    // ---- By a layout ----

    sealed class Held
    {
        readonly Dictionary<string, object> named = new();

        // Whole: nothing may be left behind it, so that what is laid out otherwise is told and not misread.
        public static Held Read(byte[] bytes, string layout, bool newer = true, bool whole = true)
        {
            var raw = new Raw(bytes);
            var held = Read(raw, layout.Split(default(char[]), StringSplitOptions.RemoveEmptyEntries), newer);
            return !whole || raw.Ends ? held : throw Wrong("it is not laid out as expected");
        }

        static Held Read(Raw raw, string[] layout, bool newer)
        {
            var held = new Held();
            for (int i = 0; i < layout.Length; i++)
            {
                var word = layout[i];
                if (word == "|") { raw.Align(); continue; }
                bool skipped = word[0] == (newer ? '-' : '+');
                if (word[0] is '-' or '+') word = word[1..];
                if (word.EndsWith('['))
                {
                    int ends = Array.IndexOf(layout, "]", i);
                    var each = layout[(i + 1)..ends];
                    if (!skipped) { held.named[word[..^1]] = Enumerable.Range(0, raw.Count()).Select(_ => Read(raw, each, newer)).ToArray(); raw.Align(); }
                    i = ends;
                    continue;
                }
                if (skipped) continue;
                var (kind, name) = word.IndexOf(':') is > 0 and var colon ? (word[..colon], word[(colon + 1)..]) : (word, null);
                int many = kind.Length > 1 ? int.Parse(kind[1..]) : 1;
                var read = Enumerable.Range(0, many).Select(_ => One(raw, kind[0], name)).ToArray();
                if (name != null) held.named[name] = many == 1 ? read[0] : read.Cast<float>().ToArray();
            }
            return held;
        }

        static object One(Raw raw, char kind, string name) => kind switch
        {
            'f' => raw.Number(), 'i' => raw.Whole(), 's' => (int)raw.Short(), 'n' => (int)raw.Byte(), 't' => raw.Text(), 'r' => raw.Reference(),
            'b' => raw.Byte() is var x && (x <= 1 || name == null) ? (int)x : throw Wrong($"{name} is neither on nor off"),
            'C' => raw.Changes(), 'K' => raw.Curve(), 'G' => raw.Tints(), 'S' => raw.Gradient(),
            _ => throw new ArgumentException($"no such word in a layout: {kind}"),
        };

        public float Number(string name) => (float)named[name];
        public float[] Numbers(string name) => (float[])named[name];
        public int Whole(string name) => (int)named[name];
        public bool On(string name) => (int)named[name] != 0;
        public string Text(string name) => (string)named[name];
        public (int File, long Number) Reference(string name) => ((int, long))named[name];
        public Changing Changes(string name) => (Changing)named[name];
        public Key[] Curve(string name) => (Key[])named[name];
        public Tint Tint(string name) => (Tint)named[name];
        public Shades Shades(string name) => (Shades)named[name];
        public Held[] List(string name) => (Held[])named[name];
    }

    // ---- The layouts ----

    // A particle system and how it is drawn, as this version of Unity and the game have them.
    const string SystemLayout = @"
        r i2 +f2 f:seconds f:speed i2 i +i f2 b:loops b:begun_before b4 | C:after i:where r i:scaled i
        b | C:lasts C:goes G:colour C:size C:size_y C:size_z C:turn_x C:turn_y C:turn f:turned_both_ways i:most b:sized_apart b:turned_apart | C:falls
        b:Shape | i:shape f:angle f:length f3 f:thick f f3:shape_place f3:shape_turned f3:shape_scale i2 f i f C r5 b2 b:shape_aligned | r i f i b3 |
            f3:astray f:radius i:along f:along_steps C:along_speed f:arc i:round f:round_steps C:round_speed
        b:Many | C:a_second C:a_metre i -f4 Bursts[ f:at C:count i:times f:every f:likely ] +i2 +f4 +i
        b:Size | C:grows C:grows_y C:grows_z b:grows_apart |
        b:Turns | C:turns_x C:turns_y C:turns b:turns_apart |
        b:Fades | G:fades
        b:Sheet | i:sheet_of i:sheet_by f:pictures_a_second C:picture C:first_picture f2 i:across i:down i:rows i f:rounds i i:row_by Sprites[ r ] f:flip_u f:flip_v
        b:Pushed | C:push C:push_y C:push_z C:orbit C:orbit_y C:orbit_z C:middle_x C:middle_y C:middle_z C:away C:times b:pushed_on_stage |
        b:Carried | i:carried_how C:carried
        b:Force | C:force_x C:force_y C:force_z b2 |
        b:Wind | C i2 Winds[ r ]
        b:Slowed | C3 C:fastest b:slowed_apart b:slowed_on_stage b2 | f:damp C:drag
        b:Noise | C:noise C2 b:noise_apart | f:often b:noise_damped | i:octaves f:octave_weaker f:octave_finer i C:noise_flows C3 b:noise_mapped |
            C:noise_moves C:noise_turns C:noise_sizes
        b:Size_by_speed | C3 f2 b |
        b:Turns_by_speed | C3 b | f2
        b:Fades_by_speed | G f2
        b:Strikes | i2 f b3 | r6 C3 f3 i3 f b3 |
        b:Triggers | r6 i4 f
        b:Children | Borne[ r:borne i2 f ]
        b:Lamps | f +f r b4 | C2 i
        b:Ribbon | i:ribbon_of f:ribbon_share C:ribbon f:ribbon_least i:ribbon_painted i f b:ribbon_on_stage b:ribbon_dies b:ribbon_as_wide b:ribbon_by_size
            b:ribbon_coloured b2 b:ribbon_fixed | G:ribbon_fades C:ribbon_width G:ribbon_colour
        b:Extra | i:extra_0 i:many_0 G:extra_colour_0 C:extra_0_0 C:extra_0_1 C:extra_0_2 C:extra_0_3
            i:extra_1 i:many_1 G:extra_colour_1 C:extra_1_0 C:extra_1_1 C:extra_1_2 C:extra_1_3
        i14 f2 i";

    const string DrawnLayout = @"
        r b:on b8 | i2 s2 f8 Materials[ r:it ] s2 r3 i s s:order b3 | i s:drawn s:sorted s2 f:least_seen f:most_seen f f:by_speed f:by_length f:further f2
        i:faces f3:pivot f3:flipped b:own_streams b b:as_light b:rolls | i3 Streams[ n:it ] r:mesh_0 r:mesh_1 r:mesh_2 r:mesh_3 i i3 +i10";

    // Plays clips of Unity's old kind.
    const string PlayerLayout = "r b:on | r:clip Clips[ r ] i b:by_itself b | i";

    const string MaterialLayout = "t r:shader t:keywords i b2 | i:queue Tags[ t2 ] Off[ t:it ]";

    // The game's own scripts. All begin alike.
    const string ScriptLayout = "r b:on | r t";
    const string GoesWithLayout = ScriptLayout + " i:place i:turn i:size";
    const string FadeLayout = ScriptLayout + " i i:comes K:coming f:come_seconds i i:goes K:going f:go_seconds";
    const string LastsLayout = ScriptLayout + " i f:seconds";
}
