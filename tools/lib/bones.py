"""骨で動かす部品。姿勢を計算し、突き抜けを数え、骨と動き入りの .glb を書いて読み直す。Blender は使わない。

角度は (x, y, z) の度で、立ち姿が 0。軸はいつも体の向きと同じ（x は左右、y は前後、z は上下の軸）。
"""
import collections, io, json, math, struct
import numpy as np
from PIL import Image
from body import flip

TURN = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.]])      # .glb は上が +Y、正面が +Z
EXTRA = ("blink", "pin", "lift", "seat")      # 角度の表に、骨のほかに書ける物
other = lambda n: n[:-1] + "R" if n.endswith(".L") else n[:-1] + "L" if n.endswith(".R") else n


class RigError(ValueError):
    pass


def rot(deg):
    x, y, z = np.radians(deg); cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])


class Rig:
    def __init__(self, b, m):
        """b は体、m は rig.py。"""
        if gone := [k for k in ("BONES", "WEIGHTS", "BLINK", "MOVES", "POSES", "skirt") if not hasattr(m, k)]: raise RigError(f"{'、'.join(gone)} がない。sample/rig.py を写し直して、消えた所を戻す")
        if not m.MOVES or not m.POSES: raise RigError("MOVES と POSES は、どちらも1つは残す")
        for k, v in m.MOVES.items():
            if not (isinstance(v, (tuple, list)) and len(v) == 2 and isinstance(v[0], (int, float)) and v[0] > 0 and callable(v[1])): raise RigError(f"MOVES の {k}: (1周の長さ 秒, 関数) の形で書く。長さは 0 より大きい数（例 (1.0, gait)）")
        self.b, self.m = b, m; self.names, self.bones = [], {}
        for n, (p, h) in m.BONES.items():
            if p is not None and p not in self.bones: raise RigError(f"BONES の {n}: 親の骨 {p} がないか、{n} より後に書いてある。親を先に書く")
            self.bones[n] = (p, np.array(h, float))
        for n, (p, h) in list(self.bones.items()):
            if n.endswith(".L"): self.bones[other(n)] = (p and other(p), h * (-1, 1, 1))
        self.names = list(self.bones); self.wgt = {}
        for text, points in m.WEIGHTS:
            try:
                w = {n: float(x) for n, x in (k.split(":") for k in text.split())}
            except ValueError:
                raise RigError(f"重み「{text}」: 「骨:割合」の形で書く（例 Head:1）")
            if gone := [n for n in w if n not in self.bones]: raise RigError(f"重み「{text}」: 骨がない: {' '.join(gone)}")
            if len(w) > 4 or not all(0 < x <= 1 for x in w.values()) or abs(sum(w.values()) - 1) > 1e-6: raise RigError(f"重み「{text}」: 骨は4本まで、割合は 0 より大きく、合計は 1 にする（いまは {len(w)}本、{sum(w.values()):.2f}）")
            for v in points.split():
                self.wgt[v] = w
                if v.endswith("_l"): self.wgt[flip(v)] = {other(n): x for n, x in w.items()}
        if gone := [v for v in b.pos if v not in self.wgt]: raise RigError(f"重みのない点: {' '.join(gone)}")
        self.vs = list(b.pos); self.at = {v: i for i, v in enumerate(self.vs)}; self.rest = np.array([b.pos[v] for v in self.vs]); self.W = np.array([[self.wgt[v].get(n, 0) for n in self.names] for v in self.vs])
        self.tris = np.array([[self.at[v] for v in t] for _, t in b.tris]); self.parts = np.array([p for p, _ in b.tris])
        ends = [{v[-2:] for v in t} for _, t in b.tris]; self.side = np.array([e.pop() if len(e) == 1 and e <= {"_l", "_r"} else "" for e in ends]); self.sole = [i for i, v in enumerate(self.vs) if b.part_of[v] == "shoe"]
        if not self.sole: raise RigError("靴（shoe）の点がない。いちばん低い靴の点を床に合わせるので、靴が要る")
        self.blink = np.zeros_like(self.rest)      # 目を閉じたとき、点が動く量。顔の面からの浮きは変えない
        for v, (x, z) in m.BLINK.items():
            for v, x in ((v, x), (flip(v), -x)) if v.endswith("_l") else ((v, x),):
                if v not in b.pos: raise RigError(f"BLINK: 点がない: {v}。名前を直すか、その点だけを BLINK から消す")
                p = b.pos[v]; y, y2 = b.front(("face",), p[0], p[2]), b.front(("face",), x, z)
                if y is None or y2 is None: raise RigError(f"BLINK の点 {v} の後ろに顔の面がない")
                self.blink[self.at[v]] = (x - p[0], y2 - y, z - p[2])

    def matrices(self, a):
        """骨ごとの、立ち姿からの動き（床に合わせる前）。"""
        M = {}
        for n in self.names:
            p, h = self.bones[n]; L = np.eye(4); L[:3, :3] = R = rot(a.get(n, (0, 0, 0))); L[:3, 3] = h - R @ h; M[n] = L if p is None else M[p] @ L
        return M

    def check(self, a):
        """角度の表の書きまちがい。"""
        for n, v in a.items():
            if n in EXTRA:
                if not isinstance(v, (int, float)): raise RigError(f"{n} は、数を1つだけ書く（いまは {v}）")
            elif n not in self.bones: raise RigError(f"骨がない: {n}。名前は BONES のとおりに書き、左右のある骨には .L か .R を付ける")
            elif not (isinstance(v, (tuple, list)) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)): raise RigError(f"{n} の角度は (x, y, z) の3つの数で書く（いまは {v}）")

    def pose(self, a):
        """角度 → (点の位置, 全身をずらした量, すその骨も入れた角度)。いちばん低い靴の点を床に合わせる。"""
        a = {**a}; self.check(a)
        for n, v in (s := self.m.skirt(a)).items(): a[n] = tuple(x + y for x, y in zip(v, a.get(n, (0, 0, 0))))      # 動きの側に書いたすその揺れは、足し合わせる
        self.check(s); M = self.matrices(a); p = np.c_[self.rest + a.get("blink", 0) * self.blink, np.ones(len(self.vs))]
        q = np.einsum("vb,bij,vj->vi", self.W, np.array([M[n] for n in self.names]), p)[:, :3]; d = np.array([0, 0, -q[self.sole, 2].min()])
        if a.get("pin"): d[1] = (self.rest - q)[self.sole, 1].mean()      # 足を元の場所に残し、腰のほうを動かす
        d[2] += a.get("lift", 0)      # 走りで、両足が床から離れる高さ
        return q + d, d, a

    def faces(self, q, parts):
        """部品の面。"leg shoe" のように並べて書く。終わりが _l・_r なら、その側だけ。"""
        on = np.zeros(len(self.parts), bool)
        for p in parts.split(): on |= (self.parts == p[:-2]) & (self.side == p[-2:]) if p[-2:] in ("_l", "_r") else self.parts == p
        return q[self.tris[on]]

    def crossing(self, q):
        """突き抜けている組と、その側（腕と脚だけ）。{"腕と上の服": ["左"], …}"""
        out = {}
        for k, (a, b) in PAIRS.items():
            if hits(self.faces(q, a), self.faces(q, b)):
                s = [t for t, e in (("左", "_l"), ("右", "_r")) if hits(self.faces(q, " ".join(p + e for p in a.split())), self.faces(q, b))] if k[0] in "脚腕" else []; out[k] = s
        return out


def hits(A, B):
    """三角形の束どうしで、突き抜けている組の数。"""
    vol = lambda a, b, c, d: np.einsum("...i,...i", np.cross(b - a, c - a), d - a)
    def cut(E, B):
        p, q = E[:, None, 0], E[:, None, 1]; a, b, c = B[None, :, 0], B[None, :, 1], B[None, :, 2]; u, v, w = vol(p, q, a, b), vol(p, q, b, c), vol(p, q, c, a)
        return (vol(a, b, c, p) * vol(a, b, c, q) < -1e-18) & (((u > 0) & (v > 0) & (w > 0)) | ((u < 0) & (v < 0) & (w < 0)))
    if not len(A) or not len(B): return 0
    e = lambda X: np.stack([X[:, [0, 1]], X[:, [1, 2]], X[:, [2, 0]]], 1).reshape(-1, 2, 3)
    return int((cut(e(A), B).reshape(len(A), 3, -1).any(1) | cut(e(B), A).reshape(len(B), 3, -1).any(1).T).sum())


PAIRS = {      # 突き抜けを数える組
    "脚とスカート": ("leg shoe", "skirt"), "左右の脚": ("leg_l shoe_l", "leg_r shoe_r"), "腕と頭": ("sleeve hand", "hair hairin face ear"), "腕と上の服": ("sleeve hand", "body"), "腕と下の服": ("sleeve hand", "skirt hips"), "腕と脚": ("sleeve hand", "leg shoe"), "左右の腕": ("sleeve_l hand_l", "sleeve_r hand_r"),
    "上の服とスカート": ("body", "skirt"), "髪と服": ("hair", "body sleeve"), "髪と下の服": ("hair", "skirt hips"), "髪と脚": ("hair", "leg shoe"), "顔と服": ("face ear hairin", "body"),
}


# ---- 書く・読む
def quat(R):
    m = np.array([[R[0, 0] - R[1, 1] - R[2, 2], 0, 0, 0], [R[0, 1] + R[1, 0], R[1, 1] - R[0, 0] - R[2, 2], 0, 0], [R[0, 2] + R[2, 0], R[1, 2] + R[2, 1], R[2, 2] - R[0, 0] - R[1, 1], 0], [R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1], R.trace()]])
    return np.linalg.eigh(m / 3, UPLO="L")[1][:, -1]


def write(path, title, rig, uv, tex, moves, fps=30):
    """骨・重み・まばたき・動き入りの .glb。moves は {英語の名前: (長さ 秒, 0〜1 → 角度)}。"""
    names = rig.names; H = {n: TURN @ h for n, (_, h) in rig.bones.items()}; flat = rig.tris.reshape(-1); view, acc, body = [], [], b""
    def put(a, kind=None, target=None, **k):
        nonlocal body
        d = a if isinstance(a, bytes) else a.tobytes(); view.append({"buffer": 0, "byteOffset": len(body), "byteLength": len(d), **({"target": target} if target else {})}); body += d + b"\0" * (-len(d) % 4)
        if not kind: return len(view) - 1
        acc.append({"bufferView": len(view) - 1, "componentType": 5121 if a.dtype == np.uint8 else 5126, "count": len(a), "type": kind, **k}); return len(acc) - 1
    f = lambda a: np.ascontiguousarray(a, "<f4"); box = lambda a: dict(min=a.min(0).tolist(), max=a.max(0).tolist())
    P = f(rig.rest[flat] @ TURN.T); n = np.cross(P[1::3] - P[::3], P[2::3] - P[::3]); n = np.repeat(n / np.linalg.norm(n, axis=1)[:, None], 3, 0); D = f(rig.blink[flat] @ TURN.T)
    J = np.argsort(-rig.W[flat], 1, kind="stable")[:, :4]; W = np.take_along_axis(rig.W[flat], J, 1); J = np.where(W > 0, J, 0).astype("u1")
    at = {"POSITION": put(P, "VEC3", 34962, **box(P)), "NORMAL": put(f(n), "VEC3", 34962), "TEXCOORD_0": put(f(np.asarray(uv).reshape(-1, 2) / tex.shape[0]), "VEC2", 34962), "JOINTS_0": put(J, "VEC4", 34962), "WEIGHTS_0": put(f(W), "VEC4", 34962)}
    blink = put(D, "VEC3", 34962, **box(D)); inv = np.tile(np.eye(4), (len(names), 1, 1)); inv[:, :3, 3] = [-H[k] for k in names]; inv = put(f(inv.transpose(0, 2, 1).reshape(-1, 16)), "MAT4")
    png = io.BytesIO(); Image.fromarray(tex).save(png, "PNG", optimize=True); img = put(png.getvalue()); node = {k: i for i, k in enumerate(names)}; mesh = len(names); anim = []
    for label, (sec, fn) in moves.items():
        N = round(sec * fps); T = f(np.arange(N + 1) / fps); Q, root, eye = {k: [] for k in names}, [], []
        for i in range(N + 1):
            _, d, a = rig.pose(fn(i / N % 1)); root.append(H[names[0]] + TURN @ d); eye.append(a.get("blink", 0))
            for k in names: q = quat(TURN @ rot(a.get(k, (0, 0, 0))) @ TURN.T); Q[k].append(-q if Q[k] and q @ Q[k][-1] < 0 else q)
        time = put(T, "SCALAR", min=[0], max=[float(T[-1])]); ch, sa = [], []
        def add(data, kind, to, path): sa.append({"input": time, "output": put(f(data), kind), "interpolation": "LINEAR"}); ch.append({"sampler": len(sa) - 1, "target": {"node": to, "path": path}})
        for k in names: add(Q[k], "VEC4", node[k], "rotation")      # 動かない骨も書く。省くと、前に再生した動きの角度が残る
        add(root, "VEC3", 0, "translation"); add(eye, "SCALAR", mesh, "weights"); anim.append({"name": label, "channels": ch, "samplers": sa})
    kids = lambda n: [node[k] for k in names if rig.bones[k][0] == n]; up = lambda n: H[n] - (H[p] if (p := rig.bones[n][0]) else 0)
    head = {"asset": {"version": "2.0", "generator": "lowpoly-character-kit"}, "extensionsUsed": ["KHR_materials_unlit"], "scene": 0, "scenes": [{"nodes": [mesh + 1, mesh]}],
            "nodes": [{"name": n, "translation": up(n).tolist(), **({"children": kids(n)} if kids(n) else {})} for n in names] + [{"name": title + "_mesh", "mesh": 0, "skin": 0}, {"name": title, "children": [0]}],
            "meshes": [{"name": title, "primitives": [{"attributes": at, "material": 0, "targets": [{"POSITION": blink}]}], "weights": [0], "extras": {"targetNames": ["blink"]}}],
            "skins": [{"joints": list(range(mesh)), "inverseBindMatrices": inv, "skeleton": 0}], "animations": anim, "accessors": acc, "bufferViews": view, "buffers": [{"byteLength": len(body)}],
            "materials": [{"name": title, "doubleSided": True, "extensions": {"KHR_materials_unlit": {}}, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}}],
            "textures": [{"source": 0, "sampler": 0}], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}], "images": [{"bufferView": img, "mimeType": "image/png"}]}
    j = json.dumps(head, ensure_ascii=False).encode("utf-8"); j += b" " * (-len(j) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(body)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(body), 0x004E4942) + body)


def replay(path):
    """書いた .glb だけを読んで動かす。{動きの名前: コマごとの、面の点の位置}"""
    raw = path.read_bytes(); n = struct.unpack_from("<I", raw, 12)[0]; g = json.loads(raw[20:20 + n]); body = raw[28 + n:]; wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    def get(i):
        a = g["accessors"][i]; k = wide[a["type"]]; return np.frombuffer(body, "u1" if a["componentType"] == 5121 else "<f4", a["count"] * k, g["bufferViews"][a["bufferView"]]["byteOffset"]).reshape(-1, k)
    pr = g["meshes"][0]["primitives"][0]; at = pr["attributes"]; P, J, W, D = get(at["POSITION"]).astype(float), get(at["JOINTS_0"]), get(at["WEIGHTS_0"]).astype(float), get(pr["targets"][0]["POSITION"]).astype(float)
    skin = g["skins"][0]; inv = get(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float); parent = {c: i for i, x in enumerate(g["nodes"]) for c in x.get("children", [])}; mesh = next(i for i, x in enumerate(g["nodes"]) if "mesh" in x); out = {}
    for an in g["animations"]:
        val = {(c["target"]["node"], c["target"]["path"]): get(an["samplers"][c["sampler"]]["output"]).astype(float) for c in an["channels"]}; out[an["name"]] = film = []
        for t in range(len(next(iter(val.values())))):
            M = {}
            def world(i):
                if i not in M:
                    x, y, z, w = val[i, "rotation"][t] if (i, "rotation") in val else (0, 0, 0, 1); L = np.eye(4)
                    L[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
                    L[:3, 3] = val[i, "translation"][t] if (i, "translation") in val else g["nodes"][i].get("translation", (0, 0, 0)); M[i] = world(parent[i]) @ L if i in parent else L
                return M[i]
            K = np.array([world(j) @ inv[k] for k, j in enumerate(skin["joints"])]); p = np.c_[P + val[mesh, "weights"][t] * D, np.ones(len(P))]
            film.append((np.einsum("vk,vkij,vj->vi", W, K[J], p)[:, :3] @ TURN).reshape(-1, 3, 3))
    return out
