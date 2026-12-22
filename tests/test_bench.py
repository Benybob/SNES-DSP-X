"""The hardware test ROM and the reader for saved results.

    python tests/test_bench.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]

import read_save  # noqa: E402


def main() -> None:
    test = ROOT / "examples" / "hardware-test"
    subprocess.run([sys.executable, str(test / "make_test.py")], check=True, stdout=subprocess.DEVNULL)
    out = ROOT / "build" / "dspx"
    rom, chip = (out / "DSPXTEST.sfc").read_bytes(), (out / "DSPXTEST.BIN").read_bytes()
    assert (len(rom), len(chip)) == (0x8000, 0x2000)
    assert rom[0x7FC0:0x7FD5] == b"DSPXTEST HW TEST     " and rom[0x7FD6] == 5 and rom[0x7FD8] == 7
    assert (out / "DSPXTEST (Mesen).sfc").read_bytes() == rom + chip

    save = (test / "mesen-reference.srm").read_bytes()
    runs = list(read_save.runs(save))
    assert len(runs) == 1 and runs[0]["done"] and runs[0]["good"]
    text = read_save.show(runs[0])
    assert "0 wrong, 0 timeouts" in text and "chip memory: good" in text and "BAD" not in text

    hurt = bytearray(save)
    hurt[40] ^= 1                       # one flipped bit in the entries
    assert not next(iter(read_save.runs(bytes(hurt))))["good"]
    others = sorted((ROOT / "examples").glob("*/*.srm"))
    for f in others:
        for r in read_save.runs(f.read_bytes()):
            assert r["done"] and r["good"], f
            read_save.show(r)
    print(f"benchmarks: hardware test builds, {len(others)} reference saves read, a damaged one is noticed")


if __name__ == "__main__":
    main()
