# Example: Wolfenstein 3-D with DSP-5

A hack of the SNES release that uses DSP-5 inside the wall renderer. It shows
what the chip is good for in a real game, and how much it is worth there.

The original draws about 15 pictures a second. This build draws 20 to 26 in the
play tests below, with shaded walls, sprites, floor and ceiling. Rewritten 65816
code and a larger ROM take it from 15 to about 20. **The chip adds about 4 pictures
a second on top** in the game's own demos.

## What DSP-5 does here

1. At boot the game sends `IDENT` (`$00`). Only `$00D5` then `$0100` turns the chip
   on. Then `CAPS` (`$0C`) tells it whether the wall and sprite commands are there.
2. Once a picture it sends `SET_VIEW` (`$0D`).
3. For each wall, and for each part of the map that might be skipped, it sends both
   ends to `ANGLES` (`$0E`). The two angles give the screen columns.
4. For each visible run of a wall it sends one `WALL` (`$0F`), and reads a texture
   position and a height per column. The chip works out the next column while the
   65816 draws this one. This is where most of the time is saved.
5. For each object and enemy it sends `SPRITE` (`$10`) and reads its size and columns.

That is about 190 angles and wall columns in an average picture. The chip is busy for
21 to 23% of the time. Words go over 16 bits at a time, with RQM checked before each.

With the first DSP-5 program, which has no `CAPS`, the game uses `ATAN2` (`$04`) for the
angles and does the rest itself. If `IDENT` fails, or the chip stops answering during
play, it sends nothing more and uses the 65816. It stays playable either way.

`SPRITE` has to put a sprite on exactly the columns the original would. The game aims
with those columns, so a more accurate answer made the recorded demos go wrong.

One engine does all the angles in a picture. Splitting them between chip and CPU was
slower: two walls that share a corner then got slightly different angles, and the
renderer could no longer tell that nothing was visible between them.

## What it does not do

The chip does not draw, shade, scale, play sound, or run the enemies. The shading
is ordinary SNES work: darker copies of the textures in ROM, and HDMA for the floor
and ceiling. Enemy logic keeps the game's own arctangent, so play is unchanged.

## Measured

Mesen 2.1.1, the game's two built-in demos, same ROM with and without the chip:

| | This program | First program, `ATAN2` only | CPU only |
| --- | --- | --- | --- |
| Demo 1, average fps | 23.3 | 19.6 | 18.9 |
| Demo 2, average fps | 20.6 | 17.5 | 16.9 |
| Demo 1, slowest second | 20.0 | 17.0 | 15.7 |
| Demo 2, slowest second | 15.5 | 12.6 | 12.8 |

Live play, same inputs:

| | Original game | This program | CPU only |
| --- | --- | --- | --- |
| Turning on the spot | 15.0 | 25.4 | 20.0 |
| Door, gunfight, strafing | 14.8 | 26.0 | 20.0 |
| Standing in a heavy view | 15.0 | 20.1 | not run |

In light scenes the picture and the player's own movement go up to 30 a second.
Enemies, doors and timers stay at the original 15.

What is sent matters more than how fast one answer is. Sending single arctangents
gained 0.7 fps at best, because the CPU waited for each. Handing over a whole wall
gained about 4.

The hack has a **Benchmark** line at the end of the main menu. It plays both demos
with the chip and then without it, and shows fps, CPU load, memory and DSP use.

Not tested: a real console, most boss fights, and the ending.

## Build it

You need your own copy of the original US ROM (1,048,576 bytes, or with a 512-byte copier
header). No ROM, artwork or finished game is stored here, so do not ask for one.

```
python make_wolf3d.py "your rom.sfc" "DSP5 Wolfenstein.sfc"
```

The script computes the shaded and enlarged textures from your ROM, applies
`wolf3d-dsp5.bps`, and checks the result. The BPS only works through the script; an
ordinary patcher will refuse your ROM.

For Mesen, run `python build.py` at the top of this repository first, then:

```
python make_wolf3d.py "your rom.sfc" "Wolfenstein Mesen.sfc" --mesen ../../build/dsp5.bin
```

For a Super EverDrive X6, use the first file, never the Mesen one. The chip is used only
if the card's menu loads `DSP5.BIN`; see `docs/card.md`. Otherwise the game uses the CPU.

Some wall edges and textures sit about a column apart with and without the chip.

The story text is restored to name the Third Reich and Hitler, as in the PC version.
