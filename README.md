# DSP-5

DSP-5 is an original program for the NEC uPD77C25, the DSP that Super
EverDrive X6 boards with the Cyclone IV already emulate. It is an 8192-byte
image: 2048 instructions of 24 bits, then 1024 data words of 16 bits.
This tree also builds a 32 KB LoROM demo that talks to the chip and
prints one line per command.

The image uses the same port a DSP-1 game uses. It does not replace
the five firmware files a retail DSP game loads, and it does not change
the FPGA bitstream. An unmodified Krikzz menu has no slot for this
file. The owner's X6 boots a private menu that loads `DSP5.BIN` when
the ROM title starts with `DSP5` and the header already requests a
DSP. That menu is not in this repository. Mesen can also run the image
when it is appended to the ROM.

[How it works](#how-it-works) is the short version. [docs/using.md](docs/using.md)
is the guide for a ROM hack or a homebrew: which port to use, how to
detect the program, and which work belongs on the chip. [docs/protocol.md](docs/protocol.md)
is the command contract.

[examples/wolf3d](examples/wolf3d/README.md) and
[examples/another-world](examples/another-world/README.md) are real games that use
the chip, with what they gained and what they did not.

## What a caller can do

The command set is fixed-width 16-bit words. Angles run from 0 to 65535
for one full turn. Sine and cosine are Q1.15. Points, the 3×3 matrix,
and Mode 7 A/B/C/D are Q8.8, the same fraction the PPU uses.

| Opcode | Name | Role |
| --- | --- | --- |
| `$00` | IDENT | Returns `$00D5` and version `$0100` |
| `$01` | SET_MATRIX | Stores nine Q8.8 matrix words |
| `$02` | SET_CAMERA | Stores position, angle, scale, and pitch |
| `$03` | SINCOS | Sine and cosine of one angle |
| `$04` | ATAN2 | Angle of an X,Y pair |
| `$05` | DISTANCE | Integer length of dx, dy, dz |
| `$06` | RECIPROCAL | Q1.15 reciprocal of a Q8.8 value |
| `$07` | ROTATE | Rotates 1 to 16 points by one angle |
| `$08` | PROJECT | Matrix times 1 to 16 points, then a perspective divide |
| `$09` | MODE7 | A, B, C, D for 1 to 16 scanlines |
| `$0A` | DOT | One Q8.8 dot product |
| `$0B` | RESET | Restores the power-on matrix and camera |
| `$0C` | CAPS | Highest opcode this program knows |
| `$0D` | SET_VIEW | Stores a first-person view for the next four |
| `$0E` | ANGLES | Angles from the view to both ends of a wall |
| `$0F` | WALL | Texture position and height for each column of a wall |
| `$10` | SPRITE | Size and columns of an upright sprite, in Wolfenstein's integer math |
| `$11` | BILLBOARD | The same for a picture of any size at any height: use this one in new work |
| `$12` | SCREEN | Stores how drawing coordinates map to the picture |
| `$13` | POLYGON | Left and right edge of a filled polygon on each row |

`$0C` to `$13` came later. The version word is still `$0100`; `CAPS` tells
the programs apart.

Any other opcode returns one word, `$FFFF`, and does not consume
arguments. `docs/protocol.md` is the contract, including the examples
the tests check.

`PROJECT` uses the matrix only. Camera X, Y, and Z are stored, and
`RESET` clears them. Fold a translation into the matrix, or translate
the points, before projecting. `MODE7` reads the camera angle, scale,
and pitch.

## How it works

The SNES never sees the multiply-accumulate unit. It sees one data
register and one status register. Every value is a 16-bit word, low
byte then high byte. Status bit 7 is RQM. The DSP sets that bit when
it wants the next byte, and clears it after both bytes of a word have
moved. Poll RQM, transfer one byte, poll again, transfer the other
byte.

The low byte of the first word is the opcode. The high byte is
ignored. The program then takes a fixed number of argument words and
returns a fixed number of result words. After the last result it waits
for another opcode. An opcode it does not know returns one word,
`$FFFF`, and does not consume arguments. The next word the SNES sends
is a new opcode.

Power-on and `RESET` store an identity matrix and a zero camera.
`IDENT` does not clear that state. `SET_MATRIX` replaces the nine
matrix words. `PROJECT` multiplies a point by that matrix and divides
by Z. It does not subtract the camera position stored by
`SET_CAMERA`. `SINCOS`, `ROTATE`, and `MODE7` share one angle unit:
`0` through `65535` is a full turn, `0` is +X, and the angle increases
counter-clockwise.

The chip pays off when the SNES hands it a list. One sine, one
distance, or one screen column is cheaper on the 65816, which already
has a multiplier at `$4202` and a divider at `$4204`. A batch of up to
16 points, or a whole run of wall columns, is the case this program is for. It cannot draw pixels, mix
audio, or read WRAM.

## What this tree keeps out

The program ROM is 2048 instructions, 7 of them still free, and the data ROM is the sine table
plus the arctangent table. There is no prime search, no audio mixer, no
compressor, and no pixel writer. The SNES CPU already multiplies one
pair on its own. The chip earns the round trip when the SNES hands it a
list of points, a band of Mode 7 lines, or a wall.

No Nintendo DSP firmware is in this repository. `DSP1.BIN`, `DSP1B.BIN`,
`DSP2.BIN`, `DSP3.BIN`, and `DSP4.BIN` on a cart are left as they are.
Do not paste those files, their bytes, or their checksums into this tree.

No license has been chosen yet. The source here is original work for
this project. Add a license file when you publish it.

## Layout

```
build.py                 assemble, test, and write build/
dsp/dsp5.asm             the uPD77C25 program
dsp/dspasm.py            assembler for that program
dsp/upd7725.py           clean-room core used by the host tests
snes/demo.asm            the 32 KB demo
snes/snesasm.py          65816 assembler used by the demo
snes/snes.py             65816 and PPU model used by the co-sim
snes/font.py             64 glyphs, ASCII $20-$5F, generated at build time
tests/test_host.py       command examples against the core
tests/test_demo.py       65816 smoke test and the demo co-sim
tests/mesen_demo.lua     Mesen 2.1.1 headless check
docs/protocol.md         port, formats, and every command
docs/using.md            calling DSP-5 from a hack or a homebrew
docs/menu.md             the launch menu that appends DSP-5 for Mesen
docs/testing.md          what was run and how to run it again
docs/card.md             where the files go on a Super EverDrive X6
docs/claude-x6-dsp5-access-prompt.md
                         paste-ready note for a caller on this X6
examples/wolf3d/         Wolfenstein 3-D hack that uses the wall and sprite commands
examples/another-world/  Another World hack that uses the polygon command
menu/menu.py             list library.txt and start Mesen
menu/library.txt         title, ROM path, and which DSP image to use
```

`build/` and `snes/font.bin` are generated. They are listed in
`.gitignore`.

## Build

Python 3.12 is enough. There are no packages to install.

```
python build.py
```

That command runs the host suite, the co-sim, and the launch-menu test, then writes:

| File | Size | Role |
| --- | --- | --- |
| `build/dsp5.bin` | 8192 | Program image. 2041 instructions are used; the rest is NOP padding. |
| `build/dsp5-demo.sfc` | 32768 | LoROM the EverDrive menu can list. |
| `build/dsp5-demo-mesen.sfc` | 40960 | The same ROM with `dsp5.bin` appended for Mesen. |

The demo header is patched after assembly. The title is `DSP5 DEMO`
(21 bytes, space padded), the map byte is `$20`, the chip byte is `$03`,
the ROM-size byte is `$05` (32 KB), SRAM size is 0, and the country
byte is `$01`. The checksum is the usual SNES sum: the four checksum
bytes are zeroed, `S` is the sum of every byte, the stored checksum is
`(S + $01FE) & $FFFF`, and the complement is that value XOR `$FFFF`.

## Test

`docs/testing.md` has the commands and the results from 2026-12-21.
Short version: `python build.py` passes, and Mesen 2.1.1's test runner
returns exit code 0 on `build/dsp5-demo-mesen.sfc`.

Mesen's log names the coprocessor DSP1B. That is the slot selected by
an unknown title. The appended 8192 bytes are the program it runs.
IDENT returning `$00D5` is how the demo tells that image from the
DSP-1B program.

## On the Super EverDrive X6

`docs/card.md` is the copy procedure. An unmodified Krikzz menu boots
`Games\Homebrew\DSP5 Demo.sfc` and the screen says `NOT DSP5`, because
that menu never opens `DSP5.BIN`. The owner's card now boots a private
build of the same menu. A ROM whose 21-byte title starts with `DSP5`,
and whose type byte already requests a DSP (`$03` with no save RAM,
`$05` with save RAM), is given `SPED\DSP\DSP5.BIN`. The demo's title
is `DSP5 DEMO` and its type is `$03`, so that card should show the
signature `$00D5`. The console has not been watched on this build yet.
`IDENT` is still the check. A failed check stops the command list.

Leave these files alone:

- `SPED\xdsp-core.rbf`
- `SPED\DSP\DSP1.BIN`, `DSP1B.BIN`, `DSP2.BIN`, `DSP3.BIN`, `DSP4.BIN`

Do not commit a menu binary to this tree. A running game cannot upload
a new program through the data port. The X-series register map is not
published.

`python menu/menu.py` is the menu that can select DSP-5. It appends
`build/dsp5.bin` and opens the result in Mesen. `docs/menu.md` has the
library format. A line with DSP `none`, `1`, `1b`, `2`, `3`, or `4` is
started unchanged.

## Using it from a hack or a homebrew

`docs/using.md` is the full guide. The shape of every caller is the
same.

1. Set the cartridge type byte to `$03` (or `$05` if the game already
   has save RAM) so the DSP window is decoded. On the owner's X6, also
   start the 21-byte title with `DSP5`. Leave the map byte alone unless
   you are also choosing LoROM or HiROM.
2. At boot, send `IDENT` (`$00`). DSP-5 returns `$00D5` then `$0100`.
   A timeout, or any other pair, means this program is not loaded.
   Keep the game's own math and do not send another word.
3. Poll RQM before every byte. The demo gives up after 16384 polls.
4. Send a batch. `ROTATE` and `PROJECT` take 1 to 16 points. Send one
   point, read its two result words, then send the next. Read every
   result word before the next opcode.

LoROM data is `$xx8000` and status is `$xxC000` in banks `$30`–`$3F`
and `$B0`–`$BF`. The demo uses `$308000` and `$30C000`. HiROM data is
`$xx6000` and status is `$xx7000` in banks `$00`–`$1F` and `$80`–`$9F`.
Use a bank the game does not already occupy. Q8.8 products stay exact
while both factors are in about -8 to +8. A count above 16 is not
clamped.

An unmodified Krikzz menu prints `NOT DSP5` for the demo. The owner's
menu should print the `$00D5` signature for a title that starts with
`DSP5`. Test the DSP path in Mesen either way. Mesen 2.1.1 loads
`build/dsp5.bin` when the file size masked with `$7FFF` equals
`$2000`, which is a power-of-two ROM with this 8192-byte image
appended. `docs/claude-x6-dsp5-access-prompt.md` is the note to hand
to another coder.

## Maintainer notes

The assembler in `dsp/dspasm.py` accepts the syntax used by `dsp5.asm`:
labels, `ld`, `mov`, `nop`, `ret`, `jmp`, `call`, the ALU forms, `.dw`,
`.sine`, `.atan`, `.rept` with `.endr`, `.+N` as a jump target, and one
instruction written as its parts with `|` between them. Serial destinations are not implemented in the
Python core, and the firmware does not use them.

The multiply timing follows the uPD7725 pipeline Mesen uses. `M` is the
high half of `K*L` and is only an ALU source. Read it with `or m, a`
after clearing `A`. `L` written on one instruction is visible in `M` on
the next. `or trb, a` clears the other carry before a `shl1` chain,
because `trb` is kept at zero.

Call depth stays at three. Commands jump from `main` and may call
divide, sine, or the word reader. Sine may call the table helpers.
Divide and sine do not call the word reader.
