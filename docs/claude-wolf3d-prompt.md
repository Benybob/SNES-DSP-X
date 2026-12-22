# Prompt: SNES Wolfenstein 3D ROM hack for DSP-5 and fast ROM

Paste everything below the line into Claude.

---

You are making a ROM hack of the owner's SNES Wolfenstein 3D. Keep that game. Same levels, sprites, textures, weapons, enemies, music, and maps. The hack changes the engine so the hot code runs in fast ROM and so sprite and angle math can go through DSP-5. Do not write a new maze shooter. Do not replace the art with original stand-ins.

## The ROM

Source archive, on this PC:

`G:\snes games\Super Nintendo\Wolfenstein 3-D.zip`

Inside it: `Wolfenstein 3-D.smc`, 1,049,088 bytes. The first 512 bytes are a copier header. Strip those before you do anything else. The headerless file is 1,048,576 bytes (1 MB).

Header at file offset `$FFC0`, read from the owner's file:

| Field | Value |
| --- | --- |
| Title | `wolfenstein 3d` (21 bytes, space padded) |
| Map | `$31` |
| Chip / ROM type | `$00` |
| ROM size | `$0A` (1 MB) |
| SRAM | `$00` |
| Country | `$01` |
| Complement / checksum | `$E1CC` / `$1E33` |

`$31` is already fast HiROM. On this Super EverDrive X6 the header map byte is what selects the speed. Banks `$80`–`$FF` already run at 3.58 MHz. Banks `$00`–`$7D` stay at 2.68 MHz. Do not flip the map byte to "add" fast ROM. The work is to find the raycast, the span writer, and the sprite setup, and to run those instructions from a fast bank.

On HiROM the bytes at `$00:8000` are the same bytes as `$80:8000`. A `jml` into `$80`–`$BF` (or into the linear image at `$C0`–`$FF`, which is a different address calculation) is the speedup. Far pointers that still name bank `$00`–`$3F` keep fetching at the slow speed. Fix the bank byte on the hot path. Leave infrequently run code where it is.

Rebuild the checksum after every edit. Zero the four checksum bytes, `S` is the sum of every byte, stored checksum is `(S + $01FE) & $FFFF`, complement is that XOR `$FFFF`.

Ship a BPS (or IPS) against the 1,048,576-byte headerless ROM, plus a patched ROM for the owner to play. Do not publish the unmodified commercial ROM. The owner's copy stays the base.

## Hardware you may use

The console is a SNES. The cart is a Super EverDrive X6 with the Cyclone IV, which already emulates a NEC uPD77C25. DSP-5 is an original 8192-byte program for that chip. It is not a Super FX, not an SA-1, and not a faster DSP. It does not draw pixels, mix audio, or see WRAM or VRAM.

Read these before you write a driver. They are the contract. If this prompt and those files disagree, follow the files.

- `C:\Users\sullins server\Documents\snes-dsp5\README.md`
- `C:\Users\sullins server\Documents\snes-dsp5\docs\protocol.md`
- `C:\Users\sullins server\Documents\snes-dsp5\docs\testing.md`
- `C:\Users\sullins server\Documents\snes-dsp5\snes\demo.asm`
- `C:\Users\sullins server\Documents\snes-dsp5\build\dsp5.bin` (8192 bytes)

Do not modify `F:\SPED\SNESOS.SMC`, `F:\SPED\xdsp-core.rbf`, or `DSP1.BIN`, `DSP1B.BIN`, `DSP2.BIN`, `DSP3.BIN`, `DSP4.BIN`. Do not invent X6 register addresses. Do not put Nintendo DSP firmware or its checksums in the hack. This card loads `DSP5.BIN` only when the 21-byte title starts with `DSP5` and the type byte is `$03` or `$05`. The original title `wolfenstein 3d` does not qualify. A running game cannot upload a DSP program through the data port. Read `docs/claude-x6-dsp5-access-prompt.md` before writing the driver.

## How the hack talks to DSP-5

This game is HiROM, map `$31`. Change the type byte from `$00` to `$03` (ROM + DSP, no SRAM) so the DSP window is decoded. Before you rely on it, disassemble every access to `$6000`–`$7FFF` in banks `$00`–`$1F` and `$80`–`$9F`. Wolfenstein shipped with no DSP. Those addresses should be unused. If the game stores something there, do not steal that RAM. Report the conflict and stop.

HiROM DSP window, same decoding as mode 21:

| Register | Addresses |
| --- | --- |
| Data | `$006000`–`$0F6FFF` and `$806000`–`$8F6FFF` |
| Status | `$007000`–`$0F7FFF` and `$807000`–`$8F7FFF` |

Use data `$006000` and status `$007000`. One 16-bit word is low byte then high byte. 8-bit accesses, the way `snes/demo.asm` does it. Status bit 7 is RQM. Poll it before every byte. Give up after 16384 polls. A timeout or a bad ident must fall back to the game's original math. The game has to remain playable on the stock X6 menu, where the chip behind that window is not DSP-5.

Boot check, once:

- Opcode `$00`, no arguments, two result words.
- DSP-5 answers `$00D5`, then version `$0100`.
- Any other pair, or a timeout, means keep the original routines for the rest of the session. Do not send `SET_MATRIX` or anything else. A DSP-1 style program treats opcode `$00` as a multiply, and extra words desynchronize it.

Opcode is the low byte. The high byte is ignored. Each command has a fixed argument count and a fixed result count. For `ROTATE` and `PROJECT`, send one point, read its two result words, then send the next point. Sending the whole list first loses results without an error. Read every result word before the next opcode.

| Opcode | Name | Arguments | Results |
| --- | --- | --- | --- |
| `$00` | IDENT | none | `$00D5`, `$0100` |
| `$01` | SET_MATRIX | 9 Q8.8 words, row by row | `$0001` |
| `$02` | SET_CAMERA | X, Y, Z, angle, scale, pitch | `$0002` |
| `$03` | SINCOS | 1 angle | sine, cosine (Q1.15) |
| `$04` | ATAN2 | X, then Y | 1 angle |
| `$05` | DISTANCE | dx, dy, dz as plain signed integers | 1 unsigned length |
| `$06` | RECIPROCAL | 1 Q8.8 | Q1.15 value, then flags |
| `$07` | ROTATE | count, angle, count Q8.8 X,Y pairs | count X',Y' pairs |
| `$08` | PROJECT | count, count Q8.8 X,Y,Z triples | count sx,sy pairs |
| `$09` | MODE7 | first scanline, count | count groups of A,B,C,D |
| `$0A` | DOT | six Q8.8 words | 1 Q8.8 word |
| `$0B` | RESET | none | `$000B` |
| `$0C` | CAPS | none | The highest opcode, `$0013` now. The first DSP-5 returns `$FFFF`. |
| `$0D` | SET_VIEW | 10 words, see `docs/protocol.md` | `$000D` |
| `$0E` | ANGLES | x1, y1, x2, y2 | 2 angles from the view |
| `$0F` | WALL | angle, distance, offset, first column, count | count pairs: texture position, half height |
| `$10` | SPRITE | x, y, width in texels | half height; if not 0, then first column, last column, step |
| `$11` | BILLBOARD | x, y, width, height, base, texels across | depth; if not 0, then first column, last column, texture position, step, top, bottom |
| `$12` | SCREEN | x scale, x offset, width, y scale, y offset, height | `$0012` |
| `$13` | POLYGON | x, y, zoom, then the shape's bytes | first row, then one word per row up to `$00FE`; `$FFFF` alone if not in view |
| other |  | none | `$FFFF` only. The next word is a new opcode. |

`ROTATE`, `PROJECT`, and `MODE7` want a count of 1 to 16. Zero returns no result words (`MODE7` still consumes the scanline). Above 16 is not clamped. Do not send it.

Formats, one set, do not mix in DSP-1 layouts:

- Angle: `0`–`65535` is one turn. `0` is +X. Counter-clockwise. `$4000` is 90 degrees.
- Q1.15: `$7FFF` is just under +1. `$8000` is -1. Sine and cosine.
- Q8.8: `$0100` is +1, `$FF00` is -1, `$0080` is +0.5. Matrix, points, scale, Mode 7 A/B/C/D.

Q8.8 products are reliable for factors from about -8 to +8 (`$F800`–`$0800`). Convert Wolfenstein's coordinates into that range before they touch the chip. A raw map cell of 32 does not belong in a Q8.8 multiply.

`PROJECT` uses the stored matrix only. Camera X, Y, and Z from `SET_CAMERA` are stored and cleared by `RESET`, and `PROJECT` does not subtract them. Subtract the player position on the 65816, or bake the translation into the matrix. `SET_CAMERA` pitch does not pitch `PROJECT`. Pitch is for `MODE7` only. This hack does not need `MODE7`. Wolfenstein's walls are a software column walk, not a PPU Mode 7 matrix.

`ROTATE`: `x' = x*cos - y*sin`, `y' = x*sin + y*cos`.

`PROJECT`: matrix times the point, then `sx = (rx<<8)/rz`, `sy = (ry<<8)/rz`. If `rz` is below `$0040`, the divisor used is `$0040`, so do your own near-plane reject before you draw.

`DOT` is three adjacent pairs `(x1,x2)`, `(y1,y2)`, `(z1,z2)`, not two vectors placed end to end.

`DISTANCE` inputs are integers. `3,4,0` returns `5`. `RECIPROCAL` of `$0200` (+2.0) returns `$4000` and flags 0. Of `$0100` returns `$7FFF` and flags `$0002` (saturated). Flags bit 0 means the input was 0.

`SINCOS` axes: angle `0` → sine `0`, cosine `$7FFF`. `$4000` → `$7FFF`, `0`. `$8000` → `0`, `$8000`. `$C000` → `$8000`, `0`. `$0100 * $7FFF` rounds to `$0100`, not `$00FF`.

Checked `PROJECT`: identity matrix, point `($0100,$0200,$0400)` → `($0040,$0080)`.

The SNES CPU multiply at `$4202` and divide at `$4204` beat the DSP for one pair. One word on the DSP is a status poll plus two bytes, and the chip is about 8 MHz. Call the DSP with a list of actors, or don't call it.

Use DSP-5 for:

- One `SINCOS` of the player yaw per frame, if you find the game's angle-to-sine step and it matches this angle unit. If the game's angle unit is different, convert at the edge. Do not rewrite every use of sine in the ROM.
- `ROTATE` or `PROJECT` of up to 16 visible sprites / billboards per call, after you have translated them into a small camera-space range.
- `ATAN2` or `DISTANCE` for a few awake enemies per frame, only where you have found the original routine and the DSP result is the same unit the rest of the game expects.

Leave on the 65816:

- The wall DDA and every texture-column fetch. A DSP call per screen column is slower than the walk, even in fast ROM.
- Collision, doors, hitscan, AI state, animation, HUD, audio.
- Every pixel store. The chip cannot write VRAM.

VBlank DMA is on the order of 6 KB. Do not invent a full-screen software framebuffer. If you raise the viewport, measure the bytes and the frame time. A hack that drops from the game's current frame rate is not an improvement. Fast ROM on the column loop is the first gain. A taller or wider view is allowed only after that loop is in a fast bank and a Mesen trace shows idle time left in the frame.

## What "improved" means here

Play the headerless original in Mesen and note the viewport, the turn speed, and the sprite pop. The hack should feel like the same game, quicker where the math was the cost.

In order:

1. Strip the copier header. Boot the 1 MB file. Confirm map `$31` and the original title `wolfenstein 3d`. Then set the 21-byte title so it starts with `DSP5`, for example `DSP5 WOLFENSTEIN`. Keep map `$31`.
2. Find the raycast and sprite projection. Note the banks. Move instruction fetch of the column loop and the sprite setup to a fast bank without moving the data the loop reads, unless those reads are also on the critical path.
3. Add the DSP driver and the `IDENT` fallback. Type byte `$03`. Checksum rebuilt. Game still finishes the first level with the DSP absent.
4. Replace only the sprite-projection or yaw-sine call sites you have proved, and only when `IDENT` was `$00D5`. Same sprites on screen, same walls. Compare a frame against the original.
5. Stop. Do not rebalance weapons, redraw sprites, import the DOS version's graphics, or add levels in this pass.

## How to prove it

Mesen 2.1.1 is `G:\SnesDev\emulators\Mesen\Mesen.exe`. It is a GUI program. PowerShell's call operator can return before it exits. Wait with `System.Diagnostics.Process`. Pass `--doNotSaveSettings`. Do not pass `--help`.

For a DSP-5 run, append `dsp5.bin` to the patched 1 MB ROM. `(fileSize & $7FFF) == $2000` is how Mesen decides the tail is firmware. 1,048,576 + 8,192 = 1,056,768, and that mask matches. Mesen will log `Coprocessor: DSP1B` because the title is not Pilotwings, Dungeon Master, or the other names that select a different slot. The appended image is what that slot runs. `IDENT` `$00D5` `$0100` is the proof it is DSP-5.

Two builds:

- Patched ROM, no appended image. Must boot on Mesen and on the X6, play the original first level, and take the fallback when ident fails.
- Patched ROM plus `dsp5.bin`. Must boot in Mesen, pass ident, and show the same level with DSP-backed sprite math.

Copy the no-append ROM to `F:\Games\Homebrew\` only after both of those have been seen. Leave the 40 KB-style mistake alone: this game is 1 MB, which is a legal menu size. The Mesen file is 1 MB + 8 KB. Do not put the +8 KB file in `Games`. On the X6 the menu binds `DSP5.BIN` from the title, so the cart file is the 1 MB ROM alone. `IDENT` still has to fall back if the answer is not `$00D5` `$0100`. The console has not shown that success screen yet.

Write a short note next to the patch: header bytes you changed, which routines moved to a fast bank, which call sites use which opcode, and the Mesen command you actually ran.
