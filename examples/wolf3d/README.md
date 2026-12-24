# Example: Wolfenstein 3-D with DSP-X

A hack of the SNES release that uses the chip inside the wall renderer. It shows
what the chip is good for in a real game, and how much it is worth there.

**[Version 2](../wolf3d-v2/README.md) is faster and draws the same pictures.** This page stays the simpler one to learn from.

The original runs at about 15 frames per second (fps). This build runs at 25 to 27 in the
play tests below, with shaded walls, sprites, floor and ceiling. Rewritten 65816
code and a larger ROM take it from 15 to about 20. **The chip adds about 5 fps
on top** in the game's own demos. While you turn, the view also slides
between frames, so turning moves 60 times per second.

The game has its own chip program, [wolf.toml](wolf.toml), with only the six commands it
uses: 836 of 2048 instructions. It was first made for the shared DSP-5 program, and that
version can still be built. Both draw the same frames at the same speed.

## How the chip is used

### Why these commands

Drawing one frame has two parts: working out *what* goes in each screen column, and
copying the texture there. The chip cannot reach video memory or the ROM, so it can only
help with the first part. That part is full of multiplications, divisions and
arctangents, which the 65816 does slowly.

What matters most is how much work goes over with each request. The first version sent
one arctangent at a time and gained under 1 fps, because the SNES waited for every
answer. Handing over a whole wall gains about 5.

| Command | Sent | Read back | Replaces |
| --- | --- | --- | --- |
| `IDENT` `$00` | nothing more | signature, ID | - |
| `CAPS` `$0C` | nothing more | highest command | - |
| `SET_VIEW` `$0D` | 10 words, once per frame | 1 word | - |
| `ANGLES` `$0E` | 4 words: both ends of a wall or box | 2 angles | two software arctangents |
| `WALL` `$0F` | 5 words: angle, distance, texture offset, first column, count | 2 words for each column: texture position, half height | a multiplication and a division for each column |
| `SPRITE` `$10` | 3 words: x, y, width | 1 word if it is out of view, else 4: height, first and last column, step | a rotation, a perspective divide, and the scaling steps |

### One frame, step by step

1. **View.** The game sends `SET_VIEW`: where the eye is, the angle, the focal length, the
   middle column, the wall height scale, how far sprites are pulled forward, the number of
   columns, and the sine and cosine. It reads one word back, so it knows the chip is done.
2. **Walls to visit.** The map is a tree of boxes. For each box and wall that might be
   seen, the game sends two corner points to `ANGLES`. The two angles give the first and
   last screen column. If those columns are already covered, the wall or the whole branch
   is skipped.
3. **Wall columns.** For each piece of wall that shows, the game sends one `WALL`. Then,
   for each column, it reads the texture position and the height, and draws that column.
   **While the SNES draws, the chip works out the next column**, so its answer is usually
   waiting. This overlap is where most of the gain comes from.
4. **Things and enemies.** Each one goes to `SPRITE`. If the first word is 0 it is out of
   view and the game moves on. Otherwise it reads three more words and draws the sprite,
   cut off by the wall heights from step 3.

An average demo frame uses about 190 angles, wall columns and sprites. The chip is in use
for 25 to 28% of the time.

### Timing at the port

Each word goes over as one 16-bit load or store, after checking RQM in the high byte of
the status register. The game waits for the chip for only about **1.1% of the time**. So a
faster chip would hardly help here. Sending less, or handing over more, would.

### Choosing the right arithmetic

- `SPRITE` has to put a sprite on exactly the columns the original would. The game aims
  with those columns, so a more accurate answer made the recorded demos go wrong.
- One engine does all the angles in a frame. Splitting them between chip and CPU was
  slower: two walls that share a corner then got slightly different angles, and the
  renderer could no longer tell that nothing was visible between them.
- Enemy logic keeps the game's own arctangent, so play does not change.

### If something goes wrong

At boot only this program's own signature and ID turn the chip on (`$00D5` then `$0100` in
the DSP-5 version). `CAPS` then says whether the wall and sprite commands are there. With the
first DSP-5 program, which has no `CAPS`, the game uses only `ATAN2` (`$04`).

Every wait has a limit of 16,384 polls. If the chip stops answering, the game sends nothing
more and the 65816 carries on in the same frame. It is slower, but fully playable.

## 60 Hz turning

A true 60 fps is out of reach: copying one frame to video memory takes about a fifth of
a screen refresh, and drawing it takes more than a whole one. Turning can still
move on every refresh, because a small turn is almost a sideways shift.

While the player turns, each frame is drawn 8 columns wider on the side coming into
view. `SET_VIEW` takes the centre and the number of columns, so the chip needs no new
command for this. On each refresh without a new frame, the SNES scrolls the last one by
the angle turned since. HDMA keeps the status bar still.

The slid frames are very slightly off in perspective until the next real one. Walking,
enemies and doors do not move at 60. The slide is off in the demos and the benchmark, and
it needs `SET_VIEW`: without the chip, or with the first program, the game
does not slide.

## What it does not do

The chip does not draw, shade, scale, play sound, or run the enemies. The shading
is ordinary SNES work: darker copies of the textures in ROM, and HDMA for the floor
and ceiling. Many wall columns are stored ready scaled and shaded, and the SNES copies
them with DMA. Consoles with CPU revision 1 skip that part, because DMA next to HDMA
can crash them. Enemy logic keeps the game's own arctangent, so play is unchanged.

## Measured

Mesen 2.1.1, the game's two built-in demos, same ROM with and without the chip:

| | This program | First program, `ATAN2` only | CPU only |
| --- | --- | --- | --- |
| Demo 1, average fps | 26.4 | 21.4 | 20.6 |
| Demo 2, average fps | 23.0 | 18.9 | 18.2 |
| Demo 1, slowest second | 22.3 | 18.1 | 17.1 |
| Demo 2, slowest second | 16.5 | 13.8 | 13.1 |

Live play, same inputs, frames per second:

| | Original game | This program | CPU only |
| --- | --- | --- | --- |
| Turning on the spot | 15.0 | 25.4, sliding at 60 | 20.3 |
| Door, gunfight, strafing | 14.8 | 24.8, sliding at 60 in turns | 20.1 |
| Standing in a heavy view | 15.0 | 27.3 | 20.1 |

In light scenes the view and the player's own movement go up to 30 fps.
Enemies, doors and timers stay at the original 15 updates per second.

## The benchmark

Choose **Benchmark** in the main menu. It takes about three minutes and needs no input:

1. It asks for the chip's ID 1,024 times and counts wrong answers.
2. It plays both built-in demos, each with the chip and then on the CPU alone, with no frame
   limit.
3. It plays demo 1 once more with the chip and compares 184 finished frames, one by one,
   with the ones from the emulator. The frames do not depend on timing: 734 of them stayed the
   same when the chip's answers were delayed at random. So any difference on a console is
   a wrong answer from the chip.

The results page stays on the screen, and everything is written to the save RAM. Read it
with [bench/read_save.py](../../bench/read_save.py). Normal play is unchanged: the same 734
frames match the build without the save.

## What you can reuse

- `SET_VIEW`, `ANGLES` and `WALL` fit any view made of flat upright walls: mazes, dungeon
  crawlers, a road with walls. They know nothing about this game's data.
- For sprites use `BILLBOARD` (`$11`), not `SPRITE`. It is the accurate, general one.
- The pattern matters more than the commands: one request, many answers, and the chip
  works on the next answer while you use the last one.

The hack has a **Benchmark** line at the end of the main menu. It plays both demos
with the chip and then without it, and shows fps, CPU load, memory and DSP use.

Not tested: a real console, most boss fights, and the ending.

## Build it

You need your own copy of the original US ROM (1,048,576 bytes, or with a 512-byte copier
header). No ROM, artwork or finished game is stored here, so do not ask for one.

```
python make_wolf3d.py "your rom.sfc"
```

That writes `DSPXWOLF.sfc`, `DSPXWOLF.BIN`, and `DSPXWOLF (Mesen).sfc` to `build/dspx`. The script computes the shaded and enlarged textures and the ready-made wall columns
from your ROM, applies
`wolf3d-dsp5.bps`, and checks the result. The BPS only works through the script; an
ordinary patcher will refuse your ROM.

For the version that uses the shared DSP-5 program, name the output. For Mesen, run
`python build.py` at the top of this repository first:

```
python make_wolf3d.py "your rom.sfc" "DSP5 Wolfenstein.sfc"
python make_wolf3d.py "your rom.sfc" "Wolfenstein Mesen.sfc" --mesen ../../build/dsp5.bin
```

For a Super EverDrive X6, never use a Mesen file. The chip is used only if the card's
menu loads the program; see `docs/card.md`. Otherwise the game uses the CPU.

Some wall edges and textures sit about a column apart with and without the chip.

The story text is restored to name the Third Reich and Hitler, as in the PC version.
