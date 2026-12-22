"""Build the first level of Doom for the SNES, with its own DSP-X chip program, from your own DOOM1.WAD.

    python make_doom.py DOOM1.WAD [--skill 1-5] [--only game|benchmark]

The WAD must be the free shareware version 1.9 (SHA-1 5b2e249b9c5133ec987b3ea77596381dc0d6bc1d). Nothing from it is stored here.
Needs Python 3.11 with numpy, and the rest of this repository. Writes to build/dspx:

    DSPXDOOM.sfc, DSPXDOOM Benchmark.sfc                      for the card
    DSPXDOOM.BIN                                              the chip program, used by both
    DSPXDOOM (Mesen).sfc, DSPXDOOM Benchmark (Mesen).sfc      for the Mesen emulator only
"""
import argparse, hashlib, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.join(HERE, "..", "..")
WAD_SHA1 = "5b2e249b9c5133ec987b3ea77596381dc0d6bc1d"
# what this project's own build gave (skill 3). Another numpy or processor may round a sample or a colour differently: that is no error.
KNOWN = {"DSPXDOOM.sfc": "77fe8abc8a1fb0d7eb98ae0a47e849beb3802db5",
         "DSPXDOOM Benchmark.sfc": "af069b81ac54f75b7fa9e14f960866ed81fe1eca",
         "DSPXDOOM.BIN": "a94ddad4077da50703e1d911f3d400fb5d193755"}


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wad"); ap.add_argument("--skill", type=int, choices=range(1, 6), default=3); ap.add_argument("--only", choices=("game", "benchmark"))
    a = ap.parse_args()
    if hashlib.sha1(open(a.wad, "rb").read()).hexdigest() != WAD_SHA1: raise SystemExit("this is not the shareware DOOM1.WAD, version 1.9 (SHA-1 differs)")
    sys.path.insert(0, os.path.join(HERE, "convert"))
    import build_rom, mapdata
    work, out = os.path.join(KIT, "build", "doom"), os.path.join(KIT, "build", "dspx")
    for d in (os.path.join(work, "cache"), out): os.makedirs(d, exist_ok=True)
    open(os.path.join(work, "wad.txt"), "w", encoding="utf-8").write(os.path.abspath(a.wad))      # for tests/
    for bench in (False, True):
        if a.only and bench != (a.only == "benchmark"): continue
        print("benchmark:" if bench else "game:")
        d = os.path.join(work, "E1M1_BENCH" if bench else "E1M1")
        build_rom.build(mapdata.load_wad(a.wad, "E1M1"), "E1M1", d, {1: 1, 2: 1, 3: 2, 4: 4, 5: 4}[a.skill], bench)
        name = "DSPXDOOM Benchmark" if bench else "DSPXDOOM"
        for f, t in (("DSPXDOOM.sfc", name + ".sfc"), ("DSPXDOOM (Mesen).sfc", name + " (Mesen).sfc"), ("DSPXDOOM.BIN", "DSPXDOOM.BIN")):
            shutil.copyfile(os.path.join(d, f), os.path.join(out, t))
            if t in KNOWN and a.skill == 3:
                same = hashlib.sha1(open(os.path.join(out, t), "rb").read()).hexdigest() == KNOWN[t]
                print(f"  {t}: {'identical to the build that was measured' if same else 'differs from the build that was measured'}")
    print("written to build/dspx")


if __name__ == "__main__":
    main()
