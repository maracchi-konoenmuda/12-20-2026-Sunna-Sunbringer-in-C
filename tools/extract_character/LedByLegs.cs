// How what lies on her thighs goes in a dance that was carried over onto her: Sunbringer's short, tight skirt in Moonlit, and the belt over it.
//
// Her legs carry it. In the clips that the game made for Moonlit its animators lift each strip with the thigh, and also slide it up her hips and shorten it, by up to 10 cm: turned alone, as other
// skirts are, it would be cut by the top of a lifted thigh. So where the strips are at a moment of the dance is taken from all the moments of those clips at which her thighs are much the same.
// Tried on clips that were left out of it: it goes as far to and fro as the animators had it (9 degrees to 11 by hand as she walks, 19 to 19 as she runs), and is 4 degrees from their keys, where
// what only follows her and is pushed off the thighs is 13 and 24 off. How it lags, swings on and keeps out of her thighs comes on top of that (Following.cs).
using System;
using System.Collections.Generic;
using System.Linq;
using AnimeStudio;

static partial class ExtractCharacter
{
    const float legsAlike = .1f;  // radians: from the moment that is most like it, others count less and less, and those further off by a few of these not at all
    const float ledEvened = 2;    // frames over which it is evened out, as one moment gives way to another

    const float slides = .02f;    // metres for each radian: so far what her thighs push off beyond that also comes away from her at the waist, or its upper part would be cut by them

    // Where a bone is at each frame of the dance, by that.
    sealed record Led(Vector3[] Place, Quaternion[] Turn, Vector3[] Size);

    // For each of these bones, if there are keys for it in clips of her own; it is not there for the others. The dance is given by how her thighs are turned at each frame, and goes round after so many.
    static Dictionary<int, Led> LedByLegs(List<int> bones, List<Clip> own, Figure figure, int[] parents, int[] thighs, Quaternion[][] dance, int round)
    {
        bool Moves(Clip clip, int bone) => clip.Tracks.Any(t => t.Moves == 1 && t.Target == bone && t.Keys.Length > t.Numbers);
        var clips = own.Where(c => c.Frames > 1 && c.Made == null && thighs.All(i => c.Tracks.Any(t => t.Moves == 1 && t.Target == i))).ToList();
        bones = bones.Where(i => clips.Any(c => Moves(c, i))).ToList();
        if (bones.Count == 0) return new();

        static float[] Ways(Quaternion[] turns) => turns.SelectMany(q => Turned(q, new(-1, 0, 0)) is var way ? new[] { way.X, way.Y, way.Z } : null).ToArray();
        var moments = new List<(float[] Legs, Vector3[] Place, Quaternion[] Turn, Vector3[] Size)>();
        foreach (var clip in clips.Where(c => bones.All(i => Moves(c, i))))
        {
            var pose = new Posed(figure, parents);
            for (int f = 0; f < clip.Frames; f += 2)
            {
                pose.Take(clip, f);
                moments.Add((Ways(thighs.Select(i => pose.Turn[i]).ToArray()), bones.Select(i => pose.Place[i]).ToArray(), bones.Select(i => pose.Turn[i]).ToArray(), bones.Select(i => pose.Size[i]).ToArray()));
            }
        }
        if (moments.Count == 0) throw Wrong("no clip of hers moves all that lies on her thighs");

        var (places, turns, sizes) = (new Vector3[round][], new Quaternion[round][], new Vector3[round][]);
        for (int f = 0; f < round; f++)
        {
            var legs = Ways(dance[f]);
            var far = moments.Select(m => m.Legs.Zip(legs, (a, b) => (a - b) * (a - b)).Sum()).ToArray();
            float nearest = far.Min();
            (places[f], turns[f], sizes[f]) = Mean(Enumerable.Range(0, far.Length).Select(i => (moments[i].Place, moments[i].Turn, moments[i].Size, MathF.Exp(-(far[i] - nearest) / (2 * legsAlike * legsAlike)))));
        }
        int wide = (int)(2.7f * ledEvened);
        var evened = Enumerable.Range(0, dance.Length).Select(f => Mean(Enumerable.Range(-wide, 2 * wide + 1)
            .Select(k => ((f + k) % round + round) % round is var at ? (places[at], turns[at], sizes[at], MathF.Exp(-k * k / (2 * ledEvened * ledEvened))) : default))).ToArray();
        return bones.Select((bone, k) => (bone, k)).ToDictionary(x => x.bone, x => new Led(evened.Select(e => e.Place[x.k]).ToArray(), evened.Select(e => e.Turn[x.k]).ToArray(), evened.Select(e => e.Size[x.k]).ToArray()));
    }

    // Where one of these hangs at each frame, once it is known how all of them are turned. What is not led stays where it is.
    static Vector3[] PlacesOf(Hanging h, List<Hanging> all, Quaternion[][] turns)
    {
        if (h.Led == null) return new[] { h.Place };
        var pushed = h.With ?? h;
        int k = all.IndexOf(pushed);
        return h.Led.Place.Select((place, f) => place + pushed.Outwards * (slides * 2 * MathF.Acos(MathF.Min(MathF.Abs(Both(Back(pushed.Led.Turn[f]), turns[f][k]).W), 1)))).ToArray();
    }

    // The mean of several, by how much each counts.
    static (Vector3[] Place, Quaternion[] Turn, Vector3[] Size) Mean(IEnumerable<(Vector3[] Place, Quaternion[] Turn, Vector3[] Size, float Counts)> many)
    {
        Vector3[] place = null, size = null;
        Quaternion[] turn = null;
        float all = 0;
        foreach (var one in many.Where(x => x.Counts > 1e-6f))
        {
            place ??= new Vector3[one.Place.Length];
            size ??= new Vector3[one.Place.Length];
            turn ??= new Quaternion[one.Place.Length];
            all += one.Counts;
            for (int k = 0; k < place.Length; k++)
            {
                var (was, q) = (turn[k], one.Turn[k]);
                float counts = was.X * q.X + was.Y * q.Y + was.Z * q.Z + was.W * q.W < 0 ? -one.Counts : one.Counts;
                (place[k], size[k]) = (place[k] + one.Place[k] * one.Counts, size[k] + one.Size[k] * one.Counts);
                turn[k] = new(was.X + q.X * counts, was.Y + q.Y * counts, was.Z + q.Z * counts, was.W + q.W * counts);
            }
        }
        return (place.Select(p => p * (1 / all)).ToArray(), turn.Select(Unit).ToArray(), size.Select(s => s * (1 / all)).ToArray());
    }
}
