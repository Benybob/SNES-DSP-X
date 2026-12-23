"""Run the ROM at fixed spots, compare every picture with the reference renderer and time it.
python tests/shot.py [--cpu] [--things]   (--cpu: chip switched off after boot)"""
import os, sys, json, subprocess, math
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, "..", "..", "..", "build", "doom-v2")
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
WAD = open(os.path.join(WORK, "wad.txt"), encoding="utf-8").read()          # written by make_doom.py
sys.path[:0] = [os.path.join(HERE, "..", "convert")]
import numpy as np
import mapdata as md, ref
from bake import W, H

name = "E1M1"
cpu = "--cpu" in sys.argv; safe = "--safe" in sys.argv          # --safe: the careful port code, which the game picks when its test fails
things = "--things" in sys.argv        # with monsters and items (pictures then differ from the reference where they stand)
TAG = "shot" + ("_cpu" if cpu else "") + ("_safe" if safe else "") + ("_things" if things else "")
REP = 4
lv = md.load_wad(WAD, name) if name != "TEST" else md.test_level()
wd = os.path.join(WORK, name + ("_FAST" if "--fast" in sys.argv else ""))
L = json.load(open(os.path.join(wd, "labels.json")))
sc = ref.Scene(lv)
perm = np.load(os.path.join(wd, "perm.npy"))
lv.palette = np.load(os.path.join(wd, "rgb.npy"))
V = []
for nm, x, y, a in ref.VIEWS[name]:
    s = lv.ssecs[md.find_ssec(lv, x, y)][1]; sg = lv.segs[s]; ln = lv.lines[sg.line]
    V.append((nm, x, y, lv.sectors[lv.sides[ln.right if sg.side == 0 else ln.left].sec].floor + 41, int(a * 65536 / 360) & 0xFFE0))
lua = "local V={" + ",".join("{%d,%d,%d,%d}" % (x & 65535, y & 65535, e & 65535, a) for _, x, y, e, a in V) + "}\n" + f"""
local R=emu.memType.snesWorkRam
local function w(a,v) emu.write(a,v&255,R) emu.write(a+1,(v>>8)&255,R) end
local function r(a) return emu.read(a,R,false)+256*emu.read(a+1,R,false) end
local i,n,on,t0,f0,sum,pics,cpu=1,0,false,0,0,0,0,{str(cpu).lower()}
local fr=0
emu.addMemoryCallback(function()
  if cpu then w({L['CHIP']},0) end {'w(%d,0)' % L['PORTF'] if safe else ''}
  {'' if things else 'for a=%d,%d do emu.write(a,0,R) end' % (L['SSH'], L['SSH'] + 473)}
  local v=V[i] if not v then return end
  w({L['PX']},v[1]) w({L['PY']},v[2]) w({L['PXF']},0) w({L['PYF']},0) w({L['EYEZ']},v[3]) w({L['PANG']},v[4]) w({L['MOMX']},0) w({L['MOMY']},0)
  local t=emu.getState()["masterClock"]
  if n==1 then f0=t end
  t0=t on=true
end, emu.callbackType.exec, {L['mn_draw']}, {L['mn_draw']})
emu.addMemoryCallback(function()
  if not on then return end
  on=false
  local t=emu.getState()["masterClock"]
  if n>=1 then sum=sum+t-t0 end
  n=n+1
  if n==1 then
    local b=r({L['FBNEXT']}) local o={{}}
    for k=0,{W*H-1} do o[#o+1]=string.format('%02x',emu.read(b+k,R,false)) end
    print('FB '..i..' '..table.concat(o))
  end
  if n=={REP+1} then
    print('T '..i..' '..(sum//{REP})..' '..((t-f0)//{REP})..' chip '..r({L['CHIP']})..' holes '..r({L['HOLES']}))
    n=0 sum=0 i=i+1 if i>#V then emu.stop(0) end
  end
end, emu.callbackType.exec, {L['mn_w']}, {L['mn_w']})
emu.addEventCallback(function() fr=fr+1
 if fr>900 then local s=emu.getState() print('STUCK view '..i..' pc '..string.format('%02X:%04X d %04X db %02X s %04X',s['cpu.k'],s['cpu.pc'],s['cpu.d'],s['cpu.dbr'],s['cpu.sp'])) emu.stop(1) end end, emu.eventType.endFrame)
"""
os.chdir(wd)
open(TAG + ".lua", "w").write(lua)
out = TAG + ".txt"
subprocess.run([sys.executable, os.path.join(HERE, "mesen.py"), TAG + ".lua", "DSPXDMV2 (Mesen).sfc", "60", out], stdout=subprocess.DEVNULL)
from PIL import Image
ims = []
for line in open(out, errors="replace"):
    p = line.split()
    if p and p[0] == "FB":
        i = int(p[1]) - 1
        fb = np.frombuffer(bytes.fromhex(p[2]), np.uint8).reshape(W, H)
        nm, x, y, e, a = V[i]
        want = perm[sc.render(x, y, e, a, {})]
        d = int((fb != want).sum())
        ims.append(np.concatenate([ref.to_rgb(lv, fb, 3), ref.to_rgb(lv, want, 3)], 1))
    elif p and p[0] == "T":
        i = int(p[1]) - 1
        t, tt = int(p[2]), int(p[3])
        print(f"{V[i][0]:14s} different pixels {d:5d}   drawing {t/357368:.2f} frames   whole loop {tt/357368:.2f} frames = {60.1*357368/tt:.1f} fps   {' '.join(p[4:])}")
    else: print(line.rstrip()[:200])
if ims: Image.fromarray(np.concatenate(ims, 0)).save(TAG + ".png")
