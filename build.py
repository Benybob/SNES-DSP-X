"""Build DSP-5, assemble the demo, and run the test suites.

    python build.py

Writes build/dsp5.bin, build/dsp5-demo.sfc, and build/dsp5-demo-mesen.sfc.
The 32 KB ROM is the file a Super EverDrive menu can list. The 40 KB file
appends the DSP image so Mesen treats it as embedded uPD77C25 firmware.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main() -> None:
    from tests.test_host import main as host_main
    from tests.test_demo import main as demo_main
    from tests.test_menu import main as menu_main

    host_main()
    demo_main()
    menu_main()


if __name__ == "__main__":
    main()
