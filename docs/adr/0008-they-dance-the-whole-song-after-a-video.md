# They dance the whole of ReDreaming Angel, in part after a video

The dance of three (0007) covers 50 of the 191 seconds of the song. On 2026-12-24 the owner asked for all of it: the choreography is whole in a rehearsal video of three dancers. For some 115 seconds there
is no motion, neither Kei's nor the game's.

So those parts are to be read from the video and made anew, in pieces of about four bars that the owner judges one by one: backwards from where Kei's motion begins, forwards from where the game's clip
ends (#67). Where the choreography repeats itself, Kei's motion and the game's clip are used again. **It is a chosen difference from the game**, which has 12 seconds of this dance, for Sunna alone.

- **Much of it is inferred.** The video has one camera, and wide clothes: how far an arm reaches towards it, or what is hidden, cannot be seen for certain. With each piece the owner is told what was guessed.
- **It is worked out in vectors and matrices.** No pose detector and no model from elsewhere: so the owner wished it, until 0009 allowed them for a first guess.
- **Only the choreography is taken**, not how the dancers look. The video, its sound, the poses read from it and all that is made of them stay on the owner's computer, as Kei's motion does.

## Time goes by the song

Bar 1 begins at 0.1095 s, a bar is 1.5385 s, there are 124. Kei's motion begins at 48.111 s, 75 ms before beat 2 of bar 32, and is played as it was before. Times are kept in seconds and turned into frames
last, or they would drift from the beat.

**F6** begins with the song, though they only stand for its first 48 seconds until the pieces before that are there: the owner hears the whole, and **F7** begins at any part of it. Where the dance lies in the
song is in the file beside theirs and not in the viewer, as it begins earlier with each piece that is put in front.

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
