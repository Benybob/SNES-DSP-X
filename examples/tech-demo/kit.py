"""The DSP-X kit plus four abilities of the chip its assembler had no names for."""
import sys
from pathlib import Path
H = Path(__file__).resolve().parent; KIT = H.parents[1]; O = KIT/"build"/"tech-demo"; O.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(KIT), str(KIT/"dspx"), str(H/"snd"), str(KIT/"examples"/"doom"/"convert")]
import dsp.dspasm as da
da.DSTS["klr"] = 11          # K = bus, L = table word at RP: with "rpdec", a multiply-add in ONE step
da.DSTS["klm"] = 12          # L = bus, K = RAM at DP with bit 6 set
da.SRCS["sgn"] = 7           # the limit value of the last overflow
da.ALUS["shl2"], da.ALUS["shl4"] = 0xD, 0xE          # these shift ones in
_enc = da._encode
def enc(n, text, a, b):
    t = text.split()
    if "|" not in text and t[0] in ("shl2", "shl4"): return da._op(0, da.ALUS[t[0]], 0 if t[1] == "a" else 1, 0, 0)
    return _enc(n, text, a, b)
da._encode = enc
import dspx
