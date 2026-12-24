# Testing on a Super EverDrive X6

Nothing in this repository has been confirmed on a real console yet. These are the runs that
would tell the most, shortest first. All of them work by themselves; nothing has to be
measured by hand.

## Before you start

- The menu on the card must have the DSP-X rule ([card.md](card.md)), or the chip program must take the
  place of `DSP1.BIN` on a spare card ([run.md](run.md)). Otherwise the games run, but on the CPU, and
  the tests say `NOT FOUND`.
- Each ROM needs its chip program in `SPED/DSP`:

| ROM | Chip program | Time |
| --- | --- | --- |
| Hardware Test | `DSPXTEST.BIN` | under 1 minute |
| Wolfenstein, menu entry **Benchmark** | `DSPXWOLF.BIN` | about 3 minutes |
| Wolfenstein, version 2, menu entry **Benchmark** | `DSPXWLV2.BIN` | about 3 minutes |
| Another World Benchmark | `DSPXAW.BIN` | about 2.5 minutes |
| Doom Benchmark | `DSPXDOOM.BIN` | about 3 minutes |
| Doom Benchmark, version 2 | `DSPXDMV2.BIN` | about 3 minutes |

## Each run

1. Start the ROM and wait for the results.
2. Take a photo of the results page. It is the backup if the save is lost.
3. When it says that the results are saved, **press reset, and wait for the EverDrive menu**. The menu
   copies the save RAM to the card, to `SPED/SAVE`. Switching the console off at once can lose it.
4. Go on with the next ROM. Each one has its own save.

Running a benchmark again keeps the last four results, so nothing is overwritten by a
second try.

If the screen freezes, reset to the menu all the same. The save says which step it was in.

## Afterwards

Put the card in the PC and copy the files from `SPED/SAVE`:

```
python bench/read_save.py "path to the save"
```

## What to look for

| Question | Where | In Mesen |
| --- | --- | --- |
| Does the menu load the program? | Hardware Test: `CHIP PROGRAM OK` | OK |
| Does the chip calculate correctly? | `ANSWERS OK`, no wrong answers in the 20-second run | 0 wrong |
| How fast is the real chip? | `CHIP SPEED` | 7593 kHz |
| Can games skip the check before each word? | `NO WAITING`, `FAST BANKS`, `DMA` | 439, 459, 2342 KB/s for writes |
| Are the finished frames right? | Wolfenstein: `Same pictures`; the others: picture check | all the same |
| Does the speed match the emulator? | frames per second in each benchmark | see each example's page |

If `NO WAITING` or `DMA` works on the console, games can send far more to the chip in the
same time. That is the most valuable single answer.
