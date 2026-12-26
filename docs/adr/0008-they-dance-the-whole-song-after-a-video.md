# They dance the whole of ReDreaming Angel, in part after a video

**Changed by 0011** (2026-12-26): it is no longer made backwards from Kei's beginning, piece by piece, but as a rough cut of the whole first, read from the video from its beginning on.

The dance of three (0007) covers 50 of the 191 seconds of the song. On 2026-12-24 the owner asked for all of it: the choreography is whole in a rehearsal video of three dancers. For some 115 seconds there
is no motion, neither Kei's nor the game's.

So those parts are to be read from the video and made anew, in pieces of about four bars that the owner judges one by one: backwards from where Kei's motion begins, forwards from where the game's clip
ends (#67). Where the choreography repeats itself, Kei's motion and the game's clip are used again. **It is a chosen difference from the game**, which has 12 seconds of this dance, for Sunna alone.

- **Much of it is inferred.** The video has one camera, and wide clothes: how far an arm reaches towards it, or what is hidden, cannot be seen for certain. With each piece the owner is told what was guessed.
- **It is worked out in vectors and matrices.** No pose detector and no model from elsewhere: so the owner wished it at first. Since 0010 AI models read the video, and vectors and matrices carry over what they read.
- **Only the choreography is taken**, not how the dancers look. The video, its sound, the poses read from it and all that is made of them stay on the owner's computer, as Kei's motion does.

## Time goes by the song

Bar 1 begins at 0.1095 s, a bar is 1.5385 s, there are 124. Kei's motion begins at 48.111 s, 75 ms before beat 2 of bar 32, and is played as it was before. Times are kept in seconds and turned into frames
last, or they would drift from the beat.

**F6** begins with the song, though for its first 48 seconds they only stand, and for a little over two of those hand in hand, until the pieces before that are there: the owner hears the whole, and **F7** begins at any part of it. Where the dance lies in the
song is in the file beside theirs and not in the viewer, as it begins earlier with each piece that is put in front.

## Hand in hand

The first pose of our own (#73): in the video the three take one another's hands at beat 3 of bar 23, 34.7 s. `tools/hand_in_hand.py` finds where the hands meet for all three at once, on the bones of each form herself.

- **They stand 0.9 m from one another**, middle to middle, where in the dance they keep 1.15 m. Their arms reach no further with a bent elbow, as Sunbringer's shoulders are 33 cm higher than Campus Lead's.
- **The key pose is in no repository**: who stands where, which way arms and palms point, and who holds whose hand is read from `key poses.json` beside the movement files.
- **It is held until bar 25**, 37.0 s. In the video the hands go up after 0.35 s and all three bow; that comes with the piece it belongs to. The other two step forwards beside Campus Lead for it, and back after it.
- **Below the neck but for their arms each stands as in her own clip in town**, and breathes. The video has their feet together and their knees a little bent.
- **Ours, and not read from the video**: elbows bent by 18° or so and pointing back, fingers curled round the other's hand, and that each arm swings 14° out of the way as hands meet and part, or they would go through one another.

## What comes again

Two parts are danced again 56 bars later: from about 144 to 158.6 s, and drop 1 as drop 2. `tools/trio_dance.py` takes them frame by frame from the finished 50 seconds and joins all of it into one
movement file (`tools/stretches.py`). What is finished stays as it is; only what is new gives way at a join, in place and in speed. Until the pieces between are made, each form stands there by her own clip of the game.

- **Drop 2 begins further back**: by 0.73 m (Campus Lead), 0.41 m (Lindverne) and 0.70 m (Sunbringer), as the dancers do in the video. They go there in steps. In chorus 2 the dancers stand where they stood before,
  as far as that can be measured, to some 10 cm.
- **Drop 2 ends otherwise than in the video.** From about 182.4 s the dancers raise their hands and take one another's, without a turn. Kei's motion and the game's clip both turn round once there, as the video does only
  after drop 1. That turn is danced to its end, at 184.4 s, until the ending is made (#84). Then they step back to where the viewer has them stand.
- **Each stretch is worked out by itself for each form** (`Together.cs`), and kept. She begins it with her hair hanging still, as she stood before it.

## Considered

- **To begin with the first bar that is danced**, as with the 50 seconds alone: then the song would begin at another place with each new piece.
- **Standing as a part of the movement file** before the dance and after it: the viewer has the game's own clip for that. Between two parts it is in the file, as nothing is to leap where they meet.
