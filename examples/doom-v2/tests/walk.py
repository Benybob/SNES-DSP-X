"""Autopilot through the level with the joypad only: python tests/walk.py [seconds] [--cpu]
Finds a way over a 16-unit grid, steers along it, presses use at doors, logs position and picture rate, takes screenshots."""
import os, sys, json, subprocess, math, heapq
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, "..", "..", "..", "build", "doom-v2")
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
WAD = open(os.path.join(WORK, "wad.txt"), encoding="utf-8").read()          # written by make_doom.py
sys.path[:0] = [os.path.join(HERE, "..", "convert")]
import mapdata as md

name = "E1M1"
cpu = "--cpu" in sys.argv
lv = md.load_wad(WAD, name) if name != "TEST" else md.test_level()
GOAL = {"TEST": [(700, 900), (2100, 1200), (-200, 200)], "E1M1": [(1520, -2496), (2100, -2560), (3050, -3200), (2912, -4700)]}[name]
G = 16
secs = lv.sectors


def sec_at(x, y):
    s = lv.segs[lv.ssecs[md.find_ssec(lv, x, y)][1]]; l = lv.lines[s.line]
    return lv.sides[l.right if s.side == 0 else l.left].sec


doors = {i for i, s in enumerate(secs) if s.ceil <= s.floor}
lines = []
for l in lv.lines:
    a, b = lv.verts[l.v1], lv.verts[l.v2]
    if l.left < 0 or l.flags & 1: lines.append((a, b, None)); continue
    f, k = lv.sides[l.right].sec, lv.sides[l.left].sec
    lines.append((a, b, (f, k)))


def dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


xs, ys = [v[0] for v in lv.verts], [v[1] for v in lv.verts]
ok = {}
posts = [t for t in lv.things if t[3] in (2028, 48, 35, 2035) and not t[4] & 16] if name != "TEST" else []


def free(p):
    """floor height if there is room for the player at p"""
    if p not in ok:
        s = sec_at(*p); r = secs[s].floor
        for a, b, two in lines:
            if min(a[0], b[0]) - 24 > p[0] or max(a[0], b[0]) + 24 < p[0] or min(a[1], b[1]) - 24 > p[1] or max(a[1], b[1]) + 24 < p[1]: continue
            blocked = two is None
            if two:
                F, K = secs[two[0]], secs[two[1]]
                gap = min(F.ceil, K.ceil) - max(F.floor, K.floor)
                blocked = (gap < 56 and not (two[0] in doors or two[1] in doors)) or abs(F.floor - K.floor) > 24
            if blocked and dist(p, a, b) < 23: r = None; break
        if any(abs(t[0] - p[0]) < 38 and abs(t[1] - p[1]) < 38 for t in posts): r = None
        ok[p] = r
    return ok[p]


def path(a, b):
    a, b = [(round(p[0] / G) * G, round(p[1] / G) * G) for p in (a, b)]
    q, best, prev = [(0, a)], {a: 0}, {}
    while q:
        d, p = heapq.heappop(q)
        if math.dist(p, b) < 40:
            r = [p]
            while p in prev: p = prev[p]; r.append(p)
            return r[::-1]
        if d > best[p]: continue
        for dx, dy in ((G, 0), (-G, 0), (0, G), (0, -G), (G, G), (G, -G), (-G, G), (-G, -G)):
            n = (p[0] + dx, p[1] + dy)
            if not (min(xs) < n[0] < max(xs) and min(ys) < n[1] < max(ys)) or free(n) is None: continue
            if free(p) is not None and free(n) - free(p) > 24: continue
            c = d + math.hypot(dx, dy)
            if c < best.get(n, 1e9): best[n] = c; prev[n] = p; heapq.heappush(q, (c, n))
    return None


st = [t for t in lv.things if t[3] == 1][0]
pos, way = (st[0], st[1]), []
for g in GOAL:
    r = path(pos, g)
    if r is None: print("no way to", g); continue
    keep = [r[0]]
    for i in range(1, len(r) - 1):
        if i % 8 == 0 or (r[i][0] - r[i - 1][0], r[i][1] - r[i - 1][1]) != (r[i + 1][0] - r[i][0], r[i + 1][1] - r[i][1]): keep.append(r[i])
    way += keep[1:] + [r[-1]]; pos = r[-1]
print("way points", len(way))
if "--plan" in sys.argv: print(way); sys.exit()
wd = os.path.join(WORK, name); os.chdir(wd)
L = json.load(open("labels.json"))
T = next((int(a) for a in sys.argv[1:] if a.isdigit()), 60)
god = "--god" in sys.argv              # health is topped up, to test the whole way through
tag = "walk" + ("_cpu" if cpu else "") + ("_god" if god else "")
lua = "local WP={" + ",".join("{%d,%d}" % p for p in way) + "}\n" + f"""
local R=emu.memType.snesWorkRam
local function r(a) return emu.read(a,R,false)+256*emu.read(a+1,R,false) end
local function s(a) local v=r(a) if v>32767 then v=v-65536 end return v end
local k,fr,stuck,best,lastp,shots,maxf,bad=1,0,0,1e9,0,0,0,0
local btn={{}}
local lost=0
local fights,fp,pl,fighting,deaths=0,0,0,false,0
local wait,cpu,lastpic=0,{str(cpu).lower()},0
emu.addEventCallback(function() emu.setInput(btn,0) end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  fr=fr+1
  if cpu then emu.write({L['CHIP']},0,R) end
  if {str(god).lower()} then emu.write({L['HEALTH']},100,R) emu.write({L['HEALTH']}+1,0,R) end
  local pn=r({L['PICS']}) if fighting then fp=fp+((pn-pl)&65535) end pl=pn
  btn={{}}
  if fr<20 then return end
  local x,y,a=s({L['PX']}),s({L['PY']}),r({L['PANG']})
  if r({L['TARGET']})~=0 and (fr//6)%2==0 then btn.b=true end
  if k>3 and math.abs(x-1056)+math.abs(y+3616)<40 then k=1 deaths=deaths+1 best=1e9 stuck=0 end
  local foe,fd=nil,700
  for t={L['TNX']},{L['TNX']}+r({L['TEND']})-1,{L['TSIZ']} do
    if r(t+26)&6==6 and (r({L['PICS']})-r(t+22))&65535<4 then
      local dx,dy=s(t+2)-x,s(t+4)-y local d=math.sqrt(dx*dx+dy*dy)
      if d<fd and r({L['AMMO']})>0 then foe={{dx,dy}} fd=d end
    end
  end
  if foe then
    fights=fights+1
    local e=(math.atan(foe[2],foe[1])*32768/math.pi-a)%65536 if e>32768 then e=e-65536 end
    if math.abs(e)>4000 or fr%8<2 then if e>600 then btn.left=true elseif e<-600 then btn.right=true end end
    if math.abs(e)<2500 and (fr//4)%2==0 then btn.b=true end
  end
  fighting=foe~=nil
  local p=WP[k]
  if foe then p=nil end
  if p then
    local dx,dy=p[1]-x,p[2]-y
    local d=math.sqrt(dx*dx+dy*dy)
    if d<{34 if cpu else 24} then k=k+1 best=1e9 stuck=0 else
      local want=math.atan(dy,dx)*32768/math.pi
      local e=(want-a)%65536 if e>32768 then e=e-65536 end
      if e>700 then btn.left=true elseif e<-700 then btn.right=true end
      if math.abs(e)<2500 then btn.up=true end
      if d<best-1 then best=d stuck=0 else stuck=stuck+1 end
      if stuck>30 and stuck%180<40 and stuck%180>=31 then btn.a=true end
      if stuck>330 then                      -- lost: go on from the nearest way point already reached, or one before it
        lost=lost+1 stuck=0 best=1e9
        local b,bd=1,1e9
        for i=1,k do local q=(WP[i][1]-x)^2+(WP[i][2]-y)^2 if q<bd then b=i bd=q end end
        if b==k then b=math.max(1,k-1-lost%3) end
        k=b
        if lost>25 then print('STUCK at '..x..','..y..' going to '..p[1]..','..p[2]) k=1e9 end
      end
    end
  end
  if fr%240==30 then print('SHOT '..shots..' '..emu.takeScreenshot():gsub('.',function(c) return string.format('%02x',c:byte()) end)) shots=shots+1 end
  if fr%60==0 then local pc=r({L['PICS']}) print(string.format('t %d pos %d,%d floor %d eye %d ang %d wp %d fps %d chip %d holes %d  health %d ammo %d kills %d',fr//60,x,y,s({L['PFLOOR']}),s({L['EYEZ']}),a*360//65536,k,(pc-lastpic)&65535,r({L['CHIP']}),r({L['HOLES']}),r({L['HEALTH']}),r({L['AMMO']}),r({L['KILLS']}))) lastpic=pc end
  if k>#WP or fr>{T*60} then print('END wp '..math.min(k,9999)..' of '..#WP..' after '..fr..string.format(' frames, %d of them fighting (%.1f fps in fights), deaths %d, all pictures ',fights,fp*60/math.max(fights,1),deaths)..r({L['PICS']})) emu.stop(0) end
end, emu.eventType.endFrame)
"""
open(tag + ".lua", "w").write(lua)
subprocess.run([sys.executable, os.path.join(HERE, "mesen.py"), tag + ".lua", "DSPXDMV2 (Mesen).sfc", "110", tag + ".txt"], stdout=subprocess.DEVNULL)
import glob
for f in glob.glob(tag + "_all.png"): os.remove(f)
ims = []
for t in open(tag + ".txt", errors="replace").readlines()[11:]:
    if t.startswith("SHOT"):
        import io
        from PIL import Image
        ims.append(Image.open(io.BytesIO(bytes.fromhex(t.split()[2]))).convert("RGB"))
    else: print(t.rstrip())
if ims:
    n = min(4, len(ims)); w, h = ims[0].size
    o = Image.new("RGB", (w * n, h * -(-len(ims) // n)))
    for i, m in enumerate(ims): o.paste(m, (i % n * w, i // n * h))
    o.save(tag + "_all.png")
