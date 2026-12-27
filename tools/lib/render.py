"""立体を、正面・横などの決まった向きから描く部品。Blender は使わない。

向き（度）: 0 正面 / -32 本人の右前から / -90 本人の右から（顔は画面の右を向く） / 180 後ろ / 90 本人の左から
"""
import math, re
import numpy as np
from body import PARTS, PLATES

BG = 236.0
LIGHT = np.array([-.34, -.58, .74]); LIGHT /= np.linalg.norm(LIGHT)
IDS = list(PARTS)


def rgb(s):
    if not isinstance(s, str) or not re.fullmatch(r"#?[0-9a-fA-F]{6}", s):
        raise ValueError(f"色は f4d3bf のような6けたの番号で書く（いまは {s!r}）")
    s = s.lstrip("#")
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float)


def camera(deg, el=0):
    """画面の右・上・奥の向き。el は見下ろす角度（マイナスなら見上げる）。"""
    a, e = math.radians(deg), math.radians(el)
    right, back, up = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0]), np.array([0, 0, 1.])
    return right, up * math.cos(e) + back * math.sin(e), back * math.cos(e) - up * math.sin(e)


def pixels(P, W, H):
    """三角形の中に入る画素と、3点の割合。P は画素の位置 (3, 2)。"""
    X, Y = P.T
    x0, x1, y0, y1 = int(max(0, X.min() - 1)), int(min(W - 1, X.max() + 1)), int(max(0, Y.min() - 1)), int(min(H - 1, Y.max() + 1))
    d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
    if abs(d) < 1e-6 or x1 < x0 or y1 < y0:
        return None
    gy, gx = np.mgrid[y0:y1 + 1, x0:x1 + 1] + .5
    a = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d; b = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d
    return np.s_[y0:y1 + 1, x0:x1 + 1], np.stack([a, b, 1 - a - b], -1), abs(d)


def trace(parts, tri, deg, W, H, ppu, floor, el=0, mid=.75, cx=None):
    """それぞれの画素に見えている面の番号（無ければ -1）、3点の割合、辺からの距離（画素）。tri は面ごとの3点の位置 (N, 3, 3)。"""
    right, up, back = camera(deg, el)
    who = np.full((H, W), -1); zb = np.full((H, W), 1e9); bar = np.zeros((H, W, 3)); edge = np.full((H, W), 1e3)
    for i, P in enumerate(tri):
        q = np.stack([P @ right * ppu + (W / 2 if cx is None else cx), H - (((P - (0, 0, mid)) @ up + mid) * ppu + floor)], -1)
        got = pixels(q, W, H)
        if got is None:
            continue
        s, L, area = got; d = L @ (P @ back); m = (L.min(-1) >= 0) & (d < zb[s])
        if not m.any():
            continue
        zb[s][m] = d[m]; who[s][m] = i; bar[s][m] = L[m]
        side = [max(np.hypot(*(q[(j + 1) % 3] - q[(j + 2) % 3])), 1e-6) for j in range(3)]
        edge[s][m] = (L * area / side).min(-1)[m]
    return who, bar, edge


def draw(job):
    """1枚描く。job は次の値の辞書。
    parts 面ごとの部品名 / tri 面ごとの3点 / deg 向き / mode "color"（色画像） "part"（部品の色分け） "inside"（裏側が見える所を赤く）
    tint {部品: 色番号} で、部品の色分けの色を差しかえる / lines 面の線を引くか / uv, tex 面ごとの色画像の位置と、色画像 / size, ppu, floor, el 絵の大きさ・縮尺・床・見下ろす角度"""
    parts, tri = job["parts"], np.asarray(job["tri"], float); W, H = job["size"]; ss = job.get("ss", 3); bg = job.get("bg", BG); mode = job.get("mode", "part")
    deg, el = job["deg"], job.get("el", 0); back = camera(deg, el)[2]
    who, bar, edge = trace(parts, tri, deg, W * ss, H * ss, job["ppu"] * ss, job["floor"] * ss, el, cx=job["cx"] * ss if "cx" in job else None)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    hit = who >= 0; w = who[hit]; plate = np.array([p in PLATES for p in parts]); away = (n @ back > 0) & ~plate
    img = np.full((H * ss, W * ss, 3), float(bg))
    if mode == "color":
        uv, T = np.asarray(job["uv"], float), np.asarray(job["tex"], float); p = np.einsum("ij,ijk->ik", bar[hit], uv[w]) - .5
        x, y = np.clip(p[:, 0], 0, T.shape[1] - 1.001), np.clip(p[:, 1], 0, T.shape[0] - 1.001); xi, yi = x.astype(int), y.astype(int); fx, fy = (x - xi)[:, None], (y - yi)[:, None]
        c = (T[yi, xi] * (1 - fx) + T[yi, xi + 1] * fx) * (1 - fy) + (T[yi + 1, xi] * (1 - fx) + T[yi + 1, xi + 1] * fx) * fy
    else:
        tint = job.get("tint", {}); base = np.array([rgb(tint.get(p, PARTS[p][1])) for p in parts]); m = np.where(away[:, None], -n, n)
        c = (np.array([rgb("d9d9d9")] * len(parts)) if mode == "inside" else base) * ((.90 + .13 * (m @ LIGHT)) if tint else (.80 + .24 * (m @ LIGHT)))[:, None]
        if mode == "inside":
            red = away & np.array([p != "hairin" for p in parts]); c[red] = rgb("e0322a")
        c = np.clip(c, 0, 255)[w]
    if mode == "part":
        c = np.where(away[w][:, None], c * (.80, .68, .62), c)      # 裏側は暗くして、表と見分ける
    img[hit] = c
    if job.get("lines"):
        k = (np.clip(1.15 * ss - edge, 0, 1) * (hit & ~np.append(plate, True)[who]) * (.85 if mode == "part" else .42))[..., None]
        ink = np.where((img.mean(-1) < 120)[..., None], rgb("2c2438") if mode == "part" else rgb("c9b3ad"), rgb("5a4048")); img = img * (1 - k) + ink * k
    return np.clip(img.reshape(H, ss, W, ss, 3).mean((1, 3)), 0, 255).astype(np.uint8)


def part_map(parts, tri, deg, W, H, ppu, floor, cx):
    """画素ごとの部品の番号（IDS の順）。無ければ -1。"""
    num = np.array([IDS.index(p) for p in parts] + [-1])
    return num[trace(parts, tri, deg, W, H, ppu, floor, cx=cx)[0]]


def run(fn, jobs):
    """同時に進める。別の処理を起動できない環境では、1つずつ進める。"""
    jobs = list(jobs)
    try:
        from concurrent.futures import ProcessPoolExecutor
        import os
        with ProcessPoolExecutor(min(6, os.cpu_count() or 1, max(1, len(jobs)))) as ex:
            return list(ex.map(fn, jobs))
    except (OSError, ImportError, NotImplementedError, RuntimeError):
        return [fn(j) for j in jobs]
