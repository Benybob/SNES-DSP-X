"""Runs the benchmark ROM without a window: python tests/bench.py TAG [options]
  --from N    jump to step N once step 0 is done (1 waits, 2 chip, 3 pictures, 4 CPU, 5 pictures fast, 6 chip fast, 7 end)
  --short     timed scenes of a second, flight of six seconds    --rom FILE   --every N  frames between pictures
  --lua TEXT  more Lua; f = frame, r(a) w(a,v) = work RAM, step() = step, L.X = addresses
Writes build/doom-v2/E1M1_BENCH/TAG.srm, TAG.png (pictures on the way) and TAG_p0-2.png (the result pages), and prints what the save says."""
import os, sys, json, subprocess, io, argparse
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.join(HERE, "..", "..", "..")
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
ap = argparse.ArgumentParser(); A = ap.add_argument
A("tag"); A("--from", dest="fr", type=int, default=0); A("--short", action="store_true"); A("--rom", default="DSPXDMV2 (Mesen).sfc"); A("--every", type=int, default=0)
A("--lua", default=""); A("--secs", type=int, default=55); A("--quiet", action="store_true")
a = ap.parse_args()
os.chdir(os.path.join(KIT, "build", "doom-v2", "E1M1_BENCH")); L = json.load(open("labels.json")); S = json.load(open("sym.json")); T = a.tag
short = ""
if a.short:                                              # shorter times: the compare values in the ROM, found in the listing
    ls = [l for l in open("listing.txt") if "#BSPOTT" in l or "#BPATHT" in l]; assert len(ls) == 2, ls
    for l in ls:
        o = (int(l[:6], 16) & 0x7FFFFF) + 1; v = 70 if "BSPOTT" in l else 360
        short += f"emu.write({o},{v & 255},emu.memType.snesPrgRom) emu.write({o + 1},{v >> 8},emu.memType.snesPrgRom) "
names = ("BSTEP", "BPH", "BMD", "CHIP", "BTO", "BPG", "BSUB", "SSH", "PICS", "FBNEXT", "STATE", "BCKW", "BCKN", "BINIT", "BLPF")
open(T + ".lua", "w").write("L={" + ",".join(f"{n}={L[n]}" for n in names) + "}\n" + f"""
local R,M=emu.memType.snesWorkRam,emu.memType.snesMemory
function r(a) return emu.read(a,R,false)+256*emu.read(a+1,R,false) end
function w(a,v) emu.write(a,v&255,R) emu.write(a+1,(v>>8)&255,R) end
function step() return r(L.BSTEP) end
f=0 stop=0 local last,done,btn='',0,{{}}
local function shot(t) print('SHOT '..t..' '..emu.takeScreenshot():gsub('.',function(c) return string.format('%02x',c:byte()) end)) end
{short}
emu.addEventCallback(function() emu.setInput(btn,0) end, emu.eventType.inputPolled)
local jumped={'false' if a.fr else 'true'}
emu.addEventCallback(function() f=f+1
 local s=step()..' '..r(L.BPH)..' '..r(L.BMD)
 if not jumped and step()==0 and r(L.BLPF)>0 then w(L.BSTEP,{a.fr - 1}) jumped=true end
 if s~=last and (step()~=3 and step()~=5 and step()~=1 or r(L.BPH)==0 and r(L.BCKN)+r(L.BCKN+2)==0) then print('PART '..s..' frame '..f..' chip '..r(L.CHIP)..' timeouts '..r(L.BTO)) last=s end
 if {a.every}>0 and f%{max(a.every, 1)}==0 and step()<8 then shot('w') end
 if step()==8 then done=done+1
  if done==20 or done==60 or done==100 then shot('p'..(done-20)//40) end
  btn.a=(done>=25 and done<35) or (done>=65 and done<75) end
 if done>100 or f>16000 or (stop>0 and step()>=stop) then local s=emu.getState()
  local t={{}} for i=0,0x1FFF do t[#t+1]=string.format('%02x',emu.read(0x306000+i,M,false)) end print('SAVE '..table.concat(t))
  print('END frame '..f..' step '..step()) emu.stop(0) end end, emu.eventType.endFrame)
{a.lua}
""")
subprocess.run([sys.executable, os.path.join(HERE, "mesen.py"), T + ".lua", a.rom, str(a.secs), T + ".txt"], stdout=subprocess.DEVNULL)
prev = ''; ims = []; got = False
for l in open(T + ".txt", errors="replace"):
    if l.startswith("SHOT"):
        _, k, h = l.split(); im = Image.open(io.BytesIO(bytes.fromhex(h))).convert("RGB")
        if k == "w": ims.append(im)
        else: im.save(f"{T}_{k}.png")
    elif l.startswith("SAVE ") and len(l) > 9999: open(T + ".srm", "wb").write(bytes.fromhex(l[5:].strip())); got = True
    elif l.startswith(("PART", "END", "NOTE")) and l != prev and not a.quiet or "rror" in l: print(l.strip()[:200])
    prev = l
if ims:
    n = 5; w, h = ims[0].size; o = Image.new("RGB", (w * n, h * -(-len(ims) // n)))
    for i, m in enumerate(ims): o.paste(m, (i % n * w, i // n * h))
    o.save(T + ".png")
print(f"== {T}", "" if got else "NO SAVE: the run did not end in time")
if got: print(subprocess.run([sys.executable, os.path.join(KIT, "bench", "read_save.py"), T + ".srm"], capture_output=True, text=True).stdout)
