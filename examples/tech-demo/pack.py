"""build/ -> dspx-demo-pack.zip: the tech demo and the hardware test, for Mesen and for a cartridge"""
import zipfile
from pathlib import Path
H = Path(__file__).resolve().parent; B = H.parents[1]/"build"
README = """DSP-X demo pack            https://github.com/Benybob/SNES-DSP-X

Original SNES programs that use their own program for the DSP chip.
No game data and no Nintendo firmware inside.

MESEN (version 2)
  Open a file from the "Mesen" folder. Nothing else is needed.
  Tech Demo: D-pad plays with the show, A or Start goes to the next one.

SUPER EVERDRIVE X6 (not confirmed on a real console yet)
  Use a spare SD card, so your normal card stays as it is.
  1. Format the spare card as FAT32. Copy the SPED folder from your normal
     card to it.
  2. On the spare card, delete SPED/DSP/DSP1.BIN. Copy the chip program there
     and rename it to DSP1.BIN:
        DSPXTEST.BIN   for DSPX Hardware Test.sfc
        DSPXSHOW.BIN   for DSPX Tech Demo.sfc
     Only one of them fits at a time.
  3. Copy the .sfc file from the "Cartridge" folder to the card and start it.
  DSP-1 games such as Super Mario Kart will not work from this card.

  Please run the Hardware Test first. A photo of its results page would help
  a lot, whatever it says. If the Tech Demo's picture breaks up, a photo of
  that helps too.

  The X5 has no DSP. The FXPAK PRO cannot load these programs yet.

Never put the files from the "Mesen" folder on a cartridge.
More: https://github.com/Benybob/SNES-DSP-X/blob/main/docs/run.md
License: MIT, see LICENSE.txt
"""
FILES = [("Mesen/DSPX Tech Demo (Mesen).sfc", "tech-demo/DSPX Tech Demo (Mesen).sfc"), ("Mesen/DSPX Hardware Test (Mesen).sfc", "dspx/DSPXTEST (Mesen).sfc"),
         ("Cartridge/DSPX Tech Demo.sfc", "tech-demo/DSPX Tech Demo.sfc"), ("Cartridge/DSPXSHOW.BIN", "tech-demo/DSPXSHOW.BIN"),
         ("Cartridge/DSPX Hardware Test.sfc", "dspx/DSPXTEST.sfc"), ("Cartridge/DSPXTEST.BIN", "dspx/DSPXTEST.BIN")]
with zipfile.ZipFile(H/"dspx-demo-pack.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name, data in [("READ ME.txt", README.replace("\n", "\r\n").encode()), ("LICENSE.txt", (H.parents[1]/"LICENSE").read_text().replace("\n", "\r\n").encode())] + [(n, (B/f).read_bytes()) for n, f in FILES]:
        i = zipfile.ZipInfo("DSP-X demo pack/" + name, (2026, 12, 23, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; z.writestr(i, data)
print((H/"dspx-demo-pack.zip").stat().st_size, "bytes")
