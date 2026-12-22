# Launch menu for Mesen

A DSP-X game needs no help here: open the `(Mesen).sfc` file the kit writes, or list it
with DSP `none`. This page is about attaching the shared DSP-5 program.

An unmodified Krikzz menu loads one of five files from `SPED/DSP`
before the game starts: `DSP1.BIN`, `DSP1B.BIN`, `DSP2.BIN`, `DSP3.BIN`,
or `DSP4.BIN`. `DSP5.BIN` is not one of those names. The owner's X6
boots a private build that also opens `DSP5.BIN` when the ROM title
starts with `DSP5` and the header already requests a DSP. That build
is not in this repository. A game that is already running cannot
upload a new program through the data port. The X-series registers
have not been published.

`menu/menu.py` is the menu that can select DSP-5. It reads
`menu/library.txt` and, for a line whose third field is `5`, appends
`build/dsp5.bin` and starts that file in Mesen. Mesen treats the tail
as the DSP program when the file size masked with `$7FFF` is `$2000`.

```
python menu/menu.py --list
python menu/menu.py --prepare 1
python menu/menu.py
```

`python -m menu.menu` does the same thing from the repository root.

`--prepare 1` writes `build/launch/dsp5-demo-dsp5.sfc` and prints the
path. The interactive command asks for a number and starts Mesen with
`--doNotSaveSettings`. The default emulator path is
`G:\SnesDev\emulators\Mesen\Mesen.exe`. Pass `--mesen` to point somewhere
else.

`menu/library.txt` lines are `title | rom path | dsp`. A path without a
drive letter is relative to the repository root. `dsp` is `5`, `1`,
`1b`, `2`, `3`, `4`, or `none`. Only `5` changes the file. The ROM must
be a multiple of 32 KB. A 512-byte copier header has to be stripped
first. If the file already ends with this `dsp5.bin`, it is not
appended again.

Add a hack or a homebrew by adding one line. The ROM still has to
follow `docs/using.md`: type byte `$03` or `$05`, a title that starts
with `DSP5` on the owner's X6, `IDENT` first, and its own math when
the answer is not `$00D5` `$0100`. On an unmodified Krikzz menu the
fallback is what runs.
