"""What happens when something is wrong: python tests/fail.py [E1M1]. Eight short runs, four at a time."""
import os, sys, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, "..", "..", "..", "build", "doom-v2")
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
WAD = open(os.path.join(WORK, "wad.txt"), encoding="utf-8").read()          # written by make_doom.py
name = (sys.argv[1:] or ["E1M1"])[0]; os.chdir(os.path.join(WORK, name))
sys.path[:0] = [os.path.join(HERE, "..", "convert")]
import mapdata as md
L = json.load(open("labels.json")); S = json.load(open("sym.json"))
lv = md.load_wad(WAD, name)
HEAD = f"""
local R=emu.memType.snesWorkRam
local function w(a,v) emu.write(a,v&255,R) emu.write(a+1,(v>>8)&255,R) end
local function r(a) return emu.read(a,R,false)+256*emu.read(a+1,R,false) end
local fr=0 local btn={{}}
emu.addEventCallback(function() emu.setInput(btn,0) end, emu.eventType.inputPolled)
local function put(x,y,a) w({L['PX']},x&65535) w({L['PY']},y&65535) w({L['PANG']},a) w({L['MOMX']},0) w({L['MOMY']},0) end
"""
end = lambda f, body: f"emu.addEventCallback(function() fr=fr+1 {body} if fr>={f} then emu.stop(0) end end, emu.eventType.endFrame)\n"
rom = open("DSPXDMV2.sfc", "rb").read(); chip = open("DSPXDMV2.BIN", "rb").read()
runs = {}
state = f"print('frame '..fr..' chip '..r({L['CHIP']})..' quick port '..r({L['PORTF']})..' pictures '..r({L['PICS']})..' health '..r({L['HEALTH']}))"
F = json.load(open("copies.json"))["fast"]
def sta(lo, op=b"\x8D\0\x60", n=0):                        # file offset of the high address byte of the n-th chip write after a label
    o = lo & 0x3FFFFF; o = o if lo & 0x7F0000 or True else o
    for _ in range(n + 1): o = rom.index(op, o + 1)
    return o + 2
open("f_wrong.sfc", "wb").write(rom + b"\0\0\xA0" * 2048 + b"\0" * 2048)    # every instruction: jump to the start
runs["chip program that does nothing"] = ("f_wrong.sfc", end(600, f"if fr%300==0 then {state} end"))
lst = [l for l in open("listing.txt") if l[:1] == "8" and int(l[:6], 16) > L["dr_chip"] and "sta $6000" in l][2]
at = int(lst[:6], 16) - 0x800000 + 2                      # one "sta $6000" of the picture start becomes "sta $7000": the word is lost
assert rom[at - 2:at + 1] == bytes([0x8D, 0, 0x60]), lst
P = lambda v, a=None: f"emu.write({a or at},{v},emu.memType.snesPrgRom)"
q = sta(F["wsend"], n=3); g = sta(F["dr_chip"], n=2)
log = f"if fr%100==0 then {state} end"
runs["at start: a word of the port test lost"] = ("DSPXDMV2 (Mesen).sfc", P(0x70, sta(L["pt_l"], b"\x8E\0\x60", 1)) + "\n" + end(500, log))
w0 = rom.index(b"\xB9", 0) if False else None
runs["at start: the quick code draws something else"] = ("DSPXDMV2 (Mesen).sfc", f"emu.write({(F['heights'] & 0x3FFFFF) + 0},0xEA,emu.memType.snesPrgRom) emu.write({(F['heights'] & 0x3FFFFF) + 1},0xEA,emu.memType.snesPrgRom)\n" + end(500, log))
runs["quick code: a word to the chip lost, once"] = ("DSPXDMV2 (Mesen).sfc", end(800, f"if fr==300 then {P(0x70, q)} print('word lost at frame 300') end if fr==303 then {P(0x60, q)} end {log}"))
runs["quick code: words lost again and again, then the careful code too"] = ("DSPXDMV2 (Mesen).sfc", end(1100, f"if fr==300 then {P(0x70, g)} print('quick code loses words from frame 300') end if fr==700 then {P(0x70)} print('careful code too from frame 700') end {log}"))
lift = [i for i, l in enumerate(lv.lines) if l.special in (88, 36)]
s = "local q={}\n"; k = 0
steps = []
for i in lift:
    l = lv.lines[i]; a, b = lv.verts[l.v1], lv.verts[l.v2]
    import math
    dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy); mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    sec = next(j for j, t in enumerate(lv.sectors) if t.tag == l.tag)
    p = (mx + dy / n * 40, my - dx / n * 40); ang = int(math.atan2(dx / n, -dy / n) * 32768 / math.pi) & 65535
    steps.append((round(p[0]), round(p[1]), ang, L["SECT"] + sec * 8, l.special))
ex = next(l for l in lv.lines if l.special == 11); a, b = lv.verts[ex.v1], lv.verts[ex.v2]
dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy)
ep = (round((a[0] + b[0]) / 2 + dy / n * 30), round((a[1] + b[1]) / 2 - dx / n * 30), int(math.atan2(dx / n, -dy / n) * 32768 / math.pi) & 65535)
b_ = ""
for j, (x, y, an, ad, sp) in enumerate(steps):
    t = 60 + j * 420
    b_ += f"if fr=={t} then put({x},{y},{an}) end if fr>={t} and fr<{t + 40} then btn={{up=true}} elseif fr=={t + 40} then btn={{}} end if fr>={t} and fr<{t + 420} and (fr-{t})%60==0 then local v=r({ad}) if v>32767 then v=v-65536 end print('line {sp}: floor '..(v//16)) end\n"
runs["lift and lowering floor"] = ("DSPXDMV2 (Mesen).sfc", end(60 + 420 * len(steps), b_))
runs["exit switch, screen timing"] = ("DSPXDMV2 (Mesen).sfc", f"""local mx={{0,0,0}} local mn={{999,999,999}}
local function sl(k) return function() local s=emu.getState()['ppu.scanline'] if fr>30 then if s<60 and k~=2 then s=s+262 end mx[k]=math.max(mx[k],s) mn[k]=math.min(mn[k],s) end end end
emu.addMemoryCallback(sl(1), emu.callbackType.exec, {L['irq_blank']}, {L['irq_blank']})
emu.addMemoryCallback(sl(2), emu.callbackType.exec, {L['irq_on']}, {L['irq_on']})
emu.addMemoryCallback(sl(3), emu.callbackType.exec, {L['iv_x']}, {L['iv_x']})
""" + end(500, f"if fr==60 then put({ep[0]},{ep[1]},{ep[2]}) w({L['AMMO']},7) end if fr==100 then btn={{a=true}} end if fr==110 then btn={{}} end if fr==99 or fr==200 then print('frame '..fr..' at '..r({L['PX']})..','..r({L['PY']})..' ammo '..r({L['AMMO']})) end if fr==499 then print('blank starts line '..mn[1]..'-'..mx[1]..', all copied by '..(mx[3]>261 and mx[3]-262 or mx[3])..' of the next screen, picture on at '..mn[2]..'-'..mx[2]) end"))
ps = []
for i, (n, (rm, body)) in enumerate(runs.items()):
    if i >= 4: ps[i - 4][2].wait()                       # four at a time
    open(f"f{i}.lua", "w").write(HEAD + body)
    ps.append((n, i, subprocess.Popen([sys.executable, os.path.join(HERE, "mesen.py"), f"f{i}.lua", rm, "50", f"f{i}.txt"], stdout=subprocess.DEVNULL)))
for n, i, p in ps:
    p.wait(); print("==", n); print("".join(open(f"f{i}.txt", errors="replace").readlines()[11:]).strip()[:900])
os.remove("f_wrong.sfc")
