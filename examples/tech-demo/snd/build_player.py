"""player.asm -> player.bin with PVSnesLib's wla-spc700 (only needed after changing player.asm)"""
import os, subprocess, tempfile, sys
if len(sys.argv) != 2: sys.exit("python build_player.py FOLDER_WITH_wla-spc700_AND_wlalink")
B = os.path.abspath(sys.argv[1])
H = os.path.dirname(os.path.abspath(__file__)); os.chdir(H)
open("link.tmp", "w").write("[objects]\nplayer.o\n")
subprocess.run([os.path.join(B, "wla-spc700.exe"), "-o", "player.o", "player.asm"], check=True)
subprocess.run([os.path.join(B, "wlalink.exe"), "link.tmp", "player.tmp"], check=True)
d = open("player.tmp", "rb").read().rstrip(b"\0"); open("player.bin", "wb").write(d)
for f in ("link.tmp", "player.o", "player.tmp"): os.remove(f)
print("player", len(d), "bytes")
