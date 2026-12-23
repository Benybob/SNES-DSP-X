"""Runs Mesen without a window: python mesen.py SCRIPT.lua ROM SECONDS OUTPUT. The environment variable MESEN holds the path of the program."""
import os, subprocess, sys, time
if not os.environ.get("MESEN"): sys.exit("set MESEN to the path of Mesen.exe")
lua, rom, timeout, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
t = time.time()
p = subprocess.run([os.environ["MESEN"], "--testRunner", "--doNotSaveSettings", "--enableStdout",
                    f"--timeout={timeout}", lua, rom], stdout=open(out, "wb"), stderr=subprocess.PIPE, timeout=timeout + 30)
print("EXIT", p.returncode, "s", round(time.time() - t, 1), "stderr", p.stderr[:300])
