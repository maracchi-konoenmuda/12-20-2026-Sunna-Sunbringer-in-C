"""The soles of the shoes as they are drawn, on each one's own body and in either outfit. The bones of a foot are inside the shoe: how deep it is in the floor cannot be told from them."""

import re
import struct

import numpy as np

import whole_song  # noqa: F401  first, for it says where the other tools are

import movement
import over_the_skirt as O


class Shoes(O.Skin):
    """The points of both shoes, as they are drawn, by the names of the bones that move them."""

    def __init__(self, path, outfit=None):
        self.figure = movement.Figure(path, outfit)
        data = self.figure.data
        self.taken = {}
        names = np.array([b[0] for b in data.bones])
        self.names = names
        got = []
        for shown, count, joints, at in data.parts:
            if not shown:
                continue
            raw = np.frombuffer(data.data, np.uint8, 92 * count, at).reshape(count, 92)
            place, joint, weight = (raw[:, a:b].copy().view(k) for a, b, k in ((0, 12, "<f4"), (28, 36, "<u2"), (36, 52, "<f4")))
            carried = [struct.unpack_from("<I12f", data.data, at + 92 * count + 52 * k) for k in range(joints)]
            bones, binds = np.array([o[0] for o in carried]), np.array([o[1:] for o in carried]).reshape(-1, 3, 4)
            seen = np.einsum("vkij,vj->vki", binds[joint], np.c_[place, np.ones(count)])
            mostly = names[bones[joint][np.arange(count), weight.argmax(1)]]
            those = np.flatnonzero([re.search(r"[LR] (Foot|Toe)", n) is not None or re.search(r"_[LR]_(Foot|Toe|Heel|Shoe)", n) is not None for n in mostly])
            if len(those):
                those = those[np.unique(np.round(place[those], 4), axis=0, return_index=True)[1]]
                got.append((seen[those], bones[joint][those], weight[those].astype(float), mostly[those], place[those]))
        self.shoe = tuple(np.concatenate([g[k] for g in got]) for k in range(5))
        self.left = np.array([re.search(r"[ _]L[ _]", n) is not None for n in self.shoe[3]])
        low = np.zeros(len(self.left), bool)
        for m in (self.left, ~self.left):
            y = self.shoe[4][:, 1]
            low |= m & (y < y[m].min() + 0.045)  # the sole and what is just over it
        self.shoe = tuple(k[low] for k in self.shoe[:4])
        self.left = self.left[low]
        self.pelvis = self.figure.at["Pelvis"]
        self.arms = self.cloth = (None, np.unique(self.shoe[1])[None], None, None)
        self.shoulders = self.hands = [self.figure.at[f"{x} {k}"] for x in "LR" for k in ("Foot", "Toe0")]

    def places_in(self, name, rows):
        """Where each of these points is in so many frames of a clip, with y up from the floor; and how each bone is there."""
        moved = self.moved(name)
        return O.Skin.places(moved, self.shoe, rows), moved
