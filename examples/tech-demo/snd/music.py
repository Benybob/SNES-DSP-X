"""Samples, song and player -> one block of sound memory, plus a rough listen"""
import math
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
from sound import brr            # examples/doom/convert/sound.py
SPEECH = 0x4000
VOL = [40, 34, 22, 15, 15, 52, 26]
def harm(a, n=64): t = np.arange(n)/n*2*math.pi; x = sum(v*np.sin(t*(i+1)) for i, v in enumerate(a)); return x/np.abs(x).max()*15000
def samples():
    rng = np.random.default_rng(3); s = []
    s.append((harm([1, .55, .38, .27, .2, .16, .12, .09, .06, .04]), 0))                                   # bass
    s.append((harm([1/(k)*math.sin(k*math.pi*.27) for k in range(1, 15)]), 0))                            # lead: a narrow pulse
    s.append((harm([1, 0, .42, 0, .12, 0, .05]), 0))                                                       # arpeggio: soft square
    s.append((harm([1, .5, .1, .25, 0, .08]), 0))                                                          # pad
    t = np.arange(4000)/16000; ph = np.cumsum(48 + 150*np.exp(-t*38))/16000*2*math.pi; s.append((np.sin(ph)*np.exp(-t*13)*20000 + rng.normal(0, 3000, 4000)*np.exp(-t*300), None))
    t = np.arange(3200)/16000; n = rng.normal(0, 1, 3200); s.append((n*np.exp(-t*24)*6500 + np.sin(2*math.pi*190*t)*np.exp(-t*30)*8000, None))
    t = np.arange(960)/16000; n = np.diff(rng.normal(0, 1, 961)); s.append((n*np.exp(-t*80)*6500, None))
    t = np.arange(2880)/16000; n = np.diff(rng.normal(0, 1, 2881)); s.append((n*np.exp(-t*20)*4500, None))
    return [brr(np.clip(x, -30000, 30000), l) for x, l in s]
# ---- the song: 32 bars, notes as semitones from A1 = 12 in the table
def freq(n): return 55*2**((n-12)/12)
NAMES = {"C": 3, "D": 5, "E": 7, "F": 8, "G": 10, "A": 0, "B": 2}
def nt(s):                                                  # A2 = 24 ...
    k = NAMES[s[0]] + ("#" in s) ; o = int(s[-1]); return 12*o + k + (0 if NAMES[s[0]] < 3 else 0) + 0 - (12 if NAMES[s[0]] >= 3 else 0)
CH = {"Am": ("A1", "A3 C4 E4"), "F": ("F1", "A3 C4 F4"), "C": ("C2", "G3 C4 E4"), "G": ("G1", "G3 B3 D4"), "Em": ("E1", "G3 B3 E4"), "Dm": ("D2", "A3 D4 F4"), "E": ("E1", "G#3 B3 E4")}
PROG = ["Am", "F", "C", "G", "Am", "F", "Dm", "E"]
M1 = ["A4 - - E5 - - D5 - C5 - - D5 C5 - B4 -", "A4 - - - - - C5 - F5 - - E5 - - C5 -", "G4 - - E5 - - D5 - E5 - - G5 - - E5 -", "D5 - - - B4 - - - G4 - A4 - B4 - D5 -",
      "E5 - - A5 - - G5 - E5 - - D5 C5 - D5 -", "C5 - - - F5 - - - E5 - D5 - C5 - A4 -", "D5 - - F5 - - A5 - G5 - F5 - E5 - D5 -", "E5 - - - - - - - G#5 - - - B5 - - -"]
M2 = ["C6 - B5 - A5 - - - E5 - - - A5 - B5 -", "C6 - - - A5 - - - F5 - - - A5 - C6 -", "B5 - - G5 - - E5 - - - G5 - - - E5 -", "D5 - E5 - G5 - - - B5 - - - A5 - G5 -",
      "A5 - - - - - E5 - A5 - B5 - C6 - B5 -", "A5 - - F5 - - C5 - F5 - G5 - A5 - - -", "F5 - - D5 - - F5 - A5 - - - F5 - - -", "E5 - - - G#5 - - - B5 - - - ~ - - -"]
def song():
    out = bytearray()
    for bar in range(32):
        sec = bar//8; root, tri = CH[PROG[bar % 8]]; r = nt(root); t = [nt(x) for x in tri.split()]; mel = (M1 if sec in (1, 2) else M2)[bar % 8].split() if sec else None
        for i in range(16):
            b = r if i % 4 == 0 else r + 12 if i % 4 == 2 else (r if (i, sec > 0) in ((7, True), (15, True)) else 0)
            l = 0
            if mel: l = 0 if mel[i] == "-" else 1 if mel[i] == "~" else nt(mel[i])
            a = (t + [t[0] + 12])[[0, 1, 2, 3, 2, 1, 2, 3][i % 8]] + (12 if sec == 0 and i >= 8 else 0) if sec != 2 or i % 2 == 0 else 0
            p1 = t[0] if i == 0 else 0; p2 = t[2] if i == 0 else 0
            kick = i in (0, 8) if sec == 0 else i in (0, 4, 8, 12) if sec != 2 else i in (0, 6, 10)
            snare = sec > 0 and i in (4, 12) if sec != 2 else i in (4, 12); fill = bar % 8 == 7 and i >= 12
            d = 3 if snare or fill else 2 if kick else 0
            h = 5 if i % 4 == 2 and sec else 4 if (i % 2 == 0 or sec == 3) else 0
            out += bytes([b, l, a, p1, p2, d, h])
    return out + b"\xff"
def build():
    code = (H/"player.bin").read_bytes()                                                # player.asm, see build_player.py
    ram = bytearray(0x4000); assert len(code) < 0x3F0; ram[0x500:0x500+len(code)] = code; at = 0x900; S = samples()
    for i, s in enumerate(S):
        lp = at if i < 4 else 0; ram[0x200+4*i:0x204+4*i] = bytes([at & 255, at >> 8, lp & 255, lp >> 8]); ram[at:at+len(s)] = s; at += len(s)
    ram[0x220:0x224] = bytes([SPEECH & 255, SPEECH >> 8]*2)
    for n in range(96):
        p = min(0x3FFF, round(4096*freq(n)/500)); 
        if n in (2, 3, 4, 5): pass
        ram[0x300+n], ram[0x360+n] = p & 255, p >> 8
    for n in (2, 3, 4, 5): ram[0x300+n], ram[0x360+n] = 0, 8         # drums: 16 kHz
    ram[0x3D8:0x3D8+7] = bytes(VOL); s = song(); ram[0x3F0:0x3F2] = bytes([at & 255, at >> 8]); ram[at:at+len(s)] = s; at += len(s); assert at < SPEECH
    print("player", len(code), "bytes, sound memory used", hex(at)); return bytes(ram[0x200:at])
