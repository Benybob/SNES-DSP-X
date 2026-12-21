DSP-5 notes for this card.

SPED\DSP\DSP5.BIN is an 8192-byte program for the uPD77C25 already
on this board. The stock menu does not select that file. DSP1.BIN,
DSP1B.BIN, DSP2.BIN, DSP3.BIN, and DSP4.BIN were not modified.
SNESOS.SMC and xdsp-core.rbf were not modified.

Games\Homebrew\DSP5 Demo.sfc is a 32 KB LoROM. Boot it from the
stock menu and the screen says NOT DSP5. That is the detection
working: IDENT did not return 00D5, so the demo stopped.

dsp5-demo-mesen.sfc is the same ROM with the 8192-byte program
appended, for Mesen 2.1.1. It is 40 KB. Leave it in this folder.

The source tree is Documents\snes-dsp5 on the PC that built these
files. README.md, protocol.md, testing.md, and card.md here are
the same notes prepared for GitHub. No license has been chosen yet.
The program is original and does not contain Nintendo DSP firmware.
