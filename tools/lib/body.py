"""名前つきの点と面で、ポリゴンの少ない体を組む部品。

座標: 正面が -Y、上が +Z、キャラ本人の左が +X。床は z=0、全身の高さは 1.5。
点の名前の終わりが _l なら、右（_r）の写しを自動で作る。
"""
import collections
import numpy as np

HEIGHT = 1.5
PLATES = ("eyewhite", "iris", "lash", "brow", "mouth")      # 顔の手前に浮かせる、厚みのない板
PARTS = {  # 部品: (日本語名, 部品の色分けに使う色)
    "hair": ("髪", "d3ad63"), "hairin": ("髪の底", "a8813c"), "face": ("顔", "f4bda9"), "ear": ("耳", "e8806a"), "neck": ("首", "c77f6d"),
    "body": ("胴", "6c98cf"), "sleeve": ("腕と袖", "98c6e8"), "hand": ("手", "ee9f88"), "skirt": ("スカート", "a588cf"), "hips": ("ズボンの腰", "a588cf"),
    "leg": ("脚", "8fc18b"), "shoe": ("靴", "a8765b"), "solid": ("立体の飾り", "c85a9a"),
    "eyewhite": ("白目", "ffffff"), "iris": ("瞳", "7c5a3c"), "lash": ("まつ毛", "33272a"), "brow": ("眉", "5e4640"), "mouth": ("口", "9a4c44")}


def flip(n):
    """点の名前の左右を入れかえる。"""
    return n[:-1] + {"l": "r", "r": "l"}[n[-1]] if n[-2:] in ("_l", "_r") else n


class ShapeError(ValueError):
    pass


class Body:
    def __init__(self, target=256, limit=280):
        self.target, self.limit = target, limit      # 目安の数と、超えたら止まる数（shape.py の LIMIT）
        self.pos, self.part_of, self.tris = {}, {}, []      # tris は (部品, (点, 点, 点))

    # ---- 点
    def v(self, part, mirror=True, **pts):
        """点を置く。名前=(x, y, z)。"""
        if part not in PARTS:
            raise ShapeError(f"知らない部品の名前: {part}。使える名前: {', '.join(PARTS)}")
        for n, p in pts.items():
            self._put(part, n, p)
            if mirror and n.endswith("_l"):
                self._put(part, flip(n), (-p[0], p[1], p[2]))

    def _put(self, part, n, p):
        if n in self.pos:
            raise ShapeError(f"同じ名前の点が2つある: {n}")
        if len(p) != 3:
            raise ShapeError(f"点 {n} の座標は (x, y, z) の3つ")
        self.pos[n], self.part_of[n] = np.array(p, float), part

    def move(self, n, p):
        """置いた点を1つだけ動かす。左右で形を変えたいときに使う。"""
        if n not in self.pos:
            raise ShapeError(f"動かす点がない: {n}")
        if len(p) != 3:
            raise ShapeError(f"点 {n} の座標は (x, y, z) の3つ")
        self.pos[n] = np.array(p, float)

    def on_face(self, part, lift, mirror=True, **pts):
        """顔の面のすぐ手前に点を置く。名前=(x, z)。lift は顔から浮かせる長さ。"""
        for n, (x, z) in pts.items():
            y = self.front(("face",), x, z)
            if y is None:
                raise ShapeError(f"{part} の点 {n} の後ろに顔の面がない (x={x}, z={z})。顔を先に作るか、位置を顔の中へ入れる")
            self.v(part, mirror, **{n: (x, y - lift, z)})

    # ---- 面
    def f(self, part, *faces, mirror=True):
        """面を張る。点の名前を空白で並べる。4点以上は、1つ目の点からの扇に割る。
        左の点だけを使う面は、右の写しを自動で作る。右の点が入った面は写さない。"""
        for s in faces:
            n = s.split()
            if len(n) < 3:
                raise ShapeError(f"{part} の面「{s}」: 点が {len(n)} 個しかない。3個以上並べる")
            for x in n:
                if x not in self.pos:
                    raise ShapeError(f"{part} の面「{s}」: 点がない: {x}")
            self.tris += [(part, (n[0], n[i], n[i + 1])) for i in range(1, len(n) - 1)]
            if mirror and any(x.endswith("_l") for x in n) and not any(x.endswith("_r") for x in n):
                m = [flip(x) for x in n]
                if gone := [x for x in m if x not in self.pos]:
                    raise ShapeError(f"{part} の面「{s}」: 写しの点がない: {' '.join(gone)}。片側だけの物なら、点の名前の終わりの _l を外し、点にも面にも mirror=False を付ける")
                self.tris += [(part, (m[0], m[i + 1], m[i])) for i in range(1, len(m) - 1)]

    def loft(self, part, a, b, closed=True, cut=0, mirror=True):
        """点の輪 a と輪 b のあいだを張る。closed=False なら輪を閉じない。cut は四角を割る向き（0 か 1。辺ごとに "1010" とも書ける）。"""
        a, b = a.split(), b.split()
        if len(a) != len(b):
            raise ShapeError(f"{part}: 2つの輪の点の数が違う: {len(a)} と {len(b)}")
        for i in range(len(a) if closed else len(a) - 1):
            j = (i + 1) % len(a)
            q = [a[i], a[j], b[j], b[i]]
            if int(cut[i] if isinstance(cut, str) else cut):
                q = q[1:] + q[:1]
            self.f(part, " ".join(q), mirror=mirror)

    def front(self, parts, x, z):
        """正面から見て、(x, z) でいちばん手前にある面の y。面がなければ None。"""
        best = None
        for p, t in self.tris:
            if p not in parts:
                continue
            a, b, c = (self.pos[n] for n in t)
            d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            if abs(d) < 1e-9:
                continue
            u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d
            v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d
            if min(u, v, 1 - u - v) < -1e-6:
                continue
            y = a[1] * u + b[1] * v + c[1] * (1 - u - v)
            best = y if best is None or y < best else best
        return best

    # ---- 仕上げ
    def _orient(self):
        """つながった面の向きをそろえ、外側を表にする。"""
        edges = collections.defaultdict(list)
        for i, (_, t) in enumerate(self.tris):
            for a, b in ((0, 1), (1, 2), (2, 0)):
                edges[frozenset((t[a], t[b]))].append(i)
        tri = [list(t) for _, t in self.tris]
        same = lambda t, a, b: (t.index(b) - t.index(a)) % 3 == 1
        cross = lambda i: np.cross(self.pos[tri[i][1]] - self.pos[tri[i][0]], self.pos[tri[i][2]] - self.pos[tri[i][0]])
        seen = set()
        for s in range(len(tri)):
            if s in seen:
                continue
            seen.add(s); group, todo = [s], [s]
            while todo:
                i = todo.pop()
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    p, q = tri[i][a], tri[i][b]; es = edges[frozenset((p, q))]
                    if len(es) != 2:
                        continue
                    for j in es:
                        if j not in seen:
                            if same(tri[j], p, q):
                                tri[j][1], tri[j][2] = tri[j][2], tri[j][1]
                            seen.add(j); group.append(j); todo.append(j)
            mid = [sum(self.pos[n] for n in tri[i]) / 3 for i in group]; c = sum(mid) / len(mid)
            out = sum(cross(i) @ (m - c) for i, m in zip(group, mid)); area = sum(np.linalg.norm(cross(i)) for i in group)
            rim = sum(len(edges[frozenset((tri[i][a], tri[i][b]))]) != 2 for i in group for a, b in ((0, 1), (1, 2), (2, 0)))
            if abs(out) < 1e-3 * area or rim > len(group):      # 平らな板や、筒になっていない板のつながり（毛束など）は、体の中心の軸から遠ざかる向きを表にする
                out = sum(cross(i) @ np.array([m[0], m[1], 0]) for i, m in zip(group, mid))
            if out < 0:
                for i in group:
                    tri[i][1], tri[i][2] = tri[i][2], tri[i][1]
        for i, (p, _) in enumerate(self.tris):
            x = sum(self.pos[n][0] for n in tri[i])
            to = (0, -1, 0) if p in PLATES else (0, 0, -1) if p == "hairin" else (np.sign(x), -.3, 0) if p == "ear" else None
            if to is not None and cross(i) @ np.array(to, float) < 0:
                tri[i][1], tri[i][2] = tri[i][2], tri[i][1]
        self.tris = [(p, tuple(t)) for (p, _), t in zip(self.tris, tri)]

    def count(self):
        """部品ごとのポリゴン数と、合計。"""
        c = collections.Counter(p for p, _ in self.tris)
        return c, sum(c.values())

    def finish(self, strict=True):
        """使われていない点を捨て、面の向きをそろえ、数を確かめる。limit を超えたら止まる。"""
        area = lambda t: np.linalg.norm(np.cross(self.pos[t[1]] - self.pos[t[0]], self.pos[t[2]] - self.pos[t[0]]))
        if flat := [" ".join(t) for _, t in self.tris if area(t) < 1e-9]:
            raise ShapeError(f"つぶれて線になった面: {flat}")
        if twice := [" ".join(sorted(k)) for k, n in collections.Counter(frozenset(t) for _, t in self.tris).items() if n > 1]:
            raise ShapeError(f"同じ面が2枚重なっている: {twice}")
        used = {n for _, t in self.tris for n in t}
        for n in [n for n in self.pos if n not in used]:
            del self.pos[n], self.part_of[n]
        c, n = self.count()
        if strict and n > self.limit:
            raise ShapeError(f"ポリゴンが {self.limit} より {n - self.limit} 多い（合計 {n}、目安 {self.target}）。check.py を動かして、直し方を見る。部品ごとの数: " + "、".join(f"{PARTS[k][0]} {v}" for k, v in c.items()))
        self._orient()
        return self

    # ---- よく使う値
    def top(self):
        return max(p[2] for n, p in self.pos.items() if self.part_of[n] == "hair")

    def chin(self):
        return min(p[2] for n, p in self.pos.items() if self.part_of[n] == "face")

    def heads(self):
        """頭身。全身の高さ ÷ 頭の高さ（髪のてっぺんからあごの先まで）。"""
        return self.top() / (self.top() - self.chin())

    def normals(self):
        q = np.array([np.cross(self.pos[t[1]] - self.pos[t[0]], self.pos[t[2]] - self.pos[t[0]]) for _, t in self.tris])
        return q / np.linalg.norm(q, axis=1)[:, None]
