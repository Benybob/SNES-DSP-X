# Example: Doom's first level with DSP-X, version 2

The same new engine as [version 1](../doom/README.md), faster and smoother: E1M1 of the shareware Doom on a
SNES, with its own DSP-X chip program and without a Super FX. **[How it works, in plain English](HOW-IT-WORKS.md).**

In Mesen the eight benchmark places average **27.8 frames per second (fps)**, 21.6 in version 1 and 8.9 on the CPU
alone. Turning moves at 60 Hz. **It has not been tried on a real console yet.** The slowest case, a wall
right in front of the player, is 16 fps with the chip and 4 without.

Version 1 stays where it is. The two have different chip programs, so version 2 has its own name, `DSPXDMV2`. Both
can be on one card.

[What is new](#what-is-new) · [Commands](#the-commands) · [Quick port](#the-quick-port-and-its-test) ·
[60 Hz turning](#turning-at-60-hz) · [When something breaks](#when-something-breaks) · [Words](#words-and-time-per-frame) ·
[Measured](#measured) · [Tried and dropped](#tried-and-dropped) · [Build it](#build-it)

How a wall goes over the port word by word, floors, monsters and the sound are described in the
[README of version 1](../doom/README.md#a-wall-word-by-word). They work the same way here.

## What is new

| Change | Where | Effect |
| --- | --- | --- |
| Lists of walls for each area **and each eighth of a turn** | `convert/build_rom.py` | the SNES no longer steps over the walls behind the player. The chip gets slightly more questions: 536 instead of 487 in the ten places |
| `POINT`: the chip turns monsters and items into the view | `chip/gen_chip.py`, `engine/engine_things.py` | replaces four multiplications on the SNES for each of them |
| Heights of a room, seen from the eye, are kept until the eye or the room moves | `heights` in `engine/engine.py` | most walls need no height math |
| The next wall's record is fetched while the chip answers | `wnext`, `wsend` | the two overlap |
| Enlarged columns read each stored pixel once and write it several times | `convert/build_rom.py`, `m_nearu` | walls that are too close: 26 to 39 fps at the zigzag door |
| The game tests the quick port at every start | `port_test` | about 2 fps more, where the hardware allows it |
| The picture follows the turning at 60 Hz | `turn60`, `predict` | smooth turning at any frame rate |
| Way back after a lost word | `chip_fault`, `chip_sync` | the chip is used again, where version 1 went on without it |

## The commands

| Command | Sent | Read back | How often |
| --- | --- | --- | --- |
| `IDENT` `$00` | nothing more | signature, ID | at the start, and to find the chip again after a fault |
| `VIEW` `$01` | 8 words | nothing | once per frame |
| `SEG` `$02` | 7 words, then 5 to 25 more if the wall shows | 0, or a list of pieces for each column | once per wall |
| `CLIP` `$03` | first column, count | 1 word per column: its open rows | once per monster or item in view |
| `POINT` `$04` | x, y in quarter units | distance ahead, distance to the side | once per monster or item in the areas passed |
| `PTEST` `$05` | 6 words | the same 6, inverted | only in the test at the start |

The program takes 1351 of 2048 instructions and 910 of 1024 data words.

## The quick port and its test

Asking "are you ready?" before every word costs the SNES more time than the chip needs. Version 1 always
asked, because a real cartridge may be slower than Mesen. Version 2 holds the drawing code twice, and finds out which one
it may use. The test takes 0.6 seconds at every start:

1. `PTEST` 1,024 times: 6 words out and back with shorter gaps than the game ever has.
2. The view in four directions, drawn with both kinds of code. The checksums must agree.

Both are right: the quick code. Anything else: the careful one. The quick code still waits wherever the chip has
something to work out; only the words of one block go over without asking.

## Turning at 60 Hz

The screen interrupt counts the angle itself, once per screen update, and the game follows it. Each picture remembers the
angle it was drawn for. At every vertical blank the Mode 7 scroll register moves the picture by the difference, 112 points
per radian. Three things make that work:

- **Drawing ahead.** A picture is drawn for the angle at the middle of the time it will be on the screen. So the slide goes
  both ways and stays small: 25 points at most in the test, mostly under 8.
- **Edges.** The three tiles next to the picture repeat its edge, and a window hides everything outside the frame.
- **Aiming.** The gun does not move with the picture. A shot goes where the player really looks, not where the picture was drawn for.

When the player stands still, the offset is 0 and the picture is the exact one.

## When something breaks

The screen interrupt notices when no picture was finished for two seconds. Then:

| Fault | What happens |
| --- | --- |
| first time | the work memory is checked, the chip is asked for its name until it answers right three times, and the game goes on with the careful code |
| again | the CPU-only mode takes over |
| a crash | the game restarts, finds the chip again, and does not use the quick code |

`tests/fail.py` causes all of these.

## Words and time per frame

Whole game with monsters and items, counted at the port in Mesen by `tests/words.py`. "Asked" is how often the SNES read
the status register, with the quick code and with the careful one.

| Place | Walls sent | Seen | Words sent | Words read | Asked, quick | Asked, careful | Drawing, quick |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Level start | 74 | 32 | 1,148 | 2,419 | 3,741 | 5,888 | 41.0 ms |
| Start hall | 75 | 34 | 1,163 | 1,974 | 3,402 | 5,272 | 36.9 ms |
| Zigzag door | 2 | 1 | 44 | 677 | 253 | 743 | 25.2 ms |
| Zigzag room | 28 | 5 | 360 | 1,442 | 2,442 | 3,360 | 36.0 ms |
| Zigzag room, second place | 33 | 23 | 603 | 1,288 | 1,712 | 2,886 | 30.8 ms |
| Outdoor view | 48 | 22 | 729 | 1,864 | 3,048 | 4,418 | 30.7 ms |
| Outdoor view, second place | 63 | 38 | 1,128 | 2,154 | 3,454 | 5,309 | 36.3 ms |
| Computer room | 50 | 24 | 756 | 2,303 | 4,001 | 5,629 | 40.9 ms |
| Right against a wall | 125 | 44 | 1,788 | 3,115 | 5,690 | 8,517 | 58.3 ms |
| Exit area | 38 | 7 | 461 | 933 | 1,200 | 1,951 | 24.3 ms |

## Measured

Mesen 2.1.1, NTSC, the finished game with monsters, from the benchmark ROM. The game picks the quick port by itself when its
test passes, as it does in Mesen.

| Place, fps | Version 1 | Quick port | Careful port | CPU only | Chip not ready |
| --- | --- | --- | --- | --- | --- |
| Level start | 19.6 | **23.2** | 21.0 | 5.7 | 9.0% |
| Start hall | 19.2 | **25.7** | 23.2 | 5.9 | 8.4% |
| Zigzag door | 24.9 | **37.7** | 36.1 | 19.6 | 0.0% |
| Zigzag room | 21.1 | **26.4** | 25.2 | 9.4 | 8.0% |
| Outdoor view | 22.4 | **31.0** | 28.4 | 7.6 | 7.3% |
| Computer room | 19.5 | **23.2** | 21.5 | 5.9 | 10.4% |
| Right against a wall | 13.0 | **16.3** | 14.8 | 3.9 | 10.3% |
| Exit area | 33.0 | **38.9** | 36.5 | 13.4 | 4.1% |
| **Average of the eight** | 21.6 | **27.8** | 25.8 | 8.9 | |
| 51 seconds of play with fights | 19.9 | not measured | 21.7 | 8.3 | 6.3% |
| Slowest second of it | 12.9 | | 12.0 | 4.1 | |

The CPU-only mode draws half as many columns.

With walls and floors only, all ten places give the same picture as the converter's own renderer, with 0 different
points, in both port modes. In the benchmark, 64 of 64 pictures have the right checksum in both.

## Tried and dropped

- **A ROM of more than 4 MB.** The cartridge takes 7.5 MB, and more stored sizes would leave less to enlarge. But Mesen
  connects the DSP at no address when a game has the ExHiROM layout that such a ROM needs, so it cannot be tested there.
  Whether the X6 does is an open question.
- **The whole episode in one ROM.** The nine levels need 1.1 to 3.3 MB of wall art each at this quality.
- **Lists for 16 directions.** They took 114 KB more, and the wall art that had to go for them cost more than they gained.
- **Sliding the picture for walking, too.** A shifted picture is right for turning. For walking, near things would have to move
  more than far ones.

## Build it

You need your own `DOOM1.WAD` from the free shareware version 1.9 (SHA-1
`5b2e249b9c5133ec987b3ea77596381dc0d6bc1d`), and Python 3.11 with numpy. No level, artwork, music or
finished game is stored here, so do not ask for one. The ROMs you build contain data from the
WAD: keep them to yourself.

From the top of this repository:

```
python examples/doom-v2/make_doom.py "path to/DOOM1.WAD"
```

The first build takes about two minutes, later ones under a minute. `--skill 1` to `--skill 5` changes the monsters (3 is
normal). `--only game` or `--only benchmark` builds one of them. In `build/dspx` you get:

| File | For |
| --- | --- |
| `DSPXDMV2.sfc` | the game |
| `DSPXDMV2 Benchmark.sfc` | the benchmark, about three minutes; steps and results as in [version 1](../doom/README.md#the-benchmark) |
| `DSPXDMV2.BIN` | the chip program for both |
| `DSPXDMV2 (Mesen).sfc`, `DSPXDMV2 Benchmark (Mesen).sfc` | the Mesen emulator only |

For a Super EverDrive X6, never use a Mesen file. How to get the chip program into the cartridge is in
[docs/run.md](../../docs/run.md). Without it the game runs on the CPU: about 6 fps at the start, with coarser columns.

**Buttons:** D-pad walks and turns, L and R step sideways, B fires, A opens doors and uses
switches, X changes the weapon, holding Y walks slowly, START turns the music off and on.

**Checks**, after a build, with Mesen 2.1.1 and Pillow. Set `MESEN` to the path of the program first.

| Command | Checks |
| --- | --- |
| `python tests/shot.py` | ten places against the reference renderer, and their speed. `--safe` (careful port), `--cpu`, `--things` |
| `python tests/walk.py 65 --god` | plays from the start to the exit area. `--cpu` |
| `python tests/turn.py` | turning: angle, slide and pictures for every screen update. `-v` lists them |
| `python tests/fail.py` | silent chip, lost words, a wrong quick picture, the lift, the exit |
| `python tests/words.py` | words and DMAs per frame. `--safe` |
| `python tests/bench.py NAME --short` | a shortened benchmark, its result pages and its save |

## Not done, not tested

- A real console and a Super EverDrive X6.
- Only E1M1. There is no title screen, menu, automap or level statistics.
- Imps do not throw fireballs. Monsters can walk through each other. There is no fist, so
  you cannot fight without ammunition.
- Fights in narrow rooms are still the slowest part: the slowest second of the recorded play is 12.0 fps with the careful port.
- Exploding barrels, armor, picking up the shotgun, and the secret places were built but not
  tested one by one.

## Sources

The WAD reader was written from public descriptions of the file format. Monster health,
sizes and item values are those of the original game, so that it plays alike. Ideas came from many ports.
No code from the Doom source or from any port was copied.
