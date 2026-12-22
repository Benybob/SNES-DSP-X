# Example: Wolfenstein 3-D with DSP-5

A hack of the SNES release that uses DSP-5 inside the wall renderer. It shows
what the chip is good for in a real game, and how much it is worth there.

The original draws about 15 pictures a second. This build draws about 20, with
shaded walls, sprites, floor and ceiling. **Most of that speed comes from
rewritten 65816 code and a larger ROM, not from the chip.** The chip adds about
0.5 to 0.7 frames a second in the game's own demos, and up to 1.6 on the best floor
measured.

## What DSP-5 does here

To draw a wall, the renderer needs the direction from the player to each end of it:
an arctangent of the X and Y distance. It asks for the same angle again when it
tests whether a whole part of the map can be skipped. That is about 40 to 45
arctangents per picture, and the 65816 has no instruction for one.

The game sends each of those to the chip:

1. At boot it sends `IDENT` (`$00`). Only `$00D5` then `$0100` turns the chip on.
2. For each wall corner it sends `ATAN2` (`$04`), then dx and dy, and reads one
   angle back. It checks RQM before every byte.
3. The angle picks the screen column, and the 65816 draws the wall.

If `IDENT` fails, or the chip stops answering during play, the game sends nothing
more and uses its own arctangent. It stays playable either way.

One engine does all the angles in a picture. Splitting them between chip and CPU was
slower: two walls that share a corner then got slightly different angles, and the
renderer could no longer tell that nothing was visible between them.

## What it does not do

The chip does not draw, shade, scale, play sound, or run the enemies. The shading
is ordinary SNES work: darker copies of the textures in ROM, and HDMA for the floor
and ceiling. Enemy logic keeps the game's own arctangent, so play is unchanged.

## Measured

Mesen 2.1.1, the game's two built-in demos, same ROM with and without the chip:

| | DSP-5 | CPU only | Gain |
| --- | --- | --- | --- |
| Demo 1, average fps | 19.6 | 18.9 | 0.7 |
| Demo 2, average fps | 17.5 | 17.0 | 0.5 |

These were taken just before a last change to colour values only. An earlier build
of the hack, without the shading, was toured through 16 floors: the gain ran from
nothing, on floors already at the 20 fps cap, to 1.6 fps on floor 11.

Speed matters inside the chip too. With the first `ATAN2`, about 1,042 chip
instructions a call, this hack ran slower with DSP-5 than without it. The current
one takes about 175 and returned the same answers on every input tried.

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

The story text is restored to name the Third Reich and Hitler, as in the PC version.
