# Command reference

These are the ready-made commands of [DSP-X](../README.md), exactly as the shared DSP-5
program has them. In a DSP-X program only the numbers are yours, `IDENT` answers `$00D8`
and your program's ID, and `CAPS` answers your highest number.

DSP-5 is a program for the NEC uPD77C25. The SNES sees the same port it
sees with DSP-1: one data register and one status register. Every value
on that port is a 16-bit word, low byte first, then high byte. The
program answers a command with a fixed number of words and then waits
for the next command.

This file is the contract. The tests in `tests/test_host.py` and the
demo ROM check the examples below.

## Port

On a LoROM cartridge the window is in banks `$30`–`$3F` and `$B0`–`$BF`.

| Address | Register |
| --- | --- |
| `$xx8000` | data |
| `$xxC000` | status |

The demo uses `$308000` and `$30C000`. A 16-bit CPU access touches the
register twice, low byte then high byte. An 8-bit pair does the same
thing. Status bit 7 is RQM. The DSP sets it when it wants the next
word, and clears it when the SNES has transferred both bytes.

Poll RQM before every word. Give up after a few thousand polls. A
missing chip, or a program that is not DSP-5, must not hang the SNES.
The demo uses 16384 polls.

A HiROM game such as Final Fantasy III (US) would use `$6000`–`$7FFF`
in banks `$00`–`$1F` instead, and only in a bank the game does not
already occupy. The demo itself is LoROM.

The high byte of a command word is ignored. The opcode is the low byte.

## Number formats

One format is used everywhere.

| Name | Meaning |
| --- | --- |
| Angle | `0` through `65535` is one full turn. `0` is the +X axis. Angles increase counter-clockwise. |
| Q1.15 | Signed fraction. `$7FFF` is the largest positive value (just under +1). `$8000` is exactly -1. Sine and cosine use this. |
| Q8.8 | Signed fixed point with 8 fraction bits. `$0100` is +1. `$FF00` is -1. `$0080` is +0.5. Matrix entries, points, scale, and Mode 7 A/B/C/D use this. |

Q8.8 multiply results are reliable while both factors are in about
-8 to +8 (`$F800` through `$0800`). Outside that range the 16-bit
product saturates. The demo stays inside the range.

### Rounding

A Q8.8 value times a Q1.15 value keeps the high half of the 32-bit
product and adds one when the discarded half is at least half an LSB.
` $0100 * $7FFF ` (1.0 times the sine of 90 degrees) therefore comes
back as `$0100`, not `$00FF`.

The same rule makes the Mode 7 example below `$2000`. The unrounded
shift would be `$1FFF` (`8192 * 32767 / 32768 = 8191.75`). DSP-5 rounds
that up to `$2000`.

## State the commands share

`RESET` and power-on set:

| Item | Value |
| --- | --- |
| Matrix | Identity. Nine Q8.8 words, row by row: `$0100, 0, 0, 0, $0100, 0, 0, 0, $0100` |
| Camera X, Y, Z | 0 |
| Camera angle | 0 |
| Camera scale | `$0100` (1.0) |
| Camera pitch | 0 |

`IDENT` does not clear this state. `SET_MATRIX` and `SET_CAMERA`
replace it. `PROJECT` uses the matrix only. Camera X, Y, and Z are
stored and restored by `RESET`, and `PROJECT` does not subtract them.
Translate the points, or fold the translation into the matrix, before
`PROJECT`. Camera angle, scale, and pitch are what `MODE7` reads.

## Commands

A command that needs no argument still has an opcode word. After the
answer, the chip waits for another opcode. A count of zero on
`ROTATE`, `PROJECT`, or `MODE7` consumes the count and returns no
result words.

`ROTATE` and `PROJECT` answer each point before they take the next one.
Send the opcode, the count, and for `ROTATE` the angle. Then, for each
point, send its words and read its two result words. Do not send the
whole list first: the chip is waiting for a read, takes the next write
in its place, and the results are lost without an error.

```
out to DSP:   0007 0002 4000
out to DSP:   0100 0000
in from DSP:  0000 0100
out to DSP:   0200 0000
in from DSP:  0000 0200
```

`MODE7` takes no words per line, so its results are read straight
through after the count.

### `$00` IDENT

No arguments. Two result words: `$00D5`, then version `$0100`.

```
in:  0000
out: 00D5 0100
```

### `$01` SET_MATRIX

Nine Q8.8 words, row by row. One result word: `$0001`.

```
in:  0001 0200 0000 0000 0000 0100 0000 0000 0000 0100
out: 0001
```

That matrix doubles X and leaves Y and Z alone.

### `$02` SET_CAMERA

Six words: X, Y, Z, angle, scale, pitch. X, Y, Z, scale, and pitch are
Q8.8. Scale is treated as non-negative. Pitch is a signed pixel count.
Angle is a full-turn angle. One result word: `$0002`.

```
in:  0002 0000 0000 0000 4000 0100 0000
out: 0002
```

That aims the Mode 7 camera 90 degrees to the left, with scale 1 and
no pitch.

### `$03` SINCOS

One angle. Two Q1.15 words: sine, then cosine.

The four axes are exact:

| Angle | Sine | Cosine |
| --- | --- | --- |
| `$0000` | `$0000` | `$7FFF` |
| `$4000` | `$7FFF` | `$0000` |
| `$8000` | `$0000` | `$8000` |
| `$C000` | `$8000` | `$0000` |

Other angles come from a 257-word quarter sine. Index 0 is sin(0) and
index 256 is sin(90 degrees), so the ends of the quarter meet the axes.
`$2000` (45 degrees) returns the same table value for sine and cosine.
In the image built with this repository that value is `$5A82`.

### `$04` ATAN2

Two words, X then Y. One angle.

| X | Y | Result |
| --- | --- | --- |
| `$0100` | `$0000` | `$0000` |
| `$0000` | `$0100` | `$4000` |
| `$0100` | `$0100` | `$2000` |
| `$FF00` | `$0000` | `$8000` |
| `$0000` | `$FF00` | `$C000` |
| `$0000` | `$0000` | `$0000` |

Equal magnitudes are the 45-degree case and return `$2000` in the
matching quadrant. A component of `$8000` is clamped to `$7FFF` before
the ratio. Other ratios use a 256-word table of `atan(i/256)`.

Quadrants, with `base` the 0-to-45-degree lookup:

| X | Y | Result |
| --- | --- | --- |
| positive | non-negative | `base` |
| negative | non-negative | `$8000 - base` |
| negative | negative | `$8000 + base` |
| non-negative | negative | `-base` |

### `$05` DISTANCE

Three signed words: dx, dy, dz. One unsigned result,
`sqrt(dx*dx + dy*dy + dz*dz)`. Pass `dz = 0` for a 2D distance.
The square root saturates at `$7FFF`.

| Input | Result |
| --- | --- |
| `3, 4, 0` | `5` |
| `6, 8, 0` | `10` |
| `0, 0, 0` | `0` |

These inputs are plain integers, not Q8.8.

### `$06` RECIPROCAL

One Q8.8 word. Two result words: the Q1.15 reciprocal, then flags.

The value is `1 / (n / 256)`, saturated to the Q1.15 range. Bit 0 of
the flags is set when the input was zero, and the value is then
`$7FFF`. Bit 1 is set when the result was saturated.

| Input | Value | Flags |
| --- | --- | --- |
| `$0200` (+2.0) | `$4000` | `$0000` |
| `$0100` (+1.0) | `$7FFF` | `$0002` |
| `$FE00` (-2.0) | `$C000` | `$0000` |
| `$0000` | `$7FFF` | `$0001` |

+1.0 does not fit in Q1.15, so it saturates. A negative input returns
a negative reciprocal.

### `$07` ROTATE

One count (`1` to `16`), one angle, then `count` pairs of Q8.8 X,Y.
Each pair comes back as X', Y' before the next pair is sent:

```
X' = X * cos - Y * sin
Y' = X * sin + Y * cos
```

A count of 0 returns no words. A count above 16 is not clamped; send
1 to 16.

| Input | Output |
| --- | --- |
| count 1, angle `$4000`, point (`$0100`, `0`) | `0000 0100` |
| count 1, angle `$8000`, point (`$0100`, `0`) | `FF00 0000` |
| count 1, angle `$C000`, point (`$0100`, `0`) | `0000 FF00` |

### `$08` PROJECT

One count (`1` to `16`), then `count` points of Q8.8 X, Y, Z.
Each point is multiplied by the stored matrix. The result is two
Q8.8 screen words, read before the next point is sent:

```
sx = (rx << 8) / rz
sy = (ry << 8) / rz
```

If `rz` is below `$0040` (0.25), including zero and negative values,
the divisor used is `$0040`. A result too large for Q8.8 is limited to
`$7FFF`, or `$8001` when it is negative. A count of 0 returns no words.

With the identity matrix:

```
in:  0008 0001 0100 0200 0400
out: 0040 0080
```

With the X-doubling matrix from `SET_MATRIX`:

```
in:  0008 0001 0100 0000 0400
out: 0080 0000
```

### `$09` MODE7

Two words: the first scanline, then a count of 1 to 16. Each scanline
returns four Q8.8 words in PPU order: A, B, C, D.

```
horizon    = 112 - pitch
rel        = max(1, scanline - horizon)
line_scale = min($7FFF, (scale << 8) / rel)
A = D      = round(line_scale * cos)
B          = round(line_scale * sin)
C          = -B
```

Angle, scale, and pitch come from `SET_CAMERA`. After reset they are
0, `$0100`, and 0. A count of 0 consumes the scanline number and
returns no words.

Default camera, scanline 120, one line:

```
in:  0009 0078 0001
out: 2000 0000 0000 2000
```

`120 - 112 = 8`, and `(1.0 << 8) / 8 = $2000`. Cosine of 0 is `$7FFF`,
and the rounding rule keeps `$2000`.

After `SET_CAMERA` with angle `$4000` (sine of 90 degrees, cosine 0):

```
out: 0000 2000 E000 0000
```

`$E000` is `-$2000`.

Sixteen lines is the cap because the chip has 256 words of RAM and a
full 224-line frame would not fit. Issue the command again for the
next band.

### `$0A` DOT

Six Q8.8 words, as three pairs `(x1, x2)`, `(y1, y2)`, `(z1, z2)`.
One Q8.8 word, the sum of the three products.

```
in:  000A 0100 0200 0000 0000 0000 0000
out: 0200
```

That is `(1, 0, 0)` dot `(2, 0, 0)`.

### `$0B` RESET

No arguments. Restores the power-on state. One result word: `$000B`.
A following `IDENT` still returns `$00D5`, `$0100`.

### Any other opcode

One result word: `$FFFF`. No further argument words are consumed.
The next word the SNES sends is a new opcode. `$00EE` is the value
the demo uses for this check.

Opcodes `$0C` to `$13` were added after the first release. `IDENT` still
returns version `$0100`, because every older command answers as before.
Send `CAPS` to find out whether they are there.

### `$0C` CAPS

No arguments. One result word: the highest opcode this program knows,
`$0013`. The first release does not know `$0C` and returns `$FFFF`, like
any unknown opcode, so this is safe to send after a good `IDENT`.

```
in:  000C
out: 0013
```

### `$0D` SET_VIEW

Ten words that describe a first-person view. One result word: `$000D`.
`ANGLES`, `WALL`, `SPRITE`, and `BILLBOARD` read it. Send it once per picture, before
any of them. There is no default view, and `RESET` does not clear one.
It is separate from the matrix and from `SET_CAMERA`.

| Word | Meaning |
| --- | --- |
| x, y | Eye position on the map, Q8.8 tiles, 0 up to 64. Map y grows **downwards**. |
| angle | Where the eye looks. `0` is +x, `$4000` is up the map (-y). |
| focal | Focal length in screen columns, Q8.8. |
| centre | The column straight ahead, Q8.8. |
| height | Wall height scale, Q8.8. A wall one tile away is this many rows high. |
| setback | `SPRITE` takes this off the depth before it works out the size, Q8.8 tiles. `0` for none. |
| columns | Width of the view in columns. |
| sine, cosine | Q1.15, for `SPRITE` only. Pass the pair your game uses for sprites. |

```
in:  000D 0800 0800 0000 589A 3873 5998 0040 0070 0000 7FFF
out: 000D
```

That is an eye at (8, 8) looking along +x, with a 112-column view, a focal
length of 88.6 columns, and a height scale of 89.6 rows. The examples below
follow it.

### `$0E` ANGLES

Four words: x1, y1, x2, y2, two map points in the units of `SET_VIEW`.
Two result words: the angle to each point, measured from the view angle.
`$0000` is straight ahead and `$4000` is a quarter turn to the left. Unlike
`ATAN2` it interpolates its table. The error is about 1.5/65536 of a turn.
A point at the eye returns minus the view angle.

```
in:  000E 0A00 0800 0800 0600
out: 0000 4000
```

The chip works out the second angle while the first is being read.

### `$0F` WALL

One flat wall, column by column. Five words, then two result words for each
column.

| Word | Meaning |
| --- | --- |
| angle | View angle minus the direction of the wall's normal. The normal points from the eye to the wall. |
| distance | From the eye to the wall's plane, Q8.8 tiles. A negative distance mirrors the texture. |
| offset | Texture position at the foot of that normal, Q8.8 tiles. |
| first | First column. |
| count | Number of columns. `0` returns no result words. |

| Result | Meaning |
| --- | --- |
| position | Texture position, Q6.10 tiles. The low 4 bits are zero. The low 10 bits are the place inside the tile. |
| half height | Rows from the horizon to the top of the wall, Q8.8. It is limited to `$7FFF`. |

```
in:  000F 0000 0200 0800 0036 0004
out: 2030 1663 2020 1663 2000 1663 1FF0 1663
```

Every column asked for has to see the wall's plane in front of the eye.
Clip the run first, for example with the two results of `ANGLES`. The chip
works out the next column while the SNES draws this one, so read a column,
draw it, then read the next. Read every column you asked for.

### `$10` SPRITE

This one repeats the arithmetic of one game. For anything new use
`BILLBOARD`.

An upright sprite at a map point. Three words: x, y, and its width in
texels, where 64 texels are one tile. The first result word is half its
height in rows, Q8.8. **`0` means it is not in view, and no more words
follow.** Any other value is followed by three words:

| Result | Meaning |
| --- | --- |
| first, last | Signed columns, not clipped to the view. |
| step | Texels per column, Q8.8. |

```
in:  0010 0A00 0800 0020
out: 19A7 002C 0044 0147
in:  0010 0600 0800 0020
out: 0000
```

A sprite is not in view when it is behind the eye, when it is 1.5 times as
far sideways as ahead or more, when it is less than a column wide, or when
all of it is off the view. The middle of the view here is `columns / 2`, not
the `centre` of `SET_VIEW`. Every step drops its fraction. That is on
purpose: it gives the same columns as the integer math of the game this was
written for, and that game aims with them. `ref_sprite` in
`tests/test_host.py` is the exact arithmetic.

### `$11` BILLBOARD

An upright picture at a map point: any width, any height, on the floor, in
the air, or hanging. It uses the angle, focal length, and centre of
`SET_VIEW`, so it lines up with `WALL`. It ignores `setback` and the sine and
cosine words. Added after `$10`, so check that `CAPS` returns `$0011` or more.

| Word | Meaning |
| --- | --- |
| x, y | The middle of its foot on the map, in the units of `SET_VIEW`. |
| width, height | Its size, Q8.8 tiles, up to 63. |
| base | Its foot above the eye, signed Q8.8 tiles. With the eye half a tile up, `$FF80` stands on the floor. |
| texels | How many texels the picture is across, 1 to 255. |

The first result word is the depth. **`0` means it is not in view, and no
more words follow.** Any other value is followed by six words:

| Result | Meaning |
| --- | --- |
| depth | Straight ahead from the eye, Q8.8 tiles. Use it to sort and to shade. |
| first, last | The columns to draw, already clipped to the view. |
| position | Texture position in the first column, Q8.8 texels, unsigned. |
| step | Texels per column, Q8.8, unsigned. |
| top, bottom | Rows above the horizon, signed Q8.8, at most `$7FFF` either way. Not clipped. |

```
in:  0011 0A00 0800 0100 0100 FF80 0040
out: 01FF 0023 004E 0104 0171 1666 E99A
in:  0011 0600 0800 0100 0100 FF80 0040
out: 0000
```

Add `step` to `position` for each column after the first. The high byte is
the texel, and it never reaches `texels`, so the last column cannot read past
the picture. A column is drawn when its number is at or right of the left
edge and left of the right edge. For square texels, the step from row to row
is `step * focal / height` of the view, which is a constant you can work out
once.

Something is not in view when it is less than 1/16 tile ahead or behind the
eye, when it or one of its edges is 64 tiles away or more, or when no column
falls on it. The view may have up to 127 columns on either side of its centre,
and the focal length must be at least 16 columns.

The depth can be read as soon as the chip knows the picture is in view; it
works out the rest meanwhile. The edges are within 0.02 column of the exact
place, and the texture within one texel or one column, whichever is more.

### `$12` SCREEN

How drawing coordinates map to the picture, for `POLYGON`. Six words, and one
result word: `$0012`. Send it once before the first `POLYGON`, and again when the
view changes. There is no default screen, and `RESET` does not clear one. Check
that `CAPS` returns `$0013` or more.

| Word | Meaning |
| --- | --- |
| x scale | Q2.14, below `$8000`. `$4000` is 1:1. |
| x offset | Added after scaling. |
| width | Of the drawing area, before scaling. |
| y scale | Q2.14, below `$8000`. |
| y offset | Added after scaling. |
| height | Of the drawing area, before scaling. |

A scaled x or y, with its offset, must stay at or below 255.

```
in:  0012 4000 0000 0100 4000 0000 00E0
out: 0012
```

That is a plain 256 by 224 picture.

### `$13` POLYGON

The left and right edge of a filled polygon on every row it covers. The chip
clips it to the screen. It does not draw: the SNES fills each row.

| Word | Meaning |
| --- | --- |
| x, y | The centre of the shape, signed, in drawing coordinates. |
| zoom | In 1/64. `$0040` is full size. 1 to `$03FF`. |
| shape | The bytes below, two to a word, first one low. Pad an odd count with one byte. |

The shape is `width`, `height`, `n`, `left`, `right`, then `n` times `y`, `left`,
`right`. All are unsigned bytes measured from the top left of the box. The first
pair is at the top, `y` counts down from there and must not go backwards, and the
edges run straight from one pair to the next. `n` is 1 to 72. The two edges may
cross. The lines filled are 0 to `last y - 2`, so a last `y` of 4 fills 3
lines. Make the last `y` one larger if the shape must touch one below it.

The first result word is the first row. **`$FFFF` means the shape is out of view,
and no more words follow.** After any other value comes one word per row, going
down, until an end mark:

| Result | Meaning |
| --- | --- |
| right << 8, left | The columns to fill, both included, already clipped. |
| `$00FF` | Nothing on this row. Go to the next one. |
| `$00FE` | End. Not a row. |

```
in:  0013 0064 0032 0040 0408 0401 0404 0800
out: 0030 6464 6563 6662 00FE
```

That is a triangle 8 wide and 4 high around (100, 50), after the `SCREEN` above.
Read every word up to the end mark before the next opcode. The chip works out the
next row while you fill this one. When the y scale puts several lines on one row,
the first of them counts.

## What was left out

DSP-1 splits its program into separate attitude paths, mixes several
fixed-point layouts in one command, and keeps rounding quirks that
Pilotwings and Mario Kart depend on. DSP-5 drops that layout. It also
has no single-multiply command and no data-dump command. The SNES CPU
already multiplies one pair faster than a round trip through this port.
The chip pays off when the SNES hands it a list: a rotation, a set of
points, a Mode 7 band, or the columns of a wall.

DSP-5 does not search for primes, mix audio, compress bytes, or draw
pixels. The data ROM holds the sine table and the arctangent table and
nothing copied from a Nintendo DSP image.
