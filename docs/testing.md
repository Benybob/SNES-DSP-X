# Testing

This page is about the shared DSP-5 program. The kit's tests are in
[dsp-x.md](dsp-x.md#what-was-tested), and `python build.py` runs both.

Two models and one emulator were used. The host suite talks to the
uPD77C25 model directly. The co-sim runs the assembled demo ROM on a
65816 model with that same DSP behind the LoROM window. Mesen 2.1.1
runs the 40 KB file, which is the 32 KB ROM with the 8192-byte image
appended.

All three passed on 2026-12-21.

## How to run the Python suites

From the repository root, with Python 3.12:

```
python build.py
```

`build.py` calls `tests/test_host.py` and then `tests/test_demo.py`.
A passing run prints `all host tests passed`, `demo co-sim passed`,
and leaves the three files in `build/`. The last run that produced
the hashes below also printed:

```
image 8192 bytes, 2035 instructions
```

The assembler reports 2035 as one past the highest instruction label. The
code after that label ends at 2041, so 7 instructions are free.
The image is padded with NOPs to 2048 instructions and with zeros to
1024 data words.

## Host suite

`tests/test_host.py` loads `dsp/dsp5.asm` into `dsp/upd7725.py` and
checks each command against the examples in `docs/protocol.md`.

Covered cases:

- IDENT returns `$00D5`, `$0100`, and does not clear state.
- Sine and cosine on the four axes, and at 45 degrees (`$2000`),
  where both results equal data-ROM word 128. This image's table
  word is `$5A82`.
- ATAN2 of +X, +Y, equal magnitudes, -X, -Y, and (0, 0).
- DISTANCE of 3,4,0 → 5; 6,8,0 → 10; 0,0,0 → 0.
- RECIPROCAL of +2.0, +1.0 (saturated), -2.0, and 0.
- ROTATE of (`$0100`, 0) by 90, 180, and 270 degrees.
- ROTATE with count 0, then IDENT still answers.
- PROJECT of (`$0100`, `$0200`, `$0400`) through the identity matrix
  returns `$0040`, `$0080`.
- PROJECT with Z of 0, `$003F`, `$0040`, -1/256, -1.0, and -128.0,
  which all divide by `$0040`.
- PROJECT results at and past the Q8.8 limit, in both signs, including
  a quotient that does not fit in 16 bits.
- PROJECT of 48 random points and ROTATE of 48 random points, in
  batches of 16, against integer math in Python. Each batch is followed
  by an IDENT to show the port is still in step.
- MODE7 of 16 lines from scanline 112, default camera.
- SET_MATRIX that doubles X, then PROJECT of (`$0100`, 0, `$0400`)
  returns `$0080`, 0.
- DOT of the adjacent pairs (`$0100`, `$0200`), (0, 0), (0, 0)
  returns `$0200`.
- MODE7 of scanline 120, count 1, default camera, returns
  `$2000`, 0, 0, `$2000`.
- SET_CAMERA with angle `$4000`, scale `$0100`, pitch 0, then the
  same MODE7 line, returns `$0000`, `$2000`, `$E000`, `$0000`.
- RESET returns `$000B`, and a following IDENT still returns
  `$00D5`, `$0100`.
- Opcode `$00EE` returns `$FFFF`, and a following IDENT still works.
- CAPS returns `$0013`.
- SET_VIEW, ANGLES, WALL, SPRITE, and BILLBOARD return the examples in
  `docs/protocol.md`, including WALL with count 0 and a SPRITE behind the
  eye.
- 150 random views. ANGLES is within 2/65536 of a turn, and WALL within
  0.02 tile and 0.05 row, of floating point. SPRITE matches an integer
  model in Python word for word.
- BILLBOARD in 250 random views, 64 to 224 columns wide, against floating
  point: edges within 0.02 column, texture within one texel or column, rows
  within 0.15, and never a texel past the edge of the picture.
- SCREEN and POLYGON return the examples in `docs/protocol.md`. 300 random
  polygons on four screens match an integer model in Python word for word.
- PROJECT through the stored matrix still answers after those.

The 45-degree sine constant is read from the assembled data ROM in
the test. `docs/protocol.md` records `$5A82` for the generator in
this repository. If the generator changes, trust the data ROM and
update the protocol.

An edge that is not in the suite: a saturated negative reciprocal
(`$8001`). The demo does not send that input.

## Against the first program

The rewrite that added `$0C` to `$10` also shortened the older commands.
Each was run on the old and the new image with the same random and edge
inputs, and every result word was the same. That script is not in this
tree. Average chip instructions, including the port:

| Command | Before | After |
| --- | --- | --- |
| SINCOS | 99 | 61 |
| ATAN2 | 173 | 119 |
| DISTANCE | 1795 | 335 |
| RECIPROCAL | 540 | 100 |
| ROTATE, a point | 163 | 76 |
| PROJECT, a point | 2210 | 477 |
| MODE7, a line | 790 | 144 |
| DOT | 299 | 135 |

New: ANGLES 355 for two points, WALL about 176 a column, SPRITE about 360.

BILLBOARD came after that. It takes about 1,220 in view and 200 when not. The
older commands were compared again with the image before it: the same words, in
the same number of instructions. A test ROM, not in this tree, sent 400
BILLBOARD commands from the 65816 in Mesen 2.1.1, and all results matched the
host model.

SCREEN and POLYGON came last. About 12,000 random older commands gave the same
words in the same number of instructions as the image before them. 11,300 random
polygons, on eight screens, matched the integer model word for word. The
Wolfenstein example had the same work RAM with both images at 70 of 70
checkpoints in Mesen. None of this has run on a console.

## 65816 co-sim

`tests/test_demo.py` does four things.

1. A tiny 65816 program checks the model: native mode, a 16-bit store
   of `$BEEF`, a stack round trip of `$1234`, a JSR that stores `$0034`,
   and an 8-bit subtract `$41 - $20 = $21`.
2. The demo ROM plus the DSP-5 image. Work RAM `$7E1000` (the same
   bytes as absolute `$1000`) must be:

   | Address | Value |
   | --- | --- |
   | `$1000` | `$D505` |
   | `$1002` | 11 passes |
   | `$1004` | 0 fails |
   | `$1006` | 0 skipped |
   | `$1008` | `$00D5` |
   | `$100A` | `$0100` |
   | `$100C` | status 0 |

   The tilemap rows are `DSP5 DEMO`, `IDENT 00D5 0100`, `SINCOS PASS`,
   `ATAN2 PASS`, `DISTANCE PASS`, `RECIP PASS`, `ROTATE PASS`,
   `PROJECT PASS`, `DOT PASS`, `MODE7 PASS`, `RESET PASS`,
   `UNKNOWN PASS`, `ALL PASS`.
3. A stand-in port that answers IDENT with `$1234`, `$5678`. Status
   becomes 1, the magic is still `$D505`, and the screen contains
   `IDENT 1234 5678` and `NOT DSP5`.
4. No chip at all (`dsp` is absent, so a status read returns 0).
   Status becomes 1, the magic is still `$D505`, and the screen
   contains `NOT DSP5`.

The no-chip case does not run an empty uPD77C25 program. An empty
program never raises RQM, and every status poll would then step the
core until its limit. The demo's own timeout (`ldy #$4000`) is what
the absent-chip case exercises.

The demo's eleven checks are IDENT, sine of 90 degrees, ATAN2 of
(1, 1) → `$2000`, distance 3,4,0 → 5, reciprocal of 2.0, rotate by
90 degrees, identity PROJECT, the DOT pair order above, MODE7 of
line 120, RESET, and opcode `$EE` → `$FFFF`. An IDENT mismatch or a
timeout on that first command jumps to `NOT DSP5` and does not add
a fail. A later mismatch still consumes every expected word, prints
`FAIL` for that line, and finishes on `FAILED`.

## Mesen 2.1.1

The emulator on this machine is:

```
G:\SnesDev\emulators\Mesen\Mesen.exe
```

Product version `2.1.1+137ae7ce3bf3f539d007e2c4ef3cb3b6c97672a1`.
The folder contains that executable only. Do not replace its firmware
directory, and do not point this test at a DSP firmware folder.
`--doNotSaveSettings` is set so the run does not write the user's
Mesen config. The test runner forces that flag on its own as well.

`Mesen.exe` is a Windows GUI program. PowerShell's call operator can
return while Mesen is still starting, and `$LASTEXITCODE` is then
empty. That empty status is not a pass and not a failure. Wait on
the process. This is the run that was measured:

```powershell
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = "G:\SnesDev\emulators\Mesen\Mesen.exe"
$psi.Arguments = '--testRunner --doNotSaveSettings --enableStdout --timeout=20 "C:\Users\sullins server\Documents\snes-dsp5\tests\mesen_demo.lua" "C:\Users\sullins server\Documents\snes-dsp5\build\dsp5-demo-mesen.sfc"'
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$p = New-Object System.Diagnostics.Process
$p.StartInfo = $psi
[void]$p.Start()
$out = $p.StandardOutput.ReadToEndAsync()
[void]$p.WaitForExit(25000)
# $p.ExitCode
# $out.Result
```

`--timeout=20` is the runner's own limit, in seconds. The script
stops the emulator first.

`tests/mesen_demo.lua` registers an end-of-frame callback. It reads
work RAM with `emu.read(addr, emu.memType.snesWorkRam, false)`.
Address 0 in that space is `$7E0000`, so `0x1000` is the result
block. The script calls `emu.stop(0)` when the magic is `$D505`,
passes is 11, fails is 0, and status is 0. It calls `emu.stop(1)`
for any other completed record, and `emu.stop(2)` if the magic is
still missing after 60 frames. If the script never stops the
emulator, the runner returns -1.

Measured result, after the script was put back to `emu.stop(0)` for
a pass:

```
EXIT=0
elapsed_ms=268
```

`--enableStdout` printed:

```
File: dsp5-demo-mesen.sfc
Game: DSP5 DEMO
Type: LoROM
Coprocessor: DSP1B
Map Mode: $20
Rom Type: $03
File size: 32 KB
ROM size: 32 KB
```

Mesen strips a trailing 8192-byte firmware image when the file size
masked with `$7FFF` equals `$2000`. 40960 masked that way is `$2000`,
so the log's 32 KB is the ROM after the strip, and the stripped tail
is the DSP program. `Coprocessor: DSP1B` is the slot an unknown title
selects. The embedded image is what that slot executes. Exit code 0
means IDENT was `$00D5` and the other ten checks passed. A stock
DSP-1B program would not return that signature.

A diagnostic run with the same checks and `emu.stop(7)` returned 7
in 327 ms. That was only to prove the exit code came from the script.
The published script uses 0.

Mesen's Lua sandbox does not open files unless I/O access is enabled
in the script window. The pass record is the process exit code.

## Hashes of the passing build

SHA-256:

```
6c90787a0389335b9f8d06f3c21b4f6dc5eed76e3d7eb3e20d53439c0f89eb59  dsp5.bin
bf8d34799c19b0e50991b60ad3458ad8ab4f926ad9fba55de0515fcad15cdc9c  dsp5-demo.sfc
0d3aada8169291318040d1e0cde253ef34ca9d3cb4e4b185b5fe53ba3643b45f  dsp5-demo-mesen.sfc
```

These are hashes of this project's output. They are not related to
the firmware files that ship with a game.
