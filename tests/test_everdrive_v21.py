"""The Super EverDrive v2.1 test ROM, its SD card package and its save reader."""

from __future__ import annotations

import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "examples" / "everdrive-v21"), str(ROOT / "dspx")]

import dspx  # noqa: E402
import make_test  # noqa: E402
import read_results  # noqa: E402


def main() -> None:
    make_test.main()
    rom = (make_test.OUT / "DSPXV21.sfc").read_bytes()
    assert len(rom) == 0x40000
    # A standard fast LoROM game with 8 KB of battery-backed save RAM; no DSP.
    assert rom[0x7FD5:0x7FD9] == bytes([0x30, 0x02, 0x08, 0x03])
    complement, checksum = struct.unpack_from("<HH", rom, 0x7FDC)
    assert complement ^ checksum == 0xFFFF and checksum == dspx.checksum(rom)
    assert make_test.FIELDS == read_results.FIELDS

    with zipfile.ZipFile(make_test.OUT / "dspx-everdrive-v21.zip") as z:
        assert z.read("card/Games/DSPX-V21/DSPXV21.sfc") == rom
        assert [n for n in z.namelist() if n.startswith("card/")] == ["card/Games/DSPX-V21/DSPXV21.sfc"]

    values = [0] * len(make_test.FIELDS)
    data = struct.pack(f"<{len(values)}H", *values)
    body = b"V2" + struct.pack("<H", len(data)) + data
    save = bytearray(0x2000)
    save[:16] = b"DSPXREC1EDV21   "
    struct.pack_into("<6H", save, 16, 1, 1, 9, len(body), 0x600D, sum(body) & 0xFFFF)
    save[32:32 + len(body)] = body
    runs = read_results.read(bytes(save))
    assert len(runs) == 1 and runs[0]["done"] and runs[0]["good"]
    assert "CPU fallback" in read_results.show(runs[0])
    save[40] ^= 1
    assert "damaged" in read_results.show(read_results.read(bytes(save))[0])
    print("EverDrive v2.1 test: ROM, package and save reader passed")


if __name__ == "__main__":
    main()
