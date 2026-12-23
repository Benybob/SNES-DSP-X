# How Doom runs on a SNES without a Super FX

This is the story of the port in plain English. The technical side is in the [README](README.md).

## The short answer

The Doom cartridge of 1995 had a second processor in it, the Super FX 2, that **drew the picture**. This
version has no such helper. It gets by with a much smaller one, and it works because of three ideas:

1. **Most of the drawing is done before the game starts.** A PC scales and shades every wall, monster
   and item in many sizes, once, and stores the results in the cartridge.
2. **The small chip only decides what goes where.** That is what DSP-X does here. It never touches a pixel.
3. **The SNES copies.** It has hardware that moves blocks of memory quickly without its processor
   doing the work. Most of the picture is made of such copies.

So the question is no longer "can the SNES draw Doom?" but "can it be told quickly enough which pieces to
copy?" It can: in the emulator, the eight test places average about 28 frames per second.

## Why Doom was so hard for the SNES

The SNES was made for flat backgrounds and sprites. Doom needs three things it is bad at:

- **Math.** Every wall has to be turned, moved and divided by its distance. The main processor has no
  division instruction, and its helper circuits only handle small numbers.
- **Scaling.** Each column of a wall has another size, and so has every monster. The SNES cannot scale
  sprites at all.
- **Moving pixels.** The SNES does not have a simple picture in memory to paint on. A finished picture must
  be copied to video memory in the short time in which the screen is dark.

The Super FX solved the first two by brute force. It reads the game's ROM by itself, has memory of its own,
and draws the pixels there. The SNES only had to put the result on the screen.

## What DSP-X is

Many SNES games, such as Super Mario Kart and Pilotwings, had a chip called DSP-1. It is a small math processor
from NEC. The Super EverDrive X6 cartridge has this processor built in, and it is loaded from a file on the SD card.
DSP-X is a program we wrote for that processor in place of Nintendo's. No new hardware is needed.

It is tiny:

| | |
| --- | --- |
| Room for the program | 2,048 instructions; Doom uses 1,351 |
| Working memory | 256 numbers |
| What it can see | nothing but the numbers the SNES hands it, one at a time |

It cannot read the ROM, the SNES's memory or the screen. **So it can never draw like a Super FX.** What it can do is
multiply very fast and remember a few things. The whole engine is built around that.

## Who does what

| | Its job |
| --- | --- |
| **The PC, once** | prepares walls, monsters and items in up to 40 sizes, darker with distance; works out which walls can be seen from each part of the level |
| **The DSP-X chip** | works out which walls are really in view, how big each column is, and which prepared piece fits |
| **The SNES** | runs the game, asks the chip about walls, and copies the pieces it names |

That is why the ROM is 4 MB, twice the size of the 1995 cartridge, for a single level: 2.6 MB of it are
walls in many sizes. We trade space for time.

## One frame, step by step

1. The SNES tells the chip where you stand and which way you look.
2. It goes through the walls near you, the closest first. For each one it asks: "Here are its two ends. Can
   anybody see it?" Often the answer is no, and that costs only a few numbers.
3. If the answer is yes, the SNES sends the wall's heights and where its art lies.
4. The chip goes through the screen from left to right, column by column. For each column it works out the
   distance and picks the stored size that fits. Then it answers with something like: *copy 38
   bytes from this place in the ROM to that place in the picture.*
5. The SNES puts these numbers straight into its copy hardware. It does no math with them. While it copies,
   the chip already works on the next column.
6. The chip remembers which part of every column is still empty. So nothing is drawn twice, and when the
   screen is full, both stop.
7. Then come monsters and items, from the farthest to the nearest, then the weapon and the status bar.
8. The finished picture goes to the screen.

At the start of the level, that is 74 questions about walls, 1,148 numbers sent, 2,419 numbers back, and
about 800 copies. For one frame.

## A few shortcuts

- **Floors and ceilings** have no pattern, only a color that gets darker with distance. For one height,
  that is always the same strip of colors. So a floor is just another piece to copy.
- **The picture** is 112 x 72 points and the SNES enlarges it to twice the size (Mode 7). That keeps the number of
  points small, in 256 colors.
- **The weapon and the status bar** are normal SNES sprites and tiles. They cost almost nothing.
- **Music and sounds** are played by the SNES's sound chip on its own.
- **Walls right in front of you** are larger than anything stored. The SNES has to stretch those itself, and that is
  still the slowest thing in the game.

## Why turning looks smoother than the frame rate

New pictures arrive about 16 to 40 times per second. But the screen is updated 60 times. When you turn, version 2 moves the last
picture sideways on every screen update by just the angle you turned, until the next one is ready.
It also draws each picture for where you *will* look when it appears. So turning follows the pad at 60 Hz.
Walking still moves at the frame rate.

## What made version 2 faster

| Change | What it does |
| --- | --- |
| Shorter lists | the list of walls now depends on where you look, not only on where you stand. The SNES no longer steps over the walls behind you |
| The chip helps with monsters | it works out where they are on the screen; the SNES did that before |
| Heights are remembered | each room is worked out once, and again only when you or the room moves up or down |
| Quicker stretching | a stretched pixel is read once and written several times |
| Less asking | "are you ready?" before every number cost more time than the chip ever needed. The game now tests at every start whether your cartridge is fine without most of these checks |

If that test fails, or a number gets lost later, the game goes back to asking every time.

## How fast it is

Frames per second (fps) in the Mesen emulator, whole game, with monsters:

| Place | Version 1 | Version 2 | Version 2 without the chip |
| --- | --- | --- | --- |
| Level start | 19.6 | 23.2 | 5.7 |
| Start hall | 19.2 | 25.7 | 5.9 |
| Zigzag door | 24.9 | 37.7 | 19.6 |
| Zigzag room | 21.1 | 26.4 | 9.4 |
| Outdoor view | 22.4 | 31.0 | 7.6 |
| Computer room | 19.5 | 23.2 | 5.9 |
| Right against a wall | 13.0 | 16.3 | 3.9 |
| Exit area | 33.0 | 38.9 | 13.4 |
| **Average** | **21.6** | **27.8** | **8.9** |

The last column shows what the chip is worth. And without the chip, the picture has only half the detail from left to
right.

## What it is not

- **Not proven on a real console.** Everything here was measured in an emulator. A real Super EverDrive X6 has
  not run it yet.
- **Not the whole game.** It is the first level of the free shareware version. Because of the many stored
  sizes, only two or three levels would fit on the largest ROM that the cartridge takes.
- **Not a full Doom yet.** There is no menu, map or saving, imps do not throw fireballs, and the floors have no
  pattern.
- **Not a replacement for the Super FX.** That chip can draw anything it is told to. This one only works because
  the engine was built around copying pieces that already exist.

## How we know it works

The converter has its own slow and exact version of the renderer. At ten places in the level, the SNES picture
is compared with it point by point: walls and floors have **0 different points**. An automatic player walks
from the start to the exit, with and without the chip. And we break things on purpose: a chip that never answers, a
number that gets lost. The game must go on each time, and it does, if need be by restarting the level or
on the SNES alone.

The engine was written from scratch. Many Doom ports, including the published source of the 1995 SNES version,
were read for ideas. No code was copied from any of them.
