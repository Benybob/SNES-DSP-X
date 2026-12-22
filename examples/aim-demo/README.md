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

- [demo.toml](demo.toml) is the whole project file.
- [aim.asm](aim.asm) is the command, with comments. It is a good one to copy.
- [make_demo.py](make_demo.py) also runs the ROM on the 65816 model with the right program,
  with DSP-5, and with no chip.
