# Super EverDrive v2.1 test

A single ROM for a Super EverDrive v2.1 without a DSP. It starts automatically,
shows the results on one screen and keeps the last four runs in save RAM.

[Download the ready-to-use package](dspx-everdrive-v21.zip).

```
python examples/everdrive-v21/make_test.py
python examples/everdrive-v21/read_results.py DSPXV21.srm --all
```

The build writes `build/everdrive-v21/DSPXV21.sfc` and
`build/everdrive-v21/dspx-everdrive-v21.zip`. The ZIP contains a Windows installer
for `F:\` and a script that collects the results. See [README.txt](README.txt).

The ROM is a 256 KB LoROM game with cartridge type `$02` (ROM, RAM and battery)
and 8 KB of save RAM. It works with the unmodified v2 menu, which is
`SPED/OS.SMC` on this cartridge.

It records:

- the console's region and CPU and PPU versions
- whether earlier saves survived
- ROM data through slow and fast banks, 8 KB of save RAM, and work RAM
- the values at all six addresses where a DSP could be
- the identification attempt and timeout on both LoROM DSP addresses
- CPU baseline timings for slow ROM, fast ROM, hardware multiplication and division,
  and DMA from ROM to work RAM

The v2.1 writes save RAM to the SD card when another game is loaded.
