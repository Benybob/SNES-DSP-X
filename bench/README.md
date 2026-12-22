# Benchmarks and result files

Every DSP-X example has a benchmark. It shows its results on the screen and also writes
them to the cartridge's save RAM, so a run on a real console can be compared with the
emulator number by number.

| File | |
| --- | --- |
| [record.asm](record.asm) | 65816 routines that write results to the save RAM. Use it in your own game |
| [read_save.py](read_save.py) | prints a save file in plain words: `python bench/read_save.py FILE.srm` |

What to run on a Super EverDrive X6, and in which order, is in [docs/x6-test.md](../docs/x6-test.md).

## What an emulator cannot tell

The benchmarks look for the things that may differ on a real cartridge:

- the chip's real clock, and whether its port keeps up with writes that do not wait
- wrong or missing answers during long runs
- whether the finished frames are exactly the ones the emulator draws
- where the time goes: frames per second, slowest second, longest frame, chip calls per
  frame, and the share of time the SNES waits for the chip

## The save

8 KB with cartridge type `$05` and RAM size `$03`. The last four runs are kept, 2 KB each:

| Offset | |
| --- | --- |
| +0 | `DSPXREC1` |
| +8 | name, 8 letters |
| +16 | build, run number, stage: three words |
| +22 | bytes used |
| +24 | `$600D` when the run finished |
| +26 | sum of the bytes in the entries |
| +32 | entries: tag (2 letters), length in bytes, data |

The stage is written before each step. If the console hangs, the save still says where.

Entries that every game writes:

| Tag | Data |
| --- | --- |
| `SY` | CPU and PPU versions, NTSC or PAL, and the header bytes |
| `ID` | the two `IDENT` words, wrong answers, timeouts, scanlines for the lot, how many |
| `RS` | one per scene and mode, 8 words: scene + 256 x mode (0 chip, 1 CPU only), frames, VBlanks, slowest second in fps x 10, longest frame in scanlines, chip calls per frame, scanlines per frame waiting for the chip, one free word |
| `FS` | frames in each second, one byte each |
| `CK` | picture check: the expected number and the one found |
| `TO` | how often the chip stopped answering |
| `TX` | plain text |

Games may add their own. `read_save.py` knows those of the examples.

## In your own game

1. Set the header: type `$05`, RAM size `$03`. Check that the game does not use `$306000`
   (HiROM) or `$700000` (LoROM) for anything else.
2. Define `XR_BASE`, `XR_W`, `XR_DR`, `XR_SR` and `XR_NAME` as the head of `record.asm`
   explains, and include it. [snes/patchasm.py](../snes/patchasm.py) assembles it.
3. Call `xr_open`, then `xr_stage` before each step, `xr_sys` once, `xr_put` for each
   result, and `xr_close` at the end. Carry set after `xr_close` means nothing was saved.

A finished use of all of it is [examples/hardware-test](../examples/hardware-test).
