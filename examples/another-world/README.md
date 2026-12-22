# Example: Another World (Out of This World) with DSP-X

A hack of the SNES release that draws its polygons with the chip. The whole game is
flat polygons, so it is a good test of `SCREEN` (`$12`) and `POLYGON` (`$13`).

Over 13 playable starting points the original averages 9.3 frames per second (fps). This
build averages 12.8. Rewritten 65816 code gives about 2.1 of that gain, and **the chip
about 1.4 fps on top**. The frames look the same as the original's.

The game has its own chip program, [aw.toml](aw.toml), with only the three commands it
uses: 429 of 2048 instructions. It was first made for the shared DSP-5 program, and that
version can still be built. Both draw the same frames at the same speed.

## What the chip does here

1. At the start the game sends `IDENT` (`$00`). Only its own signature and ID turn the
   chip on (`$00D5` then `$0100` in the DSP-5 version). Then `CAPS` (`$0C`) must answer `$0013` or more.
2. It sends `SCREEN` once: 320 x 200 drawing coordinates onto 224 x 160 pixels.
3. For each polygon it sends `POLYGON` with the place, the zoom, and the shape's bytes
   exactly as they lie in the ROM.
4. It reads one word per row, the left and right edge. The chip works out the next row
   while the 65816 fills this one.

Shapes with more than 24 points and very large zooms stay on the CPU. So do rows the game
has stored ready-made, boxes, and single dots: the chip would not save time there.

If `IDENT` fails, `CAPS` is too low, or the chip stops answering, the game sends nothing
more and the 65816 draws the same frames. A chip that stops in the middle of a level
costs one pause of about 5 screen refreshes.

## What the 65816 code does

- A faster edge walk and faster fills.
- It copies back only the parts of a page that were drawn on.
- It sends only the 8-row bands that changed to video memory.
- A faster loop for the game's script.

## Game speed

The game moves one step per drawn frame, and its script says how many screen refreshes
(60 per second) each frame should last. The original is usually too slow to keep up with it. This build is closer, so
play is faster than on an original cartridge, but it waits rather than run past the script.
Where the original ran ahead of the script, the frame is held for about as long as
the original took. Two such scenes still come out 10 to 14% quicker overall.

## Measured

Mesen 2.1.1, the same 500 frames and inputs in each column, loading left out. Frames per
second. The level is the game's part and position number.

| | Original | CPU only | This program | Script asks for |
| --- | --- | --- | --- | --- |
| 2-0 | 11.0 | 12.3 | 13.3 | 14.9 |
| 4-30 | 10.4 | 14.2 | 14.3 | 14.4 |
| 4-31 | 8.0 | 10.2 | 11.7 | 15.0 |
| 4-33 | 9.3 | 12.3 | 14.2 | 14.9 |
| 4-35 | 13.4 | 15.0 | 15.0 | 15.0 |
| 4-37 | 7.7 | 10.6 | 12.7 | 14.8 |
| 4-39 | 9.0 | 10.6 | 11.8 | 14.4 |
| 4-49 | 8.9 | 11.9 | 14.1 | 15.0 |
| 5-50 | 6.3 | 6.6 | 8.5 | 13.7 |
| 6-60 | 8.1 | 9.4 | 11.5 | 11.9 |
| 6-62 | 13.3 | 16.5 | 16.5 | 15.0 |
| 6-64 | 8.8 | 12.4 | 13.3 | 14.5 |
| 6-66 | 11.9 | 14.2 | 14.3 | 14.5 |
| All 13 | 9.3 | 11.4 | 12.8 | 14.4 |

The gain is small where large areas are filled or copied, as in 5-50: that is work the chip
cannot do. Where the script has many small shapes, part of the time goes on the script.

Every 5th frame of 18 runs was compared with the original, in work RAM and in video memory.
The only real difference was one row of garbage that the original's own page fill sometimes
leaves behind.

Not tested: a real console, a full play-through, and whether the sound is the same.

## Build it

You need your own copy of the original US ROM (1,048,576 bytes, or with a 512-byte copier
header). No ROM, artwork or finished game is stored here, so do not ask for one.

```
python make_another_world.py "your rom.sfc"
```

That writes `DSPXAW.sfc`, `DSPXAW.BIN`, and `DSPXAW (Mesen).sfc` to `build/dspx`. The script applies `another-world-dsp5.bps`, which holds only new code and tables, and
checks the result.

For the version that uses the shared DSP-5 program, name the output. For Mesen, run
`python build.py` at the top of this repository first:

```
python make_another_world.py "your rom.sfc" "DSP5 Another World.sfc"
python make_another_world.py "your rom.sfc" "Another World Mesen.sfc" --mesen ../../build/dsp5.bin
```

For a Super EverDrive X6, never use a Mesen file. The chip is used only if the card's
menu loads the program, and the DSP-5 version needs this `DSP5.BIN` or a later one; see
`docs/card.md`. Otherwise the game uses the CPU.
