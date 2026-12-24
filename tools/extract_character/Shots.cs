// The game's own camera, for the clips that it has one for: such a clip moves the camera and nobody on the stage, and is called as the clip that they are in then,
// so that nothing else has to say which belongs to which. The game stands it where they stand and the way they face as that state begins.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using AnimeStudio;

static partial class ExtractCharacter
{
    const int CameraOfGame = 8, NumbersOfCamera = 9;  // TrackMoves in src/character.h

    static readonly uint seesSoMuch = Checksum(Encoding.UTF8.GetBytes("m_Lens.FieldOfView"));  // in degrees, from the lower to the upper edge

    // One of those, with the clip that they are in then, until which frame of it the game looks through it, and between which it has darkness for all that is behind them.
    sealed record Shot(string Clip, AnimationClip Camera, float Until, float DarkFrom, float DarkUntil);

    // Of what somebody does in a fight. The camera's clip is called as the one they are in; the rest is in the game's tables of what begins when.
    static List<Shot> ShotsOf(string wanted, Figure figure, Bundles bundles, Dictionary<(string Kind, string Name), List<string>> index)
    {
        var shots = new List<Shot>();
        if (!fights.TryGetValue(wanted, out var states) || !effectPlaces.TryGetValue(figure.Of.Wanted, out var places)) return shots;
        var controller = ControllerOf(figure.InFight, bundles) ?? throw Wrong("there is no controller of the figure in a fight");
        List<Table> Entries(string kind, string place, string state) => Odin.Read(Named<MonoBehaviour>(bundles, place, $"AnimatorEventPattern_{figure.Fighter}_{kind}")).List("patterns")
            .First(p => p.Text("name") == $"{figure.Of.Wanted}_{calledInTables.GetValueOrDefault(state, state)}").List("entries").ToList();
        foreach (var (state, _, _) in states)
        {
            var its = controller.m_Controller.m_StateMachineArray[0].m_StateConstantArray.First(s => Named(controller, s.m_NameID) == state);
            var node = its.m_BlendTreeConstantArray.SelectMany(t => t.m_NodeArray).First(n => n.m_ClipID != uint.MaxValue);
            var clip = bundles.Follow<AnimationClip>(controller, controller.m_AnimationClips[(int)node.m_ClipID]).m_Name;
            var name = clip.Replace("_Ani_", "_Cam_");
            if (!index.TryGetValue(("AnimationClip", name), out var found)) continue;
            // From the frame of the first until that of what ends it; to the end of the clip if that says so, or nothing does.
            (float From, float Until)? Between(List<Table> entries, Func<Table, bool> begins, Func<Table, bool> ends)
            {
                if (entries.FirstOrDefault(begins) is not { } first) return null;
                var last = entries.FirstOrDefault(ends);
                return (first.Number("frame"), last == null || last.On("maxFrame") ? float.MaxValue : last.Number("frame"));
            }
            if (Between(Entries("Battle", places.Fight, state), e => e.Kind.Contains("CameraShotEntry"), e => e.Kind.Contains("CameraShotEndEntry")) is not { } seen) throw Wrong($"nothing says when {name} is seen through");
            if (seen.From != 0) throw Wrong($"{name} begins in the midst of a clip");
            var dark = Between(Entries("Effect", places.Effects, state), e => e.Kind.Contains("BlackCurtainEntry") && e.On("Enable"), e => e.Kind.Contains("BlackCurtainEntry") && !e.On("Enable")) ?? (0, 0);
            shots.Add(new(clip, found.SelectMany(bundles.Read).SelectMany(f => f.Objects).OfType<AnimationClip>().First(c => c.m_Name == name), seen.Until, dark.From, dark.Until));
            Console.WriteLine($"  the game's camera goes with {state}{(seen.Until < float.MaxValue ? $" until frame {seen.Until}" : "")}, and it is dark {(dark.Until < float.MaxValue ? $"from frame {dark.From} to {dark.Until}" : "all the time")}");
        }
        return shots;
    }

    // Gives each of those clips the camera, frame by frame. Where the camera's own clip is longer or shorter, its first frames count, and its last one goes on.
    static void AddShots(List<Clip> clips, List<Shot> shots)
    {
        foreach (var shot in shots)
        {
            var (clip, camera) = (clips.Single(c => c.Name == shot.Clip && c.Frames > 0), shot.Camera);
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
                float at = frame / clip.Rate * FramesASecond + .001f;
                to[7] = at < shot.Until ? from[sees] * MathF.PI / 180 : 0;
                to[8] = at >= shot.DarkFrom && at < shot.DarkUntil ? 1 : 0;
            }
            clip.Tracks.Add(new Track(CameraOfGame, 0, NumbersOfCamera, keys));
        }
    }
}
