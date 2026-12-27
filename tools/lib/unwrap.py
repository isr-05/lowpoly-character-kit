"""色画像（256×256 を1枚）の、どこにどの面を置くかを自動で決める部品。

- 部品ごとに、となり合って向きの近い面を「島」にまとめ、平らに開いて、すき間をあけて詰める。
- 左右で同じ色になる面は、右が左の場所をいっしょに使う。
"""
import collections
import numpy as np
from body import flip

SIZE, GAP = 256, 2
# 色画像の中での大きさの比。細かく描く部品ほど大きくする
DENSITY = {"iris": 2.3, "mouth": 1.9, "lash": 1.6, "brow": 1.6, "eyewhite": 1.2, "face": 1.05, "ear": 1.0, "body": 1.05, "hair": .85, "sleeve": .8, "skirt": .85, "hips": .8,
           "leg": .75, "shoe": .85, "hand": .8, "neck": .5, "hairin": .15, "solid": .9}


def turn(q, deg):
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[deg]
    q = q @ np.array([[c, s], [-s, c]])
    return q - q.min(0)


def fill(P, tris, W, H, pad=0.):
    """三角形の束を塗った面。pad 画素ぶん太らせる。"""
    m = np.zeros((H, W), bool)
    for t in tris:
        q = P[t]; d = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[1, 1] - q[0, 1]) * (q[2, 0] - q[0, 0])
        if abs(d) < 1e-9:
            continue
        x0, y0 = np.maximum(np.floor(q.min(0) - pad).astype(int), 0); x1, y1 = np.ceil(q.max(0) + pad).astype(int)
        gy, gx = np.mgrid[y0:min(y1 + 1, H), x0:min(x1 + 1, W)] + .5; ok = np.ones(gx.shape, bool)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = q[b] - q[a]; ok &= ((gy - q[a, 1]) * e[0] - (gx - q[a, 0]) * e[1]) * np.sign(d) / max(np.hypot(*e), 1e-9) >= -pad
        m[y0:y0 + gx.shape[0], x0:x0 + gx.shape[1]] |= ok
    return m


def flatten(b, ids):
    """島を平らに開く。上は、なるべく立体の上のまま。重なったり裏返ったりするなら None。"""
    n = sum(np.cross(b.pos[t[1]] - b.pos[t[0]], b.pos[t[2]] - b.pos[t[0]]) for t in (b.tris[i][1] for i in ids)); n = n / np.linalg.norm(n)
    up = np.array([0, 0, 1.]) if abs(n[2]) < .9 else np.array([0, 1., 0]); right = np.cross(up, n); right /= np.linalg.norm(right); up = np.cross(n, right)
    vs = sorted({v for i in ids for v in b.tris[i][1]}); k = {v: q for q, v in enumerate(vs)}
    uv = np.array([(b.pos[v] @ right, b.pos[v] @ up) for v in vs]); tri = np.array([[k[v] for v in b.tris[i][1]] for i in ids])
    E = np.array(sorted({tuple(sorted((t[a], t[c]))) for t in tri for a, c in ((0, 1), (1, 2), (2, 0))})); L = np.array([np.linalg.norm(b.pos[vs[p]] - b.pos[vs[q]]) for p, q in E])
    area = lambda x: (x[tri[:, 1], 0] - x[tri[:, 0], 0]) * (x[tri[:, 2], 1] - x[tri[:, 0], 1]) - (x[tri[:, 1], 1] - x[tri[:, 0], 1]) * (x[tri[:, 2], 0] - x[tri[:, 0], 0])
    if (area(uv) <= 1e-9).any():
        return None
    for _ in range(400):                      # 辺をばねとみなして、元の長さへ近づける
        d = uv[E[:, 1]] - uv[E[:, 0]]; l = np.linalg.norm(d, axis=1); f = d * ((l - L) / np.maximum(l, 1e-9) * .18)[:, None]
        g = np.zeros_like(uv); np.add.at(g, E[:, 0], f); np.add.at(g, E[:, 1], -f)
        if (area(uv + g) <= area(uv) * .2).any():
            break
        uv = uv + g
    uv = uv - uv.min(0); s = 200 / max(uv.max(), 1e-9); W, H = (np.ceil(uv.max(0) * s).astype(int) + 2)
    if fill(uv * s, tri, W, H).sum() < area(uv).sum() / 2 * s * s * .94:
        return None
    return vs, uv, tri


def islands(b, share):
    """share は {右の面: 左の面}。[(部品, 大きさの比, 面の番号, 開いた形)] を返す。"""
    N = b.normals(); left = [i for i in range(len(b.tris)) if i not in share]; edges = collections.defaultdict(list)
    for i in left:
        t = b.tris[i][1]
        for a, c in ((0, 1), (1, 2), (2, 0)):
            edges[(b.tris[i][0], frozenset((t[a], t[c])))].append(i)
    size = {i: np.linalg.norm(np.cross(b.pos[b.tris[i][1][1]] - b.pos[b.tris[i][1][0]], b.pos[b.tris[i][1][2]] - b.pos[b.tris[i][1][0]])) for i in left}
    paired = set(share.values()); todo, out = sorted(left, key=lambda i: -size[i]), []
    used = set()
    for s in todo:
        if s in used:
            continue
        g, queue, tot = [s], [s], N[s] * size[s]; used.add(s)
        while queue:
            i = queue.pop(0); t = b.tris[i][1]
            for a, c in ((0, 1), (1, 2), (2, 0)):
                for j in edges[(b.tris[i][0], frozenset((t[a], t[c])))]:
                    m = tot / np.linalg.norm(tot)
                    if j in used or N[j] @ N[s] < .5 or N[j] @ m < .62 or (j in paired) != (s in paired):
                        continue
                    if flatten(b, g + [j]) is None:
                        continue
                    used.add(j); g.append(j); queue.append(j); tot = tot + N[j] * size[j]
        part = b.tris[s][0]; m = tot / np.linalg.norm(tot); low = .35 if m[2] < -.85 else .8 if part in ("body", "hips") and m[1] > .55 else 1
        out.append((part, DENSITY.get(part, .8) * low, g, flatten(b, g)))
    return out


def pack(isl, k):
    """大きさ k で全部の島を詰める。入らなければ None。"""
    F = 2 * SIZE; used = np.zeros((SIZE, SIZE), bool); at = {}
    for n in sorted(range(len(isl)), key=lambda n: -np.prod(isl[n][3][1].max(0)) * isl[n][1] ** 2):
        _, dens, _, (_, uv, tri) = isl[n]; free = np.fft.rfft2(used, (F, F)); best = None
        for deg in (0, 90, 180, 270):
            q = turn(uv * k * dens, deg); q[:, 1] = q[:, 1].max() - q[:, 1]; q = q + GAP / 2 + .25; W, H = np.ceil(q.max(0) + GAP / 2 + .25).astype(int)
            if W > SIZE or H > SIZE:
                continue
            m = fill(q, tri, W, H, GAP / 2 + .2); hit = np.fft.irfft2(free * np.conj(np.fft.rfft2(m, (F, F))), (F, F))[:SIZE - H + 1, :SIZE - W + 1]
            ys, xs = np.nonzero(hit < .5)
            if not len(ys):
                continue
            c = (ys + H) + (xs + W) * .999; i = c.argmin()
            if best is None or c[i] < best[0]:
                best = (c[i], ys[i], xs[i], q, m)
        if best is None:
            return None
        _, y, x, q, m = best; used[y:y + m.shape[0], x:x + m.shape[1]] |= m; at[n] = q + (x, y)
    return at


def layout(b, share):
    """面ごとの3点の画素の位置 (N, 3, 2) を返す。"""
    isl = islands(b, share); tri_area = lambda uv, t: abs((uv[t[1], 0] - uv[t[0], 0]) * (uv[t[2], 1] - uv[t[0], 1]) - (uv[t[1], 1] - uv[t[0], 1]) * (uv[t[2], 0] - uv[t[0], 0])) / 2
    need = sum(tri_area(uv, t) * d * d for _, d, _, (_, uv, tri) in isl for t in tri); k = (SIZE * SIZE * .80 / need) ** .5
    while (at := pack(isl, k)) is None:
        k *= .965
    uv = np.zeros((len(b.tris), 3, 2))
    for n, (_, _, ids, (vs, _, _)) in enumerate(isl):
        where = dict(zip(vs, at[n]))
        for i in ids:
            uv[i] = [where[v] for v in b.tris[i][1]]
    for r, l in share.items():
        where = dict(zip(b.tris[l][1], uv[l])); uv[r] = [where[flip(v)] for v in b.tris[r][1]]
    return uv, len(isl), k
