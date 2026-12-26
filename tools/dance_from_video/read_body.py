"""How the body of one dancer moves in a part of the video, by GEM-X, from all 60 pictures a second.

    build/reading-by-ai/env/Scripts/python.exe tools/dance_from_video/read_body.py WHO HOW PART          read_part.py does this and all that follows

WHO is C, L or R; HOW is plain, mirror (everything mirrored) or wide (a wider crop): the same read otherwise, to be averaged. It writes WORK/PART/WHO.pt or WHO-HOW.pt, which joints_of_body.py makes joints of.
The other two are painted out of each picture by their outlines, so that a crop never holds two people. Joints and features are read from every picture; the motion model works at 30 a second, so it reads the even and the odd
pictures each by themselves. The camera is the studio's own, which stands still.
"""

import glob
import os
import sys
import time
from dataclasses import asdict

os.environ["HF_HUB_OFFLINE"] = "1"
import cv2
import numpy as np
import torch
from gem.inference.body_video import load_body_video_config, body_release, extract_body_features
from gem.inference.camera_motion import camera_motion
from gem.inference.motion import load_predictor, run_motion
from gem.common.detectors.tracks import smooth_boxes, square_crops
from gem.common.pose2d import load_native77_detector
from gem.motion.api import MotionConditionSpec
from gem.motion.frontend.joint_sets import SOMA77_JOINT_NAMES
from gem.pose.api import load_pose_checkpoint

from whole_song import MODELS, WORK, lens

D = str(MODELS)
who = sys.argv[1]
HOW = "" if sys.argv[2] == "plain" else sys.argv[2]
P = str(WORK / sys.argv[3])
j = "CLR".index(who)
t = time.time()
say = lambda *a: print(who, *a, round(time.time() - t), "s", flush=True)
card = "cuda"
focal, middle_x, middle_y = lens()
if HOW == "mirror":
    middle_x = 1919 - middle_x
K = torch.tensor([[focal, 0, middle_x], [0, focal, middle_y], [0, 0, 1]])
files = sorted(glob.glob(P + "/frames/*.jpg"))
m = np.unpackbits(np.load(P + "/outlines.npz")["masks"], axis=-1).astype(bool)
n = len(files)
if HOW == "mirror":
    m = m[..., ::-1]
# boxes round the outline; where next to nothing of her is seen they are drawn over from the frames beside
box = np.full((n, 4), np.nan)
seen = m[:, j].sum((1, 2))
usual = np.median(seen)
for f in range(n):
    if seen[f] < usual * 0.12:
        continue
    c, k, s, _ = cv2.connectedComponentsWithStats(m[f, j].astype(np.uint8))
    big = [s[i] for i in range(1, c) if s[i, 4] > seen[f] * 0.03]
    box[f] = [min(b[0] for b in big) * 2, min(b[1] for b in big) * 2, max(b[0] + b[2] for b in big) * 2, max(b[1] + b[3] for b in big) * 2]
good = np.isfinite(box[:, 0])
say("frames without a box", int((~good).sum()))
for q in range(4):
    box[:, q] = np.interp(np.arange(n), np.flatnonzero(good), box[good, q])
box = smooth_boxes(box.astype(np.float32), 9)
xys = square_crops(box).astype(np.float32)
if HOW == "wide":
    xys[:, 2] *= 1.14
frames = []
for f in range(n):
    i = cv2.cvtColor(cv2.imread(files[f]), cv2.COLOR_BGR2RGB)
    i = i[:, ::-1].copy() if HOW == "mirror" else i
    others = (m[f, [x for x in range(3) if x != j]].any(0) & ~cv2.dilate(np.ascontiguousarray(m[f, j]).astype(np.uint8), np.ones((3, 3))).astype(bool)).astype(np.uint8)
    others = cv2.resize(cv2.dilate(others, np.ones((5, 5))), (1920, 1080), interpolation=cv2.INTER_NEAREST).astype(bool) & ~cv2.resize(
        m[f, j].astype(np.uint8), (1920, 1080), interpolation=cv2.INTER_NEAREST
    ).astype(bool)
    i[others] = (124, 116, 104)
    frames.append(i)
say("pictures ready")
cfg = load_body_video_config(D + "/weights/body_video_native77.yaml")
o = cfg["observations"]
det = load_native77_detector(o["checkpoint"], release_id=o["release_id"], device=card, batch_size=8)
points = det.predict(frames, torch.from_numpy(xys))
rel = det.release_id
del det
torch.cuda.empty_cache()
say("joints in the picture read")
pose = load_pose_checkpoint(cfg["pose"]["checkpoint"], body_release(cfg), device=card)
feats, ver = extract_body_features(frames, xys, K, pose, batch_size=8, device=card)
del pose
torch.cuda.empty_cache()
say("features read")
pred = load_predictor(cfg["motion"]["checkpoint"], cfg["motion"], stats_path=cfg["motion"].get("stats"), device=card)
spec = asdict(MotionConditionSpec(ver, rel, cfg["motion"]["condition_spec"]["observation_joint_set"]))
parts = []
for odd in (0, 1):
    r = slice(odd, None, 2)
    x = torch.from_numpy(xys)[r]
    L = len(x)
    cam = camera_motion(None, K.numpy(), box[r], mode="static")
    parts.append(
        run_motion(
            pred,
            dict(
                condition_spec=spec,
                length=torch.tensor([L]),
                f_imgseq=feats[r][None],
                kp2d_native77=points[r][None],
                bbx_xys=x[None],
                K_fullimg=K.expand(L, 3, 3)[None].clone(),
                cam_angvel=cam["cam_angvel"][None],
                frame_times=(torch.arange(L, dtype=torch.float64) / 30)[None],
                sampling_fps=30.0,
            ),
            device=card,
        )
    )
say("motion read")
out = {}
for key in ("pred_soma_params_incam", "pred_soma_params_global"):
    a, b = parts[0][key], parts[1][key]
    new = {}
    for k in a:
        u, v = a[k].cpu(), b[k].cpu()
        if u.ndim >= 3 and u.shape[1] in (n // 2, n - n // 2):
            w = torch.zeros((1, n) + tuple(u.shape[2:]), dtype=u.dtype)
            w[:, 0::2] = u
            w[:, 1::2] = v
            new[k] = w
        else:
            new[k] = torch.stack([u, v])
    out[key] = new
torch.save(dict(points=points, boxes=box, xys=xys, seen=seen, names=SOMA77_JOINT_NAMES, static=[p["static_conf_logits"].cpu() for p in parts], **out), f"{P}/{who}{'-' + HOW if HOW else ''}.pt")
say("done; card at most", round(torch.cuda.max_memory_allocated() / 1e9, 1), "GB; ", {k: tuple(v.shape) for k, v in out["pred_soma_params_incam"].items()})
