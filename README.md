# DSP-X

DSP-X lets a SNES homebrew or ROM hack bring its own program for the NEC uPD77C25,
the math chip behind DSP-1. You pick the commands your game needs, add your own, and
number them as you like. A kit builds the chip program, the constants for your SNES
code, and a ROM that asks for the chip.

It needs no new hardware design and contains no Nintendo firmware. The chip program is
original code. It runs where a uPD77C25 or a model of it is present and something loads
the program: Mesen today, and a Super EverDrive X6 whose menu has the DSP-X rule.

![The tech demo](examples/tech-demo/demo.png)

**Try it:** [download the demo pack](https://github.com/Benybob/SNES-DSP-X/raw/main/examples/tech-demo/dspx-demo-pack.zip)
and open the tech demo in Mesen. For a Super EverDrive X6, see [docs/run.md](docs/run.md).

> **Status, 2026-12-23.** Everything was tested on models of the chip, not on a real one: the model in
> this repository, and Mesen 2.1.1 for the finished ROMs. **No DSP-X program has been confirmed on a real console yet.**

This project began as **DSP-5**, one fixed program shared by all games. That program is
full. It is frozen, still here, and games made for it keep working: see
[docs/dsp5.md](docs/dsp5.md).

**Contents:** [Why it exists](#why-it-exists) · [Quick start](#quick-start) · [The big picture](#the-big-picture) ·
[The chip](#the-chip) · [How the program gets into the chip](#how-the-program-gets-into-the-chip) ·
[How the SNES and the chip talk](#how-the-snes-and-the-chip-talk) ·
[Inside the program](#inside-the-program) · [The ID check](#the-id-check-and-the-cpu-fallback) ·
[How the kit builds a program](#how-the-kit-builds-a-program) · [Commands](#ready-made-commands) ·
[Where the speed comes from](#where-the-speed-comes-from) · [Limits](#limits) ·
[Examples](#examples) · [Benchmarks](#benchmarks) · [Tests](#tests) · [Layout](#layout) · [License](#license) · [Credits](#credits)

## Why it exists

Some of the best SNES hacks today use the SA-1 or the Super FX, and you need a flash cart that
supports those chips to play them on a console. Many people don't have one. For them, speeding up a
game has mostly meant FastROM hacks: the same CPU with faster access to the ROM.

DSP-X is meant as another option for those people. Some carts, like the Super EverDrive X6, can't
run SA-1 or Super FX games but do have the DSP. With DSP-X it can run a program made for your
hack, and you can combine it with FastROM.

It doesn't replace an SA-1 or a Super FX. Those chips are much more powerful and can read the
ROM themselves. The DSP only does math on the numbers you send it, but used well, that is enough
to make a real difference.

## Quick start

Python 3.11 or later, no packages.

```
python dspx/dspx.py list                        the ready-made commands and what they cost
python dspx/dspx.py new RPG mygame              a small project with one command of its own
python dspx/dspx.py build mygame/rpg.toml       the chip program and the constants
python dspx/dspx.py rom mygame/rpg.toml my.sfc  the ROM for the card, and one for Mesen
python examples/aim-demo/make_demo.py           a finished demo ROM to try in Mesen
```

The step-by-step guide, including how to write a command, is [docs/dsp-x.md](docs/dsp-x.md).

## The big picture

```
 ON YOUR PC                                     ON THE SNES

 rpg.toml   the commands you want               1. menu or emulator loads DSPXRPG.BIN
 rpg.asm    your own commands                      into the chip, then starts the game
     |                                          2. the game sends IDENT and compares the
     v                                             answer with DSPX_SIG and DSPX_ID
 dspx.py ----> DSPXRPG.BIN    chip program      3. match:    use the commands
     |-------> dspxrpg.*.inc  constants            no match: use the game's own math
     '-------> DSPXRPG.sfc    the game          4. send a command, do other work,
                                                   collect the answer
```

There are two processors. The SNES CPU runs the game. The chip runs one small program of
yours, over and over: wait for a command number, read the arguments, work out the answer,
hand it back, wait again. They share no memory. All they have in common is one 16-bit
data register and one status register.

## The chip

The uPD77C25 is a 16-bit signal processor.

| Part | Size | What DSP-X uses it for |
| --- | --- | --- |
| Program memory | 2048 instructions of 24 bits | your commands and the routines they share |
| Data ROM | 1024 words of 16 bits | tables, such as sine and arctangent |
| RAM | 256 words of 16 bits | values kept between commands, and scratch |
| Stack | 4 return addresses | calls inside the program |
| Multiplier | 16 x 16 bits, signed | runs by itself: load `K` and `L`, and the next instruction can read the product in `M` and `N` |
| Accumulators | `A` and `B`, each with its own flags | adding, comparing, shifting by one |
| Pointers | `DP` into RAM, `RP` into the data ROM | both can move as part of another instruction |

There are four kinds of instruction: work, work and return, jump or call, and load a
constant. One work instruction can do several things at once: an operation on `A` or `B`,
a move between two registers or memory, a step of `DP`, and a step of `RP`. That is why
well-packed code is much faster than its length suggests.

There is no divide instruction and no shift by many bits. Division, square roots, and
angles are built from multiplies, single shifts, and tables, so they cost more than
products.

A finished program is always a file of 8192 bytes:

| Bytes | Contents |
| --- | --- |
| 0 to 6143 | 2048 instructions, 3 bytes each, low byte first. Unused ones are zero, which does nothing. |
| 6144 to 8191 | 1024 table words, 2 bytes each, low byte first |

## How the program gets into the chip

**The program is loaded before the game starts. A running game cannot change it:** the
register the SNES sees carries only data, never instructions. "Each game assigns its own
commands" therefore happens when you build, and the loader puts that game's program in
place at boot.

- **Mesen.** The program is attached to the end of the ROM file as its last 8192 bytes.
  Mesen notices the odd size and uses those bytes for the chip. The kit writes this file
  as `DSPXRPG (Mesen).sfc`.
- **Super EverDrive X6.** The menu reads the ROM header. When the cartridge type asks for
  a DSP, it copies a program from `SPED/DSP` on the card into the chip and then starts the
  game. An unmodified Krikzz menu knows only the five retail names. DSP-X needs one more
  rule:

  > If the title starts with `DSPX`, open `SPED/DSP/<title up to the first space, at most
  > 8 characters>.BIN`.

  `DSPXWOLF WOLFENSTEIN` opens `DSPXWOLF.BIN`. `DSP5` titles still open `DSP5.BIN`, and
  retail games keep their own files. The menu itself is not in this repository, because it is
  Krikzz's work. With the normal menu, one DSP-X game at a time can use the name `DSP1.BIN` on a spare
  card. Both are explained in [docs/run.md](docs/run.md).
- **No loader.** The game still starts. It finds no program of its own and uses the CPU.

So three things have to agree: the **title** (`DSPX`, a code of 1 to 4 letters or digits, a
space, then any name), the **cartridge type** (`$03`, `$04`, or `$05` for a DSP without
RAM, with RAM, or with RAM and a battery), and the **program file**. `dspx.py rom` sets the
first two and the checksum. The file for the card stays a plain ROM: never put the Mesen
file on it.

## How the SNES and the chip talk

| Cartridge | Data register | Status register |
| --- | --- | --- |
| HiROM | `$006000` | `$007000` |
| LoROM | `$308000` | `$30C000` |
| LoROM of 1 MB or more, in Mesen | `$600000` | `$604000` |

Every value is a 16-bit word, low byte first. Bit 7 of the status register is **RQM**,
"request for master". It is the whole handshake:

1. The chip reaches a point where it wants a word, or has one to give. It sets RQM and
   waits.
2. The SNES sees RQM and transfers both bytes. The second byte clears RQM.
3. The chip carries on. RQM stays clear until it wants something again.

The chip never interrupts the CPU and never skips ahead. If the SNES is late, the chip
waits. If the chip is still working, RQM is clear and the SNES waits or does something
else. So **poll RQM before every transfer, and put a limit on the wait.** This is the
tested code in [snes/demo.asm](snes/demo.asm), with 8-bit A and 16-bit index registers:

```
wait_rqm:
    ldy #$4000              ; give up after 16384 polls
wait_loop:
    lda $30C000             ; status: bit 7 is the sign
    bmi wait_ready
    dey
    bne wait_loop
    lda #$01                ; no answer
    sta $02
    rts
wait_ready:
    stz $02
    rts

dsp_write:                  ; send the word at $00
    jsr wait_rqm
    lda $02
    bne write_done
    lda $00
    sta $308000
    lda $01
    sta $308000
write_done:
    rts
```

A command is a fixed conversation. The first word's low byte is the command number. Then
come its arguments, then its answers. The demo's own command `AIM` is number 2. It takes a
target and a speed, and returns the speed in x and y:

| Step | Word | Meaning |
| --- | --- | --- |
| SNES sends | `$0002` | command 2 |
| SNES sends | `$FFFD` | target is 3 to the left |
| SNES sends | `$FFFC` | and 4 up |
| SNES sends | `$0500` | fly at speed 5.0 (8 fraction bits) |
| chip answers | `$FD00` | x speed -3.0 |
| chip answers | `$FC00` | y speed -4.0 |

Always send every argument and read every answer. If the two sides lose count, the chip
takes your next command for an argument. That is also why a game that once ran out of
patience must stop using the chip instead of trying again.

An unknown command number answers one word, `$FFFF`, and reads no arguments.

## Inside the program

Every DSP-X program has the same skeleton around your commands:

```
reset:
    call ...                ; only if a command needs its RAM prepared
main:
    ld 0x0000, trb          ; TRB is 0 when a command starts
    call read_word          ; wait for the SNES: A = the word it sent
    ld 0x00FF, tr
    and tr, a               ; keep the low byte
    jza cmd_ident           ; command 0
    ...                     ; compare and jump to the others
cmd_unknown:
    ld 0xFFFF, a
reply:
    call write_word         ; hand A to the SNES
    jmp main                ; and wait for the next command
```

Reading and writing the shared register look like this. Naming the register `drq` sets
RQM; `jrqm .+0` jumps to itself for as long as RQM is set, which is how the chip waits:

```
read_word:
    mov drq, none           ; "I want a word"
    jrqm .+0                ; until the SNES has sent both bytes
    mov dr, a | ret         ; take it, and return in the same instruction

write_word:
    mov a, drq              ; "here is a word"
    jrqm .+0                ; until the SNES has read both bytes
    ret
```

With a few commands the jump is a simple chain of comparisons. With many, the kit writes
a small decision tree on the bits of the number, so the last command is not much
slower to reach than the first.

**RAM** has two uses. *Kept* words hold state that later commands rely on, such as the
view that `SET_VIEW` stores for `WALL`. *Scratch* words are free for any command while it
runs. Nothing clears RAM at power-on, so a command whose state must start at a known value
names a routine that prepares it, and the kit calls that at `reset`.

## The ID check and the CPU fallback

A game must never trust that its program is there. The menu may lack the rule, the file
may be missing or from another build, or the ROM may be running somewhere without the
chip. So command `$00`, `IDENT`, exists in every program and answers two words:

| Word | Value | Meaning |
| --- | --- | --- |
| 1, `DSPX_SIG` | `$00D8` | made by the DSP-X kit (DSP-5 answers `$00D5`) |
| 2, `DSPX_ID` | differs per program | this exact build |

The second word is a CRC-16 of the whole 8192-byte program, taken while the ID field is
still zero. The same project always gives the same ID, and changing a command changes it.
With 16 bits, two different programs could share an ID by chance, about once in 65,000.

At the start of the game:

1. Send `$0000` and read one word. If it is not `DSPX_SIG`, stop using the chip.
2. Read the second word. If it is not `DSPX_ID`, stop using the chip.
3. If any wait runs out, stop using the chip.

"Stop" means send nothing more until the console is reset, and let the 65816 do the work.
Do the same if a wait runs out later, in the middle of play. Reading one word before
judging it matters: a retail DSP-1 treats `$0000` as a multiply and is waiting for
arguments, so nothing else you send would mean what you intend.

## How the kit builds a program

A project is a short file:

```toml
code = "RPG"                 # title starts DSPXRPG, program is DSPXRPG.BIN
title = "MY GAME"
source = ["rpg.asm"]         # your own commands, if any

[commands]
SINCOS = 0x01                # any numbers from 0x01 to 0xFF
MODE7 = 0x02
SCALE = 0x10
```

`dspx.py build` then does this:

1. **Reads the library**, the files in `dspx/modules`, and your own source. Each command is
   declared with a line that says what it reads, returns, keeps, and overwrites:
   `.command AIM cmd_aim in=3 out=2 scratch=50-54 : x and y speed to fly towards dx, dy`
2. **Cuts the code into routines** and starts from the commands you chose. It follows every
   call, jump, and table reference, and takes only what is reached. Two commands that use
   the same sine routine share one copy.
3. **Checks the RAM.** It refuses a program in which one command would overwrite what
   another keeps, or in which two kept areas overlap.
4. **Writes the skeleton**: `reset`, the main loop, and the jumps to your command numbers.
5. **Assembles** the result with [dsp/dspasm.py](dsp/dspasm.py). If it does not fit in 2048
   instructions, it says so.
6. **Checks the calls.** The chip remembers 4 return addresses and gives no error past
   that, so the kit works out the deepest nesting and refuses more.
7. **Computes the ID**, puts it into the program, and writes the program, the finished
   source to read, and the constants for asar, ca65, and WLA-DX. The three constant files
   have not been run through those assemblers yet.

Always use the constants and the `.BIN` from the same build.

## Ready-made commands

"Alone" is what a command costs beyond the 19 instructions every program has. Commands
share routines, so together they cost less than the sum.

| Command | In | Out | Alone | What it does |
| --- | --- | --- | --- | --- |
| `SINCOS` | 1 | 2 | 64 | sine and cosine of an angle |
| `ATAN2` | 2 | 1 | 108 | the angle of the arrow x, y |
| `DISTANCE` | 3 | 1 | 62 | the length of dx, dy, dz |
| `RECIPROCAL` | 1 | 2 | 128 | 1 / x |
| `DOT` | 6 | 1 | 36 | a dot product |
| `ROTATE` | list | list | 106 | turns up to 16 points by one angle |
| `SET_MATRIX` | 9 | 1 | 36 | stores a 3 x 3 matrix |
| `PROJECT` | list | list | 268 | up to 16 3D points to screen positions |
| `SET_CAMERA` | 6 | 1 | 33 | stores the camera for `MODE7` |
| `MODE7` | 2 | list | 245 | A, B, C, D for up to 16 lines |
| `RESET` | 0 | 1 | 24 | identity matrix, camera at 0 |
| `SET_VIEW` | 10 | 1 | 191 | stores the eye for the next four |
| `ANGLES` | 4 | 2 | 294 | the angles to both ends of a wall |
| `WALL` | 5 | list | 447 | texture position and height of each column of a wall |
| `SPRITE` | 3 | list | 362 | a square sprite, in Wolfenstein's rounding |
| `BILLBOARD` | 6 | list | 594 | size and place of any upright picture |
| `SCREEN` | 6 | 1 | 14 | stores the drawing scale for `POLYGON` |
| `POLYGON` | list | list | 397 | left and right end of each row of a shape |
| `CAPS` | 0 | 1 | 4 | the highest command number, for code that came from DSP-5 |

They answer word for word what DSP-5 answers. [docs/protocol.md](docs/protocol.md) has
every argument, result, and example. The number formats are the same everywhere:

| Name | Meaning |
| --- | --- |
| Angle | 0 to 65535 is one full turn, 0 points to +X, counter-clockwise |
| Q8.8 | signed, 8 fraction bits: `$0100` is 1 |
| Q1.15 | signed fraction: `$7FFF` is just under 1 |

## Where the speed comes from

The chip is not automatically faster. Each word costs the SNES a status check and a
transfer, and the CPU has its own multiplier (`$4202`) and divider (`$4204`). Two things
decide whether a command pays.

**A few words in, a lot of work out.** One multiply on the chip loses to the CPU. A sine,
an angle, or a distance is a closer race. A whole wall or polygon wins clearly.

**Both processors working at once.** The best commands use the chip while the CPU is busy
anyway:

```
 waiting:      SNES  send |  wait .......... | read | draw column
               chip       |  work            |      |

 overlapping:  SNES  read 1 | draw column 1 | read 2 | draw column 2 | read 3
               chip         | work on 2     |        | work on 3     |
```

`WALL` and `POLYGON` work this way. The chip hands over one column or row and starts on the
next while the SNES draws. In the Wolfenstein example, asking for one angle at a time
gained under 1 frame per second (fps). Handing over whole walls gained about 5 fps.

## Limits

- The chip cannot draw, play sound, or read the ROM, WRAM, video memory, or the card.
- It cannot be reprogrammed while a game runs, and one game has one program.
- It does not make the SNES CPU faster.
- It takes the place of any other cartridge chip. A Super FX or SA-1 game cannot add it.
- Q8.8 products are exact enough only while the factors stay within about -8 to +8. The
  commands say where that matters.
- The addresses in the table must be free in your game. Search for other uses first.

## Examples

| Example | Shows | Instructions used | In the emulator |
| --- | --- | --- | --- |
| [aim-demo](examples/aim-demo/README.md) | the smallest complete use, with a command of its own | 315 of 2048 | ends on `ALL PASS` |
| [hardware-test](examples/hardware-test/README.md) | measures a real chip, its port, and the save RAM | 470 of 2048 | all tests pass |
| [tech-demo](examples/tech-demo/README.md) | the chip feeds the screen by DMA: solid 3D, hills on Mode 7, cloth, speech | 2040 of 2048 | 60 fps with 86 to 98% of the CPU free |
| [film-demo](examples/film-demo/README.md) | a video player: the chip unpacks picture and sound. With the tool that makes a ROM from a video | 2036 of 2048 | 160x96 at 12 fps, no late frames |
| [wolf3d](examples/wolf3d/README.md) | Wolfenstein 3-D: walls and sprites | 836 of 2048 | the chip adds about 5 fps |
| [wolf3d-v2](examples/wolf3d-v2/README.md) | version 2 of it: the chip hands out finished copy orders, turning at 60 Hz | 1800 of 2048 | about 37 fps with the chip, 23 without |
| [another-world](examples/another-world/README.md) | Another World: polygons | 429 of 2048 | the chip adds about 1.4 fps on average |
| [doom](examples/doom/README.md) | a new Doom engine for the first level | 1236 of 2048 | about 20 fps with the chip, 8 without |
| [doom-v2](examples/doom-v2/README.md) | version 2 of it: faster, turning at 60 Hz ([in plain English](examples/doom-v2/HOW-IT-WORKS.md)) | 1351 of 2048 | about 28 fps with the chip, 9 without |

Speeds are from Mesen. In the two ROM hacks, most of the total gain is rewritten SNES code,
not the chip. In Doom it is the other way round.

### How each one uses the chip

Each example answers the same question in a different way: *which part of the work can be
described in a few words?*

| | Sent to the chip | What comes back | What the SNES does meanwhile |
| --- | --- | --- | --- |
| Aim demo | target and speed: 3 words | the speed in x and y | nothing, the answer is quick |
| Wolfenstein | the view, once per frame. Then both ends of a wall, and one request for each visible piece | first and last screen column; then texture position and height for each column | draws the last column |
| Another World | a place, a zoom, and the shape's bytes straight from the ROM | left and right edge for each row | fills the last row |
| Doom | the view, once per frame. Then one wall at a time: first only where it is, and its heights and art if it can be seen | whether it can be seen at all; then finished copy orders: from where, to where, how many rows | copies the last piece |

**Aim demo.** One command does an arctangent, a sine, a cosine and two multiplications.
With ready-made single commands, the SNES would have to carry every value in between.

**Wolfenstein 3-D.** The game's own map walk stays on the SNES. The chip replaces the
arctangents that decide where a wall starts and ends, and the division for each column.
The first version sent single arctangents and gained almost nothing. The gain came with
`WALL`: one request, many answers, and the chip always works one column ahead.
[Version 2](examples/wolf3d-v2/README.md) goes the way Doom does: the chip also decides what is hidden.

**Another World.** Everything on the screen is a flat polygon. The chip scales the points,
walks both edges, and gives one word per row. Shapes that are quicker on the CPU, such as
single dots and boxes, never go to the chip.

**Doom.** This one goes furthest. The chip also keeps the state that decides what is
visible: which rows of each screen column are still open. So it can turn down a hidden wall
after a few words, and it hands out addresses that are ready to use. The SNES mostly
copies. This is what a program made for one game can do and a shared set of
commands cannot.

Three things turned out the same in all three games:

1. **Send whole jobs.** Asking for single numbers gained almost nothing.
2. **Let the chip work ahead.** It prepares the next answer while the SNES uses the last one.
3. **Keep the CPU version.** Every game checks the chip's ID and stays playable without it,
   even if the chip stops in the middle of a level.

The games hold no ROM, artwork, level or sound. You build them from your own copy; for
Doom that is the free shareware file. Doom also needs the Python package numpy.

```
python examples/wolf3d/make_wolf3d.py "your rom.sfc"
python examples/wolf3d-v2/make_wolf3d.py "your rom.sfc"
python examples/another-world/make_another_world.py "your rom.sfc"
python examples/doom/make_doom.py "path to/DOOM1.WAD"
python examples/doom-v2/make_doom.py "path to/DOOM1.WAD"
```

[examples/to_dspx.py](examples/to_dspx.py) is how the two ROM hacks moved from DSP-5 to DSP-X.
Only the expected ID, the title, and the checksum changed.

## Benchmarks

Every example except the tech demo and the film demo has a benchmark with a results page. The results also go to the save RAM:
frames per second, slowest second, time spent waiting for the chip, wrong answers, and a
check that the finished frames are exactly the emulator's.

- [docs/x6-test.md](docs/x6-test.md): what to run on a real cartridge, and in which order
- [bench/README.md](bench/README.md): the format, and how to use it in your own game

## Tests

`python build.py` builds the frozen DSP-5 program and runs everything:

- each ready-made command, alone and in random mixes under random numbers, against DSP-5,
  word for word
- the documented examples, and floating-point or integer models of the larger commands
- the demo ROMs on a 65816 model: with the right program, a different one, and none
- the hardware test ROM: it builds, and the reader understands the results from Mesen
- the kit's own checks: overlapping RAM, calls nested too deep, repeated numbers, and more

The two games were also compared with their DSP-5 versions in Mesen. Wolfenstein drew 1611
identical demo frames at the same moments. Another World showed no difference in 1739
checks from 18 starting points. More in [docs/dsp-x.md](docs/dsp-x.md#what-was-tested) and
[docs/testing.md](docs/testing.md).

## Layout

```
dspx/dspx.py             the kit
dspx/modules/            the ready-made commands
examples/                the demos, the hardware test, and the three games
bench/                   results in the save RAM: the SNES routines and the reader
dsp/dspasm.py            assembler for the chip
dsp/upd7725.py           clean-room model of the chip, used by the tests
dsp/dsp5.asm             the frozen DSP-5 program
snes/                    the 65816 assemblers, CPU model, and DSP-5 demo
menu/                    starts ROMs in Mesen, with DSP-5 attached if asked
tests/                   everything build.py runs
docs/dsp-x.md            guide: projects and your own commands
docs/protocol.md         every ready-made command in detail
docs/using.md            calling the chip from a game
docs/dsp5.md             the shared DSP-5 program
docs/run.md              how to run DSP-X games in Mesen and on an EverDrive
docs/card.md             files on a Super EverDrive X6
docs/x6-test.md          what to run on a real console
docs/testing.md          what was run and how to repeat it
```

`build/` and `snes/font.bin` are generated and not stored.

No Nintendo DSP firmware is in this repository, and no menu file. Please keep it that way:
do not add `DSP1.BIN` to `DSP4.BIN`, their bytes, or their checksums.

## License

[MIT](LICENSE). You may use, change and share this work, also in games you sell and without
publishing your own source. Keep the copyright notice and the license text with it.

It covers this project's own work: the kit, the chip programs, the SNES code, the tools, the
documentation, the tech demo, and the video player. It gives no rights to work that belongs to others:

- Wolfenstein 3-D, Out of This World (Another World) and Doom, their names, code, art and
  levels. A finished ROM built from one of them contains parts of the original game, and this
  license does not allow you to share those.
- Krikzz's EverDrive menu and firmware, and Nintendo's DSP programs. None of them is in this repository.
- The film in the film demo: *Big Buck Bunny*, (c) copyright 2008, Blender Foundation /
  www.bigbuckbunny.org, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). You may share it with this credit.
- The voice in the tech demo's recordings, which is a Windows text to speech voice.

## Credits

The idea behind the project is Benybob's: using the DSP as another option for people without an
SA-1 or Super FX cart, and letting every game bring its own chip program. Benybob also chose the
games and the goals, and decided what to build next.

Two AI assistants, Claude and Grok, were used throughout development. They wrote most of the code
and documentation, ran the emulator tests, and worked out many of the technical details.
