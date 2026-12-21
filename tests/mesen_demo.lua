-- Headless check for Mesen 2.1.1.
-- The executable is a Windows GUI program. Wait on the process
-- (System.Diagnostics.Process). A bare PowerShell call can return
-- before Mesen exits, and that empty status is not a result.
--
--   Mesen.exe --testRunner --doNotSaveSettings --enableStdout --timeout=20
--             tests/mesen_demo.lua build/dsp5-demo-mesen.sfc
--
-- Exit 0 when work RAM $1000 is $D505, passes is 11, fails is 0,
-- and status is 0. Exit 1 on any other record. Exit 2 when the
-- record is still missing after 60 frames. The runner itself
-- returns -1 when the ROM does not load or the timeout expires.

local frames = 0

local function word(addr)
  local lo = emu.read(addr, emu.memType.snesWorkRam, false)
  local hi = emu.read(addr + 1, emu.memType.snesWorkRam, false)
  return lo + hi * 256
end

local function check()
  frames = frames + 1
  if word(0x1000) ~= 0xD505 then
    if frames >= 60 then
      emu.stop(2)
    end
    return
  end
  local passes = word(0x1002)
  local fails = word(0x1004)
  local status = emu.read(0x100C, emu.memType.snesWorkRam, false)
  if passes == 11 and fails == 0 and status == 0 then
    emu.stop(0)
  else
    emu.stop(1)
  end
end

emu.addEventCallback(check, emu.eventType.endFrame)
