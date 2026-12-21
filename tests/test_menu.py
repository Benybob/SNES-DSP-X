"""The launch menu appends DSP-5 and leaves every other ROM alone."""

from __future__ import annotations

import tempfile
from pathlib import Path

from menu.launch import parse_library, prepare_rom


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    entries = parse_library(
        "Demo | build/game.sfc | 5\nPlain | games/plain.sfc | none\n",
        root,
    )
    if len(entries) != 2 or entries[0].dsp != "5" or entries[1].rom != root / "games/plain.sfc":
        raise AssertionError(entries)

    image = bytes([0xD5, 0x00]) + bytes(8190)
    rom = bytes(32768)
    temp = tempfile.TemporaryDirectory(prefix="dsp5-menu-")
    out = Path(temp.name)
    rom_path = out / "game.sfc"
    dsp_path = out / "dsp5.bin"
    rom_path.write_bytes(rom)
    dsp_path.write_bytes(image)

    prepared = prepare_rom(rom_path, "5", dsp_path, out)
    data = prepared.read_bytes()
    if len(data) != 40960 or data[-8192:] != image or (len(data) & 0x7FFF) != 0x2000:
        raise AssertionError(f"bad append {len(data)}")
    again = prepare_rom(prepared, "dsp-5", dsp_path, out)
    if again != prepared:
        raise AssertionError("appended image was wrapped a second time")

    plain = prepare_rom(rom_path, "none", dsp_path, out)
    if plain != rom_path:
        raise AssertionError("a non-DSP-5 ROM was rewritten")

    copier = out / "header.sfc"
    copier.write_bytes(bytes(512) + rom)
    try:
        prepare_rom(copier, "5", dsp_path, out)
    except ValueError:
        pass
    else:
        raise AssertionError("copier header was accepted")
    temp.cleanup()
    print("  ok  launch menu")


if __name__ == "__main__":
    main()
