// The game's own camera, for the clips that it has one for: such a clip moves the camera and nobody on the stage, and is called as the state of the controller it goes
// with, so that nothing else has to say which belongs to which. The game stands it where they stand and the way they face as that state begins.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int CameraOfGame = 8, NumbersOfCamera = 8;  // TrackMoves in src/character.h

    static readonly uint seesSoMuch = Checksum(Encoding.UTF8.GetBytes("m_Lens.FieldOfView"));  // in degrees, from the lower to the upper edge

    // The clips of the camera for what somebody does in a fight, by the state.
    static Dictionary<string, AnimationClip> ShotsOf(string wanted, Figure figure, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var shots = new Dictionary<string, AnimationClip>();
        foreach (var (state, _, _) in attacks.GetValueOrDefault(wanted) ?? Array.Empty<(string, int, int)>())
        {
            var name = $"{figure.Name}_Cam_{state}";
            if (!index.TryGetValue(("AnimationClip", name), out var places)) continue;
            shots[state] = places.SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<AnimationClip>().First(c => c.m_Name == name);
        }
        return shots;
    }

    // Gives the clip of each of those states the camera, frame by frame. Where the camera's own clip is longer or shorter, its first frames count, and its last one goes on.
    static void AddShots(Figure figure, List<Clip> clips, Dictionary<string, AnimationClip> shots)
    {
        foreach (var (state, camera) in shots)
        {
            var clip = clips.Single(c => c.Name == $"{figure.Name}_Ani_{state}");
            var moved = camera.m_ClipBindingConstant.genericBindings;
            static int Numbers(GenericBinding b) => b.typeID != ClassIDType.Transform ? 1 : b.attribute == 2 ? 4 : 3;
            var (frames, values) = Unpack(camera, moved.Sum(Numbers));
            if (camera.m_SampleRate != clip.Rate) throw Wrong($"{camera.m_Name} has {camera.m_SampleRate} frames a second, and {clip.Name} {clip.Rate}");
            int At(Func<GenericBinding, bool> which) => moved.Count(which) == 1 ? moved.TakeWhile(b => !which(b)).Sum(Numbers) : throw Wrong($"{camera.m_Name} is not laid out as expected");
            int place = At(b => b.typeID == ClassIDType.Transform && b.attribute == 1), turn = At(b => b.typeID == ClassIDType.Transform && b.attribute == 2),
                sees = At(b => b.typeID == ClassIDType.MonoBehaviour && b.attribute == seesSoMuch), across = moved.Sum(Numbers);
            var keys = new float[clip.Frames * NumbersOfCamera];
            for (int frame = 0; frame < clip.Frames; frame++)
            {
                var from = values.AsSpan(Math.Min(frame, frames - 1) * across, across);
                var to = keys.AsSpan(frame * NumbersOfCamera, NumbersOfCamera);
                from.Slice(place, 3).CopyTo(to);
                from.Slice(turn, 4).CopyTo(to[3..]);
                to[7] = from[sees] * MathF.PI / 180;
            }
            clip.Tracks.Add(new Track(CameraOfGame, 0, NumbersOfCamera, keys));
        }
    }
}
