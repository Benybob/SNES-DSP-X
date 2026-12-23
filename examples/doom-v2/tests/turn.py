"""Turning at the speed of the screen: python tests/turn.py. Holds left, lets go, taps; logs angle, slide and pictures for every
screen frame and saves screenshots (build/doom-v2/E1M1/turn.png)."""
import os, sys, json, subprocess, io
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, "..", "..", "..", "build", "doom-v2")
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
WAD = open(os.path.join(WORK, "wad.txt"), encoding="utf-8").read()          # written by make_doom.py
os.chdir(os.path.join(WORK, "E1M1")); L = json.load(open("labels.json")); cpu = "--cpu" in sys.argv
open("turn.lua", "w").write(f"""local R=emu.memType.snesWorkRam local function r(a) return emu.read(a,R,false)+256*emu.read(a+1,R,false) end
local fr=0 local btn={{}} local T=260
emu.addEventCallback(function() emu.setInput(btn,0) end, emu.eventType.inputPolled)
emu.addEventCallback(function() fr=fr+1
 {'emu.write(%d,0,R)' % L['CHIP'] if cpu else ''}
 local k=fr-T
 btn={{}} if k>=0 and k<60 then btn.left=true end if k>=80 and k<84 then btn.right=true end if k>=100 and k<150 then btn.right=true btn.up=true end
 if k>=-2 and k<170 then print('F '..k..' '..r({L['LANG']})..' '..r({L['SHOWA']})..' '..r({L['SHOFS']})..' '..r({L['PICS']})..' '..r({L['PANG']}))
  if k%3==1 and k>8 and k<84 then print('SHOT '..k..' '..emu.takeScreenshot():gsub('.',function(c) return string.format('%02x',c:byte()) end)) end end
 if k==170 then emu.stop(0) end end, emu.eventType.endFrame)
""")
subprocess.run([sys.executable, os.path.join(HERE, "mesen.py"), "turn.lua", "DSPXDMV2 (Mesen).sfc", "50", "turn.txt"], stdout=subprocess.DEVNULL)
ims, rows = [], []
for l in open("turn.txt", errors="replace"):
    p = l.split()
    if p and p[0] == "SHOT": ims.append((int(p[1]), Image.open(io.BytesIO(bytes.fromhex(p[2]))).convert("RGB")))
    elif p and p[0] == "F": rows.append([int(v) for v in p[1:]])
s16 = lambda v: (v + 32768) % 65536 - 32768
clamped = 0; big = 0; hist = {}
for a, b in zip(rows, rows[1:]):
    d = s16(b[1] - b[2]); px = -s16((b[3] - (0x1FF0)) << 3) // 8
    if abs(d) > 0x1130: clamped += 1
    big = max(big, abs(px)); hist[abs(px) // 8 * 8] = hist.get(abs(px) // 8 * 8, 0) + 1
print("frames", len(rows), "pictures", rows[-1][4] - rows[0][4], "slide at most", big, "points; frames past the limit", clamped, "; slide sizes", dict(sorted(hist.items())))
if "-v" in sys.argv:
    for r_ in rows[:90]: print(r_[0], "angle", r_[1], "picture made for", r_[2], "slide", -s16((r_[3] - 0x1FF0) << 3) // 8, "pic", r_[4], "game", r_[5])
if ims:
    w, h = ims[0][1].size; sh = Image.new("RGB", (w * 5, h * ((len(ims) + 4) // 5)))
    for i, (k, im) in enumerate(ims): sh.paste(im, (w * (i % 5), h * (i // 5)))
    sh.save("turn.png")
