"""お手本の絵（4人が横にならぶ）から、立体と同じ単位で寸法を読み取る部品。

お手本は下敷きの上に描いてあるので、下敷きの置き場所の表を使って、絵の位置を立体の座標に直せる。
画像AIの絵は少しずれるので、人ごとに、頭のてっぺん・足の裏・左右の中心を合わせ直す。
"""
import pathlib
import numpy as np
from PIL import Image
import kit, render
from body import PARTS, HEIGHT
from render import IDS, rgb

# 部品の色分けの絵で使う色。明るい面と暗い面があるので、明るさをのぞいた色あいで見分ける
CHART = {p: rgb(PARTS[p][1]) for p in ("hair", "face", "ear", "neck", "body", "sleeve", "hand", "skirt", "leg", "shoe", "solid")}


MERGE = {"hairin": "hair", "hips": "skirt", "eyewhite": "face", "iris": "face", "lash": "face", "brow": "face", "mouth": "face"}      # 色分けの絵では、いっしょに塗られている部品
LEVELS = {"hair": (1.45, 1.40, 1.35, 1.30, 1.25, 1.20, 1.15, 1.10, 1.05, 1.00, .90, .80, .70, .60), "face": (1.20, 1.10, 1.05, 1.02), "body": (.90, .85, .80, .75, .70, .65), "skirt": (.60, .55, .50, .45, .40, .35, .30, .25, .20),
          "leg": (.30, .25, .20, .15), "shoe": (.02, .06)}      # 幅と奥行きを測る高さ


class Unseen(SystemExit):
    """人の場所を読み取れない。白い髪や服は、白い背景と見分けにくい。"""


def load(path, lay):
    im = kit.picture(path)
    if abs(im.width / im.height - lay["W"] / lay["H"]) > .03:
        kit.stop(f"{path.name} の縦横の比が下敷き（{lay['W']}×{lay['H']}）と違う。まわりに白い余白を足して 3:2 にするか、{'選んだお手本' if path.name.startswith('parts') else '下敷き'}を1枚目に渡して、横長で描き直してもらう。引き伸ばしと、人を切る切り抜きはしない")
    a = np.array(im.resize((lay["W"], lay["H"]), Image.LANCZOS) if im.size != (lay["W"], lay["H"]) else im)
    if np.median(np.concatenate([a[:8], a[-8:]]).reshape(-1, 3), 0).min() < 240:
        kit.stop(f"{path.name} の背景が白でない。真っ白な背景で描き直してもらう")
    return a


def solid(img):
    """背景（白）でない所。"""
    m = img.min(-1) < 238
    for _ in range(2):                                       # 小さなごみを消す
        m = m & (np.roll(m, 1, 0) & np.roll(m, -1, 0) | np.roll(m, 1, 1) & np.roll(m, -1, 1))
    return m


def figures(m, lay, guide, name):
    """4人の (向き, 横の中心, 床の行, 1単位の画素, 左端, 右端)。m は人のある所、guide は下敷きの絵。"""
    g, out = solid(guide), []; cx = [v["cx"] for v in lay["views"]]; wide = lay["ppu"] * .06      # これより細い所（細いあほ毛など）は、頭の高さに入れない
    tall = [np.ptp(np.flatnonzero(g[:, max(int(x - lay["ppu"] * .4), 0):int(x + lay["ppu"] * .4)].sum(1) >= wide)) for x in cx]; tall = [lay["top"] * t / max(tall) for t in tall]      # 頭の先がとがって見える向きは、そのぶん低く測れる
    x = np.flatnonzero(m.sum(0) >= 4); run = [r for r in np.split(x, np.flatnonzero(np.diff(x) > 1) + 1) if len(r) > lay["W"] * .05]      # 横にとぎれず続く所 = 1人
    if len(run) > 4:
        kit.stop(f"{name} に人が {len(run)} 人いる。下敷きと同じ4人だけの絵に描き直してもらう")
    cut = [0] + ([int((a[-1] + b[0]) / 2) for a, b in zip(run, run[1:])] if len(run) == 4 else [int((a + b) / 2) for a, b in zip(cx, cx[1:])]) + [lay["W"]]
    for v, l, r, t in zip(lay["views"], cut, cut[1:], tall):
        y = np.flatnonzero(m[:, l:r].sum(1) >= wide)
        if len(y) < lay["H"] * .5:
            raise Unseen(f"止まりました: {name} の {len(out) + 1} 人目が見つからない。白い背景に、下敷きと同じ場所に4人いる絵か確かめる")
        top, low = y[0], y[-1] + 1; ppu = (low - top) / t
        def rows(k, y1, s): return k[np.clip((y1 - (np.arange(98)[::-1] + .5) / 100 * s).astype(int), 0, k.shape[0] - 1)]      # 中心は、首から下の形（1単位100画素にそろえる）を下敷きと重ねて決める
        def body(k, s, c):
            xs = (c + (np.arange(-60, 60) + .5) / 100 * s).astype(int); ok = (xs >= 0) & (xs < k.shape[1]); z = np.zeros((98, 120), bool); z[:, ok] = k[:, xs[ok]]; return z
        G = body(rows(g, lay["H"] - lay["floor"], lay["ppu"]), lay["ppu"], v["cx"]); mine = rows(m, low, ppu); same = lambda s: ((A := body(mine, ppu, v["cx"] + s)) & G).sum() / max((A | G).sum(), 1)
        best = max(range(-120, 121), key=lambda s: same(s) - abs(s) * 1e-4); out.append(dict(deg=v["deg"], cx=v["cx"] + best, floor=int(low), ppu=ppu, l=l, r=r, same=same(best)))
    return out


def outline(m, q):
    """1人ぶんの形を、高さ 1.5・1単位100画素にそろえて切り出す。"""
    z = (np.arange(150)[::-1] + .5) / 100; y = np.clip((q["floor"] - z * q["ppu"]).astype(int), 0, m.shape[0] - 1); c = (q["cx"] + (np.arange(-60, 60) + .5) / 100 * q["ppu"]).astype(int); ok = (c >= q["l"]) & (c < q["r"]); out = np.zeros((150, 120), bool); out[:, ok] = m[y][:, c[ok]]; return out


def grow(m, n):
    """ふちを n 画素ふとらせる。"""
    for _ in range(n):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m


def smooth(who, m):
    """まわりの多数決で、細かい間違いと細すぎる所を消す。"""
    H, W = who.shape; ids = [k for k in np.unique(who) if k >= 0]; votes = np.zeros((len(ids), H, W), np.int16)
    for i, k in enumerate(ids):
        c = np.pad((who == k).astype(np.int32), ((4, 3), (4, 3))).cumsum(0).cumsum(1); votes[i] = (c[7:, 7:] - c[:-7, 7:] - c[7:, :-7] + c[:-7, :-7])[:H, :W]
    return np.where(m & (votes.max(0) > 0), np.array(ids)[votes.argmax(0)], -1)


def chart_parts(img, m, figs, skip=()):
    """色分けの絵を、画素ごとの部品の番号にする。似た色の部品は、体のどこにあるかも使って見分ける。"""
    H, W = m.shape; names = [p for p in CHART if p not in skip]; f = img.astype(np.float32); lum = f.mean(-1); hue = f / np.maximum(lum, 1)[..., None]
    names += ["hair"]; colour = [CHART[p] for p in names[:-1]] + [CHART["hair"] * (.80, .68, .62)]      # 髪の内側は、暗い茶に塗られている
    base = np.array([c / c.mean() for c in colour], np.float32); d = np.linalg.norm(hue[..., None, :] - base, axis=-1); z = np.full((H, W), np.nan); u = np.zeros((H, W)); side, back = np.zeros((2, H, W), bool)
    for q in figs:
        s = np.s_[:, q["l"]:q["r"]]; z[s] = ((q["floor"] - np.arange(H)) / q["ppu"])[:, None]; u[s] = abs(np.arange(q["l"], q["r"]) - q["cx"]) / q["ppu"]; side[s] = q["deg"] == -90; back[s] = q["deg"] == 180
    where = {"face": z > .82, "ear": z > .95, "hair": z > .30, "neck": (z > .88) & (z < 1.10), "body": (z > .40) & (z < 1.25), "hand": (z > .35) & (z < .80) & ((u > .16) | side), "sleeve": (z > .40) & (z < 1.20), "shoe": z < .26, "leg": z < .66, "skirt": z < .80}
    for i, p in enumerate(names):
        d[..., i] += np.where(where.get(p, z > -9), 0, 9)
    d[..., -1] += np.where((z < 1.06) & ~back, 0, 9); near, who = d.min(-1), d.argmin(-1); skin = np.isin(who, [names.index(p) for p in ("face", "ear") if p in names])
    who[~(shrink(m, 3) & ((lum > 105) & (near < .75) | (lum > 72) & (near < .30) & ((z < 1.06) | back) & ~skin))] = -1      # 暗くて色あいの合わない所は線。顔の高さの暗い所は目
    out = np.array([IDS.index(p) for p in names] + [-1])[who]; empty = m & (out < 0)
    for _ in range(40):                                      # 線の所は、となりの部品で埋める
        if not empty.any():
            break
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            n = np.roll(out, (dy, dx), (0, 1)); t = empty & (n >= 0); out[t] = n[t]; empty &= out < 0
    return smooth(out, m)


def model_parts(b, figs, W, H, extras=False):
    """立体を、お手本の人と同じ場所・縮尺で描いた、部品の番号の図。extras=True なら、お手本に描いていない飾りを入れない。"""
    m = kit.mesh(b); out = np.full((H, W), -1)
    if extras: keep = [p != "solid" for p in m["parts"]]; m = dict(parts=[p for p, k in zip(m["parts"], keep) if k], tri=m["tri"][keep])
    for q in figs:
        k = render.part_map(m["parts"], m["tri"], q["deg"], W, H, q["ppu"], H - q["floor"], q["cx"]); s = np.s_[:, q["l"]:q["r"]]; out[s] = k[s]
    return out


def shrink(m, n):
    """ふちを n 画素けずる。"""
    for _ in range(n):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m


def span(who, q, part, z, half=3):
    """高さ z での、部品の左右の端（立体の単位）。無ければ None。"""
    y = int(round(q["floor"] - z * q["ppu"])); rows = who[max(y - half, 0):y + half + 1, q["l"]:q["r"]]; at = lambda p: (rows == IDS.index(p)).sum(0) >= half
    x = np.flatnonzero(at(part))
    if part == "hair" and q["deg"] == -90 and 1.03 < z < 1.16 and len(x):      # 横顔の瞳は、髪に似た色だと髪と読まれる。両わきが顔で、横の房より前（y が -.125 より前）にある所は、髪に数えない
        face = np.pad(at("face"), 5); runs = [r for r in np.split(x, np.flatnonzero(np.diff(x) > 1) + 1) if not (face[r[0]:r[0] + 5].any() and face[r[-1] + 6:r[-1] + 11].any() and (r[0] + r[-1]) / 2 + q["l"] - q["cx"] > .125 * q["ppu"])]; x = np.concatenate(runs) if runs else x
    return ((x[0] + q["l"] - q["cx"]) / q["ppu"], (x[-1] + 1 + q["l"] - q["cx"]) / q["ppu"]) if len(x) > 1 else None


def rise(who, q, part):
    """部品の下の端と上の端の高さ。"""
    n = (who[:, q["l"]:q["r"]] == IDS.index(part)).sum(1); y = np.flatnonzero(n >= 3)
    if len(y): y = max(np.split(y, np.flatnonzero(np.diff(y) > 6) + 1), key=lambda r: n[r].sum())      # 離れた所の小さな間違いは入れない
    return ((q["floor"] - y[-1] - 1) / q["ppu"], (q["floor"] - y[0]) / q["ppu"]) if len(y) > 3 else None


class Sheet:
    """キャラのフォルダのお手本と色分けを読み、立体と同じ単位で比べる。b（立体）を渡さなければ、絵だけを調べる。
    bad は、お手本を描き直す理由。notes は、見て決めてほしい所。"""
    def __init__(self, d, b=None, ref="reference.png", chart="parts.png"):
        c = kit.features(d); png, lay = kit.layout(b or (c["bottom"], c["hair_length"])); self.trousers = (b.choice[0] if b else c["bottom"]) == "trousers"; self.b, self.lay, self.W, self.H = b, lay, lay["W"], lay["H"]; self.bad, self.notes, self.heads, self.raw = [], [], None, None
        guide = np.array(Image.open(png).convert("RGB")); self.guide = solid(guide); self.img = load(d / ref, lay); mask = self.alone = solid(self.img); self.figs = None; self.chart = self.ref = self.at = None
        faint = self.img.min(-1) < np.median(np.concatenate([self.img[:8], self.img[-8:]]).reshape(-1, 3), 0).min() - 6
        for i, v in enumerate(lay["views"]):                     # 白い髪や服でも、うすい影や、目・肌は残る。ほとんど何も無ければ、人がいない
            s = np.s_[:, max(int(v["cx"] - lay["ppu"] * .3), 0):int(v["cx"] + lay["ppu"] * .3)]
            if faint[s].sum() < solid(guide)[s].sum() * .05: self.bad.append(f"{ref} の {i + 1} 人目がいない")
        if not chart or not (d / chart).is_file():
            try:
                if not self.bad: self.figs = figures(mask, lay, guide, ref); self.alike(self.figs, ref)
            except Unseen as e:                                  # 下敷きと同じ場所にいると見て進む
                self.figs = figures(solid(guide), lay, guide, "layout"); self.notes.append(str(e).removeprefix("止まりました: ") + "（髪や服が白いせいなら、そのままでよい）")
            if b and not self.bad: self.mask = mask; self.widen(); mask = self.mask; self.raw = model_parts(b, self.figs, self.W, self.H, bool(c.get("extras")))
            self.mask = mask; return
        self.chart = load(d / chart, lay); m = solid(self.chart); self.ref_figs = figures(m, lay, guide, chart); self.alike(self.ref_figs, chart)
        if (a := d / "ask/2-1_reference.png").is_file() and not kit.same_picture(a, d / "reference.png"): self.bad.append("お手本の絵 reference.png が、色分けの絵を頼んだときの物と違う。prompt.py をもう一度動かして、色分けの絵も描き直す")
        hidden = [p for p, k in (("ear", "ear"), ("solid", "solid")) if c and not str(c.get(k, "")).strip()] + ([] if c else ["solid"])      # 特徴の表で「無い」とした部品は、色分けから探さない
        self.ref = chart_parts(self.chart, m, self.ref_figs, hidden); self.chart_faults()

        # お手本と色分けの人の場所が少しずれていたら、部品の図をお手本の場所へ動かす。白い髪や服は背景と見分けにくいので、輪郭は色分けの絵からも取る
        alone = self.ref_figs; off = []
        try:
            if not self.bad: alone = figures(mask, lay, guide, "reference.png"); self.alike(alone, "reference.png"); self.same_picture(mask, alone, m)
        except SystemExit as e:
            self.notes.append(str(e).removeprefix("止まりました: ") + "（髪や服が白いせいなら、そのままでよい）")
        self.at = np.full_like(self.ref, -1); X = np.arange(self.W); sure = []
        for p, q in zip(alone, self.ref_figs):
            size = p["ppu"] / q["ppu"] - 1; ok = p["same"] > .80 and abs(size) < .016; dx, dy = (p["cx"] - q["cx"], p["floor"] - q["floor"]) if ok else (0, 0); sure.append(ok)
            k = np.roll(np.where((X >= q["l"]) & (X < q["r"]), self.ref, -1), (dy, dx), (0, 1)); self.at = np.where(k >= 0, k, self.at)
            if ok and max(abs(dx), abs(dy)) > 30: self.notes.append(f"お手本と色分けで、{len(sure)} 人目の場所が {max(abs(dx), abs(dy))} 画素ずれている")
            if p["same"] > .80 and not ok: off.append(len(sure))
        if off: self.notes.append(f"お手本と色分けで、{'・'.join(map(str, off))} 人目の大きさが違う。髪や服が白いせいでなければ、床の影を消すか、色分けを描き直す")
        self.mask = mask | (self.at >= 0); both = figures(self.mask, lay, guide, "reference.png"); self.figs = [{**p, "l": q["l"], "r": q["r"]} if ok else q for p, q, ok in zip(alone, both, sure)]
        if not b: return
        self.widen()
        self.raw = model_parts(b, self.figs, self.W, self.H, bool(c.get("extras"))); self.mine = np.array([IDS.index(MERGE.get(p, p)) for p in IDS] + [-1])[self.raw]; self.mine = smooth(self.mine, self.mine >= 0)
        for p in CHART:                                          # 片方にだけある部品
            r, n = (self.ref == IDS.index(p)).sum(), (self.mine == IDS.index(p)).sum()
            if n == 0 and r > 1000: self.notes.append(f"お手本には{PARTS[p][0]}があるが、立体にはない")
            if n > 0 and p in ("body", "sleeve", "skirt", "leg") and r < n / 2: self.notes.append(f"色分けの絵から、{PARTS[p][0]}をほとんど読み取れない。色が決まりと違うなら、色分けを描き直す")

    def overlay(self, path):
        """お手本の絵を、上の段で下敷きの輪郭（青い線）と、下の段で色分けの絵と重ねた図。お手本と色分けの重なりの割合を返す（色分けがなければ None）。2枚を切りかえて見るかわり。"""
        W, H, lay = self.W, self.H, self.lay; top = (self.img * .62 + 255 * .38).astype(np.uint8); chin = []
        for v, q in zip(lay["views"], self.figs):            # 下敷きを、人ごとに、床・背の高さ・左右の中心をそろえて重ねる
            y, x = np.mgrid[0:H, q["l"]:q["r"]]; k = lay["ppu"] / q["ppu"]; gx = ((x - q["cx"]) * k + v["cx"]).round().astype(int); gy = (H - lay["floor"] - (q["floor"] - y) * k).round().astype(int); l = v["cx"] - lay["ppu"] * .5
            z = np.where((gx >= max(l, 0)) & (gx < min(l + lay["ppu"], W)) & (gy >= 0) & (gy < H), self.guide[gy.clip(0, H - 1), gx.clip(0, W - 1)], False); c = int(q["floor"] - .982 * q["ppu"]); s = np.s_[:, q["l"]:q["r"]]
            f = lambda k: np.logical_or.accumulate(k, 1) & np.logical_or.accumulate(k[:, ::-1], 1)[:, ::-1]; z = np.where((y < c), f(z), z); top[s][grow(z, 1) & ~shrink(z, 2)] = (40, 90, 220)      # あごより上は、白目の穴をふさぐ
            # うすい帯の外にあごがあれば、頭身が違う
            x, t = slice(max(int(q["cx"] - .42 * q["ppu"]), 0), int(q["cx"] + .42 * q["ppu"])), round(H / 1024 * 20); top[c - t:c + t, x] = top[c - t:c + t, x] * .8 + np.array((230, 60, 50)) * .2; top[c - 1:c + 1, x] = (230, 60, 50); chin.append((max(int(q["cx"] - .42 * q["ppu"]), 0), c - 26 - int(H * .10), "chin"))
        y0, y1 = int(H * .10), int(H * .90); out, text, same = [top[y0:y1]], [(12, 6, "1  reference, with the outline of the layout in blue. The chin should be inside the pink band"), *chin], None
        if self.ref is not None and self.at is not None:
            a, b = self.alone, self.at >= 0; over = np.full((H, W, 3), 255, np.uint8); over[a & b] = (214, 214, 214); red, blue = a & ~grow(b, 2), b & ~grow(a, 2); over[red] = (224, 72, 60); over[blue] = (70, 120, 220); same = 1 - (red | blue).sum() / max((a | b).sum(), 1)
            out.append(over[y0:y1]); text.append((12, y1 - y0 + 6, "2  red: only in the reference / blue: only in the colour chart"))
        kit.save(kit.label(kit.column(out, 255), text), path); return same

    def widen(self):
        """長い房などで、立体がとなりの人の場所へはみ出すときだけ、4人のあいだを広げて並べ直す。大きさは変えない。"""
        T = kit.mesh(self.b)["tri"].reshape(-1, 3); X = [T @ render.camera(q["deg"])[0] * q["ppu"] for q in self.figs]
        if all(q["cx"] + x.min() >= q["l"] and q["cx"] + x.max() <= q["r"] for q, x in zip(self.figs, X)): return
        two = self.figs, (self.ref_figs if self.ref is not None else self.figs); at, move = 0, []
        for i, x in enumerate(X):
            c = self.figs[i]["cx"]; left = int(np.ceil(max(8 - x.min(), *(c - g[i]["l"] for g in two)))); right = int(np.ceil(max(8 + x.max(), *(g[i]["r"] - c for g in two)))); move.append((at, at + left - int(np.floor(c)), at + left + right)); at += left + right
        def spread(a, figs, empty):
            if a is None: return None
            z = np.full((a.shape[0], at, *a.shape[2:]), empty, a.dtype)
            for q, (_, d, _) in zip(figs, move): z[:, q["l"] + d:q["r"] + d] = a[:, q["l"]:q["r"]]
            return z
        self.img, self.mask, self.at = spread(self.img, two[0], 255), spread(self.mask, two[0], False), spread(self.at, two[0], -1); self.chart, self.ref = spread(self.chart, two[1], 255), spread(self.ref, two[1], -1); self.W = at
        self.figs, new = ([{**q, "cx": q["cx"] + d, "l": l, "r": r} for q, (l, d, r) in zip(g, move)] for g in two)
        if self.ref is not None: self.ref_figs = new

    def same_picture(self, mask, alone, m):
        """お手本と色分けが、同じ絵から作った組か。白い服のお手本は、形が欠けて見えるだけで、はみ出さない。"""
        A, B = [outline(mask, q) for q in alone], [outline(m, q) for q in self.ref_figs]; out, lack = (np.mean([(x & ~grow(y, 3)).sum() / max(z.sum(), 1) for x, y, z in zip(X, Y, B)]) for X, Y in ((A, B), (B, A)))
        if out > .045 or out > .012 and lack > .05: self.bad.append("色分けの絵 parts.png の形が、いまのお手本 reference.png と違う。お手本を描き直す前の古い絵なら、色分けの絵も描き直す")

    def alike(self, figs, name):
        """体の形が、下敷きと大きく違わないか。"""
        if (s := min(q["same"] for q in figs)) < .65: self.notes.append(f"{name} の首から下の形が、下敷きと大きく違う（重なり {s * 100:.0f}%）。白い服や長い服のせいでなければ、頭身か向きが違うので描き直す")

    def chart_faults(self):
        """色分けの絵から分かる、お手本の使えない所。"""
        F = self.ref_figs[0]; seen = []
        if s := rise(self.ref, F, "face"):
            self.heads = self.lay["top"] / (self.lay["top"] - s[0])
            if not 2.65 <= self.heads <= 3.12: self.bad.append(f"お手本が約2.9頭身でない（約{self.heads:.1f}頭身）")
        for q in self.ref_figs:                              # 顔の見える広さと、顔のある側から、4人の向きを調べる
            y = (q["floor"] - np.arange(self.H)) / q["ppu"]; x = np.nonzero((self.ref[:, q["l"]:q["r"]] == IDS.index("face")) & ((y > 1) & (y < 1.3))[:, None])[1]; seen.append((len(x) / q["ppu"] ** 2, (x.mean() + q["l"] - q["cx"]) / q["ppu"] if len(x) > 20 else 0))
        for i, (ok, want) in enumerate(((seen[0][0] > .02 and abs(seen[0][1]) < .045, "正面"), (seen[1][0] > .012 and .025 < seen[1][1] < .13, "右前（顔が画面の右寄り）"), (seen[2][1] > .08, "右（顔が画面の右端）"), (seen[3][0] < .008, "後ろ（顔が見えない）"))):
            if not ok: self.bad.append(f"{i + 1} 人目が、{'左を向いている。正しくは' if i in (1, 2) and seen[i][1] < -.025 else '正しい向きでない。正しくは'}{want}")
        if max((s[1] - s[0] if (s := span(self.ref, F, "body", z)) else 0) for z in (.85, .80, .75)) < .19: self.notes.append("正面の胴の青い所が細すぎる。上着の前や、上着のあいだに見える服が、袖やスカートの色で塗られていれば、色分けを描き直す（胴は、前を開けた上着も中の服も、全部同じ青）")
        if (s := rise(self.ref, F, "shoe")) and s[0] > .015: self.bad.append("床に、影か文字がある")

    def table(self, who):
        """寸法の一覧。{(部品, 測る所, 高さ): 値}"""
        f = {q["deg"]: q for q in (self.ref_figs if who is self.ref else self.figs)}; F, R, B = f[0], f[-90], f[180]; t = {}
        for part, zs in LEVELS.items():
            end = [r for k in (self.ref, self.mine) if (r := rise(k, F, part))]
            for z in zs:
                if any(abs(z - e) < .015 for r in end for e in r): continue      # 部品の境目ぎりぎりの高さは、測っても当てにならない
                if s := span(who, F, part, z): t[(part, "right_x", z)], t[(part, "left_x", z)] = s      # 正面: 画面の左が本人の右（x がマイナス）
                if s := span(who, R, part, z): t[(part, "front_y", z)], t[(part, "back_y", z)] = -s[1], -s[0]      # 本人の右から: 画面の右が前（y がマイナス）
        for p in ("hair", "face", "body", "skirt", "shoe"):
            if s := rise(who, F, p): t[(p, "low_z", 0)], t[(p, "top_z", 0)] = s
        if s := rise(who, B, "hair"): t[("hair", "back_low_z", 0)] = s[0]
        return t

    def eyes(self):
        """正面の目（まつ毛と瞳）の範囲。(お手本の [右, 左], 立体の [右, 左])。1つは (x の小さいほう, 大きいほう, z の下, 上)"""
        q = self.figs[0]; x = (np.arange(q["l"], q["r"]) - q["cx"]) / q["ppu"]; z = (q["floor"] - np.arange(self.H)) / q["ppu"]; lum = self.img.astype(float).mean(-1); skin = shrink(self.at == IDS.index("face"), 3); dark = skin & (lum < np.median(lum[skin]) * .68 if skin.any() else False); own = np.isin(self.raw, [IDS.index("iris"), IDS.index("lash")]); out = []
        for k in (dark, own):
            two = []
            for s in (-1, 1):
                m = k[:, q["l"]:q["r"]] & ((x * s > .02) & (x * s < .20))[None] & ((z > 1.05) & (z < 1.21))[:, None]; m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0); ys, xs = np.nonzero(m)
                two.append((np.quantile(x[xs], .01), np.quantile(x[xs], .99), np.quantile(z[ys], .01), np.quantile(z[ys], .99)) if len(xs) > 30 else None)
            out.append(two)
        return out

    def colours(self):
        """お手本の部品ごとの、明るい面と暗い面の色番号。模様の色は入らないように、いちばん多い色あいから取る。"""
        out = {}
        for p in CHART:
            m = shrink((self.at == IDS.index(p)) & self.mask, 4); c = self.img[m].astype(float)
            if len(c) < 60: continue
            mid = np.median(c, 0); k = c[c.mean(1) > mid.mean() * (.75 if p == "face" else .4)]; k = k[np.linalg.norm(k / np.maximum(k.mean(1), 1)[:, None] - mid / max(mid.mean(), 1), axis=1) < .25]; c = k if len(k) >= 20 else c; l = c.mean(1); a, z = np.quantile(l, (.75, .15)); hexa = lambda v: "".join(f"{int(round(x)):02x}" for x in v)
            out[p] = hexa(np.median(c[l >= a], 0)), hexa(np.median(c[l <= z], 0))
        return out

    def crop(self, m):
        """並べる図に入れる、上と下の端。飾りが高いときは、上を広げる。"""
        return max(0, min(int(self.H * .10), *(int(q["floor"] - np.asarray(m["tri"])[..., 2].max() * q["ppu"]) - 36 for q in self.figs))), int(self.H * .90)

    def compare(self, m, path, parts=False):
        """上の段にお手本（parts=True なら、その色分けの絵）、中の段に立体、下の段に重ねた形を並べた図。重なりの割合を返す。"""
        W, H = self.W, self.H; low = np.full((H, W, 3), 255, np.uint8); mine = self.raw >= 0; mask = self.mask
        jobs = [{**m, "size": (W, H), "ppu": q["ppu"], "floor": H - q["floor"], "cx": q["cx"], "deg": q["deg"], "bg": 255, "ss": 2, "lines": parts} for q in self.figs]
        for q, x in zip(self.figs, render.run(render.draw, jobs)):
            s = np.s_[:, q["l"]:q["r"]]; low[s] = x[s]
        fill = mask.copy()                                   # 白いえりなど、体の中の白い所は背景ではない
        for q in self.figs:
            s = np.s_[:, q["l"]:q["r"]]; k = mask[s]; fill[s] |= np.logical_or.accumulate(k, 1) & np.logical_or.accumulate(k[:, ::-1], 1)[:, ::-1] & np.logical_or.accumulate(k, 0) & np.logical_or.accumulate(k[::-1], 0)[::-1] & mine[s]
        over = np.full((H, W, 3), 255, np.uint8); over[fill & mine] = (214, 214, 214); over[fill & ~mine] = (224, 72, 60); over[mine & ~fill] = (70, 120, 220)
        y0, y1 = self.crop(m); top = self.chart if parts and self.chart is not None else self.img; h = y1 - y0
        kit.save(kit.label(kit.column([x[y0:y1] for x in (top, low, over)], 255), [(12, 6, "reference"), (12, h + 6, "model"), (12, 2 * h + 6, "red: only in reference / blue: only in model")]), path)
        return (fill & mine).sum() / (fill | mine).sum()

    def show(self, m, tint, path):
        """使う人に見せる図。上の段にお手本の絵、下の段に、部品ごとの仮の色を付けた立体。"""
        W, H = self.W, self.H; low = np.full((H, W, 3), 255, np.uint8)
        jobs = [{**m, "size": (W, H), "ppu": q["ppu"], "floor": H - q["floor"], "cx": q["cx"], "deg": q["deg"], "bg": 255, "ss": 2, "tint": tint} for q in self.figs]
        for q, x in zip(self.figs, render.run(render.draw, jobs)):
            s = np.s_[:, q["l"]:q["r"]]; low[s] = x[s]
        y0, y1 = self.crop(m); kit.save(kit.label(kit.column([self.img[y0:y1], low[y0:y1]], 255), [(12, 6, "1  drawing by the image AI"), (12, y1 - y0 + 6, "2  3D shape so far (temporary colours)")]), path)

    def close_up(self, m, path, k=900):
        """頭を拡大し、shape.py と同じ座標の目盛りを付けた図。上の段が正面（横 x、縦 z）、下の段が本人の右から（横 y、縦 z）。左から お手本、色分け、立体。"""
        hair = m["tri"][[p == "hair" for p in m["parts"]]].reshape(-1, 3); z0, z1, half = .90, 1.54, .38
        if self.b.tails or self.b.choice[1] == "long": z0 = max(.40, min(z0, np.floor(hair[:, 2].min() * 20 - .5) / 20)); half = max(half, np.ceil(np.abs(hair[:, :2]).max() * 20 + .5) / 20); k = 700      # 結んだ髪や長い髪の先まで入れる
        w, h = round(half * 2 * k), round((z1 - z0) * k); rows, text = [], []
        def cut(img, q):                                     # お手本から頭の所を切り出して拡大する
            x, y = q["cx"] - q["l"], q["floor"]; s = q["ppu"]; return np.array(Image.fromarray(img[:, q["l"]:q["r"]]).transform((w, h), Image.EXTENT, (x - half * s, y - z1 * s, x + half * s, y - z0 * s), Image.BICUBIC, fillcolor=(255, 255, 255)))
        for i, r in ((0, 0), (2, 1)):
            a = render.draw({**m, "size": (w, h), "ppu": k, "floor": -round(z0 * k), "deg": self.figs[i]["deg"], "bg": 255, "ss": 2, "lines": True}); im = [cut(self.img, self.figs[i])] + ([cut(self.chart, self.ref_figs[i])] if self.chart is not None else []) + [a]
            for c, x in enumerate(im):
                x = im[c] = x.astype(float)
                for v in range(-int(half * 20 - .1), int(half * 20 - .1) + 1):
                    p = round((half + v * .05) * k); x[:, p - (v == 0):p + 1 + (v == 0)] = x[:, p - (v == 0):p + 1 + (v == 0)] * .55 + np.array([70, 110, 200]) * .45
                    if v % 2 == 0: text.append((c * (w + 8) + p, r * (h + 8) + h - 12, f"{(v if i == 0 else -v) * .05:+.1f}"))
                for v in range(int(z0 * 20 + .1) + 1, 31):
                    p = round((z1 - v * .05) * k); x[p:p + 1] = x[p:p + 1] * .55 + np.array([70, 110, 200]) * .45; text.append((c * (w + 8) + 20, r * (h + 8) + p, f"{v * .05:.2f}"))
            rows.append(kit.row([x.astype(np.uint8) for x in im], 8))
        kit.save(kit.label(kit.column([rows[0], np.full((8, rows[0].shape[1], 3), 236, np.uint8), rows[1]]), text, 16, (30, 60, 150), centre=True), path)
