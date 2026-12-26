"""How shoulder, elbow and wrist have to give way so that no forearm or hand is in the clothes, in both outfits at once: as little as it takes, and evenly over time.

    build/reading-by-ai/env/Scripts/python.exe tools/dance_from_video/arms_give_way.py [rest]

It runs on the graphics card, on what clothes.py has written into WORK/clothes, and writes WORK/clear.npz. carry_over.py puts that on the arms; then the stretches are worked out again, for the clothes move otherwise with
other arms, and clothes.py says whether anything is still in. For that, "rest" does it once more, on top, and writes WORK/clear-rest.npz.
Of the chest it knows nothing beyond how far out it is: an arm never pushes it.
"""

import sys
import time

import numpy as np
import torch

from whole_song import BAR_29, BEAT, WORK

ROUND, HIGH, LOW, ROWS = 72, 0.02, -0.75, 60  # as in clothes.py
dev = "cuda"
hinges = np.load(WORK / "clothes" / "hinges.npz")
A, Z = int(hinges["first"]), int(hinges["after"])
out = {}


def T(x):
    return torch.tensor(np.asarray(x), dtype=torch.float32, device=dev)


def rot(v):
    """A turn as a matrix, from the vector that it goes round, as long as its angle."""
    a = torch.sqrt((v * v).sum(-1, keepdim=True) + 1e-12)
    k = v / a
    O = torch.zeros_like(a[..., 0])
    K = torch.stack([O, -k[..., 2], k[..., 1], k[..., 2], O, -k[..., 0], -k[..., 1], k[..., 0], O], -1).reshape(*v.shape[:-1], 3, 3)
    I = torch.eye(3, device=dev)
    s, c = torch.sin(a)[..., None], torch.cos(a)[..., None]
    return I + s * K + (1 - c) * K @ K


def depth(m, p):
    """As in clothes.py: how deep each point is in clothes or body, in metres."""
    h = (p[..., 1] - LOW) / HIGH
    k = (torch.atan2(p[..., 0], p[..., 2]) / (2 * np.pi) + 0.5) * ROUND
    h0 = h.detach().floor().clamp(0, ROWS - 2).long()
    k0 = k.detach().floor().long()
    u = (h - h0).clamp(0, 1)
    v = k - k0
    f = torch.arange(len(p), device=dev)[:, None]
    g = lambda a, c: m[f, a, c % ROUND]
    R = (g(h0, k0) * (1 - v) + g(h0, k0 + 1) * v) * (1 - u) + (g(h0 + 1, k0) * (1 - v) + g(h0 + 1, k0 + 1) * v) * u
    ok = (h >= 0) & (h <= ROWS - 1)
    return torch.where(ok, torch.relu(R - torch.sqrt(p[..., 0] ** 2 + p[..., 2] ** 2 + 1e-9)), torch.zeros_like(R))


fr = np.arange(A, Z)
ease = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
gate = T(ease((fr - A - 7) / 10) * ease((Z - 10 - fr) / 12))[:, None]  # it comes in and goes out, for beside these frames nothing gives way
ker = torch.exp(-0.5 * (torch.arange(-12, 13, device=dev).float() / 3.2) ** 2)
ker = (ker / ker.sum())[None, None]
even = lambda q: torch.nn.functional.conv1d(torch.nn.functional.pad(q.T[:, None], (12, 12), mode="replicate"), ker)[:, 0].T
for w in "LCR":
    for x in "LR":
        t = time.time()
        sets = []
        for o in ("own", "Moonlit"):
            z = np.load(WORK / "clothes" / f"{w}-{o}.npz")
            m = T(z["map"])
            m = torch.nn.functional.avg_pool2d(torch.nn.functional.pad(m[:, None], (1, 1, 0, 0), mode="circular"), (1, 3), 1)[:, 0] * 0.5 + m * 0.5
            sets.append((m, T(z[x]), torch.tensor(z[x + "hand"], device=dev), T(z[x + "S"]), T(z[x + "E"]), T(z[x + "W"])))
        a = T(hinges[f"{w}{x}"])
        bend = T(hinges[f"{w}{x}bend"])
        q = torch.zeros((Z - A, 7), device=dev, requires_grad=True)
        opt = torch.optim.Adam([q], lr=0.02)
        size = T([1, 1, 1, 0.6, 2.2, 2.2, 2.2])

        def moved(s, p):
            m, pts, hand, S, E, W = s
            Rs, Ra, Rw = rot(p[:, :3]), rot(a * p[:, 3:4]), rot(p[:, 4:])
            r = pts - W[:, None]
            pts = torch.where(hand[None, :, None], W[:, None] + torch.einsum("fij,fvj->fvi", Rw, r), pts)
            return S[:, None] + torch.einsum("fij,fvj->fvi", Rs, (E - S)[:, None] + torch.einsum("fij,fvj->fvi", Ra, pts - E[:, None]))

        for i in range(900):
            p = even(q) * gate
            loss = 0
            for s in sets:
                d = torch.relu(depth(s[0], moved(s, p)) - 0.004) / 0.01
                loss = loss + (d**2).mean(1).sum() + 0.6 * torch.topk(d, 12, 1)[0].pow(2).mean(1).sum()
            b = bend + p[:, 3]
            loss = (
                loss
                + 3.0 * ((p * size) ** 2).sum()
                + 900 * ((p[1:] - p[:-1]) ** 2).sum()
                + 16000 * ((p[2:] - 2 * p[1:-1] + p[:-2]) ** 2).sum()
                + 4e3 * (torch.relu(0.05 - b) ** 2 + torch.relu(b - 2.5) ** 2).sum()
            )
            opt.zero_grad()
            loss.backward()
            opt.step()
            if i == 650:
                [g.update(lr=0.006) for g in opt.param_groups]
        with torch.no_grad():
            p = even(q) * gate
            line = f"{w} {'left ' if x == 'L' else 'right'}"
            for o, s in zip(("own", "Moonlit"), sets):
                u, v = [torch.quantile(depth(s[0], c), 0.97, dim=1) for c in (s[1], moved(s, p))]
                line += f" | {o}: {u.max() * 100:.0f} cm at most, over 3 in {(u > 0.03).float().mean() * 100:.0f}% -> {v.max() * 100:.1f} at beat {(A + int(v.argmax()) - BAR_29) / BEAT:.1f}, {(v > 0.03).float().mean() * 100:.1f}%"
            s = sets[0]
            W2 = moved((s[0], s[5][:, None], torch.zeros(1, dtype=torch.bool, device=dev), s[3], s[4], s[5]), p)[:, 0]
            go = (W2 - s[5]).norm(dim=1)
            print(
                line
                + f" | wrist goes {go.max() * 100:.0f} cm at beat {(A + int(go.argmax()) - BAR_29) / BEAT:.1f}, shoulder {np.degrees(p[:, :3].norm(dim=1).max().item()):.0f}, elbow {np.degrees(p[:, 3].abs().max().item()):.0f}, wrist {np.degrees(p[:, 4:].norm(dim=1).max().item()):.0f} degrees; {time.time() - t:.0f} s",
                flush=True,
            )
        full = np.zeros((int(hinges["frames"]), 7), np.float32)
        full[A:Z] = p.cpu().numpy()
        out[f"{w}{x}"] = full
np.savez(WORK / ("clear-rest.npz" if "rest" in sys.argv[1:] else "clear.npz"), **out)
