# Example: hardware test

A 32 KB ROM that measures the chip on a real console. It needs no game, takes less
than a minute, and runs by itself. If this passes, the chip program was loaded and works. If
a game then misbehaves, the fault is in the game.

```
python examples/hardware-test/make_test.py
```

writes to `build/dspx`:

| File | For |
| --- | --- |
| `DSPXTEST.sfc` and `DSPXTEST.BIN` | the card: the ROM, and its chip program for `SPED/DSP` |
| `DSPXTEST (Mesen).sfc` | the Mesen emulator only |

## How the chip is used

Five commands are ready-made ones from the kit, so the test checks the same code games use.
Four are written for this ROM in [test.asm](test.asm). They show how small a command of
your own can be:

| Command | Sent | Read back | Measures |
| --- | --- | --- | --- |
| `BURN` `$20` | how long to work | `$600D` | The chip counts through a known number of steps while the SNES counts scanlines. That gives the real clock |
| `SINK` `$21` | a count, then that many words | their sum | How fast the port takes words. A lost word changes the sum |
| `SOURCE` `$22` | a count | that many words | How fast the port gives words |
| `MEMTEST` `$23` | a seed | two sums | Fills all 256 words of the chip's RAM and adds up the RAM and the 1,024-word table |
| `SINCOS`, `ATAN2`, `DISTANCE`, `RECIPROCAL`, `DOT` | known questions | answers | 64 questions each. The right answers come from the chip model in this repository and are stored in the ROM |

## What it does

1. Reads the console's versions, and the status port at four addresses.
2. Asks for the ID 2,048 times.
3. Tests the chip's memory with four patterns.
4. Measures the clock.
5. Checks and times the five commands.
6. Moves 32 KB each way in five manners: a byte at a time with a check before each, whole
   words with a check, whole words **without** a check, the same through the fast banks,
   and DMA. Every transfer is checked.
7. Tests the save RAM and finds out how much there is.
8. Repeats the five commands for 20 seconds and counts wrong answers.

Step 6 is the most useful one for making games faster. In Mesen, words without a check go
over 2.5 times as fast, and DMA writes 13 times as fast:

| KB per second, Mesen 2.1.1 | Write | Read |
| --- | --- | --- |
| a byte at a time, checked | 151 | 151 |
| whole words, checked | 173 | 173 |
| whole words, no check | 439 | 439 |
| the same, fast banks | 459 | 459 |
| DMA | 2342 | words lost |

Whether a real cartridge keeps up is not known yet. DMA reads fail in Mesen too, because
the SNES asks faster than the chip can answer. That failure is expected.

## Results

They stay on the screen and go to the save RAM. [mesen-reference.srm](mesen-reference.srm)
is what Mesen measured:

```
python bench/read_save.py examples/hardware-test/mesen-reference.srm
```

Tested in Mesen with its chip program, without one, with another game's program, and with a
chip that stops in the middle. All four runs finish and save. **It has not run on a real
console yet.**
