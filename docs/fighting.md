# How they attack and evade

She does it in combat alone, which **Tab** begins, and **Tab** or **Esc** ends. There the keys are the game's: the left mouse button attacks, **Shift** and the right button evade, **E** is her special attack
and **Q** her ultimate. What the game leaves to an enemy or a comrade has a key that stands for them: **8** her counter, **9** a heavy blow, **M** her chain attack. In town no key does any of it.
It is driving (`docs/driving.md`) with more clips: the states of her controller in a fight stand in her data file behind
those of town, with every crossing between them, and `src/driving.c` goes from one to the next in the same way.

## Where it is written

`tools/extract_character/Fighting.cs` has two lists and reads the rest from the controller:

- `movesInFight` and `fights`: which states there are, and what she does in each, for Sunna and for each of Sunbringer's forms. One more attack is its states, one line each.
- `keys`: which trigger of the controller a key of the viewer is, and what else is so while it is asked for (`Press` in `src/character.h`; the keys are in `src/act_keys.c`).

What the controller asks and nothing in the viewer brings about, such as a comrade, or a hit, is in `neverSo`: a crossing that needs it is left out. Only for Campus Lead a key stands for the hit (**8**, below).

## Town keys and combat keys

The game has a set of keys for town and one for a fight, and so has the viewer (`add_town_controls` and `add_combat_controls` in `src/viewer.c`); the buttons at the left edge show the one that is on. As combat begins the mouse is caught,
and she stands as in a fight; if she runs, she runs on, over 0.2 s into her stride of a fight. That number is ours: in the game nobody goes into a fight on their feet.

In combat dances, moods and faces have no key, as the game's keys need the letters; the list of all clips has them. Only **F6** and **F7**, for the dance of three (`docs/forms.md`), are there as well; while they perform to the song they stand as every day, and whatever has her fight ends it. **Space** and **C**, the game's keys for the next and the previous agent of the team, bring the next form and
the one before. So pause is on **P** there, and Sunna's cat on **T**.

## Which special attack, and when the counter

One key, **E**, does all three special attacks as in the game, and what she has at the time decides (`src/energy.c`):

| What comes | When |
|---|---|
| The second EX special attack | while it is open to her. It costs nothing |
| The first EX special attack | once she has the energy for it, and uses that up |
| The special attack | else |

The counter is in the game the button of the normal attack, right after an enemy's blow was evaded at the last moment. Here it is **8**, wherever a normal attack can begin.

**Her energy** stands over the buttons of the fight, and the button of **E** says what it would bring. Sunbringer's is called Sharpness in the game, and her forms share it. The numbers are the game's (`Energy.cs` says from which table or setting each is).
The tables give their columns no names: which of them hold the most there can be, what comes back in a second and what an attack earns was concluded by comparing all characters. The costs and the 60 are in settings that have names.
One number is written into `Energy.cs` by hand, as it was read from the setting `EnhanceControl`: frame 46, at which the held attack opens the second EX special attack.

| | Sunna | Sunbringer and her forms |
|---|---|---|
| The most there can be | 120 | 120 |
| As combat begins, and again 180 s later at the earliest | 60 | 60 |
| Comes back in a second, in combat | 1 | 1.5 |
| The first EX special attack is there from, and costs | 70 | 30 |
| The four normal attacks earn | 0.451, 1.896, 2.043, 4.192 | Sunbringer 0.901, 1.634, 2.101, 2.734; Lindverne 1.401, 1.6, 2.868, 5.233; Campus Lead's one 1.434 |
| The attack out of a run | 1.381 | 0.634; Lindverne 0.6 |
| The counter | 4.022 | 3; Lindverne 3.435 |
| The attack out of the dash, and the held one | | 2.267, 2.734 |
| The second EX special attack opens | as the first begins, for 30 s, once | at frame 46 of the held attack, once for Sunbringer and once for Lindverne |

There is no enemy, so each attack counts as landed. **E** in the first 0.6 s of Sunna's first EX special leads straight into the second, as holding the button does in the game.
If an enemy is close, the game plays another clip in place of the first EX special, in which she leaps back and not forwards. It never comes here, and is in the list of all clips.

## Sunbringer and her forms

One controller has all three in a fight. A number in it says who is there, and each state belongs to one of them (`formsInFights`). So each form's file has the states of that form, and the keys play the set of the
form that is there.

| | Normal attacks | Out of an evade or a run | Evades | More |
|---|---|---|---|---|
| Sunbringer | four; after the fourth comes the rush attack, and then the second again | the rush attack | forwards, backwards | the held attack; the dash, its attack, and an evade out of it |
| Lindverne | four; the fourth ends in a blast by itself, and lasts longer while the key to attack is pressed again and again | the rush attack | forwards, backwards | the held attack, which is Sunbringer's |
| Campus Lead | one, again and again | the same | forwards, backwards | the held attack, which is Sunbringer's; two parries, and who comes in after them |

**A crossing can lead into another form.** The dash is Sunbringer's alone, but an evade forwards of any form becomes it as frame 17 is passed if the key of the evade is held; so Lindverne's and Campus Lead's lead into
hers. An evade backwards of Lindverne's that is held becomes a run of Campus Lead's, and one of Campus Lead's becomes Sunbringer's rush attack. Such a crossing names a *way out*: the form and its state (`WayOut` in
`src/character.h`). The other form is there at once, where the first had got to, in the same outfit.

Held is **Shift** or the right mouse button. No fight has a sprint, so kept down **Shift** leads nowhere but where a held evade does.

### The key to attack held, and pressed again and again

- **Held**, it leads out of nearly every attack of all three into Sunbringer's `P2_Attack_Normal_Enhance`, the held attack: from the frame on that the controller has for each, such as frame 22 of her first or 36 of
  Lindverne's. Where she only stands the key begins an attack first, as in the game. After it she stands, and the key has to be pressed anew.
- Lindverne's third attack goes over into her fourth instead, that ends in its blast, and out of the blast it is the held attack. So do three more of her states: the second EX special attack and the second part of her ultimate
  as they end, and the blast of her assist follow-up.
- **Pressed again and again** in Lindverne's fourth attack, the key has it last from 72 up to 84 frames before the blast comes, and her assist follow-up from 60 up to 80. That counts for 0.25 s after each time: the game's own number.

A crossing says that of itself (`Only` in `src/character.h`). How long a key is down before it counts as held was not found in the game; here it is 0.25 s (`kHolds` in `src/driving.c`), so that a tap at the end of an attack still asks for the
next one.

### Campus Lead meets a blow

In the game a blow that hits her has her parry it, and Sunbringer strikes back. There is no enemy here, so **8** stands for the blow, wherever she is:

- **8**: a light blow: `P3_Parry_L`, its end, and Sunbringer's rush attack from frame 40 in all.
- **9**: a heavy one: `P3_Parry_H`, and the rush attack as frame 40 is passed.
- Either again before Sunbringer has taken over: it waits, and Sunbringer's counter comes out of her rush attack from frame 28 on.

**After it the assist follow-up**, from frame 10 of the light parry on and from frame 30 of the heavy one: the key to attack, or **E**, has whoever was there before Campus Lead come in for it: Lindverne
(`Attack_AssaultAid`, `Attack_AssaultAid_Explode`) or Sunbringer (`P2_Attack_AssaultAid`). In the controller of a fight nothing leads there out of these parries. It is in Campus Lead's own, by which she is a comrade: there the same clips (`Attack_ParryAid_L`, `Attack_ParryAid_H`) lead into it by the key of
the special attack, or by that to attack if the player has set it so, and whoever was there before comes in (`followUps` in `Fighting.cs`).
If nobody was there before Campus Lead, as when the viewer starts with her, the first of the other forms comes in. That is ours: in the game somebody always was.

**Moonlit** has clips of its own for all that Sunbringer does by these keys but the evade out of the dash. For Lindverne and Campus Lead the game has none, so theirs are the default outfit's.

### Their special attacks, counters, ultimates and chain attacks

The keys are Sunna's, **E** for the three special attacks (above), and play what the form who is there has. In the game most of these attacks are how one form takes over from another, so **after them another form is there**:

| Attack | Sunbringer | Lindverne, and Campus Lead too | Then there is |
|---|---|---|---|
| Special | `P2_SwitchTo_P1`: it strikes twice, at frames 17 and 34 | `P1_SwitchTo_P2`, which strikes at 11 and 31 | the other of the two |
| First EX special | `Attack_P2_SwitchTo_P1_01`; out of the fourth attack, the counter, the chain attack and the ultimate the stronger one (`_Enhance`), in which Campus Lead helps | `Attack_P1_SwitchTo_P2_01`, and the stronger one as well | the other of the two |
| Second EX special | `Attack_P2_SwitchTo_P1_02` | `Attack_P1_SwitchTo_P2_02`, which begins with a shot. In both all three land together as it ends | the other of the two |
| Counter, **8** | `P2_Attack_Counter_01` | `Attack_Counter_01`; Campus Lead meets a blow instead (above) | the same; after Campus Lead, Sunbringer |
| Ultimate, **Q** | `SwitchIn_Attack_Ex_Start`, `SwitchIn_Attack_Ex` | `SwitchIn_Attack_Ex_P2_Start`, `SwitchIn_Attack_Ex_P2` | the same; after Campus Lead, Lindverne |
| Chain attack, **M** | `SwitchIn_Attack` | `SwitchIn_Attack_P1`; Campus Lead has none | the same |

Held, an evade backwards of Sunbringer's becomes `P2_SwitchTo_P1` as frame 24 is passed. One of Lindverne's becomes Campus Lead's run: the game asks that first, and `P1_SwitchTo_P2` only if Campus Lead is out already.

**Who is seen beside her.** In the game all forms stand in one figure, and a clip moves the bones of two of them. Here each has her part of it in her own file, and the attack names who is there as well, by which clip and
until when: a *partner* (`Partner` in `src/character.h`). She begins where the other stands as the attack begins, and is played by the same time (`somebody.c`); so she is the same paused, slowed down and looked back at,
and what her clip begins hangs on her. A face that the owner picks meanwhile is hers too, if she has one of that name, and with **G** both look at the camera. Campus Lead is called in by a setting of the game into a controller of her own (`calledIn` in `Forms.cs`).

In the second EX special attack all three are there, and in the game the two others are figures in effects, with clips of their own. The tool takes them for partners too, who come in the midst of the attack: at which frame, by which clip and how far from the one who attacks is
in `inEffects` in `Forms.cs`. Out of Lindverne they are seen from frame 131 to 200, out of Sunbringer from 148 to 174.

**When each of them is seen.** The game's table hides one of them in some frames (`Zones.cs`). In others it has her dissolve through a grid of points, or come so: the table of effects says when that begins and ends, and a table of
changes of materials has the curve (`Fades.cs`). Both are in one track of each part, `TRACK_SEEN`: how much of it is there.

**Moonlit** has clips of its own for all of these of Sunbringer's, with Lindverne beside her in them. Lindverne has them for her own first EX special attack and chain attack; for her special attack, second EX special attack, counter and ultimate she plays the default outfit's, and so does Sunbringer beside her in the chain attack and as the ultimate begins.

## Her ultimate and her chain attack

**Q** begins the ultimate out of whatever else she does, and **M** can begin wherever **Q** can. Both begin as a cut. In the game the ultimate needs her full power, and the chain attack is played only as
she comes in for a comrade: here there is neither, so **M** pulls the trigger of the ultimate and leads elsewhere.

The ultimate has three parts, the chain attack two, and the controller has them follow one another. The first part of the ultimate is left for nothing: what is asked in it waits.

The cat in both is the one in her own model (`docs/the-cat.md`).

## The game's own camera

The first part of Sunna's ultimate, 2.9 s, is a **shot**: it is seen through a camera of the game's, which has a clip of its own. `tools/extract_character/Shots.cs` finds it by its name, which has that of the
state in it, and writes it into her clip as one more track (`TRACK_CAMERA`): where the camera is, how it is turned, and how much it sees, for each frame. One more shot needs nothing but its state in `fights`. Sunbringer's and Lindverne's ultimates have one over both of their parts, and Lindverne's second EX special attack over its first 105 frames: such a clip says for each frame
whether the game still looks through it, and whether all that is behind them is dark.

- **Where**: it counts from where she stood, and the way she faced, as the state began. The clip takes her further meanwhile; `src/shot.c` takes that off again.
- **When**: for as long as she is driven by such a clip. It goes by what she is doing alone, so it is the same paused, slowed down, stepped, and looked back at later. Out of the list of all clips the same clip is
  seen through the owner's camera, to look at her from all sides, on the stage that is chosen: what goes with the game's camera is not there then.
- **What is behind her**: the background of her ultimate, as large as that camera sees it, whichever stage is chosen. With the effects on it moves (docs/effects.md). There is no ground, and so neither its ring nor her shadow on it. Without the file of the
  background it is dark.
- **What the owner can do**: the camera cannot be moved in it. All other keys work.
- **Afterwards** the owner's camera is behind her at once, 15 degrees to one side and somewhat further off than **F4** has it, as the game's is. If she is made to do something else before its end, it is where it was.

## A key that is pressed too early

The game's data has no time for that, neither in its settings nor in hers. It has the triggers of the controller: one stays set until a crossing uses it.
So a press waits until the clip can be left for it. Of two the later counts.

## Her weapons

The game's files have them switched off in all her figures. Two things say when one is seen in a fight, and both have to:

- a table of the game's, `AnimatorZone`, with the frames of each state in which her hammer, her gun and her phone are drawn (`tools/extract_character/Zones.cs`);
- the size that the clip gives them, down to nothing while she does not hold them.

The same table takes something off her: the small hammer that hangs on her bag is gone for as long as she holds the big one. All that is the same in her three outfits, and holds
for a clip that is picked from the list too. A few clips are played by no state of the controller, such as an attack together with a comrade: there the size alone says it.
Outside of a fight her weapons are put away, though the clips of town leave them at full size.

Those clips also have them lying metres away from her. So where one clip goes over into another, a weapon that only one of the two shows is in her hand as that one has it, from the
first to the last, and only its size is mixed (`pose_weapon` in `src/pose.h`). One that both show goes over as she does.

Of Sunbringer's and her forms' weapons the table only says when one is gone, and they are drawn at all other times of a fight: Sunbringer's lance is not there in frames 38 to 100 of her fourth attack, in which an
effect has its place, and from frame 133 of her counter to frame 45 of its end.

The table goes by the state and not by the clip, and two states can play the same one. The held attack plays the clip of her fourth attack, but the table takes nothing off her there. So the lance is seen as
the clip moves it: she throws it at frame 39, it flies off some 16 m ahead of her, lies under the ground from about frame 55 on, and is back in her hand at about 112. A state can say of a part what its clip does not (`DrivenHead` in
`src/character.h`). Of all that they are driven by it is the only such case. Picked from the list of all clips, that clip is seen as in the fourth attack.
The flag on it is there as she rests, in the dash and as her attacks settle (docs/effects.md).

Her phone is drawn in the first part of her ultimate alone. The clips of her EX specials have it at full size, but under the ground.

## What she is doing

`playing_doing` in `src/playing.h` says it in one place, now or at a moment that is looked back at: which state she is in and by which clip, since when, at which frame she came into it and
at which she is, which key it answers, and which one waits. Two attacks of the same name one after the other differ in since when. A script's report has it in the line `state`. Her effects go by it: `docs/effects.md`.

## What differs from the game

- Her controllers of town and of a fight know nothing of one another. Here **Tab** has her go over from one into the other. Should she still be in a state of every day when a key of combat goes down, that does what it does in the
  state of a fight that is most like it (`MostLike` in `Fighting.cs`). A clip, a dance or a mood picked from the list in combat is played as it is; driven after it, she is as in a fight again.
- Where she attacks: in the game that is up to its code, and to the enemies. Here it is straight ahead, or the way the keys ask for in the first 0.3 s of each attack.
- In the game each trigger waits by itself, so that an attack and an evade can wait at once. Here only the last key pressed does.
- The 60 that Sunna has as combat begins is in the game only for a team that fits her; there is no team here, so it is as if there were one. Sunbringer's asks for none. What either has besides, before that, was not found; here it is nothing.
- The game's table says what an attack earns in all, not how much with each hit. Here each hit earns the same share. All count as landed, and nothing else that earns energy in the game is there: no enemy, no team, no discs or engines.
- The game's usual camera shakes, comes closer, goes back and sees more or less in most attacks, above all in the ultimate, the chain attack and the second EX special attack. Here only the shots
  are as the game has them: those of the ultimates, and the one with which Lindverne's second EX special attack begins. In Sunna's the game also changes colours and glow, darkens the edges, blurs what is far off, and has lamps that light her: none of that is built, nor what it does so in the others (docs/effects.md).
- Time slows down in the game after an evade at the last moment, and for the first half second of the chain attack. Neither is built.
- How far above her the owner's camera is after the shot, 10 degrees, is ours. That it is 15 degrees to one side and 1.3 times as far off is concluded from numbers of the game whose names cannot be read.
- What she earns for more power in the game changes some crossings. Here she has none of it.
- In a fight the camera goes up with her when she leaps, as soon as her head or her middle is a little higher than as she stands (in the third attack a
  few centimetres), and looks a moment ahead, so that her head stays in the picture. **F2** and **F3** stay close on her. How the game's camera does it is not known.
- The camera pays no heed to her weapons. Her hammer is as large as she is: where it swings past the camera, it fills the picture for a moment.

- The held attack is there at any time, and opens the second EX special attack each time. In the game it takes points that she earns as her blows land, and only without them does Lindverne's third attack go over into her fourth: here it always does.
- Campus Lead stays until something else takes over from her: **E**, **Q**, the key to attack held, an evade that is held, a parry, or **Space** and **C**. No time after which she goes was found in the game's data either.
- A key stands for the blow that she meets, **8** for a light one and **9** for a heavy one. In the game it is the enemy's.
- Whoever comes in for the assist follow-up comes from 4 m behind in the game; here she is there at once where Campus Lead was.
- The key of the special attack held is not built. Sunna's controller asks for it (`Bool_HoldAttackB`) in each of her four normal attacks, the rush attack, the counter, the chain attack and the second part of her ultimate, from the same
  frame on as for the key pressed, and in the first EX special attack, where it leads into the second. So in the game holding it brings the next special attack as soon as there can be one; here it has to be pressed each time. The key to attack
  held or pressed again and again she has nowhere in her controller, so there the key to attack misses nothing. Sunbringer's controller asks for the special attack held as well.
- The two figures in effects of the second EX special attack are drawn as the forms themselves are, and stand on the ground. In the game they flash in another colour for a moment as they come.
  Out of Sunbringer they are placed by where Lindverne is as the effect begins. Whether they go along with her after that is not known.
- Picked from the list of all clips, the four clips by which the two others come into that attack show her only for the part that is seen of it there. In the game that belongs to the effect, not to the clip.
- Sunbringer and Lindverne each have an ultimate. In the game Lindverne's comes first, and Sunbringer's once that has struck an enemy who staggers. Here each form plays her own. After Lindverne's the game also gives another second EX special attack than here, by a point that it changes: that is not built.
- The stronger of the first EX special attacks is there out of the states that the game's setting names, and at once. In the game it needs a share of what she has as well.
- Whoever has dissolved as another form takes over stays away until the attack is over. The game's table lets go of her again some frames later, when her clip moves her no more: there she would hang in the air (`Fades.cs`).
- The game's controller asks which of Lindverne's evades she attacks out of (`Int_CurEvadeIndex`). Here it is always the first (`Driving.cs`). By that controller the same attack follows either way.
- Lindverne's counter is mixed of two clips in the game, a short one and a longer one, by a number that its code sets (`Float_CounterBlend`). A setting of the game (`Sunbringer_BlendTreeControl`) sets another such number by how far the enemy is, from 7 m on; whether this one goes by that too is not known. Here the number stays 0, and she plays the short one alone.
- Bodies dissolve as the game has it in the attacks that show two forms. In an evade backwards or forwards of Sunbringer's and as she throws her lance it does so for a moment too: that is not built.
- The space that opens in both ultimates is dark here, with those effects of it that can be drawn. In the second part of Lindverne's the camera looks into it for over two seconds, away from all three of them: in the game it is full of blocks and walls there, and here nearly empty (docs/effects.md). None of them has a picture behind her as Sunna has.

## What needs an enemy or a team, and is not there

| What | Why |
|---|---|
| Campus Lead's block in the midst of her attack, and what she answers with | It begins only as a blow hits her in certain frames (`Trigger_P3LightGPSuccess`), and leads back into the same attack |
| The defensive assist, the evasive assist and the quick assist | They are how somebody comes in for a comrade as an enemy strikes. The viewer has one at a time. The parry itself is on **8** |
| The second ultimate right after the first, and from there straight into the second EX special attack | The second needs an enemy who staggers, and what it leads to needs the points that it brings |
| How she comes into a fight, and what she does after she has stood for long | The game's code calls for them as a fight begins and once nothing was asked for a while, not a key. Their clips are in the list of all clips |
| Being hit, thrown down and getting up | There is nobody to do it |

The controller has no sprint in a fight, and no way from the run back to the walk but by stopping. So **Shift** evades there and has nobody sprint; kept down it is an evade that is held (above), and **Ctrl** only as she sets off.
