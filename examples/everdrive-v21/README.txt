DSP-X test for Super EverDrive v2.1

1. Extract the entire ZIP file on your Windows PC.
2. Connect the SD card as drive F: and double-click "Install to F.bat".
   To install by hand, copy the contents of the "card" folder to the root of F:.
   Merge the folders and keep the existing files.
3. Safely eject the card and insert it into the Super EverDrive v2.1.
4. Open Games > DSPX-V21 > DSPXV21.sfc, press B and choose Load And Start.
   The test starts automatically and takes a few seconds.
5. Take a photo of the results. Press RESET to return to the EverDrive menu.
6. Load DSPXV21.sfc again. PREVIOUS SAVE should now say INTACT.
7. Reset to the menu and load a different game. The v2.1 copies the test's save
   to SPED/SAVE on the SD card when it loads a different game.
8. Connect the SD card to the PC and double-click "Collect results from F.bat".
   Send the .srm file from the new results folder, or SPED/SAVE/DSPXV21.srm.

The test uses the standard EverDrive menu. Its ROM header describes a normal
256 KB LoROM game with 8 KB of battery-backed save RAM, and it does not request
a DSP. The menu detects these settings automatically.

If the test does not start or cannot save, open the main menu > Options and set:
  Map Mode: LoROM
  ROM Size: 256K
  RAM: On
  RAM Size: 8K
  DSP: Off
  Reset: On

The save keeps the last four runs. START runs the test again without leaving it.
HIGH on the screen is the number of readings, out of 256, in which bit 7 of that
DSP status address was set. A game interprets that bit as the chip being ready.

The installer does not format the card or replace the menu, games or saves.
For another drive, run:
  powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Action Install -Drive G:\

read_results.py reads the save file with Python 3.
