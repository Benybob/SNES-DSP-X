# Example: Another World (Out of This World) with DSP-X

A hack of the SNES release that draws its polygons with the chip. The whole game is
flat polygons, so it is a good test of `SCREEN` (`$12`) and `POLYGON` (`$13`).

Over 13 playable starting points the original averages 9.3 frames per second (fps). This
build averages 12.8. Rewritten 65816 code gives about 2.1 of that gain, and **the chip
about 1.4 fps on top**. The frames look the same as the original's.

The game has its own chip program, [aw.toml](aw.toml), with only the three commands it
uses: 429 of 2048 instructions. It was first made for the shared DSP-5 program, and that
version can still be built. Both draw the same frames at the same speed.

| File | |
| --- | --- |
| `make_another_world.py` | builds the game or the benchmark from your own ROM |
| `another-world-dsp5.bps`, `another-world-benchmark.bps` | the patches: new code and tables only |
| [chip.asm](chip.asm) | the 65816 code that talks to the chip, for reading and reuse |
| [benchmark.asm](benchmark.asm) | the code of the benchmark |
| `mesen-reference.srm` | the benchmark's results in Mesen, to compare a console with |

Everything here was measured in Mesen 2.1.1. **It has not run on a real console yet.**

## How the chip is used

### Why these commands

To draw a polygon you need two things: where each row starts and ends, and the pixels in
between. The chip cannot reach work RAM, video memory or the ROM, so it can only help with
the first. For every line of every edge, that means scaling points, dividing to get a
slope, adding it up, sorting left and right, clipping, and squeezing the game's 320 x 200
drawing area onto 224 x 160 pixels. The 65816 is slow at that.

One general command per edge would send and read too much. `POLYGON` takes the whole shape at once
and hands back finished rows.

| Command | Sent | Read back | Used |
| --- | --- | --- | --- |
| `IDENT` `$00` | nothing more | signature, ID | once at the start |
| `CAPS` `$0C` | nothing more | highest command, `$0013` | once at the start |
| `SCREEN` `$12` | 6 words | `$0012` | once at the start |
| `POLYGON` `$13` | 3 words and the shape | 1 word, then one for each row, then an end mark | for each polygon, 15 to 35 times a frame |

### `SCREEN`, word by word

| Word | Value | Meaning |
| --- | --- | --- |
| 1 | `$0012` | the command |
| 2 | 11456 | x scale: 0.699 x 16384 |
| 3 | 16 | x offset: the picture starts 16 pixels from the left |
| 4 | 320 | width of the drawing area |
| 5 | 13108 | y scale: 0.8 x 16384 |
| 6 | 0 | y offset |
| 7 | 200 | height of the drawing area |

### One polygon, word by word

| Word sent | Meaning |
| --- | --- |
| 1 | `$0013`, the command |
| 2 | x of the centre, signed |
| 3 | y of the centre, signed |
| 4 | zoom, 64 is full size |
| 5 | width of the box, height of the box (low byte, high byte) |
| 6 | n, how many points follow the first; left x at the top |
| 7 | right x at the top; y of the next point |
| 8 | its left x, its right x |
| 9 ... | y, left, right of the others, two bytes to a word |

A "point" here is one height with a left and a right x.

From word 5 on, these are **the shape's bytes exactly as they lie in the ROM**. Nothing is
unpacked or converted, so sending is a plain copy. A shape is (3n + 6) / 2 words, rounded
down, and the average polygon takes 11 to 13 words with the command.

| Word read | Meaning |
| --- | --- |
| first | the first row to draw, or `$FFFF`: out of view, nothing follows |
| one for each row, going down | right edge x 256 + left edge, already scaled and clipped |
| | `$00FF`: nothing on this row, go to the next |
| last | `$00FE`: the end |

An example, a triangle 8 wide and 4 high around the middle of the screen:

```
sent: 0013 00A0 0064 0040  0408 0401 0404 0800
read: 004E  7F7F 807F 817E  00FE
```

It starts on row 78 (`$4E`) and fills columns 127 to 127, 127 to 128, and 126 to 129.

### What the SNES does while the chip works

```
SNES:  send 11 to 13 words | short wait | fill row 1 | fill row 2 | fill row 3 ...
chip:   take them           | row 1      | row 2      | row 3      | row 4 ...
```

1. The SNES sends the shape. The chip accepts each word at once or nearly so.
2. It asks for the first row. This is the only real wait: about 20 microseconds, because the
   chip has to scale the first points and divide for the first slopes.
3. While the chip works, the SNES finds the address of the first row and the fill routine for the
   colour.
4. **While the SNES fills a row, the chip works out the next one.** A row takes the chip
   about 130 instructions, 16 microseconds. Filling it takes the SNES longer, about 80,
   so the next answer is almost always there.

### Talking to the port quickly

This is the inner step for each word sent, from [chip.asm](chip.asm):

```
 lda [STATP]     ; 16-bit load from $30C000: bit 7 of the status ends up as the sign
 bmi ready       ; almost always
 jsr chipwait
ready:
 lda [PTR],y     ; two bytes of the shape
 sta [DATAP]     ; 16-bit store to $308000: both bytes of the word
 iny
 iny
```

- A 16-bit load of the status register needs no switch to 8 bits.
- The loop is written out, once for each word. The code jumps into it at the right place for the
  length of the shape.
- The port is reached through pointers, so the same code works at `$30:8000` and `$60:0000`.
  The game tries `$30` first, then `$60`.

### What it costs

Per polygon and per frame, measured with Mesen's own clock in the five benchmark scenes (96
frames each). Times are for the SNES, with the video upload taken out.

| Scene | Polygons a frame | Words sent / read a frame | Send one | First row | Fill the rest | Same polygon, CPU only |
| --- | --- | --- | --- | --- | --- | --- |
| 4-31 | 23 | 251 / 254 | 0.12 ms | 0.04 ms | 0.70 ms | 1.40 ms |
| 5-50 | 15 | 189 / 436 | 0.14 ms | 0.04 ms | 2.21 ms | 3.75 ms |
| 6-60 | 35 | 406 / 509 | 0.13 ms | 0.04 ms | 1.00 ms | 1.97 ms |
| 4-37 | 16 | 204 / 394 | 0.14 ms | 0.04 ms | 1.65 ms | 3.10 ms |
| 3-0 | 15 | 185 / 529 | 0.13 ms | 0.04 ms | 2.64 ms | 4.52 ms |

With the chip, drawing polygons takes 36 to 41% less time than on the CPU alone. Nearly
all that is left is filling, which is work the chip cannot do.

Where a whole frame goes, in milliseconds ("the rest" is what remains after the others):

| Scene | Polygons, CPU only | Polygons, chip | Copy and clear pages | Send to video memory | Script and the rest | Whole frame, chip |
| --- | --- | --- | --- | --- | --- | --- |
| 4-31 | 32.6 | 20.0 | 13.9 | 4.7 | 47 | 85 |
| 5-50 | 56.9 | 36.3 | 23.2 | 6.7 | 1 | 68 |
| 6-60 | 69.3 | 40.9 | 15.5 | 4.6 | 25 | 86 |
| 4-37 | 50.0 | 29.6 | 13.6 | 5.2 | 17 | 65 |
| 3-0 | 69.2 | 43.0 | 13.1 | 3.8 | 31 | 91 |

The SNES waits for the chip for **0.5 to 0.9% of the time**, and the chip itself is busy for
roughly 6 to 11% (counted from its instructions, not measured). So a faster chip would hardly help here. More speed has to
come from the SNES code, or from handing over more work.

## Where the chip does not help

These stay on the 65816:

- **Filling, copying and clearing pages.** The chip cannot touch memory. In 5-50 that is
  more than 80% of a frame.
- **The game's script.** In 4-31 more than half of a frame goes on it and on other work.
- **Boxes, single dots, and rows the game has stored ready-made.** There are no edges to work
  out, so sending them costs more than it saves.
- **Shapes with more than 24 points, and zooms of 16 times or more.** They are rare. The first limit
  keeps the written-out loop short, the second is the command's own.
- **Sound, input, and anything that decides what happens.** Play does not depend on the chip.

In the five benchmark scenes every polygon went to the chip.

## If something goes wrong

- At the start the game sends `IDENT`. Only this program's own signature and ID turn the
  chip on (`$00D5` then `$0100` in the DSP-5 version). Then `CAPS` must answer `$0013` or more.
- Every wait has a limit of 16,384 polls. If the chip stops answering, the game sends nothing
  more to it and draws that same polygon again from the start on the 65816.
- The CPU code gives the same rows, so the frames are the same. It is slower, but fully
  playable. A chip that stops in the middle of a level costs one pause of about 5 screen
  refreshes.

This was tested with no chip, with another game's program, with a wrong ID, with a program that stops
at the new command, and with a chip that stops in the middle of play.

## What the 65816 code does

- A faster edge walk and faster fills.
- It copies back only the parts of a page that were drawn on.
- It sends only the 8-row bands that changed to video memory.
- A faster loop for the game's script.

### Game speed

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

"CPU only" is this build without the chip. The gain from the chip is small where the frame already
keeps up with the script, as in 4-35, and where the time goes on the script.

Every 5th frame of 18 runs was compared with the original, in work RAM and in video memory.
The only real difference was one row of garbage that the original's own page fill sometimes
leaves behind.

Not tested: a real console, a full play-through, and whether the sound is the same.

## The benchmark

A separate ROM, so the normal game stays as it is. It takes about 2.5 minutes and needs no
input. This is build 1; the number is on the results screen and in the save.

1. It asks for the chip's ID 1,024 times and counts wrong answers.
2. It plays five scenes, 96 frames each, with fixed button presses: first with the chip, then on
   the CPU alone. There is no speed limit, unlike in the game, so spare speed shows.
3. It plays the first scene once more with the chip through the fast banks (`$B0` or `$E0`), to
   see whether they work and what they bring.
4. Every 8th finished frame is turned into a number and compared with the one from the emulator.
   The frames do not depend on timing, so any difference on a console means that something
   was calculated or drawn wrongly.

What Mesen gives:

| fps | Chip | CPU only | Slowest second, chip | Waiting for the chip |
| --- | --- | --- | --- | --- |
| 4-31 | 11.7 | 10.2 | 10.6 | 0.5% |
| 5-50 | 14.8 | 11.3 | 9.6 | 0.5% |
| 6-60 | 11.6 | 8.7 | 8.3 | 0.9% |
| 4-37 | 15.3 | 11.6 | 11.5 | 0.7% |
| 3-0 | 11.1 | 8.5 | 3.4 | 0.7% |
| All | 12.7 | 9.9 | | |

4-31 through the fast banks: 11.8. These runs are shorter than those in the table above and have
no speed limit, so the numbers differ.

Without the chip, with another game's program, or after the chip stops, only the CPU runs are played.
START runs it again. Counting costs about 0.2% of the speed.

### What it saves

The results go to the save RAM, 8 KB, the last four runs. Read them with
[bench/read_save.py](../../bench/read_save.py), which also explains the entries that every
game writes. This game adds:

| Tag | Data |
| --- | --- |
| `PL` | the status byte at `$30:C000`, `$B0:C000`, `$60:4000`, `$E0:4000` |
| `RS` | its last word is the number of polygons per frame, chip and CPU together. Mode 2 is the chip through the fast banks |
| `AW` | one after each `RS`, 6 words: scene + 256 x mode; how often per frame the SNES had to wait for the chip; scanlines per frame sending to video memory; scanlines per frame copying and clearing pages; scanlines per frame waiting to show the frame; screen refreshes the script asked for in the whole scene |
| `CP` | only if a frame differs: scene + 256 x mode; which check was the first (1 is frame 8, 2 is frame 16); all 12 numbers found |
| `ST` | only if the chip stopped: the step, and the frame in that scene |

## What you can reuse

- **`SCREEN` and `POLYGON` for any flat polygons**: vector scenes, cutscenes, simple 3D. They know
  nothing about this game. Set your own size with `SCREEN`; a plain 256 x 224 picture is in
  [docs/protocol.md](../../docs/protocol.md).
- **The shape format.** Store shapes the way the command reads them, and sending is a copy.
- **[chip.asm](chip.asm):** finding the chip in two places, the fast port access, the loop that
  reads rows, and the way back to the CPU in the middle of a polygon.
- **[benchmark.asm](benchmark.asm):** a clock from the VBlank count and the scanline counter, the frame check, and
  the results screen.
- **The pattern:** one request, many answers, and the chip works on the next answer while you use
  the last one. If you wait after each request, most of the gain is lost.
- **Test without the chip first.** Here the 65816 code gave more than the chip did.

## Build it

You need your own copy of the original US ROM (1,048,576 bytes, or with a 512-byte copier
header). No ROM, artwork or finished game is stored here, so do not ask for one.

```
python make_another_world.py "your rom.sfc"
python make_another_world.py "your rom.sfc" --bench
```

The first writes `DSPXAW.sfc` and `DSPXAW (Mesen).sfc` to `build/dspx`, the second
`DSPX Another World Benchmark.sfc` and `DSPX Another World Benchmark (Mesen).sfc`. Both also
write the chip program, `DSPXAW.BIN`; the game and the benchmark share it. The script checks your ROM and
the result by SHA-1.

For the version that uses the shared DSP-5 program, name the output. For Mesen, run
`python build.py` at the top of this repository first:

```
python make_another_world.py "your rom.sfc" "DSP5 Another World.sfc"
python make_another_world.py "your rom.sfc" "Another World Mesen.sfc" --mesen ../../build/dsp5.bin
```

For a Super EverDrive X6, never use a Mesen file. `DSPXAW.BIN` goes into `SPED/DSP`, the ROMs
anywhere in `Games`. The chip is used only if the card's menu loads the program, and the DSP-5
version needs this `DSP5.BIN` or a later one; see [docs/card.md](../../docs/card.md). Otherwise the
game uses the CPU.
