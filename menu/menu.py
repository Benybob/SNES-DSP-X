"""Launch menu for DSP-5.

    python menu/menu.py

Lists menu/library.txt. A DSP-5 line is started in Mesen with
build/dsp5.bin appended. This does not replace SNESOS.SMC.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __package__:
    from menu.launch import parse_library, prepare_rom, wants_dsp5
else:
    from launch import parse_library, prepare_rom, wants_dsp5

DEFAULT_MESEN = Path(r"G:\SnesDev\emulators\Mesen\Mesen.exe")


def load_entries(root: Path):
    library = root / "menu" / "library.txt"
    return parse_library(library.read_text(encoding="utf-8"), root)


def rom_for(index: int, root: Path) -> Path:
    entries = load_entries(root)
    entry = entries[index]
    return prepare_rom(
        entry.rom,
        entry.dsp,
        root / "build" / "dsp5.bin",
        root / "build" / "launch",
    )


def command_for(rom: Path, mesen: Path) -> list[str]:
    return [str(mesen), "--doNotSaveSettings", str(rom)]


def print_menu(root: Path) -> None:
    entries = load_entries(root)
    print("DSP-5 launch menu")
    print("The stock X6 menu does not load DSP5.BIN. This one appends it for Mesen.")
    print()
    for number, entry in enumerate(entries, start=1):
        mark = "DSP-5" if wants_dsp5(entry.dsp) else entry.dsp
        print(f"  {number}  {entry.title}  [{mark}]")
    print("  q  quit")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch a ROM with DSP-5 in Mesen.")
    parser.add_argument("--list", action="store_true", help="print the menu and exit")
    parser.add_argument("--prepare", type=int, metavar="N", help="build image N and print its path")
    parser.add_argument("--mesen", type=Path, default=DEFAULT_MESEN)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.list:
        print_menu(root)
        return 0
    if args.prepare is not None:
        rom = rom_for(args.prepare - 1, root)
        print(rom)
        return 0
    print_menu(root)
    picked = input("Launch: ").strip().lower()
    if picked in {"q", ""}:
        return 0
    if not picked.isdigit():
        print("Enter a number from the list.")
        return 1
    rom = rom_for(int(picked) - 1, root)
    if not args.mesen.is_file():
        print(f"Mesen was not found at {args.mesen}")
        print(f"Prepared ROM: {rom}")
        return 1
    subprocess.Popen(command_for(rom, args.mesen))
    print(f"Started {rom.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
