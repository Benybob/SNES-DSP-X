# Example: a small DSP-X demo

A 32 KB ROM that shows whether its own chip program loaded and works. It uses one
ready-made command, `SINCOS`, and one of its own, `AIM`: given a target and a speed, it
returns the x and y speed to fly there. Enemies and homing shots need that all the time.

```
python examples/aim-demo/make_demo.py
```

writes to `build/dspx`:

| File | For |
| --- | --- |
| `DSPXDEMO (Mesen).sfc` | open it in Mesen: it should end on `ALL PASS` |
| `DSPXDEMO.sfc` and `DSPXDEMO.BIN` | the ROM and the chip program for a card whose menu has the DSP-X rule |

`NOT DSPXDEMO` means the program is not loaded. The demo then sends nothing more, as a
game should.

## How the chip is used

This is the smallest complete use of DSP-X. The program has three commands:

| Command | Sent | Read back |
| --- | --- | --- |
| `IDENT` `$00` | nothing more | `$00D8` and this program's own number |
| `SINCOS` `$01`, ready-made | 1 angle | sine, cosine |
| `AIM` `$02`, its own | dx, dy, speed | x speed, y speed |

One `AIM` goes like this:

1. The SNES writes the number `$0002`, then the distance to the target in x and in y, and a
   speed. That is four words.
2. The chip finds the angle with its arctangent table, looks up sine and cosine, and
   multiplies both by the speed.
3. The SNES reads two words and adds them to the shot's position in every frame.

On the 65816 alone this takes a division, a table search, and two signed multiplications.
A diagonal shot would also be too fast without the correction.

**Why it is one command and not three.** With `ATAN2`, `SINCOS` and two multiplications the
SNES would send and fetch every value in between. Most of the time at the port is spent on
words, not on calculating. So put the whole question into one command. `AIM` is 25 lines of
its own; the arctangent, the sine and the multiplication are library routines that the kit adds
by itself.

The whole program takes 315 of 2048 instructions, so there is room for a lot more.

## Files

- [demo.toml](demo.toml) is the whole project file.
- [aim.asm](aim.asm) is the command, with comments. It is a good one to copy.
- [make_demo.py](make_demo.py) also runs the ROM on the 65816 model with the right program,
  with DSP-5, and with no chip.

The benchmark that goes with it is the [hardware test](../hardware-test).
