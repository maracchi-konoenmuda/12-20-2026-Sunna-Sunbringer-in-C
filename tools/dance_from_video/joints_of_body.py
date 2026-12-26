"""The bodies that read_body.py has read as joints in space: 77 of a dancer and picture, as the camera sees them (metres; x right, y down, z away), and how each is turned.

    build/reading-by-ai/env/Scripts/python.exe tools/dance_from_video/joints_of_body.py FOLDER WHO [WHO ...]          FOLDER is that of the part; it writes WHO-joints.npz there

How each is turned is put together from the turns against its parent, and it says how far that puts the joints from where the model has them: a tenth of a millimetre or so when it is right.
"""

import sys

import numpy as np
import torch
from gem.motion.geometry import MotionGeometry
from scipy.spatial.transform import Rotation as Rot

from whole_song import MODELS

P = sys.argv[1]
g = MotionGeometry(str(MODELS / "soma"), device="cuda", lod="low", apply_correctives=False)
for who in sys.argv[2:] or "CLR":
    r = torch.load(f"{P}/{who}.pt", weights_only=False)
    o = {}
    for key, name in (("pred_soma_params_incam", "camera"), ("pred_soma_params_global", "world")):
        p = r[key]
        n = p["global_orient"].shape[1]
        q = {k: (v if v.ndim >= 3 and v.shape[1] == n else v[0]) for k, v in p.items()}
        j = [c["joints"] for _, c in g.iter_chunks(q)]
        o[name] = torch.cat(j, 1)[0].numpy()
    # and the same body standing upright with nothing turned: what every turn is measured from
    p = r["pred_soma_params_incam"]
    q = {k: (v if v.ndim >= 3 and v.shape[1] == n else v[0]) for k, v in p.items()}
    still = {k: (v[:, :1] * (0 if k in ("body_pose", "global_orient", "transl") else 1) if v.ndim >= 3 and v.shape[1] == n else v) for k, v in q.items()}
    o["still"] = torch.cat([c["joints"] for _, c in g.iter_chunks(still)], 1)[0, 0].numpy()
    o["shape_changes"] = np.array([float(q["identity_coeffs"].std(1).max()) if q["identity_coeffs"].ndim >= 3 else 0])
    # how each joint is turned in the space of the camera, from the turns against its parent; shown to be right by where that puts the joints
    names = list(r["names"])
    up = {"Spine1": "Hips", "Spine2": "Spine1", "Chest": "Spine2", "Neck1": "Chest", "Neck2": "Neck1", "Head": "Neck2", "HeadEnd": "Head", "Jaw": "Head", "LeftEye": "Head", "RightEye": "Head"}
    for s in ("Left", "Right"):
        up |= {
            s + "Shoulder": "Chest",
            s + "Arm": s + "Shoulder",
            s + "ForeArm": s + "Arm",
            s + "Hand": s + "ForeArm",
            s + "Leg": "Hips",
            s + "Shin": s + "Leg",
            s + "Foot": s + "Shin",
            s + "ToeBase": s + "Foot",
            s + "ToeEnd": s + "ToeBase",
        }
        for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"):
            last = s + "Hand"
            for e in ("1", "2", "3", "4", "End"):
                k = f"{s}Hand{f}{e}"
                if k in names:
                    up[k] = last
                    last = k
    mine = q["body_pose"][0].reshape(n, 76, 3).numpy()
    G = {"Hips": Rot.from_rotvec(q["global_orient"][0].numpy())}
    off = []
    for k in names[1:]:
        G[k] = G[up[k]] * Rot.from_rotvec(mine[:, names.index(k) - 1])
    for k in names[1:]:
        i, j_ = names.index(k), names.index(up[k])
        off.append((np.linalg.norm(o["camera"][:, j_] + G[up[k]].apply(o["still"][i] - o["still"][j_]) - o["camera"][:, i], axis=1).mean() * 1000, k))
    print(who, "joints rebuilt from the turns are off by (mm)", [(round(float(v), 1), k) for v, k in sorted(off, reverse=True)[:8]])
    o["turned"] = np.stack([G[k].as_quat() for k in names], 1)
    np.savez(
        f"{P}/{who}-joints.npz",
        names=np.array(r["names"]),
        points=r["points"].numpy(),
        boxes=r["boxes"],
        seen=r["seen"],
        static=np.stack([s[0].numpy() for s in r["static"]]) if r["static"][0].shape == r["static"][1].shape else 0,
        **o,
    )
    print(who, {k: v.shape for k, v in o.items()})
