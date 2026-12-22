# Example: Wolfenstein 3-D with DSP-X

A hack of the SNES release that uses the chip inside the wall renderer. It shows
what the chip is good for in a real game, and how much it is worth there.

The original draws about 15 pictures a second. This build draws 25 to 27 in the
play tests below, with shaded walls, sprites, floor and ceiling. Rewritten 65816
code and a larger ROM take it from 15 to about 20. **The chip adds about 5 pictures
a second on top** in the game's own demos. While you turn, the view also slides
between pictures, so turning moves at 60 a second.

The game has its own chip program, [wolf.toml](wolf.toml), with only the six commands it
uses: 836 of 2048 instructions. It was first made for the shared DSP-5 program, and that
version can still be built. Both draw the same pictures at the same speed.

## What the chip does here

1. At boot the game sends `IDENT` (`$00`). Only its own signature and ID turn the chip
   on (`$00D5` then `$0100` in the DSP-5 version). Then `CAPS` (`$0C`) tells it whether the wall and sprite commands are there.
2. Once a picture it sends `SET_VIEW` (`$0D`).
3. For each wall, and for each part of the map that might be skipped, it sends both
   ends to `ANGLES` (`$0E`). The two angles give the screen columns.
4. For each visible run of a wall it sends one `WALL` (`$0F`), and reads a texture
   position and a height per column. The chip works out the next column while the
   65816 draws this one. This is where most of the time is saved.
5. For each object and enemy it sends `SPRITE` (`$10`) and reads its size and columns.

That is about 190 angles and wall columns in an average picture. The chip is in use for
24 to 26% of the time. Words go over 16 bits at a time, with RQM checked before each.

With the first DSP-5 program (DSP-5 version only), which has no `CAPS`, the game uses `ATAN2` (`$04`) for the
angles and does the rest itself. If `IDENT` fails, or the chip stops answering during
play, it sends nothing more and uses the 65816. It stays playable either way.

`SPRITE` has to put a sprite on exactly the columns the original would. The game aims
with those columns, so a more accurate answer made the recorded demos go wrong.

One engine does all the angles in a picture. Splitting them between chip and CPU was
slower: two walls that share a corner then got slightly different angles, and the
renderer could no longer tell that nothing was visible between them.

## 60 Hz turning

A full new picture 60 times a second is out of reach: copying one to video memory takes
about a fifth of a frame, and drawing it takes more than a whole one. Turning can still
move every frame, because a small turn is almost a sideways shift.

While the player turns, each picture is drawn 8 columns wider on the side coming into
view. `SET_VIEW` takes the centre and the number of columns, so the chip needs no new
command for this. In each frame without a new picture, the SNES scrolls the last one by
the angle turned since. HDMA keeps the status bar still.

The slid pictures are very slightly off in perspective until the next real one. Walking,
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
| Demo 1, slowest second | 22.6 | 18.1 | 17.1 |
| Demo 2, slowest second | 16.5 | 13.8 | 13.1 |

Live play, same inputs, new pictures a second:

| | Original game | This program | CPU only |
| --- | --- | --- | --- |
| Turning on the spot | 15.0 | 25.4, sliding at 60 | 20.3 |
| Door, gunfight, strafing | 14.8 | 24.8, sliding at 60 in turns | 20.1 |
| Standing in a heavy view | 15.0 | 27.3 | 20.1 |

In light scenes the picture and the player's own movement go up to 30 a second.
Enemies, doors and timers stay at the original 15.

What is sent matters more than how fast one answer is. Sending single arctangents
gains under 1 fps, because the CPU waits for each. Handing over a whole wall
gains about 5.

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
