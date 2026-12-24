# DSP-X guide: a chip program for each game

How the chip, the port, and the kit work is on the [front page](../README.md). This is
the how-to.

DSP-5 is one program shared by every game that uses it, and it is full.
DSP-X turns that round. Each game brings its own 8192-byte program for the
same chip, with only the commands it needs, numbered as it likes. All 2048
instructions and 1024 table words belong to that one game.

`DSP5.BIN` is frozen. Games whose title starts with `DSP5` keep using it and
nothing about them changes.

## What a running game can and cannot do

The chip program is loaded before the game starts, by the cartridge menu or
the emulator. A running game cannot send the chip new instructions: the port
only carries data. So "choosing the commands" happens when you build the game.

| Where | How the program gets loaded |
| --- | --- |
| Mesen | It is the last 8192 bytes of the ROM file. The kit makes that file. |
| Super EverDrive X6 | The menu copies it from `SPED/DSP`. An unmodified Krikzz menu only knows the five retail files. It needs a menu with the rule below. |
| No program, or another one | `IDENT` gives a different answer, and the game uses its own math. |

The menu rule: if the title starts with `DSPX` and the header asks for a DSP,
open `SPED/DSP/<title up to the first space, 8 characters at most>.BIN`. The
title `DSPXWOLF WOLFENSTEIN` opens `DSPXWOLF.BIN`.

## Start a project

Python 3.11 or later is all it takes.

```
python dspx/dspx.py list
python dspx/dspx.py new RPG mygame
python dspx/dspx.py build mygame/rpg.toml
python dspx/dspx.py rom mygame/rpg.toml mygame.sfc
```

`list` shows the ready-made commands and what each costs. `new` writes a small
project with one command of its own. The project file is short:

```toml
code = "RPG"                 # 1 to 4 letters or digits: the title starts DSPXRPG
title = "MY GAME"            # the rest of the 21 characters
source = ["rpg.asm"]         # your own commands, if any

[commands]
SINCOS = 0x01                # any number from 0x01 to 0xFF
MODE7 = 0x02
SCALE = 0x10
```

`build` writes to an `out` folder next to the project:

| File | For |
| --- | --- |
| `DSPXRPG.BIN` | the chip program, for the card |
| `dspxrpg.asar.inc`, `.ca65.inc`, `.wla.inc` | the command numbers and the program's ID, for the SNES side. The three forms have not been run through those assemblers yet. |
| `dspxrpg.asm` | the finished chip source, to read |

`rom` also takes the game, sets the title, the cartridge type, and the
checksum, and writes `DSPXRPG.sfc` for the card and `DSPXRPG (Mesen).sfc`. Do
not put the Mesen file on the card.

The ready-made commands behave exactly as in [protocol.md](protocol.md). Only
their numbers are yours. `ANGLES`, `WALL`, `SPRITE`, and `BILLBOARD` need
`SET_VIEW`, and `POLYGON` needs `SCREEN`. The kit says so if one is missing.

## On the SNES side

The port works as described in [using.md](using.md): status bit 7 before every
transfer, low byte first, and a limit on the wait.

| Memory map | Data | Status |
| --- | --- | --- |
| HiROM | `$006000` | `$007000` |
| LoROM | `$308000` | `$30C000` |
| LoROM of 1 MB or more, in Mesen | `$600000` | `$604000` |

Another World is a 1 MB LoROM game. It asks at `$30` first, then at `$60`.
Before you try an address, make sure your game does not use it for anything else.

Ask once, when the game starts:

1. Send `$0000`. Read one word. If it is not `DSPX_SIG`, stop using the chip.
2. Read the second word. If it is not `DSPX_ID`, stop using the chip.
3. If a wait runs out, stop using the chip. Do not send anything more.

`DSPX_ID` is worked out from the program itself, so it changes when the
program does. Always use the constants and the `.BIN` from the same build. Keep
the game playable without the chip.

## Your own commands

[examples/aim-demo/aim.asm](../examples/aim-demo/aim.asm) is a complete one: three words in, the
speed towards a target out. It calls three library routines, and the kit
brings them and their tables along.

```
.command SCALE cmd_scale in=2 out=1 scratch=20 : a number times a Q8.8 factor

cmd_scale:
    call read_word          ; a word from the SNES in A
    mov a, k
    call read_word
    mov a, l
    call q88                ; K times L, Q8.8
    jmp reply               ; send A, wait for the next command
```

- **Ending:** `jmp reply` sends A. Use `call write_word` for the words before
  the last, or `jmp main` when there is nothing left to send.
- **Calls** can nest four deep. The kit counts, and refuses a program that goes deeper.
- **RAM** is 256 words. `scratch=` lists the words a command uses while it
  runs; any command may reuse them. `.state name 10-1E init` declares words that
  must survive between commands. The kit refuses a program in which one command
  would overwrite what another keeps. RAM is not cleared at the start: name an
  `init` routine if yours must be.
- **Tables** go after `.data`, with `.dw`. `.prog` goes back to code.
- **`.equ NAME 0x20`** names a number.
- **Data as a command:** a routine named `op_high` gets every command word with bit 15 set, with the
  word in B, and ends like any command. This saves sending a number before each record; see
  [Wolfenstein, version 2](../examples/wolf3d-v2/README.md#a-wall-word-by-word).
- Every routine must end in `ret` or `jmp`. Routines nobody calls are left out.

The chip helps when a few words in lead to a lot of work, and most when the
SNES has something to do meanwhile. `WALL` and `POLYGON` work on the next
column or row while the SNES draws the last one. One multiply or one compare
is faster on the SNES.

You can call a program from Python, on the kit's chip model:

```python
import sys; sys.path.insert(0, "dspx")
import dspx
from pathlib import Path
chip = dspx.load_project(Path("mygame/rpg.toml")).chip()
print(chip.command(0x10, [300, 0x0180], 1))     # SCALE: 300 * 1.5
```

## How much room a game gets

| Program | Instructions used | Free |
| --- | --- | --- |
| DSP-5, for every game | 2041 | 7 |
| [Wolfenstein 3-D](../examples/wolf3d/wolf.toml) alone | 836 | 1212 |
| [Wolfenstein 3-D, version 2](../examples/wolf3d-v2/chip/gen_chip.py) alone | 1800 | 248 |
| [Another World](../examples/another-world/aw.toml) alone | 429 | 1619 |
| [Doom](../examples/doom/chip/doom.toml) alone | 1236 | 812 |
| [Doom, version 2](../examples/doom-v2/chip/doom.toml) alone | 1351 | 697 |
| [The hardware test](../examples/hardware-test) | 470 | 1578 |
| [The demo](../examples/aim-demo) | 315 | 1733 |

## What was tested

- Every ready-made command, alone and in random mixes under random numbers,
  answers word for word what DSP-5 answers, on the kit's chip model:
  `python tests/test_dspx.py`.
- The two games were built once more to look for their own programs, with no
  other change, and compared with the released ones in Mesen 2.1.1.
  Wolfenstein: 1611 frames of its demos, all identical in video memory and
  shown at the same moment. Another World: 18 starting points, 1739 checks of the drawn
  page and video memory, none different. Speeds are the same.
- `python examples/aim-demo/make_demo.py` builds a ROM that ends on `ALL PASS`, or on
  `NOT DSPXDEMO` when its program is not there.
- **No DSP-X program has run on a real console yet.**
