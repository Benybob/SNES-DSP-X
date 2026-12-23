"""Counts what goes through the chip's port in one frame, at ten places: python tests/words.py. Four emulators at once, a few seconds.
wall = questions about walls, fit = heights, art = where the art lies, msg = pieces named, near = enlarged pieces, point = where things are, clip = open rows for them.
"asked" counts how often the engine looked at the ready bit. --safe: with the careful port code."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, "..", "..", "..", "build", "doom-v2")
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
sys.path[:0] = [os.path.join(HERE, "..", "convert")]
import mapdata as md, ref
lv = md.load_wad(open(os.path.join(WORK, "wad.txt"), encoding="utf-8").read(), "E1M1"); os.chdir(os.path.join(WORK, "E1M1")); L = json.load(open("labels.json")); Q = json.load(open("copies.json"))["fast"]
V=[]
for nm,x,y,a in ref.VIEWS["E1M1"]:
    sg=lv.segs[lv.ssecs[md.find_ssec(lv,x,y)][1]]; ln=lv.lines[sg.line]
    V.append((nm,x,y,lv.sectors[lv.sides[ln.right if sg.side==0 else ln.left].sec].floor+41,int(a*65536/360)&0xFFE0))
ctx={"dr_chip":"view","wnext":"wall","ws_solid":"art","mloop":"msg","m_nearu":"near","m_nearl":"near","ti_l":"point","ti_clip":"clip","wn_seg":"wall","wsend":"wall","holes":"holes","heights":"fit"}
cb="".join(f"emu.addMemoryCallback(function() if on then x='{v}' n_['{k}']=(n_['{k}'] or 0)+1 end end, emu.callbackType.exec, {a}, {a})\n" for k,v in ctx.items() for a in {L.get(k, 0), Q.get(k, 0)} if a >= 0x808000)
def go(k):
    vs=V[k::4]
    lua="local V={"+",".join("{%d,%d,%d,%d}"%(x&65535,y&65535,e&65535,a) for _,x,y,e,a in vs)+"}\n"+f"""
local R=emu.memType.snesWorkRam
local function w(a,v) emu.write(a,v&255,R) emu.write(a+1,(v>>8)&255,R) end
local i,n,fr,t0=1,0,0,0
on=false x='' n_={{}} local h={{}}
local function c(k) if on then local p=k..x h[p]=(h[p] or 0)+1 end end
for _,b in ipairs{{0,0x800000}} do
emu.addMemoryCallback(function() c('W') end, emu.callbackType.write, b+0x6000,b+0x6000)
emu.addMemoryCallback(function() c('R') end, emu.callbackType.read, b+0x6000,b+0x6000)
emu.addMemoryCallback(function() c('S') end, emu.callbackType.read, b+0x7000,b+0x7000)
emu.addMemoryCallback(function() c('D') end, emu.callbackType.write, b+0x420B,b+0x420B) end
{cb}
emu.addMemoryCallback(function()
  local v=V[i]
  if not v then return end
  w({L['PX']},v[1]) w({L['PY']},v[2]) w({L['PXF']},0) w({L['PYF']},0) w({L['EYEZ']},v[3]) w({L['PANG']},v[4]) w({L['MOMX']},0) w({L['MOMY']},0)
  {'w(%d,0)' % L['PORTF'] if '--safe' in sys.argv else ''}
  n=n+1 if n==3 then h={{}} n_={{}} on=true t0=emu.getState()['masterClock'] end
end, emu.callbackType.exec, {L['mn_draw']}, {L['mn_draw']})
emu.addMemoryCallback(function()
  if not on then return end
  on=false local o='W '..i..' M='..(emu.getState()['masterClock']-t0) for k,v in pairs(h) do o=o..' '..k..'='..v end for k,v in pairs(n_) do o=o..' N'..k..'='..v end print(o)
  n=0 i=i+1 if i>#V then emu.stop(0) end
end, emu.callbackType.exec, {L['mn_w']}, {L['mn_w']})
emu.addEventCallback(function() fr=fr+1 if fr>900 then print('STUCK') emu.stop(1) end end, emu.eventType.endFrame)
"""
    open(f"words{k}.lua","w").write(lua)
    return subprocess.Popen([sys.executable,os.path.join(HERE, "mesen.py"),f"words{k}.lua","DSPXDMV2 (Mesen).sfc","45",f"words{k}.txt"],stdout=subprocess.DEVNULL)
ps=[go(k) for k in range(4)]
for p in ps: p.wait()
for k in range(4):
    for l in open(f"words{k}.txt", errors="replace"):
        if l.startswith("W "):
            q = l.split(); g = {e.split("=")[0]: int(e.split("=")[1]) for e in q[2:]}
            t = lambda c: sum(v for a, v in g.items() if a[0] == c)
            part = lambda c: ", ".join(f"{a[1:]} {v}" for a, v in sorted(g.items()) if a[0] == c)
            print(f"{V[(int(q[1]) - 1) * 4 + k][0]:14s} walls {g['Wwall'] // 8} seen {g['Nws_solid']}  sent {t('W')} ({part('W')})  read {t('R')} ({part('R')})  DMA {t('D')}  asked {t('S')}  drawing {g['M'] / 21477.27:.1f} ms")
        elif "rror" in l or "STUCK" in l: print(l.strip())
