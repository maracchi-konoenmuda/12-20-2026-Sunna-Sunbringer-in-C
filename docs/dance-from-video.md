# The dance of three from the rehearsal video

How a part of the video becomes the dance of Eldreda, Lindverne and Dracaene. Why it is done so is in `docs/adr/0010` and `0011`.
The steps are in `tools/dance_from_video/`; each says at its top how it is started. `whole_song.py` holds what they share: the folders, the parts of the video, and the gaps of the film they fill.

The video, the song, the AI models and all that is made of them stay in `build/` and `pictures/` on the owner's computer.

## The steps

1. **Read a part**: `read_part.py PART`. Pictures, then outlines (`outlines.py`), bodies (`read_body.py`) and joints (`joints_of_body.py`). Look at `who.jpg` of the part: nobody may be taken for another.
2. **Lay a gap in**: `lay_in.py GAP`. The reading is carried over onto the figures (`carry_over.py`), and each shoe set on its own sole (`shoes_on_floor.py`).
   Then `whole_song.py` writes of which stretches the film is joined. `sticks.py` shows the movement beside the video before anything is worked out.
3. **Work it out**: `figures.py work STRETCH ...`, then `figures.py join ...`, which puts the stretches together with faces (`faces.py`) and seams (`seams.py`).
4. **Take the arms out of the clothes**: `clothes.py`, then `arms_give_way.py`; then steps 2 and 3 again for that stretch, for the clothes move otherwise with other arms.
5. **Check it**: `check.py FROM TO`, in seconds of the song. Then look at it with `beside_video.py`, for the check sees only what can be measured.

A rough cut leaves out step 4.

## Where the limits of the check come from

| Check | Limit | From |
|---|---|---|
| arms in clothes or body | 3 cm | the clips that the game has for the three |
| soles in the floor | 1 cm | the game's clips |
| steps along the floor | 70 % of the way | the game's own dance has one at 69 % |
| feet that slide further than the dancer's | 10 cm | Dracaene's went 24 cm further in the tenth try, where the owner saw it, and 5 at most since |
| heads that go to and fro | 1.5 cm in a second | told the ninth try, in which they swayed, from all others |
| shoulders under a raised arm | 16 degrees too low | they were 17 to 21 too low in the tenth try, where the owner missed them |
| room between two | 70 cm | told the eleventh try, in which an elbow had to give way, from the twelfth |
| hair, cape or skirt that jumps | 50 degrees in a frame | the most in the twelfth try was 49 |

The twelfth try, which the owner found good, is still over two of them: Lindverne's feet slide 14 and 18 cm between 37.2 and 40.5 s, and two shoulders are 17 degrees too low at 48.0 s.

A dancer hidden behind another is not read but guessed. There the two checks that go by the dancers do not look, and say so: look there yourself.
