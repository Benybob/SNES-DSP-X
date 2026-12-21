# Installing DSP-5 on a Super EverDrive X6

The card in this write-up is the owner's Super EverDrive X6, drive
`F:`, volume label `SEVERDRIVE`, FAT32. The copy below matches that
layout. Another card uses the same folders if its menu is the stock
Krikzz menu.

The host suite, the 65816 co-sim, and Mesen 2.1.1 had passed before
these files were copied. See `testing.md`.

## Files that stay where they are

| Path | Why it stays |
| --- | --- |
| `F:\SPED\SNESOS.SMC` | Boot menu. Replacing it with an untested menu stops the card from booting. |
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

`DSP5.BIN` sits next to the five stock images because that is the
folder a future loader will look in. The stock menu does not have a
name for it. Leaving the file there does not change which image a
DSP-1, DSP-1B, DSP-2, DSP-3, or DSP-4 game receives.

The homebrew folder already holds other `.sfc` titles. `DSP5 Demo.sfc`
is a power-of-two size, which is what this menu lists. The 40 KB
Mesen file is not a power of two, so it is not placed under
`Games`. It lives in `X6OS\dsp5` with the notes.

`F:\SPED\DSP\readme.txt` is the stock three-line note. One sentence
was added at the end: the stock menu does not load `DSP5.BIN`. The
original lines were not rewritten.

`F:\SETUP.txt` gained a DSP-5 section after the X6OS paragraph. That
section does not repeat the checksums of the stock DSP files.

## What the demo does in the stock menu

Boot `Games\Homebrew\DSP5 Demo.sfc` from the menu. The screen should
say `NOT DSP5`, under an IDENT line whose words are not `00D5 0100`.

That is the result this port is supposed to show. The menu selected
its usual program for an unknown title. The demo sends IDENT, the
answer is not `$00D5`, and the demo stops. It does not send the rest
of the command list. Those extra words would desynchronize a DSP-1
style program, whose opcode `$00` is a multiply.

The same ROM in Mesen, with the 8192-byte image appended, prints
`ALL PASS`. The difference is which program is behind the port.

A missing chip takes the same `NOT DSP5` path. The demo polls RQM
16384 times and then gives up, so a cart with no DSP answer does not
spin forever.

## What a later loader has to do

The other half of DSP-5 is a menu that can bind `DSP5.BIN` to a ROM
whose header asks for it. The stock menu cannot do that, and a
running ROM cannot upload a program through the data register. Until
that loader exists, develop against an emulator that accepts this
image, and treat `NOT DSP5` on the card as the detection check.

The X6 enables the DSP window from the cartridge header. This demo's
chip byte is `$03`. Whether a future game uses LoROM `$308000` or a
HiROM window at `$6000` in a free bank, the program behind that
window is whichever image the menu loaded. Check IDENT before sending
a matrix or a Mode 7 band.
