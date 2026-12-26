"""The finished figures as the viewer shows them, under the video at the same seconds of the song.

python tools/dance_from_video/beside_video.py OUT.jpg SECOND [SECOND ...] [second] [columns=6] [folder=WORK]          "second" puts the other outfit on; the folder is one with assets/ in it
"""

import os
import subprocess
import sys

from PIL import Image, ImageDraw

from whole_song import WORK, picture

if len(sys.argv) < 3:
    sys.exit(__doc__)
out, *N = sys.argv[1:]
o = {v.split("=")[0]: v.split("=")[1] for v in N if "=" in v}
second = "second" in N
N = [float(v) for v in N if v != "second" and "=" not in v]
H = os.path.abspath(o.get("folder", str(WORK)))
c = int(o.get("columns", min(6, len(N))))
W, H_ = 480, 270


C = H + "/look"
os.makedirs(C, exist_ok=True)
k = f"st{os.getpid()}"
s = "resize 1600 900\npress H\npress F6\n" + ("press V\n" if second else "")
now = 0
for i, x in enumerate(N):
    s += f"wait {x - now:.3f}\npicture {k}-{i:02d}.png\n"
    now = x
open(f"{C}/{k}.script", "w").write(s)
open(f"{C}/{k}.c", "w").write("")
r = subprocess.run(
    [os.path.abspath("build/sunna_viewer.exe"), "--script", f"{k}.script", "--choices", f"{k}.c", "--assets", H + "/assets", "--character", "Sunbringer"], cwd=C, capture_output=True, timeout=110
)
if r.returncode:
    print(r.returncode, r.stdout[-400:], r.stderr[-400:])
i_ = Image.new("RGB", (c * W, -(-len(N) // c) * 2 * H_), "white")
d = ImageDraw.Draw(i_)
for i, t in enumerate(N):
    x, y = i % c * W, i // c * 2 * H_
    i_.paste(picture(t).convert("RGB").resize((W, H_)), (x, y))
    f = f"{C}/{k}-{i:02d}.png"
    i_.paste(Image.open(f).convert("RGB").resize((W, H_)), (x, y + H_))
    os.remove(f)
    d.text((x + 5, y + 4), f"{t:.1f} s", fill="red")
for e in ("script", "c"):
    os.remove(f"{C}/{k}.{e}")
i_.save(out, quality=90)
