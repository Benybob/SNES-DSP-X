"""Choose a ROM image for the DSP-5 menu.

The stock Super EverDrive menu never reads this. It only loads
DSP1.BIN, DSP1B.BIN, DSP2.BIN, DSP3.BIN, and DSP4.BIN. This module
appends the DSP-5 image for an emulator that accepts that tail.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


DSP5_NAMES = {"5", "dsp5", "dsp-5"}


@dataclass(frozen=True)
class Entry:
    title: str
    rom: Path
    dsp: str


def parse_library(text: str, root: Path) -> list[Entry]:
    entries: list[Entry] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) != 3 or not parts[0] or not parts[1] or not parts[2]:
            raise ValueError(f"library line needs title | rom | dsp: {raw}")
        rom = Path(parts[1])
        if not rom.is_absolute():
            rom = root / rom
        entries.append(Entry(parts[0], rom, parts[2].lower()))
    return entries


def wants_dsp5(dsp: str) -> bool:
    return dsp.lower() in DSP5_NAMES


def prepare_rom(rom: Path, dsp: str, dsp5: Path, out_dir: Path) -> Path:
    """Return the ROM Mesen should open.

    A DSP-5 entry must be a multiple of 32 KB, or already end in this
    exact 8192-byte image. Other DSP values are launched unchanged.
    """
    if not wants_dsp5(dsp):
        return rom
    data = rom.read_bytes()
    image = dsp5.read_bytes()
    if len(image) != 8192:
        raise ValueError(f"{dsp5} is {len(image)} bytes, not 8192")
    if len(data) >= 8192 and data[-8192:] == image and (len(data) & 0x7FFF) == 0x2000:
        return rom
    if (len(data) & 0x7FFF) != 0:
        raise ValueError(
            f"{rom.name} is {len(data)} bytes. Strip a copier header so the "
            "ROM is a multiple of 32 KB before DSP-5 is appended."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{rom.stem}-dsp5.sfc"
    dest.write_bytes(data + image)
    return dest
