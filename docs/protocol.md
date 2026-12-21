# DSP-5 protocol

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

## What was left out

DSP-1 splits its program into separate attitude paths, mixes several
fixed-point layouts in one command, and keeps rounding quirks that
Pilotwings and Mario Kart depend on. DSP-5 drops that layout. It also
has no single-multiply command and no data-dump command. The SNES CPU
already multiplies one pair faster than a round trip through this port.
The chip pays off when the SNES hands it a list: a rotation, a set of
points, or a Mode 7 band.

DSP-5 does not search for primes, mix audio, compress bytes, or draw
pixels. The data ROM holds the sine table and the arctangent table and
nothing copied from a Nintendo DSP image.
