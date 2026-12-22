# Example: Doom's first level with DSP-X, without a Super FX

A new engine for the SNES that plays E1M1 of the shareware Doom: rooms of any shape and
height, stairs, doors, a lift, monsters, items, two weapons, a status bar, music and sound
effects. It is not a hack of an existing SNES game. The 65816 engine, the chip program, the
sound driver and the converter were written for this example.

In Mesen it runs at about 20 frames per second (fps) with the chip and about 8 without it.
**It has not been tried on a real console yet.** The slowest case, a wall right in front
of the player, is 13 fps with the chip and 4 without.

The picture is 112 x 72 points in 256 colors, shown at 224 x 144 through Mode 7. The game
has its own chip program, [chip/doom.toml](chip/doom.toml), with three commands besides
`IDENT`: 1236 of 2048 instructions and 910 of 1024 data words.

[The idea](#the-idea) · [Commands](#the-commands) · [A wall](#a-wall-word-by-word) ·
[Floors](#floors-ceilings-and-sky) · [Monsters](#monsters-and-items) ·
[Words and time](#words-and-time-per-frame) · [Measured](#measured) ·
[Faster port](#waiting-before-every-word-or-not) ·
[Where it did not help](#where-the-chip-did-not-help) · [CPU only](#without-the-chip) ·
[Benchmark](#the-benchmark) · [Reuse](#what-you-can-reuse) · [Build it](#build-it)

## The idea

The chip cannot reach the ROM, work RAM or video memory. So it cannot draw. What it can do
is decide **what** to draw. The work is split three ways:

| Part | Does |
| --- | --- |
| Converter on the PC | scales, darkens and stores every wall, monster and item in up to 40 sizes, and works out which walls can ever be seen from each area of the map |
| DSP-X chip | turns walls into screen columns, keeps track of which rows of each column are still open, and names the pieces to copy |
| SNES | sends walls from near to far, starts one DMA for each piece the chip names, and runs the game |

Scaling a texture with the 65816 costs far more per point than copying it. DMA copies one
byte in 8 master clocks. So nothing is scaled while playing, except walls and monsters
that are closer than the largest stored size. The 4 MB ROM holds about 2.6 MB of ready-made
walls and 0.9 MB of monsters and items.

The chip never gives the SNES something to calculate with. Its answers are **finished DMA
settings**: a destination, a source address and a length. The SNES reads each word and
stores it straight into a DMA register.

## The commands

| Command | Sent | Read back | How often |
| --- | --- | --- | --- |
| `IDENT` `$00` | nothing more | signature, ID | at the start |
| `VIEW` `$01` | 8 words | nothing | once per frame |
| `SEG` `$02` | 7 words, then 5 to 25 more if the wall shows | 0, or a list of pieces for each column | once per wall |
| `CLIP` `$03` | first column, count | 1 word per column: its open rows | once per monster or item in view |

Why these three:

- **A whole wall in one command.** The time goes on talking to the chip, not on the math.
  A command that only turned a point or only divided would need several words out and back
  for each wall end, and the SNES would still have to work out every column.
- **The question comes first.** In the ten places below, fewer than half of the walls sent can be seen:
  230 of 487. So the first 7 words only say where the wall is. The chip
  answers 0 if no open column can show it, and the heights and texture are never sent.
- **The chip remembers.** It keeps the open rows of all 112 columns. The SNES does not
  need to know them to draw walls, and nothing is drawn twice. `CLIP` hands them out only
  where a monster needs them.
- **The chip works one column ahead.** It works out the next column while the SNES copies
  the last one.

`VIEW` sends the eye position in quarter units (2 words), the cosine, the sine, the angle,
the address of the frame buffer, the address of the sky, and the number of columns. The
chip then marks every column as open from row 0 to 72.

The program is made by [chip/gen_chip.py](chip/gen_chip.py), which takes its tables from the
same Python code that stores the art. So the two cannot disagree on a size. The result is
[chip/doom.asm](chip/doom.asm), which is easier to read.

## A wall, word by word

The SNES walks a ready-made list of walls for the area the player is in, near ones first.
For each wall:

**1. The question.** 8 words with the command.

| Word | Meaning |
| --- | --- |
| `$0002` | the command `SEG` |
| x1, y1 | first end, in quarter units |
| x2, y2 | second end |
| dx, dy | direction of the wall, length 1 |
| u | texture position at the first end |

**2. The answer.** One word. 0 means the wall faces away, is outside the view, or all its
columns are full. The SNES goes on with the next wall. Anything else means "send the rest".

**3. The heights.** The SNES works them out while the chip prepares its division.

| Word | Meaning |
| --- | --- |
| kind | bit 0: an opening to another room, 1: sky above, 2: has an upper or whole wall, 3: has a lower wall |
| ceiling, floor | heights seen from the eye |
| ceiling ramp, floor ramp | where their colors are stored |
| next room's ceiling, floor | only for an opening |

**4. The art.** 9 words for the upper or whole wall and 9 for the lower one, each only if
the kind says so: width, height of the top edge, stored height, address of the small sizes,
height and address of the large sizes, their first row, the largest stored size, and a mask
that repeats the texture.

**5. The columns.** Now the chip talks. For each column with something to draw:

| Word | Goes to | Meaning |
| --- | --- | --- |
| message | a jump table | which pieces follow. 1: ceiling, 2: upper or whole wall, 4: lower wall, 8: floor, 64: all in one run |
| destination | `$2181` | address in the frame buffer |
| source | `$43x2` | for each piece: address in the ROM |
| length | `$43x5` | for each piece: rows to copy |

After each length the SNES writes `$420B`, and the DMA runs at once. The frame buffer is
stored column by column, and the write address moves on by itself. So a column with
ceiling, wall and floor is 1 destination and 3 DMAs. There is one DMA channel per
kind of piece, with its bank already set, so a piece costs two reads and three writes.
Every message has its own short routine, picked with `jmp (table,x)`.

Message 0 ends the wall. Message 48 means that every column is full, and the frame's walls
are done.

**Walls that are too close.** When the wall is larger than the largest stored size, the
message is 16 or 32, followed by 5 words: destination, source, enlargement, first row,
row after the last. The SNES then jumps into unrolled code that repeats rows. This is the slow path.

**What the chip does for one column.** It turns the column's direction into a position
along the wall, a distance and a scale. The scale gives the stored size and the rows. It
cuts them to what is still open, works out the address of the texture column, and
stores what stays open for the walls behind.

## Floors, ceilings and sky

Floors are not drawn as horizontal lines. They have no texture here, only a color that
gets darker with distance. For one height and one light level, that color depends only on
the row. So the converter stores a **ramp**: one column of 72 bytes for each floor
color, light and height step.

A piece of floor is a piece of such a ramp. It needs no work on the chip beyond adding
the row to the ramp's address, and it is just another DMA in the column's run: 2 words. The
same goes for ceilings. The sky is a picture of ready-made columns, and the chip picks the
column from the view angle.

This is the biggest shortcut in the engine. Textured floors would need a calculation
for every point, and neither the chip nor the SNES has the time.

## Monsters and items

The chip does only one thing here. While the SNES walks the list from near to far, it
reaches an area with things in it. At that moment, the open rows are what those
things can show in. So it sends `CLIP`:

| Word | Direction | Meaning |
| --- | --- | --- |
| `$0003` | sent | the command |
| first column, count | sent | where the monster is on screen |
| open rows | read, 1 per column | top row x 256 + end row, 0 if the column is full |

The SNES keeps these words. After the walls it draws the things from far to near, cut off
by them. It works out the position and size itself, and copies the columns from the stored
sizes with DMA. There are only a few things in view, so a chip command for the rest would
save little.

The weapon is made of hardware sprites and the status bar of tiles. They cost almost no drawing time.

## What the SNES does meanwhile

| While the chip | The SNES |
| --- | --- |
| decides if a wall shows | loads the wall's record |
| prepares the wall | works out the heights, chooses the DMA banks |
| works out the next column | reads the last column's words and copies its pieces |
| is idle after the walls | draws monsters, moves the game on, sends the frame to video memory |

The game's clock is separate from the frame rate: 30 steps per second, counted by the
screen interrupt. The finished frame is copied to video memory in one go at the bottom of
the screen. The screen is dark there anyway, because the status bar and the view do not
fill it.

## Words and time per frame

Counted at the chip's port in Mesen, for one frame of the finished game with monsters and
items. "Asked" is how often the SNES read the status register. "Drawing" is walls, things
and weapon, with the screen interrupts that fall into that time.

| Place | Walls sent | Seen | Words sent | Words read | Asked | DMAs | Drawing |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Level start | 70 | 32 | 1,062 | 2,379 | 797 | 5,489 | 48.0 ms |
| Start hall | 72 | 34 | 1,094 | 1,941 | 667 | 5,285 | 49.7 ms |
| Zigzag door | 1 | 1 | 33 | 674 | 114 | 724 | 38.2 ms |
| Zigzag room | 19 | 5 | 258 | 1,413 | 502 | 3,220 | 45.5 ms |
| Zigzag room, second place | 33 | 23 | 597 | 1,284 | 411 | 2,934 | 37.2 ms |
| Outdoor view | 42 | 22 | 648 | 1,836 | 580 | 4,354 | 38.6 ms |
| Outdoor view, second place | 51 | 38 | 999 | 2,120 | 764 | 5,237 | 43.2 ms |
| Computer room | 50 | 24 | 738 | 2,291 | 627 | 5,680 | 45.4 ms |
| Right against a wall | 119 | 44 | 1,674 | 3,065 | 1,005 | 8,511 | 73.3 ms |
| Exit area | 30 | 7 | 352 | 895 | 465 | 1,800 | 28.7 ms |

At the level start, 560 of the 1,062 words sent are questions about walls, 184 are heights and
288 are art. Of the 2,379 words read, 2,282 name pieces.

`python tests/words.py` counts them again.

## Measured

Mesen 2.1.1, NTSC, the finished game with monsters, from the benchmark ROM. "Not ready" is
the share of time in which the chip had not finished yet, counted in a separate pass.

| Place, fps | With the chip | CPU only | Faster port | Chip not ready |
| --- | --- | --- | --- | --- |
| Level start | 19.6 | 5.8 | 21.5 | 10.0% |
| Start hall | 19.2 | 5.7 | 20.4 | 8.8% |
| Zigzag door | 24.9 | 16.0 | 25.6 | 0.0% |
| Zigzag room | 21.1 | 9.2 | 21.9 | 6.7% |
| Outdoor view | 22.4 | 7.3 | 24.0 | 7.0% |
| Computer room | 19.5 | 5.7 | 23.2 | 10.4% |
| Right against a wall | 13.0 | 3.9 | 18.2 | 10.5% |
| Exit area | 33.0 | 13.7 | 34.6 | 3.8% |
| **Average of the eight** | **21.6** | **8.4** | 23.7 | |
| 51 seconds of play with fights | 19.9 | 8.1 | | 5.8% |
| Slowest second of it | 12.9 | 4.1 | | |

The two modes use the same stored art and the same game code. **The CPU-only mode also
draws only half as many columns**, so the chip gives about 2.5 times the speed and
twice the detail from left to right.

With walls and floors only, all ten places give the same frame as the converter's own
renderer, with 0 different points.

## Waiting before every word, or not

The game reads the status register before every single word. That is the safe way, and the
way it is released. The chip is usually ready: it was not in 0 to 10.5% of the time. But
at the level start the SNES asks 5,489 times for 3,441 words, and **asking costs more time than
the waiting itself**.

The "faster port" build waits only where the chip has something to work out. Between the
words of one block it does not ask, because the chip takes a word sooner than the SNES
can send the next one. That gives 21.6 to 23.7 fps on average, and 13.0 to 18.2 in the slowest place.

It is correct in Mesen. Whether it is on a real cartridge is not known. If it is not, a word gets
lost and the two sides no longer agree. So it is only in the benchmark, which tries it as its
last step. Use it in a game only after such a test on real hardware.

A chip with no delay at all would not make this game more than about 12% faster. Fewer words, or
words that go over without asking, are worth as much as a faster program.

## Where the chip did not help

- **Close walls and monsters.** They have to be enlarged row by row on the 65816. The chip
  only says where.
- **Copying.** The DMA time and the copy to video memory are the same with or without it.
- **Monsters and items.** `CLIP` only hands out what the chip knows anyway. Scaling is
  solved by stored sizes.
- **Game rules.** Movement, doors, collisions and shots stay on the 65816. They are short jobs
  with a lot of data, and sending the data would cost more than the work.
- **Finding the walls.** The order and the list of possible walls come from the converter.
  In a level that is worked out while playing, this would be a job for the chip.
- **Small jobs.** Where one wall fills the view, as at the zigzag door, the chip adds only half
  as much again: 16.0 to 24.9 fps.

## Without the chip

At the start the game sends `IDENT` and compares both words with the ones from its own
build. If they differ, or no answer comes, it uses the CPU and never touches the port
again.

If the chip stops during play, the SNES is stuck in a wait loop. The screen interrupt counts
frames, and after 2 seconds without a finished one it leaves that loop, turns the chip off and
starts the frame again on the CPU. So a lost word costs 2 seconds, not the game.
The wait loops need no counter of their own this way, so each one stays short.

The CPU-only mode ([engine/engine_cpu.py](engine/engine_cpu.py)) does the same steps with
tables in place of divisions, in 56 double-width columns. It needs 94 KB of tables.

## The benchmark

`DSPXDOOM Benchmark.sfc` runs by itself in about three minutes and uses the same
`DSPXDOOM.BIN`. The frame rate is shown at the top.

| Step | What happens |
| --- | --- |
| 0 | console type; `IDENT` 2,048 times |
| 1 | a special build counts how long the SNES waits for the chip |
| 2 | with the chip: eight places, then 51 seconds of recorded play with fights |
| 3 | 64 frames, compared with the checksums from the converter |
| 4 | the same as step 2 on the CPU only |
| 5 | the 64 frames again with the faster port |
| 6 | the eight places with the faster port |

Then it shows three result pages: **A** turns the page, **START** runs it again. The results also go into the save RAM, with
[bench/record.asm](../../bench/record.asm). Before step 5 the save is closed, so if the faster port hangs a
real console, everything up to there is kept. Read a save on the PC:

```
python bench/read_save.py "DSPXDOOM Benchmark.srm"
```

Besides the usual entries it writes:

| Tag | Words |
| --- | --- |
| `DR` | step 1: place (8 is the recorded play), scanlines per frame, scanlines waited, times asked, pieces named |
| `SM` | samples taken during play, samples that found the SNES in a wait loop. Rough, and too high |
| `CP` | frames checked, right ones, mode |
| `PH` | mode, 0, one checksum for each of the eight places |
| `CC` | first wrong frame: mode x 256 + place, then a sum for each of the 112 columns |
| `LO` | the chip stopped: step, place, tries until it answered again (`$FFFF`: never), 1 if it works again |

Mode 0 is the chip, 1 the CPU, 2 the faster port. The code is in
[engine/engine_bench.py](engine/engine_bench.py).

One lesson: do not measure short waits by sampling from an interrupt. The chip is ready
again before the interrupt looks, and the result was far too high. Count the loops
that found the chip busy instead.

## What you can reuse

- **Answers as DMA settings.** This works for any game that copies ready-made pieces: tiles,
  scaled sprites, columns.
- **A cheap question first**, and the rest of the data only on a yes.
- **State on the chip.** A list of open rows, a camera, or a depth per column stays there
  and never crosses the port.
- **Message numbers that are jump table offsets**, one routine for each case.
- **The watchdog** in the screen interrupt, in place of a limit in every wait loop.
- **One source for both sides.** Tables and rounding of the chip program come from the
  converter, and a renderer in Python with the same rounding
  ([convert/ref.py](convert/ref.py)) gives exact frames to test against.
- **The sound driver.** [sound/player.asm](sound/player.asm) is 525 bytes and plays a song with
  effects on top. [convert/sound.py](convert/sound.py) turns a song in the WAD's format into
  data for it, with instruments calculated from the WAD's AdLib settings. It does not use the chip.

| Folder | Holds |
| --- | --- |
| `chip/` | the chip program and its generator |
| `engine/` | the 65816 code: walls, CPU-only walls, things and game, sound, benchmark |
| `convert/` | WAD reader, stored sizes, visible walls, sprites, sound, reference renderer, ROM builder |
| `sound/` | the driver for the sound chip |
| `tests/` | checks that run in Mesen |

`engine/bench_path.json` is the way walked in the benchmark: positions, angles and
buttons from an automatic run of this engine.

## Not done, not tested

- A real console and a Super EverDrive X6.
- Only E1M1. There is no title screen, menu, automap or level statistics.
- Imps do not throw fireballs. Monsters can walk through each other. There is no fist, so
  you cannot fight without ammunition.
- Exploding barrels, armor, picking up the shotgun, and the secret places were built but not
  tested one by one.
- Effects are stored at 4 to 8 kHz, and 98 of the song's 2,332 notes are left out or cut short.

An automatic player that uses only the joypad reaches the exit area with the chip and
on the CPU. Its health was topped up on the way.

## Build it

You need your own `DOOM1.WAD` from the free shareware version 1.9 (SHA-1
`5b2e249b9c5133ec987b3ea77596381dc0d6bc1d`), and Python 3.11 with numpy. No level, artwork, music or
finished game is stored here, so do not ask for one. The ROMs you build contain data from the
WAD: keep them to yourself.

From the top of this repository:

```
python examples/doom/make_doom.py "path to/DOOM1.WAD"
```

The first build takes about two minutes, later ones under a minute. `--skill 1` to `--skill 5` changes the monsters (3 is
normal). `--only game` or `--only benchmark` builds one of them. In `build/dspx` you get:

| File | For |
| --- | --- |
| `DSPXDOOM.sfc` | the game |
| `DSPXDOOM Benchmark.sfc` | the benchmark |
| `DSPXDOOM.BIN` | the chip program for both |
| `DSPXDOOM (Mesen).sfc`, `DSPXDOOM Benchmark (Mesen).sfc` | the Mesen emulator only |

For a Super EverDrive X6, never use a Mesen file. The chip is used only if the card's menu
loads `DSPXDOOM.BIN`; see [docs/card.md](../../docs/card.md). Otherwise the game runs on the
CPU: about 6 fps at the start, with coarser columns.

**Buttons:** D-pad walks and turns, L and R step sideways, B fires, A opens doors and uses
switches, X changes the weapon, holding Y walks slowly, START turns the music off and on.

**Checks**, after a build, with Mesen 2.1.1 and Pillow. Set `MESEN` to the path of the program first.

| Command | Checks |
| --- | --- |
| `python tests/shot.py` | ten places against the reference renderer, and their speed. `--cpu`, `--things` |
| `python tests/walk.py 65 --god` | plays from the start to the exit area. `--cpu` |
| `python tests/fail.py` | a chip that does nothing, a word lost in mid game, the lift, the exit |
| `python tests/words.py` | words and DMAs per frame |
| `python tests/bench.py NAME --short` | a shortened benchmark, its result pages and its save |

After a change to `chip/gen_chip.py`, run it to write `doom.asm` again. After a change to
`sound/player.asm`, run `sound/build.py` with the folder of wla-spc700.

## Sources

The WAD reader was written from public descriptions of the file format. Monster health,
sizes and item values are those of the original game, so that it plays alike. Ideas came from many ports, for example
stored wall columns and drawing from near to far. No code from the Doom source or from any port was copied.
