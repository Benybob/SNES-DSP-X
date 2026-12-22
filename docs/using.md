# Calling the chip from a hack or a homebrew

Written for the shared DSP-5 program. For [DSP-X](dsp-x.md) the ports, the waiting, and the
commands are the same. Three things differ: the title starts with `DSPX` and your code,
`IDENT` must answer your own `DSPX_SIG` and `DSPX_ID`, and the numbers are the ones in
your project file.

DSP-5 is a program for the uPD77C25. A SNES game already on a cart, or
a new program you write, talks to it through the same two registers a
DSP-1 game uses. The command set is the one in `protocol.md`. This
file is how to call it without hanging the game, and which work is
worth sending.

An unmodified Krikzz menu does not load `DSP5.BIN`. It keeps using
`DSP1.BIN` through `DSP4.BIN` for the games those files belong to.
The owner's X6 boots a private menu, not included here, that loads
`DSP5.BIN` when the 21-byte title starts with `DSP5` and the type
byte already requests a DSP. Every caller still treats a failed
`IDENT` as a reason to stay on the 65816. Test the DSP path in an
emulator that accepts this image.

Do not replace `SNESOS.SMC`, `xdsp-core.rbf`, or the five stock DSP
images. A running game cannot upload a new program through the data
register. The menu binary is not part of this repository.

## What the chip will and will not do

It will:

- Return a signature so you can tell this program from DSP-1.
- Store a 3×3 matrix and a camera.
- Return sine and cosine, an angle from X and Y, an integer distance,
  and a reciprocal.
- Rotate, project, or build Mode 7 matrices for 1 to 16 items per call.
- Return one dot product.
- With the later commands: give the angles to both ends of a wall, the height
  and texture position of each of its columns, and the place and size of an
  upright sprite.

It will not draw pixels, mix audio, compress data, read the SD card,
or see WRAM. One multiply is faster on the SNES CPU at `$4202`. One
divide is faster at `$4204`. Send a list, or do the math yourself.

A call per wall column loses to a short integer walk. `WALL` is one call
for a whole run of columns: the chip works out each column while the SNES
draws the one before it, so the CPU hardly waits. It still does not draw.
For sprites and billboards use `BILLBOARD`, or translate on the CPU and then
`ROTATE` or `PROJECT` up to 16 points.
`MODE7` is for a flat floor or ceiling driven by the PPU, a band of
scanlines at a time. It is not a substitute for a column renderer.

Fast ROM is a separate switch. On an X6 the header map byte selects
it: `$30` is fast LoROM, `$31` is fast HiROM. Banks `$80`–`$FF` then
fetch at 3.58 MHz. Banks below that stay at 2.68 MHz. DSP-5 does not
make the CPU faster. If a game's header is already `$31`, leave the
map byte alone and move the hot loop's instruction fetch into a fast
bank.

## Header

| Byte | Homebrew demo | A hack that adds the DSP window |
| --- | --- | --- |
| Map | `$20` LoROM, or `$30` if you want fast LoROM | Keep the game's map. `$21` / `$31` stay HiROM. |
| Type | `$03` | `$03` when the game had no SRAM. `$05` when it already had SRAM and a battery. |
| ROM size | log2 of the kilobytes, `$05` = 32 KB | Leave it, unless you also grow the ROM. |
| SRAM | `$00` | Leave the game's value. |
| Title | 21 bytes, space padded | On the owner's X6, the first four characters must be `DSP5`. The other 17 can name the game. An unmodified Krikzz menu ignores that prefix. |

Avoid these titles if you want Mesen to keep the DSP1B slot, which is
the slot that still honors an appended image: `PILOTWINGS`,
`DUNGEON MASTER`, `SD Gundam GX`, `PLANETS`, `TOP GEAR 3000`. Any
other title selects that slot. The appended 8192 bytes are the
program it runs. `IDENT` returning `$00D5` is how you tell.

Rebuild the checksum after a header edit. Zero the four checksum
bytes, let `S` be the sum of every ROM byte, store
`(S + $01FE) & $FFFF`, and store the complement of that.

## Ports

Poll status bit 7 (RQM) before every byte. Transfer the low byte,
then the high byte. Give up after a few thousand polls. The demo uses
16384. On a timeout, stop the command and use your CPU math. Do not
write more words. The port is waiting for a byte that will never be
consumed, and the next opcode will be read as data.

### LoROM

Banks `$30`–`$3F` and `$B0`–`$BF`.

| Register | Address |
| --- | --- |
| Data | `$xx8000` |
| Status | `$xxC000` |

The demo uses `$308000` and `$30C000`. Copy `wait_rqm`, `dsp_write`,
and `dsp_read` in `snes/demo.asm`.

### HiROM

Banks `$00`–`$1F` and `$80`–`$9F`. This is the mode 21 decoding.

| Register | Address |
| --- | --- |
| Data | `$xx6000` |
| Status | `$xx7000` |

`$006000` and `$007000` are the pair to use. Before you claim them,
search the ROM for accesses to `$6000`–`$7FFF` in those banks. A game
that shipped without a DSP usually leaves that window alone. If it
stores data there, do not take it.

Final Fantasy III (US) is HiROM and does not ship with a DSP. A hack
that adds one uses this window in a bank the game does not already
occupy.

## Boot check

Send opcode `$00` and read two words.

```
in:  0000
out: 00D5 0100
```

`$00D5` and version `$0100` means DSP-5 is running. `IDENT` does not
clear the matrix or the camera.

Anything else is a different program. DSP-1 uses opcode `$00` as a
multiply, so a second word is an argument, not your next command.
Read the two words, then stop. Keep that decision for the session.
A later timeout also means stop sending and finish the frame on the
CPU.

After a good `IDENT`, send `CAPS` (`$0C`) once if you want `SET_VIEW`,
`ANGLES`, `WALL`, or `SPRITE`. `$0010` or more means they are there,
`$0011` or more means `BILLBOARD` is too, and `$0013` or more means `SCREEN`
and `POLYGON` are.
`$FFFF` means the first release: use `$00` to `$0B` only.

## Calling a command

The opcode word's low byte is the command. Then the arguments, then
you read exactly the result count from `protocol.md`.

`ROTATE` and `PROJECT` go one point at a time. After the count (and the
angle, for `ROTATE`), send one point, read its two result words, then
send the next. Sending every point first loses results without an
error. `MODE7` results are read straight through after the count.

`ROTATE`, `PROJECT`, and `MODE7` take a count of 1 to 16. Zero is
legal and returns no result words. `MODE7` with a count of zero still
consumes the scanline number. A count above 16 is not clamped.

Stay inside the Q8.8 range of about -8 to +8 (`$F800` through
`$0800`) on both factors of a product. Translate world coordinates
into a small camera-space range before `PROJECT` or `ROTATE`. A map
cell index is not a Q8.8 value.

`PROJECT` does not subtract camera X, Y, or Z. Those words are stored
by `SET_CAMERA` and cleared by `RESET`. Subtract them on the CPU, or
fold the translation into the nine matrix words. Pitch in
`SET_CAMERA` is a pixel count for `MODE7` only. It does not tilt
`PROJECT`.

`DOT` takes the six words as pairs `(x1, x2)`, `(y1, y2)`, `(z1, z2)`.
That is `(1, 0, 0)` dot `(2, 0, 0)` when the words are
`$0100, $0200, 0, 0, 0, 0`.

Angles are `0` through `65535` for one full turn. `0` is +X.
`$4000` is 90 degrees counter-clockwise. Sine and cosine are Q1.15.
`$0100 * $7FFF` rounds back to `$0100`.

`SET_VIEW` goes first in each picture that uses `ANGLES`, `WALL`, or
`SPRITE`, or `BILLBOARD`. Read every column `WALL` was asked for. `SPRITE` and
`BILLBOARD` return one word when nothing is in view. When something is, three
more follow for `SPRITE` and six for `BILLBOARD`, so look at the first word
before you read on.

`POLYGON` returns `$FFFF` when nothing is in view. Otherwise read rows until the
end mark `$00FE`.

`BILLBOARD` is the one for a new game. Its columns come clipped, with the
texture position for the first one, so the CPU only adds `step`. `SPRITE` keeps
the rounding of the Wolfenstein example.

The driver may use 16-bit loads and stores, with one RQM poll before each
word. That is faster than byte by byte, and Mesen runs it. It has not been
tried on a console. `snes/demo.asm` goes byte by byte.

Unknown opcodes return `$FFFF` and consume nothing else. Do not send
argument words after one.

## What to send from a game

Per frame, if `IDENT` succeeded:

1. One `SINCOS` of the player's yaw, if you want the DSP's table.
   Convert from the game's own angle unit at the edge. Do not rewrite
   every sine user in a commercial ROM.
2. Build a list of at most 16 visible sprites. Subtract the camera on
   the CPU. `ROTATE` them by the yaw, or write the world-to-camera
   matrix with `SET_MATRIX` and `PROJECT` the batch.
3. Reject points whose Z is below `$0040` yourself. `PROJECT` clamps
   that divisor, and the sprite would come back huge.
4. Sort and draw on the CPU. The chip does not write the screen.

`ATAN2` and `DISTANCE` are for a few awake actors, and only when you
have matched the units the rest of the game already uses. `DISTANCE`
wants plain integers. `3, 4, 0` returns `5`.

Leave collision, doors, hitscan, animation, the HUD, and audio on the
65816. VBlank can move on the order of 6 KB. Do not add a full-screen
software framebuffer to "use the DSP."

## Homebrew

`python build.py` writes three files.

| File | Size | Use |
| --- | --- | --- |
| `build/dsp5.bin` | 8192 | The program. Append this, or hand it to a loader. |
| `build/dsp5-demo.sfc` | 32768 | LoROM the menu can list. Title `DSP5 DEMO`, type `$03`. An unmodified menu prints `NOT DSP5`. The owner's menu should return `$00D5`. |
| `build/dsp5-demo-mesen.sfc` | 40960 | The demo with `dsp5.bin` on the end. |

A new LoROM can follow the demo: map `$20` or `$30`, type `$03`, a
title that starts with `DSP5`, your own code, and the same port
routines. Call `IDENT` before any other opcode.

## Mesen

Mesen 2.1.1 treats a trailing 8192 bytes as the DSP program when
`(fileSize & $7FFF) == $2000`. A ROM whose size is a multiple of
32 KB, plus this 8192-byte image, matches. The log line
`Coprocessor: DSP1B` means the title did not select DSP-1, DSP-2,
DSP-3, or DSP-4. The tail is still the program that runs.

The executable is a Windows GUI program. Wait on the process.
`--doNotSaveSettings` keeps the run from writing your config.
`tests/mesen_demo.lua` is the headless check for the demo. The same
shape works for a hack: wait until your result block says ident was
`$00D5`, then `emu.stop(0)`.

Two files are the useful pair:

- The power-of-two ROM, for a menu. This is the fallback build.
- That ROM with `dsp5.bin` appended, for Mesen. Do not put the odd
  size in a menu that only lists power-of-two ROMs.

## A ROM hack, in order

1. Start from a headerless dump you already have. If the file is
   512 bytes over a power of two, strip the copier header first.
2. Disassemble the math you mean to replace. Confirm units before
   you swap in Q8.8 or the full-turn angle.
3. Confirm the DSP window is unused. Set the type byte. Rebuild the
   checksum.
4. Add the driver and the `IDENT` fallback. Boot with no DSP image.
   The game must still play.
5. Append `dsp5.bin` and boot in Mesen. Replace one call site. The
   frame should match the original, aside from the rounding in
   `protocol.md`.
6. Ship a BPS or IPS against the headerless original. Ship the
   patched ROM only for your own cart. Leave the stock DSP files and
   the boot menu on the card alone.

`docs/claude-wolf3d-prompt.md` is one filled-in example of that order,
written against a specific fast-HiROM dump. The steps above are the
general ones.
