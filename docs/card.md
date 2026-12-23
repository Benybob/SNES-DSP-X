# Files on a Super EverDrive X6

## DSP-X games

| Card path | File |
| --- | --- |
| `SPED\DSP\DSPX<code>.BIN` | the game's chip program |
| anywhere in `Games` | the game, `DSPX<code>.sfc`, not the Mesen file |

The menu needs one rule: when the header asks for a DSP and the title starts with `DSPX`,
open `SPED\DSP\<title up to the first space, at most 8 characters>.BIN`. If that file is
missing, the menu reports that the DSP firmware was not found. The owner's card has a private
menu with this rule since 2026-12-22. That menu is not in this repository, and it has not
been confirmed on the console yet. An unmodified Krikzz menu does not have the rule; the
game then runs on the CPU, unless its program takes the place of `DSP1.BIN` on a spare card. See [run.md](run.md).

The rest of this page is about the shared DSP-5 program.

## Installing DSP-5

The card in this write-up is the owner's Super EverDrive X6, drive
`F:`, volume label `SEVERDRIVE`, FAT32. The copy below matches that
layout. An unmodified Krikzz card uses the same folders and will
not open `DSP5.BIN`.

The host suite, the 65816 co-sim, and Mesen 2.1.1 had passed before
these files were copied. See `testing.md`.

## Files that stay where they are

| Path | Why it stays |
| --- | --- |
| `F:\SPED\SNESOS.SMC` | Boot menu on this card. It is a private build that can load `DSP5.BIN`. The bytes are not in this repo. The untouched original is `F:\X6OS\SNESOS-stock-v105.SMC`. |
| `F:\SPED\xdsp-core.rbf` | FPGA bitstream for the existing uPD77C25. DSP-5 is a program for that core, not a new bitstream. |
| `F:\SPED\DSP\DSP1.BIN` | Stock DSP-1 image. Games that ask for DSP-1 still need it. |
| `F:\SPED\DSP\DSP1B.BIN` | Stock DSP-1B image. |
| `F:\SPED\DSP\DSP2.BIN` | Stock DSP-2 image. |
| `F:\SPED\DSP\DSP3.BIN` | Stock DSP-3 image. |
| `F:\SPED\DSP\DSP4.BIN` | Stock DSP-4 image. |

Do not reformat the card, and do not convert it to exFAT. Do not
write the cartridge's internal flash.

## Files that were added

| Card path | Source | Size |
| --- | --- | --- |
| `F:\SPED\DSP\DSP5.BIN` | `build/dsp5.bin` | 8192 |
| `F:\Games\Homebrew\DSP5 Demo.sfc` | `build/dsp5-demo.sfc` | 32768 |
| `F:\X6OS\dsp5\` | `README.md`, `docs/protocol.md`, `docs/testing.md`, `docs/card.md`, `docs/card-readme.txt` (as `README.txt`), and `build/dsp5-demo-mesen.sfc` | notes plus the 40960-byte Mesen file |

`DSP5.BIN` sits next to the five stock images. The owner's menu opens
it for a title that starts with `DSP5`. An unmodified Krikzz menu
does not. Leaving the file there does not change which image a
DSP-1, DSP-1B, DSP-2, DSP-3, or DSP-4 game receives.

The homebrew folder already holds other `.sfc` titles. `DSP5 Demo.sfc`
is a power-of-two size, which is what this menu lists. The 40 KB
Mesen file is not a power of two, so it is not placed under
`Games`. It lives in `X6OS\dsp5` with the notes.

`F:\SPED\DSP\readme.txt` keeps the stock lines. The last sentence now
says this menu loads `DSP5.BIN` when the ROM title starts with `DSP5`.

`F:\SETUP.txt` gained a DSP-5 section after the X6OS paragraph. That
section does not repeat the checksums of the stock DSP files.

## What the demo does on this card

Boot `Games\Homebrew\DSP5 Demo.sfc` from the menu. The title is
`DSP5 DEMO` and the type byte is `$03`, so the installed menu should
load `DSP5.BIN`. The screen should reach `ALL PASS` and show
`00D5 0100`. That screen has not been watched on the console yet.

An unmodified Krikzz menu still prints `NOT DSP5` for the same ROM,
because it never opens `DSP5.BIN`. The demo sends `IDENT`, and on any
answer other than `$00D5` it stops. It does not send the rest of the
command list. Those extra words would desynchronize a DSP-1 style
program, whose opcode `$00` is a multiply.

The same ROM in Mesen, with the 8192-byte image appended, prints
`ALL PASS`. Mesen uses the appended image. The X6 uses the file the
menu opened.

A missing chip takes the same `NOT DSP5` path. The demo polls RQM
16384 times and then gives up, so a cart with no DSP answer does not
spin forever.

## What the menu rule is

This card loads `DSP5.BIN` when the 21-byte title starts with `DSP5`
and the type byte already requests a DSP (`$03` with no save RAM,
`$05` with save RAM). Retail DSP titles do not start with those four
characters, so they keep `DSP1.BIN` through `DSP4.BIN`. The menu
binary is not published here. A running ROM cannot upload a program
through the data register.

The X6 enables the DSP window from the cartridge header. This demo's
chip byte is `$03`. Whether a game uses LoROM `$308000` or a HiROM
window at `$6000` in a free bank, the program behind that window is
whichever image the menu loaded. Check `IDENT` before sending a
matrix or a Mode 7 band.
