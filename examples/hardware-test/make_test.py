"""Build the hardware test for DSP-X: a 32 KB ROM that measures the real chip, its port, and the save RAM.

    python examples/hardware-test/make_test.py        writes build/dspx/DSPXTEST.BIN, DSPXTEST.sfc, and a copy for Mesen

The expected answers in the ROM come from the chip model in dsp/upd7725.py.
"""
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "dspx")]

import dspx  # noqa: E402

from snes import font, patchasm as sasm  # noqa: E402

OUT = ROOT / "build" / "dspx"
BUILD = 1

for ch, art in {".": ("........",) * 5 + (".##.....", ".##.....", "........"), "-": ("........",) * 3 + (".#####..",) + ("........",) * 4,
                ":": ("........", ".##.....", ".##.....", "........", ".##.....", ".##.....", "........", "........"),
                "/": (".....#..", ".....#..", "....#...", "...#....", "..#.....", ".#......", ".#......", "........")}.items():
    font._ART[ch] = font._g(*art)

p = dspx.build(HERE / "test.toml", OUT)
chip = p.chip()
r = random.Random(7)
w16 = lambda: r.randrange(65536)
CMDS = [("SINCOS", 3, 1, 2, lambda: [w16()]), ("ATAN2", 4, 2, 1, lambda: [w16(), w16()]),
        ("DISTANCE", 5, 3, 1, lambda: [r.randrange(-9000, 9000) & 0xFFFF for _ in range(3)]),
        ("RECIPROCAL", 6, 1, 2, lambda: [w16()]), ("DOT", 10, 6, 1, lambda: [r.randrange(-2000, 2000) & 0xFFFF for _ in range(6)])]
tab, vecs = ["vt_tab:"], []
for name, op, nin, nout, make in CMDS:
    tab.append(f"        dw {op}\n        db {nin},{nout}\n        dw v_{name},0")
    words = []
    for _ in range(64):
        a = make(); words += a + chip.command(op, a, nout)
    vecs.append(f"v_{name}: dw " + ",".join(map(str, words)))
mt = ["mt_tab:"]
for seed in (0x0000, 0x5555, 0xA5C3, 0xFFFF):
    mt.append(f"        dw {seed}," + ",".join(map(str, chip.command(0x23, [seed], 2))))
STEPS = 40 * 99999
kn, kp = round(STEPS * 15.734266), round(STEPS * 15.601905)   # lines a second: master clock / 1364
kb = 32 * 15734   # 4 x 8 KB, lines a second
eq = {"C_BUILD": BUILD, "C_SIG": p.ident[0], "C_ID": p.ident[1], "C_BURN": 0x20, "C_SINK": 0x21, "C_SOURCE": 0x22, "C_MEMTEST": 0x23, "C_VEND": 8 * len(CMDS)}
for n, v in (("KN", kn), ("KP", kp), ("KB", kb)):
    eq[f"C_{n}_LO"], eq[f"C_{n}_HI"] = v & 0xFFFF, v >> 16
S = {"t_title": "DSP-X HARDWARE TEST", "t_run": "RUN", "t_con": "CONSOLE", "t_ntsc": "NTSC", "t_pal": "PAL", "t_chip": "CHIP PROGRAM",
     "t_nochip": "NOT FOUND", "t_mem": "CHIP MEMORY", "t_ok": "OK", "t_bad": "BAD", "t_clk": "CHIP SPEED", "t_khz": "KHZ", "t_ans": "ANSWERS",
     "t_port": "KB A SECOND     WRITE  READ", "t_p1": "SAFE", "t_p2": "WHOLE WORDS", "t_p3": "NO WAITING", "t_p4": "FAST BANKS", "t_p5": "DMA",
     "t_fail": "FAIL", "t_no": "  NO", "t_sram": "SAVE RAM", "t_kb": "KB", "t_soak": "20 SECOND RUN", "t_saved": "RESULTS SAVED.",
     "t_saved2": "NOW RESET TO THE X6 MENU", "t_nosave": "NOT SAVED: TAKE A PHOTO", "t_again": "START: RUN AGAIN"}
data = [f"{k} = {v}" for k, v in eq.items()]
rom_data = [f"{k}: db " + ",".join(str(ord(c)) for c in v) + ",0" for k, v in S.items()]
rom_data += ["pow: dw 10000,1000,100,10,1", "pt_name: dw t_p1,t_p2,t_p3,t_p4,t_p5",
             "pal: dw 0,$7FFF,$7FFF,$7FFF,0,$03E8,$03E8,$03E8,0,$1C1F,$1C1F,$1C1F,0,$03FF,$03FF,$03FF",
             "XR_NAME: db " + ",".join(str(ord(c)) for c in "HWTEST  ")] + mt + tab + vecs
fnt = font.build()
rom_data.append("font: db " + ",".join(map(str, fnt)))
src = "\n".join(data) + "\n" + (HERE / "hwtest.asm").read_text() + "\n" + (ROOT / "bench" / "record.asm").read_text() + "\n" + "\n".join(rom_data)
src += "\norg $80FFE0\n        dw irq,irq,irq,irq,irq,nmi,irq,irq,irq,irq,irq,irq,irq,irq,reset,irq\n"
a = sasm.Asm(); chunks = a.run(src)
rom = bytearray(b"\xff" * 0x8000)
seen = set()
for pc, bs, raw in chunks:
    o = pc & 0x7FFF
    assert pc >> 16 == 0x80 and o + len(bs) <= 0x8000, (hex(pc), raw)
    assert not seen & set(range(o, o + len(bs))), (hex(pc), raw)
    seen |= set(range(o, o + len(bs))); rom[o:o + len(bs)] = bytes(bs)
rom[0x7FB0:0x7FC0] = bytes(16)
rom[0x7FC0:0x7FE0] = b"TEST".ljust(21) + bytes([0x30, 0x05, 0x05, 0x07, 1, 0, 0, 0, 0, 0, 0])
rom = dspx.make_rom(bytes(rom), p)
(OUT / "DSPXTEST.sfc").write_bytes(rom); (OUT / "DSPXTEST (Mesen).sfc").write_bytes(rom + p.image)
print("rom ok", len([x for x in seen if x < 0x7FB0]), "bytes used;", bytes(rom[0x7FC0:0x7FD5]), "type %02X ram %02X" % (rom[0x7FD6], rom[0x7FD8]))
