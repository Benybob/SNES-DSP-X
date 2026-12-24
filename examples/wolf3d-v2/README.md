# Example: Wolfenstein 3-D with DSP-X, version 2

The hack from [version 1](../wolf3d/README.md), faster and smoother, with the same pictures. The chip no longer answers
with numbers to calculate with. It answers with ready values for the SNES's copy unit (DMA).

In Mesen all 30 floors average **36.7 frames per second (fps)**: 21.1 in version 1, 13.9 in the original. While you turn,
the view moves 60 times per second. **It has not been tried on a real console yet.**

Version 1 stays where it is. Version 2 has its own chip program and name, `DSPXWLV2`, so both fit on one card.

[What is new](#what-is-new) · [Commands](#the-commands) · [A wall, word by word](#a-wall-word-by-word) ·
[Quick port](#the-quick-port-and-its-test) · [Turning](#turning-at-60-hz) · [When something breaks](#when-something-breaks) ·
[Measured](#measured) · [Tried and dropped](#tried-and-dropped) · [Build it](#build-it)

## What is new

| Change | Effect |
| --- | --- |
| The chip keeps the list of covered screen columns, and turns down hidden walls and whole parts of the map itself | the SNES no longer handles angles while drawing |
| For each visible column it sends the bank, the address and the lengths for three DMA copies: ceiling, wall, floor | the SNES stores three words and starts the copy |
| The quick port: no "are you ready?" where the chip cannot be late | tested at every start and on every floor |
| Pictures are drawn for the direction the player will have, then moved by the rest | replaces version 1's eight extra columns, which cost speed |
| Sprites: the chip says which columns are not behind a wall and which texture column belongs there | one shared loop on the SNES |
| A picture appears as soon as it is done | version 1 waited for steps of 2, 3 or 4 screen refreshes |

## The commands

| Command | Sent | Read back | How often |
| --- | --- | --- | --- |
| `IDENT` `$00` | nothing more | signature, ID | at the start, and to find the chip again after a fault |
| `SET_VIEW` `$0D` | 10 words | 1 word | once per frame |
| `FRAME` `$01` | where the picture lies in work RAM | nothing | once per frame |
| a word with bit 15 set | that word and 1 more: a wall record of the game as it is | 0, or a stream of columns | once per wall in the visited areas |
| `SEGW` `$02` | 5 words | the same stream | doors and push walls |
| `BOX` `$03` | 2 words: a box of the map tree | can any part of it still be seen? | once per branch |
| `GAPS` `$04` | nothing more | columns without a wall | once per frame |
| `SPRITE` `$10` | 3 words | 0, or size and place | once per thing in the visited areas |
| `DRAWSPR` `$05` | 5 words | visible columns: address, texture column | once per visible thing |
| `HEIGHT` `$07` | a column | half height of the wall there | when the player shoots |
| `PTEST` `$06` | 6 words | the same 6, inverted | only in the test at the start |

The program takes 1800 of 2048 instructions and 942 of 1024 data words. The source is [chip/gen_chip.py](chip/gen_chip.py).

## A wall, word by word

The first word of a wall record starts with bit 15 set, so it is the command itself. The kit supports this for any program that
has a routine named `op_high`; see [docs/dsp-x.md](../../docs/dsp-x.md).

The chip looks at where the wall starts and ends on the screen, compares that with its list of covered columns, and answers 0
if nothing shows. If something does, a stream follows. The SNES looks at each first word to know what comes:

| First word | Meaning | More words |
| --- | --- | --- |
| below `$8000` | bank and length of a ready-made column | its address, length of ceiling and floor |
| `$8000` to `$9FFF` | no ready-made copy, or a near wall: the CPU draws it | which texture column |
| `$A000`, `$A001`, `$A002` | end; the next columns lie elsewhere, address follows; end, and the picture is full | |
| `$B000` and up | a ready-made column as tall as the picture | its address |
| `$C000` and up | another texture or size: where is it stored? | the SNES sends one word |

**The SNES checks what it stores.** A DMA length of 0 means 64 KB, which would wipe the work RAM after one wrong word. So lengths
are masked and must not be 0, and addresses must lie inside the pictures. Do the same if your chip program sends DMA values.

**Aiming.** `SPRITE` still uses the original's integer math, because the game aims with the drawn columns. And a shot stops at the
wall in the middle of the screen, whose height the game reads from a table. Now that the chip draws the walls, the SNES never fills
that table, and shots went through walls until `HEIGHT` was added. If the chip takes over a job, search for who else used the results.

## The quick port and its test

Asking "are you ready?" before every word costs the SNES more than the chip needs. The drawing code exists twice, with and without
those questions. The quick one still asks wherever the chip has something to work out. Which one may run is decided by the console itself:

1. At power-on the chip echoes 384 words sent and read with short gaps.
2. At the start of every floor four views are drawn by both and compared byte by byte, in 0.2 seconds, while the screen is dark.
   This needs no stored pictures, so it fits any game.

Anything wrong: the careful code until power-off. If the test itself crashes the console three times, a mark in the save RAM keeps
the careful code for good.

## Turning at 60 Hz

A picture is drawn for the direction in the middle of its time on the screen, predicted from the current turning speed. On every
screen refresh the Mode 7 scroll register moves it by what is left, at most 12 pixels to either side. The outer tiles are repeated
there, and a window hides what sticks out. Between shown and real direction, 130 refreshes in a row had an error of at most one pixel.

When the player stands still the picture is the exact one. Demos and the benchmark never move it.

## When something breaks

| Fault | What happens |
| --- | --- |
| the chip does not answer for a third of a second, or no picture is finished for two | the picture is drawn again: first with the careful code, then without the chip |
| no chip, or a different program | the CPU draws, slower but playable |
| CPU revision 1 | no DMA while drawing, as in version 1, because DMA next to HDMA can crash it |

Tried on purpose: chip dead in walls or sprites, silent for three seconds, nonsense answers, words read too early. The game
went on in all but two of about 25 cases. Those two were rare single wrong words in the middle of a game.

## Measured

Mesen 2.1.1, same inputs, fps:

| | Original | Version 1 | **Version 2** | Version 2, CPU only |
| --- | --- | --- | --- | --- |
| Demo 1 | about 15 | 26.4 | **33.9** | 20.3 |
| Demo 1, slowest second | | 22.3 | **28.7** | 17.5 |
| Demo 2 | about 15 | 23.0 | **30.5** | 18.5 |
| Demo 2, slowest second | | 16.5 | **24.0** | 13.5 |
| Turning on the spot | 15.0 | 25.4 | **50.1** | 28.9 |
| Door, gunfight, strafing | 14.8 | 24.8 | **39.9** | 25.8 |
| Standing in a heavy view | 15.0 | 27.3 | **48.9** | 24.6 |
| 30 floors, average | 13.9 | 21.1 | **36.7** | 22.8 |
| 30 floors, slowest one | 10.5 | 16.9 | **26.8** | 16.8 |

- Careful port: 32.2 and 28.7 fps in the demos.
- CPU revision 1: 23.1 and 20.4 with the chip, like version 1. **Without the chip version 2 is slower there than version 1**
  (15.3 and 13.8 instead of 18.7 and 16.8), because the plain textures it needs made room for ready-made columns.
- All 1,302 demo pictures are identical to version 1, in every mode. Both demos end in the same place.
- Enemies, doors and timers run at the original 15 updates per second. Walking and turning speeds are the original's.

**Benchmark** in the main menu works as in [version 1](../wolf3d/README.md#the-benchmark), about three minutes. Its save also says which port was
used. Compare with [mesen-reference.srm](mesen-reference.srm) through [bench/read_save.py](../../bench/read_save.py).

## Tried and dropped

- **Remembering the last wall corner on the chip.** It would help only about one time in ten.
- **Keeping stretched columns of near walls for reuse, a third picture buffer.** No memory or no gain.
- **Fewer brightness steps for enemies.** Faster, but it shows.
- **DMA directly from the chip's port.** Not proven on a real cartridge, so not used.

## Build it

You need your own copy of the original US ROM (1,048,576 bytes, or with a 512-byte copier header) and Python 3.11. No ROM, artwork or
finished game is stored here, so do not ask for one. The ROM you build contains the game's art: keep it to yourself.

```
python examples/wolf3d-v2/make_wolf3d.py "your rom.sfc"
```

The script computes the shaded and enlarged textures, the ready-made columns and one table of the chip program from your ROM, applies
`wolf3d-v2.bps` with the new code, and checks the result. An ordinary patcher will refuse your ROM. In `build/dspx` you get:

| File | For |
| --- | --- |
| `DSPXWLV2.sfc` | the game |
| `DSPXWLV2.BIN` | its chip program |
| `DSPXWLV2 (Mesen).sfc` | the Mesen emulator only |

For a Super EverDrive X6, never use the Mesen file. How to get the chip program into the cartridge is in [docs/run.md](../../docs/run.md).

Not tested: a real console, most boss fights, and the ending.
