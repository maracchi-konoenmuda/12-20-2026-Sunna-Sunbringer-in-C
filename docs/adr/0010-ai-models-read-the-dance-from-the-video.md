# AI models read the dance from the video

The parts of the dance of three that nobody has a motion for (0008) are taken from the dancers in the video themselves: AI models from elsewhere read how each of them moves in all 60 pictures of a second, and that is carried
over onto the forms as Kei's motion is. On 2026-12-26 the owner asked for this, after six tries at build 1 (#74) with movement of our own between key poses, and said of the first one made so: "now it's so much more smoother".

This takes the place of what 0008 and 0009 had: no pose detector, then one for a first guess only.

## Why not key poses

A key pose is right on its beat, but the way to the next one was ours. In the sixth try, in bars 29 to 32, the feet of the three stood still for 43 to 64% of the time, and then went at up to 5 m/s. Read from the
video they stand still for 10 to 38% of it, in Kei's chorus for 26 to 34%, and for the same speed the movement jolts less than Kei's does.

## Who decides what now

1. **The video**: where in the music, how the whole body goes, which foot stands, how the three differ from one another. Not only the key poses, but the way between them.
2. **What a form can do**: her joint ranges, her lengths and her clothes. Elbows and knees bend one way, a planted foot does not slide, an arm stays out of a skirt.
3. **We ourselves**, only for what the video does not show or what is lost on the way. The owner is told of it each time.

Key poses and motion profiles (0009) stay for that third part, and the profiles for judging the rest.

## What reads what

| Model | Reads |
|---|---|
| SAM 3.1 (Meta) | which part of each picture is which dancer, also as they cross. The rough cut was still read with SAM 2.1 (0011) |
| GEM-X (NVIDIA) | how a dancer's whole body is posed, in space, with the pictures before and after it taken into account |
| Depth Anything V2 | how far away each point is: only to check the distances |

- **One dancer at a time**, with the other two painted out, and three times: as filmed, mirrored, and with a wider crop. The three readings are made one, as what only one of them has wrong counts for less then.
- **The studio's floor and lens** say how far away a dancer stands. A reading by one camera is least sure of that, so it is evened out more than the rest.
- **Where a dancer is hidden** behind another the models guess. That is laid over the video first: often it is right, also where little of them is seen. Only where it is wrong is it thrown away, and bridged from before to after.
  A bridge has no steps in it, so whoever goes anywhere during one slides.
- **Which foot stands from when until when** is looked up in the pictures wherever somebody changes places. There the ball of the foot is pinned.
- **Every reading is laid over the video** and looked at before a form wears it, and then the knees and hips of the form are compared with the dancer's.

## What stays ours

- Where they stand on the stage, and that nobody comes too near to another.
- Fingers, eyes and faces, which the video hardly shows.
- What gets too small: of a small move, such as a shoulder that lifts by a centimetre, about half is lost. How the body answers a leap or a landing is made larger again, in the dancer's own time,
  but only up and down and in nodding. In turning and to the sides a form stays as steady as the dancer: the owner turned down a try in which both were larger, as all three swayed.
- The first and last frames of a piece, in which it goes over into what is finished. That stays as it is.

## What stays on the owner's computer

The models run there, and nothing of the video is sent anywhere. The models, the readings and all that is made of them go into no repository, as before with the video, the song and Kei's motion. Each model has a licence of its own.

## Considered

- **Joints marked by hand on each beat** (`tools/mark_joints.py`, `tools/poses.py`): what lies between two beats is not in them, and that is where the stiffness came from. They stay for where the models fail.
- **Phrases of the game's dances and of Kei's, joined**: the owner saw at once that it was a remix.
- **SAM 3D Body**: its files are given out only on request.
- **A model that keeps arms out of clothes**: there is none on Hugging Face that fits game figures (looked for on 2026-12-26). It is worked out from the clothes themselves.
