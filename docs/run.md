# Running DSP-X games

A DSP-X game is two files: a normal SNES ROM and its chip program, 8192 bytes, which has to be in
the DSP chip before the game starts.

| You have | What to do | Tested |
| --- | --- | --- |
| [Mesen](https://github.com/SourMesen/Mesen2/releases) 2.1.1 on a PC | open the `(Mesen).sfc` file | yes, this is where everything is tested |
| Super EverDrive X6, Krikzz's normal menu | [a spare SD card with one renamed file](#super-everdrive-x6-normal-menu) | only the menu's choice of file, in an emulator |
| Super EverDrive X6, a menu with the DSP-X rule | copy both files, start the game | only in an emulator |
| Super EverDrive X5, or a cartridge without a DSP | the game starts but does not find its chip | - |
| FXPAK PRO / sd2snes | not yet: its firmware would need a small addition | - |

**No DSP-X game has been confirmed on a real console yet.** If you try one, please say what happened.

## Mesen

1. Open the file with `(Mesen)` in its name. That is all: the chip program is the last 8192 bytes
   of the file, and Mesen finds it there. You need no DSP firmware files.
2. If the buttons do nothing, set up a controller in Mesen's SNES settings.

Do not put the `(Mesen)` file on a flash cartridge. The plain ROM is the one for the card. Other
emulators have not been tried.

## Super EverDrive X6, normal menu

The X6 has the DSP built in and fills it from a file in `SPED/DSP` on the SD card. Krikzz's menu
picks one of five files by the game's title: `DSP1.BIN`, `DSP1B.BIN`, `DSP2.BIN`, `DSP3.BIN` or
`DSP4.BIN`. A DSP game that it does not know gets `DSP1.BIN`. So a DSP-X game works if its own
program has that name.

**Use a spare SD card for this**, so your normal card stays as it is. With the renamed file, DSP-1
games such as Super Mario Kart will not work from that card.

1. Format the spare card as FAT32 and copy the whole `SPED` folder from your normal card to it.
2. In `SPED/DSP` on the spare card, delete `DSP1.BIN`. Copy the game's chip program there, for
   example `DSPXSHOW.BIN`, and rename the copy to `DSP1.BIN`.
3. Copy the plain ROM to the card, for example `DSPX Tech Demo.sfc`.
4. Start it from the menu.

One card can hold the program of one DSP-X game at a time this way. For the next game, put its
`.BIN` there instead.

If the game says that its chip program is not loaded, a different file was used. Nothing is harmed:
a DSP-X game asks the chip for its number first and leaves it alone if the answer is wrong.

How this was checked: the file choice in menu version 1.05 was run in an emulator with the title of the
tech demo, and it asked for `SPED/DSP/DSP1.BIN`. The rest, on a real cartridge, is untested. Other menu
versions may choose differently.

## Why there is no modified menu here

The convenient way is one more rule in the menu:

> If the title starts with `DSPX`, open `SPED/DSP/<title up to the first space, at most 8 characters>.BIN`.

Then every game finds its own program, nothing is renamed, and the retail DSP games keep their files. A
menu with this rule exists, on the author's own card. It is not here because **the menu is Krikzz's
work, and its source is not public**. A modified copy would still be mostly their code, and sharing it needs
their permission. It also has not run on a real console yet, and a menu is not something to hand out untested.

The plan is to finish the tests on a real X6 and then ask Krikzz to add the rule to the official
menu, or to allow others to. Please do not ask for the file, and do not post one here.
