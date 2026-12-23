"""Build the first level of Doom for the SNES, with its own DSP-X chip program, from your own DOOM1.WAD.

    python make_doom.py DOOM1.WAD [--skill 1-5] [--only game|benchmark]

The WAD must be the free shareware version 1.9 (SHA-1 5b2e249b9c5133ec987b3ea77596381dc0d6bc1d). Nothing from it is stored here.
Needs Python 3.11 with numpy, and the rest of this repository. Writes to build/dspx:

    DSPXDMV2.sfc, DSPXDMV2 Benchmark.sfc                      for the card
    DSPXDMV2.BIN                                              the chip program, used by both
    DSPXDMV2 (Mesen).sfc, DSPXDMV2 Benchmark (Mesen).sfc      for the Mesen emulator only
"""
import argparse, hashlib, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.join(HERE, "..", "..")
WAD_SHA1 = "5b2e249b9c5133ec987b3ea77596381dc0d6bc1d"
# what this project's own build gave (skill 3). Another numpy or processor may round a sample or a colour differently: that is no error.
KNOWN = {"DSPXDMV2.sfc": "8b4a7e24245242f708e481cf0ab48396c39e555a",
         "DSPXDMV2 Benchmark.sfc": "47ba4177110be27ad0c85f5ce2b348111a824c53",
         "DSPXDMV2.BIN": "2ad849bbfa2d26cc7d1a3e407ba3577148b7e85a"}


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wad"); ap.add_argument("--skill", type=int, choices=range(1, 6), default=3); ap.add_argument("--only", choices=("game", "benchmark"))
    a = ap.parse_args()
    if hashlib.sha1(open(a.wad, "rb").read()).hexdigest() != WAD_SHA1: raise SystemExit("this is not the shareware DOOM1.WAD, version 1.9 (SHA-1 differs)")
    sys.path.insert(0, os.path.join(HERE, "convert"))
    import build_rom, mapdata
    work, out = os.path.join(KIT, "build", "doom-v2"), os.path.join(KIT, "build", "dspx")
    for d in (os.path.join(work, "cache"), out): os.makedirs(d, exist_ok=True)
    open(os.path.join(work, "wad.txt"), "w", encoding="utf-8").write(os.path.abspath(a.wad))      # for tests/
    for bench in (False, True):
        if a.only and bench != (a.only == "benchmark"): continue
        print("benchmark:" if bench else "game:")
        d = os.path.join(work, "E1M1_BENCH" if bench else "E1M1")
        build_rom.build(mapdata.load_wad(a.wad, "E1M1"), "E1M1", d, {1: 1, 2: 1, 3: 2, 4: 4, 5: 4}[a.skill], bench)
        name = "DSPXDMV2 Benchmark" if bench else "DSPXDMV2"
        for f, t in (("DSPXDMV2.sfc", name + ".sfc"), ("DSPXDMV2 (Mesen).sfc", name + " (Mesen).sfc"), ("DSPXDMV2.BIN", "DSPXDMV2.BIN")):
            shutil.copyfile(os.path.join(d, f), os.path.join(out, t))
            if t in KNOWN and a.skill == 3:
                same = hashlib.sha1(open(os.path.join(out, t), "rb").read()).hexdigest() == KNOWN[t]
                print(f"  {t}: {'identical to the build that was measured' if same else 'differs from the build that was measured'}")
    print("written to build/dspx")


if __name__ == "__main__":
    main()
