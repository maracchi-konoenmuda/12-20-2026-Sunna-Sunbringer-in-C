"""Who is where in each picture of a part of the video, by SAM 3.1.

    build/reading-by-ai/env-sam3/Scripts/python.exe tools/dance_from_video/outlines.py PART          read_part.py does this and all that follows

It takes WORK/PART/frames, and from WORK/who.txt who is who: lines of PART PICTURE WHO x y x y [WHO x y x y ...], two points on somebody in a picture of 1920 by 1080, which are to be clearly in front of everybody else there.
It writes WORK/PART/outlines.npz (of each picture an outline of C, L and R, 960 by 540, packed) and WORK/PART/who.jpg, on which one sees whether anybody was taken for another. Look at that before going on.

It runs with Meta's own code, which stays as it is. That looks for people by the word; the points only say which of them is who, for with points alone it loses everybody after the first picture. It wants at least 16 pictures.
"""

import glob
import os
import shutil
import sys
import time
import types

os.environ["HF_HUB_OFFLINE"] = "1"  # nothing goes out: the model is on this computer
import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw

from whole_song import MODELS, WORK


def distances(data):
    """What Meta's code takes from triton, which there is none of on Windows: how far each point of a mask is from its edge."""
    return torch.stack([torch.from_numpy(cv2.distanceTransform((one != 0).astype(np.uint8), cv2.DIST_L2, 0)) for one in data.cpu().numpy()]).to(data.device)


stand_in = types.ModuleType("sam3.model.edt")
stand_in.edt_triton = distances
sys.modules["sam3.model.edt"] = stand_in
from sam3.model_builder import build_sam3_multiplex_video_predictor
import sam3.model.decoder as decoder
from torch.nn.attention import sdpa_kernel, SDPBackend

decoder.sdpa_kernel = lambda wanted: sdpa_kernel([SDPBackend.FLASH_ATTENTION, SDPBackend.EFFICIENT_ATTENTION, SDPBackend.MATH])  # torch has no flash attention on Windows: the others give the same

PART = sys.argv[1]
P = str(WORK / PART)
every = sorted(glob.glob(P + "/frames/*.jpg"))
files = every[::2]
names = "CLR"
t = time.time()
said = lambda *v: print(*v, round(time.time() - t), "s", flush=True)
AT = {}
for v in (v.split() for v in open(WORK / "who.txt", encoding="utf-8")):  # PART FRAME WHO x y x y ...
    if v and v[0] == PART:
        AT[int(v[1]) // 2] = {v[k]: [[int(v[k + 1]) / 1920, int(v[k + 2]) / 1080], [int(v[k + 3]) / 1920, int(v[k + 4]) / 1080]] for k in range(2, len(v), 5)}
half = P + "/halves"
shutil.rmtree(half, ignore_errors=True)
os.makedirs(half)
for k, f in enumerate(files):
    os.link(f, f"{half}/{k:05d}.jpg")
model = build_sam3_multiplex_video_predictor(checkpoint_path=str(MODELS / "models/sam3.1/sam3.1_multiplex.pt"), use_fa3=False, use_rope_real=False, async_loading_frames=False)
begin = model.model.init_state
model.model.init_state = lambda offload_state_to_cpu=None, **k: begin(**k)  # their predictor hands this on, and their model does not know it
LOT = 4  # pictures at a time: with 16, as Meta has it, it takes nearly the whole card
for m in model.model.modules():
    for name in ("batched_grounding_batch_size", "postprocess_batch_size"):
        if hasattr(m, name):
            setattr(m, name, LOT)
said("model ready")
s = model.handle_request(dict(type="start_session", resource_path=half, offload_video_to_cpu=True))["session_id"]
said("pictures ready")
model.handle_request(dict(type="add_prompt", session_id=s, frame_index=0, text="person"))
said("people looked for")
all_ = {}  # of each one it follows: from which picture on, and the outlines, packed
for r in model.handle_stream_request(dict(type="propagate_in_video", session_id=s, propagation_direction="forward", start_frame_index=0, evict_cached_frame_outputs=True)):
    f, o = r["frame_index"], r["outputs"]
    if o is None:
        continue
    for i, m in zip(np.asarray(o["out_obj_ids"]).tolist(), o["out_binary_masks"]):
        all_.setdefault(i, {})[f] = np.packbits(cv2.resize(np.asarray(m).astype(np.uint8) * 255, (960, 540), interpolation=cv2.INTER_AREA) > 127, axis=-1)
    if f % 100 == 0:
        said(f)
at = lambda i, f, x, y: f in all_[i] and bool(np.unpackbits(all_[i][f], axis=-1)[int(y * 540), int(x * 960)])
who_is = {}
for f, who in AT.items():
    for w, points in who.items():
        hits = {i: sum(at(i, f, *q) for q in points) for i in all_}
        best = max(hits, key=hits.get)
        if hits[best] == 0:
            sys.exit(f"Nobody is found where {w} is to be in picture {2 * f}.")
        if best not in who_is.setdefault(w, []):
            who_is[w].append(best)
print("who is which:", who_is, "| all it follows, pictures from, to, how many:", {i: (2 * min(v), 2 * max(v), len(v)) for i, v in all_.items()})
out = np.zeros((len(files), 3, 540, 960), bool)
for w, ids in who_is.items():
    for i in ids:
        for f, m in all_[i].items():
            out[f, names.index(w)] |= np.unpackbits(m, axis=-1).astype(bool)
np.savez_compressed(P + "/outlines.npz", masks=np.packbits(np.repeat(out, 2, axis=0)[: len(every)], axis=-1))
shutil.rmtree(half)
print("card used at most", round(torch.cuda.max_memory_allocated() / 1e9, 1), "GB; pixels of each, least", out.sum((2, 3)).min(0), "middle", np.median(out.sum((2, 3)), 0))
sheet = Image.new("RGB", (6 * 480, 4 * 270))
for q, f in enumerate(int(v) for v in np.linspace(0, len(files) - 1, 24)):
    i = np.asarray(Image.open(files[f]).convert("RGB").resize((960, 540))).astype(float)
    for j, c in enumerate(((60, 110, 255), (255, 60, 200), (255, 190, 0))):
        i[out[f, j]] = i[out[f, j]] * 0.45 + np.array(c) * 0.55
    i = Image.fromarray(i.astype("uint8")).resize((480, 270))
    ImageDraw.Draw(i).text((200, 4), f"{PART} {2 * f}", fill="red")
    sheet.paste(i, (q % 6 * 480, q // 6 * 270))
sheet.save(P + "/who.jpg", quality=88)
said("all")
