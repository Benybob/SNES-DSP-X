# Prompt: access DSP-5 from a ROM on this Super EverDrive X6

Paste everything below the line into Claude.

---

You are adding DSP-5 support to a SNES ROM hack or a homebrew. The cart is the owner's Krikzz Super EverDrive X6. DSP-5 is an original 8192-byte program for the NEC uPD77C25 that this board's Cyclone IV already emulates. It is not a new chip, not a Super FX, not an SA-1, and not a replacement FPGA bitstream.

Your job is the SNES-side caller. A running game reaches the DSP through the public data and status registers. The menu binds the program before the game starts. Do not write a boot menu. Do not guess cartridge registers. Do not patch `SNESOS.SMC`.

If this prompt and the files under `C:\Users\sullins server\Documents\snes-dsp5` disagree, follow those files. `docs/protocol.md` is the command contract. `docs/using.md` is the calling guide. `snes/demo.asm` is the working port code. The public repo is https://github.com/Benybob/snes-dsp5

## Two steps that are not the same

1. **Bind.** Before the game runs, the menu copies an 8192-byte program into the DSP. `F:\SPED\DSP\DSP5.BIN` is already on the card. This card's boot file loads that file when both of these are true:

   - The 21-byte ROM title starts with the four characters `DSP5` (ASCII, uppercase).
   - The cartridge type already requests a DSP. Use `$03` when the game has no save RAM. Use `$05` when it already has save RAM and a battery.

   The other 17 title characters can name the game. `DSP5 DEMO` and `DSP5 WOLFENSTEIN` both qualify. `wolfenstein 3d` does not. An unmodified Krikzz menu does not have this rule. It only opens `DSP1.BIN`, `DSP1B.BIN`, `DSP2.BIN`, `DSP3.BIN`, and `DSP4.BIN`. This repository does not contain the boot file. Do not try to recreate it.

   Retail DSP games keep their own files. Mario Kart and Lock On stay on DSP-1. Pilotwings stays on DSP-1B. Dungeon Master stays on DSP-2. Top Gear 3000 stays on DSP-4. Do not rename those titles, and do not start a retail title with `DSP5`.

2. **Call.** After boot, the 65816 talks to whichever program was bound. The window is the same one a DSP-1 game uses. This is the access you implement. It is DSP-5 only when `IDENT` returns `$00D5` then `$0100`. If it does not, stop and use the 65816. The game has to stay playable.

A running game cannot upload a new program through the data port. Appending `dsp5.bin` to a ROM is how Mesen loads the image. The X6 does not read the last 8192 bytes of the file as DSP firmware.

## What you must not do

- Do not modify `F:\SPED\SNESOS.SMC`, `F:\SPED\xdsp-core.rbf`, or `DSP1.BIN`, `DSP1B.BIN`, `DSP2.BIN`, `DSP3.BIN`, `DSP4.BIN`.
- Do not replace `DSP1B.BIN` with `DSP5.BIN`. Real DSP-1B games need the stock file.
- Do not patch, hook, or redistribute `SNESOS.SMC`. There is no public register manual for the Super EverDrive X-series. Do not invent addresses, and do not copy a map from sd2snes or the Turbo EverDrive. Those are different boards.
- Do not write the cartridge's internal flash. Do not reformat the card. Do not convert it to exFAT.
- Do not put Nintendo DSP firmware, its bytes, or its checksums in the hack or in any note.
- Do not tell the owner to open the shell.
- Do not put a Mesen file (ROM plus the appended 8192-byte image) in `F:\Games`. The menu lists power-of-two ROMs. The file on the card is the game alone. The menu supplies `DSP5.BIN`.

The FPGA file stays the 2021 bitstream. To put the original menu back, copy `F:\X6OS\SNESOS-stock-v105.SMC` over `F:\SPED\SNESOS.SMC` on the PC. There is no button chord on the console that does that.

## How the ROM reaches the port

Set the header so the console decodes the DSP window. Leave the map byte alone unless you are also choosing LoROM or HiROM.

| Situation | Type byte | Title |
| --- | --- | --- |
| ROM only, no SRAM | `$03` | Starts with `DSP5` |
| The game already has SRAM and a battery | `$05` | Starts with `DSP5` |
| Demo already on the card | `$03`, map `$20` | `DSP5 DEMO` |

`$30` is fast LoROM and `$31` is fast HiROM. Banks `$80`–`$FF` then fetch at 3.58 MHz. Banks `$00`–`$7D` stay at 2.68 MHz. DSP-5 does not speed up the CPU. If the header is already `$31`, do not flip it.

For a power-of-two ROM, rebuild the checksum after a header edit. Zero the four checksum bytes, `S` is the sum of every ROM byte, the stored checksum is `(S + $01FE) & $FFFF`, and the complement is that value XOR `$FFFF`. A 24-megabit (3 MB) ROM does not use that raw sum. Do not "repair" one of those checksums with this formula.

Strip a 512-byte copier header before you edit. The SNES header is not at the start of a headered file.

Poll status bit 7 (RQM) before every byte. Transfer the low byte, then the high byte. Use 8-bit absolute-long loads and stores, as `wait_rqm`, `dsp_write`, and `dsp_read` do in `snes/demo.asm`. Give up after 16384 polls. On a timeout, stop the command and use the 65816. Do not write more words. The next opcode would be read as data.

### LoROM

Banks `$30`–`$3F` and `$B0`–`$BF`.

| Register | Address |
| --- | --- |
| Data | `$xx8000` |
| Status | `$xxC000` |

The demo uses data `$308000` and status `$30C000`.

### HiROM

Banks `$00`–`$1F` and `$80`–`$9F`. This is mode 21.

| Register | Address |
| --- | --- |
| Data | `$xx6000` |
| Status | `$xx7000` |

Use `$006000` and `$007000`. Before you claim that window, search the ROM for accesses to `$6000`–`$7FFF` in those banks. If the game stores data there, do not take it. Report the conflict and stop.

## Boot check, once per session

Send opcode `$00` and read two words.

```
in:  0000
out: 00D5 0100
```

`$00D5` then version `$0100` means DSP-5 is behind the port. `IDENT` does not clear the matrix or the camera.

Any other pair, or a timeout, means a different program is loaded. DSP-1 uses opcode `$00` as a multiply, so a second word is an argument, not your next command. Read the two words, then send nothing else for the rest of the session. Keep the game's own math.

On this card, a title that starts with `DSP5` and a DSP type byte should produce `$00D5` `$0100`. That console screen has not been watched yet. If the owner reports `NOT DSP5`, the bind did not happen. Keep the fallback. Do not send the rest of the command list to a program that failed `IDENT`.

The demo records the failure path as `NOT DSP5` and status 1. `F:\Games\Homebrew\DSP5 Demo.sfc` is 32768 bytes, title `DSP5 DEMO`, type `$03`. Under the installed rule it should take the success path. Do not treat either screen as a bug in a caller you have not run.

## Commands, after IDENT succeeds

The opcode is the low byte of the first word. The high byte is ignored. Send the fixed argument count, then read the fixed result count. For `ROTATE` and `PROJECT`, send one point, read its two result words, then send the next point. Sending the whole list first loses results without an error. Read every result before the next opcode. Full examples and rounding rules are in `docs/protocol.md`.

| Opcode | Name | Arguments | Results |
| --- | --- | --- | --- |
| `$00` | IDENT | none | `$00D5`, `$0100` |
| `$01` | SET_MATRIX | 9 Q8.8 words, row by row | `$0001` |
| `$02` | SET_CAMERA | X, Y, Z, angle, scale, pitch | `$0002` |
| `$03` | SINCOS | 1 angle | sine, cosine (Q1.15) |
| `$04` | ATAN2 | X, then Y | 1 angle |
| `$05` | DISTANCE | dx, dy, dz as plain signed integers | 1 unsigned length |
| `$06` | RECIPROCAL | 1 Q8.8 | Q1.15 value, then flags |
| `$07` | ROTATE | count, angle, then count XY pairs | count XY pairs |
| `$08` | PROJECT | count, then count XYZ triples | count screen XY pairs |
| `$09` | MODE7 | first scanline, count | count times A, B, C, D |
| `$0A` | DOT | six Q8.8 words as three adjacent pairs | 1 Q8.8 |
| `$0B` | RESET | none | `$000B` |
| `$0C` | CAPS | none | The highest opcode, `$0013` now. The first DSP-5 returns `$FFFF`. |
| `$0D` | SET_VIEW | 10 words, see `docs/protocol.md` | `$000D` |
| `$0E` | ANGLES | x1, y1, x2, y2 | 2 angles from the view |
| `$0F` | WALL | angle, distance, offset, first column, count | count pairs: texture position, half height |
| `$10` | SPRITE | x, y, width in texels | half height; if not 0, then first column, last column, step |
| `$11` | BILLBOARD | x, y, width, height, base, texels across | depth; if not 0, then first column, last column, texture position, step, top, bottom |
| `$12` | SCREEN | x scale, x offset, width, y scale, y offset, height | `$0012` |
| `$13` | POLYGON | x, y, zoom, then the shape's bytes | first row, then one word per row up to `$00FE`; `$FFFF` alone if not in view |

Angles run from 0 to 65535 for one full turn. 0 is +X. The angle increases counter-clockwise. Q8.8 `$0100` is +1. Stay near -8 to +8 on both factors of a product. `ROTATE`, `PROJECT`, and `MODE7` take a count of 1 to 16. A count above 16 is not clamped, so do not send one. `PROJECT` does not subtract camera X, Y, or Z. Subtract on the CPU, or fold the translation into the matrix. An unknown opcode returns one word, `$FFFF`, and consumes nothing else.

One multiply is faster on the SNES at `$4202`. One divide is faster at `$4204`. Send a batch, or do the math yourself. The chip does not draw pixels, mix audio, read WRAM, or see the SD card.

## Where to test

Mesen 2.1.1 on this PC:

`G:\SnesDev\emulators\Mesen\Mesen.exe`

It treats a trailing 8192 bytes as the DSP program when `(fileSize & $7FFF) == $2000`. A ROM whose size is a multiple of 32 KB, plus `build/dsp5.bin`, matches. A 512-byte copier header breaks that test. Strip it first. Mesen does not read the `DSP5` title prefix. The appended image is what it runs.

From `C:\Users\sullins server\Documents\snes-dsp5`:

```
python menu/menu.py --list
python menu/menu.py --prepare 1
python menu/menu.py
```

`menu/library.txt` is `title | rom path | dsp`. A third field of `5` appends `build/dsp5.bin` and starts Mesen with `--doNotSaveSettings`. `none`, `1`, `1b`, `2`, `3`, and `4` start the file unchanged. Paths without a drive letter are relative to the repo root. The prepared demo is `build/launch/dsp5-demo-dsp5.sfc` (40960 bytes). The same bytes already exist as `build/dsp5-demo-mesen.sfc`.

Mesen's log line `Coprocessor: DSP1B` means the title did not select DSP-1, DSP-2, DSP-3, or DSP-4. The appended image is still the program that runs. `IDENT` returning `$00D5` is the proof. Avoid these titles or Mesen will pick a different slot and ignore the tail: `PILOTWINGS`, `DUNGEON MASTER`, `SD Gundam GX`, `PLANETS`, `TOP GEAR 3000`. Do not overwrite Mesen's own DSP-1 or DSP-1B firmware files.

`python build.py` rebuilds `build/dsp5.bin` (8192), `build/dsp5-demo.sfc` (32768), and `build/dsp5-demo-mesen.sfc` (40960), and runs the host suite, the 65816 co-sim, and the launch-menu test. Python 3.12 is at `C:\Users\sullins server\AppData\Local\Programs\Python\Python312\python.exe`.

On the X6, copy only the power-of-two ROM. The card is drive `F:`, volume `SEVERDRIVE`, FAT32. `DSP5.BIN` is already in `F:\SPED\DSP`. The demo is already `F:\Games\Homebrew\DSP5 Demo.sfc`. Do not append `dsp5.bin` onto a ROM you put in `Games`.

Ship a BPS or IPS against the headerless original when the base is a commercial ROM. Do not publish the commercial ROM. The owner's copy stays the base.

## Done when

- In Mesen, with `dsp5.bin` appended, `IDENT` returns `$00D5` `$0100` and the feature you added uses the chip.
- The same ROM without the tail still runs. `IDENT` fails, no further DSP words are sent, and the 65816 path does the work.
- The ROM that goes on the card is a power-of-two size, its title starts with `DSP5`, and its type byte is `$03` or `$05`.
- The source contains no guessed EverDrive register, no edit to `SNESOS.SMC`, and no stock DSP image.
