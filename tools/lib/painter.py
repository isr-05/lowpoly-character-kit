"""立体の上の位置から色を決めて、色画像（256×256）に描く部品。characters/名前/paint.py の paint(p) から使う。

位置は shape.py と同じ座標で書く。描く順に上へ重なる。無い部品への指示は飛ばす。
side を付けると、その向きの面にだけ描く: front 前 / back 後ろ / left 本人の左 / right 本人の右 / top 上 / bottom 下
"""
import pathlib, sys
import numpy as np
from body import PARTS, flip
from render import rgb
import unwrap

SS = 4
# 面の向きによる明るさの差: (上下, 左右と前後, 面ごとのばらつき)。面の折れ目が見えるようにする
FACET = {"hair": (.20, .09, .10), "hairin": (0, 0, 0), "body": (.20, .15, .04), "sleeve": (.17, .13, .05), "skirt": (.04, .04, .03), "hips": (.06, .08, .02), "leg": (.04, .06, .02),
         "shoe": (.12, .05, .03), "hand": (.05, .04, .025), "neck": (0, .04, 0), "ear": (.04, .03, .02), "solid": (.14, .09, .04)}
WARM = np.array([.62, 1.02, 1.30])      # 暖かい色は、暗くするとき赤みを残す。黒を混ぜるだけだと、肌や白い服が灰色ににごる
SIDES = {"front": (1, -1), "back": (1, 1), "left": (0, 1), "right": (0, -1), "top": (2, 1), "bottom": (2, -1)}
OWN = ("hair", "face", "iris")          # 左右で色画像の同じ場所を使わない部品


class Paint:
    def __init__(self, b, face, pos):
        self.b, self.i, self.pos = b, face, pos; self.x, self.y, self.z = pos.T
        self.part = np.array([p for p, _ in b.tris])[face]; N = b.normals(); self.N = N; self.n = N[face]
        self.mid = np.array([sum(b.pos[v] for v in t) / 3 for _, t in b.tris]); self.c = np.full((len(face), 3), np.nan)
        self.facet = {**FACET, **({"leg": (.06, .13, .03)} if self.has("hips") else {})}; self.gain = np.ones(len(face)); self.notes = []

    # ---- 描く所を選ぶ
    def on(self, part, side=None):
        """部品と向きで選ぶ。部品は空白で並べてよい。"""
        for q in part.split():
            if q not in PARTS:
                raise ValueError(f"知らない部品の名前: {q}。使える名前: {', '.join(PARTS)}")
        m = np.isin(self.part, part.split())
        if side:
            if side not in SIDES:
                raise ValueError(f"side は {'・'.join(SIDES)} のどれか（いまは {side}）")
            a, s = SIDES[side]; m &= (self.n[:, a] * s > .3) & ((a > 0) | (self.x * s > 0))      # 左右は、体のその側だけ。反対の脚の内側などは選ばない
        return m

    def put(self, m, color, part):
        """選んだ所に色を置く。1点も当たらなかった行は、あとで知らせる。"""
        self.c[m] = rgb(color); f = sys._getframe(1); name = f.f_code.co_name
        while f and pathlib.Path(f.f_code.co_filename).name != "paint.py": f = f.f_back
        self.notes.append((bool(m.any()) or not any(self.has(q) for q in part.split()), f"{f.f_lineno if f else '?'} 行目の {name}（{part}）"))

    def has(self, part):
        """その部品があるか。"""
        return any(p == part for p, _ in self.b.tris)

    def flat(self, side):
        """side の向きから見た、横と縦の位置。"""
        return (self.y, self.z) if side in ("left", "right") else (self.x, self.y) if side in ("top", "bottom") else (self.x, self.z)

    # ---- 塗る
    def fill(self, part, color, side=None):
        """部品をひと色で塗る。"""
        self.put(self.on(part, side), color, part)

    def band(self, part, z0, z1, color, side=None):
        """高さ z0 から z1 までを塗る。靴下、すその線、靴底など。"""
        self.put(self.on(part, side) & (self.z >= z0) & (self.z <= z1), color, part)

    def arm(self, t0, t1, color, only=None):
        """腕を、肩 0 から手首 1 までの割合で塗る。半袖なら、袖の終わりから 1 までを肌の色にする。only に "left" か "right" で片方だけ。"""
        q = [v for v in self.b.pos if self.b.part_of[v] == "hand"]
        if not self.has("sleeve"):
            return
        if not q:
            raise ValueError("arm は手（hand）の位置から腕の長さを測る。手の面がないので使えない。band か poly で塗る")
        w = np.array([self.b.pos[v] for v in q if self.b.pos[v][0] > 0]); e = w[np.argsort(-w[:, 2])[:4]].mean(0)
        s = [self.b.pos[v] for p, t in self.b.tris if p == "sleeve" for v in t if self.b.part_of[v] == "body" and self.b.pos[v][0] > 0]
        s = np.mean(s, 0) if s else np.array([.13, 0, .84]); d = e - s; at = np.stack([abs(self.x), self.y, self.z], -1); t = (at - s) @ d / (d @ d)
        t0, t1 = -9 if t0 <= 0 else t0, 9 if t1 >= 1 else t1      # 端は、はみ出した所まで塗る
        self.put(self.on("sleeve") & (t >= t0) & (t <= t1) & self.half(only), color, "sleeve")

    def half(self, only):
        """体の片側。None なら両方。"""
        if only not in (None, "left", "right"):
            raise ValueError(f"only は left（本人の左）か right（本人の右）。いまは {only}")
        return np.ones(len(self.x), bool) if only is None else self.x > 0 if only == "left" else self.x < 0

    def poly(self, part, points, color, side="front", mirror=False):
        """多角形に塗る。points は (横, 縦) の並び。前と後ろなら (x, z)、左右なら (y, z)。mirror=True で左右の両方に描く。"""
        if mirror and side in ("left", "right"):
            return [self.poly(part, points, color, s) for s in ("left", "right")]
        u, v = self.flat(side); P = np.array(points, float); m = np.zeros(len(u), bool)
        for u in ((u, -u) if mirror else (u,)):
            k = np.zeros(len(u), bool); j = len(P) - 1
            for i in range(len(P)):
                (xi, yi), (xj, yj) = P[i], P[j]
                if yi != yj:
                    k ^= ((yi > v) != (yj > v)) & (u < (xj - xi) * (v - yi) / (yj - yi) + xi)
                j = i
            m |= k
        self.put(self.on(part, side) & m, color, part)

    def dots(self, part, points, r, color, side="front", mirror=False):
        """丸を描く。ボタン、水玉など。"""
        if mirror and side in ("left", "right"):
            return [self.dots(part, points, r, color, s) for s in ("left", "right")]
        u, v = self.flat(side); m = np.zeros(len(u), bool)
        for a, b in points:
            m |= (u - a) ** 2 + (v - b) ** 2 < r * r
            if mirror:
                m |= (u + a) ** 2 + (v - b) ** 2 < r * r
        self.put(self.on(part, side) & m, color, part)

    def line(self, part, points, width, color, side="front", mirror=False):
        """折れ線を描く。width は太さ。0.006 より細いと、色画像ではかすれる。"""
        if mirror and side in ("left", "right"):
            return [self.line(part, points, width, color, s) for s in ("left", "right")]
        u, v = self.flat(side); q = np.stack([u, v], -1); P = np.array(points, float); d = np.full(len(u), 9.)
        for a, b in zip(P[:-1], P[1:]):
            e = b - a
            for s in ((1, 1), (-1, 1)) if mirror else ((1, 1),):
                r = q * s - a; t = np.clip(r @ e / max(e @ e, 1e-12), 0, 1); d = np.minimum(d, np.linalg.norm(r - t[:, None] * e, axis=1))
        self.put(self.on(part, side) & (d < width / 2), color, part)

    def sector(self, part, ranges, color, only=None):
        """体のまわりの角度で、面ごとに塗り分ける。0 が正面、90 が真横、180 が真後ろ。スカートのひだの明暗など。"""
        a = np.degrees(np.arctan2(abs(self.mid[:, 0]), -self.mid[:, 1]))[self.i]; m = np.zeros(len(a), bool)
        for lo, hi in ranges:
            m |= (a >= lo) & (a <= hi)
        self.put(self.on(part) & m & self.half(only), color, part)

    def fade(self, part, table):
        """面の高さで明るさを変える。table は (高さ, 倍率) の並び。髪を毛先へ向けて暗くするときなど。"""
        z, k = zip(*sorted(table)); m = self.on(part); self.gain[m] *= np.interp(self.mid[self.i[m], 2], z, k)

    def shine(self, color, wedges, y0=.05):
        """髪のつや。wedges は (頭のまわりの角度, 幅の角度, 上の端の高さ, 長さ)。角度は 0 が正面、プラスが本人の左。上は短く、下は長くとがる。"""
        s = np.degrees(np.arctan2(self.x, -(self.y - y0))); m = np.zeros(len(s), bool)
        for at, w, top, long in wedges:
            d = (s - at + 180) % 360 - 180; t = (top - self.z) / long; m |= abs(d - t * 1.5) < w / 2 * np.where(t > 0, 1 - t, 1 + t / .30)
        self.put(self.on("hair") & m, color, "hair")

    # ---- 顔
    def box(self, part, left):
        """片側の板の範囲 (x の小さいほう, 大きいほう, z の下, 上)。"""
        q = np.array([self.b.pos[v] for p, t in self.b.tris if p == part for v in t if (self.b.pos[v][0] > 0) == left]).reshape(-1, 3)
        return (q[:, 0].min(), q[:, 0].max(), q[:, 2].min(), q[:, 2].max()) if len(q) else None

    def eyes(self, white, iris, pupil=None, light="fffaf4", glow=None, shade=None, round=0.):
        """目を描く。位置は、shape.py の瞳の板に合わせて自動で決まる。
        iris は上から下への色 [(ここより上, 色), …]。高さは板の下を 0、上を 1 とする。pupil 瞳孔、light 光、glow 下の小さい光、shade 白目に落ちるまぶたの影
        round は瞳の丸み。0 で板の形のまま、1 で楕円（外側は白目の色になる）。"""
        if not iris or min(t[0] for t in iris) > 0: raise ValueError("iris の並びの最後の高さは 0 にする（瞳のいちばん下まで塗る）")
        self.fill("eyewhite", white)
        for left in (True, False):
            half = self.x > 0 if left else self.x < 0
            if (w := self.box("eyewhite", left)) and shade:
                self.c[self.on("eyewhite") & half & (self.z > w[2] + (w[3] - w[2]) * .69)] = rgb(shade)
            q = self.box("iris", left)
            if not q:
                continue
            m = self.on("iris") & half; u, v = (self.x - q[0]) / (q[1] - q[0]), (self.z - q[2]) / (q[3] - q[2])      # u は画面の左から右
            for lo, col in sorted(iris, key=lambda t: t[0]):
                self.c[m & (v >= lo - (9 if lo <= 0 else 0))] = rgb(col)
            if pupil:
                self.c[m & (((u - .5) / .15) ** 4 + ((v - .53) / .28) ** 4 < 1)] = rgb(pupil)
            if glow:
                self.c[m & (abs(u - .71) < .065) & (abs(v - .25) < .06)] = rgb(glow)
            if light:
                self.c[m & (abs(u - .28) < .10) & (abs(v - .71) < .105)] = rgb(light)
            if round > 0:
                k = 2 + (1 - round) * 10; m &= np.abs((u - .5) * 2) ** k + np.abs((v - .5) * 2) ** k > 1; self.c[m] = rgb(white)
                if w and shade: self.c[m & (self.z > w[2] + (w[3] - w[2]) * .69)] = rgb(shade)

    def crease(self, color, gap=.010):
        """まつ毛の少し上に引く、まぶたの線。"""
        for left in (True, False):
            q = np.array([self.b.pos[v] for p, t in self.b.tris if p == "lash" for v in t if (self.b.pos[v][0] > 0) == left])
            if not len(q):
                continue
            s = 1 if left else -1; q = q[np.argsort(q[:, 0] * s)]; a = q[:, 0] * s; lo, hi = a.min(), a.max(); xs = np.linspace(lo, hi, 9); top = [q[abs(a - x) <= (hi - lo) / 6][:, 2].max() if (abs(a - x) <= (hi - lo) / 6).any() else np.nan for x in xs]
            ok = ~np.isnan(top); u = self.x * s; t = (u - lo) / (hi - lo); m = self.on("face") & (t > .12) & (t < .72)
            self.c[m & (abs(self.z - np.interp(u, xs[ok], np.array(top)[ok]) - gap) < .0026)] = rgb(color)

    def blush(self, color, style="lines", down=.021, size=1.):
        """ほおの赤み。style は "lines"（斜めの線3本）か "oval"（楕円）。位置は、白目の下に自動で決まる。"""
        for left in (True, False):
            q = self.box("eyewhite", left) or self.box("iris", left)
            if not q:
                continue
            s = 1 if left else -1; a = self.x * s; cx = (abs(q[0]) + abs(q[1])) / 2 + .008; cz = q[2] - down; m = self.on("face") & (a > 0)
            if style == "oval":
                m &= ((a - cx) / (.030 * size)) ** 2 + ((self.z - cz) / (.014 * size)) ** 2 < 1
            else:
                f = (a - cx - (self.z - cz) * .55) / (.027 * size); m &= (abs(f) < 1) & (abs(self.z - cz) < .0105 * size) & (((f + 1) * 1.5) % 1 < .52)
            self.c[m] = rgb(color)

    def hair_shadow(self, color, drop=.017):
        """前髪のすぐ下に落ちる影を、顔に描く。前髪の形から自動で決まる。"""
        m = np.flatnonzero(self.on("face") & (self.n[:, 1] < -.2)); x, z = self.x[m] / .985, self.z[m] + drop; hit = np.zeros(len(m), bool)
        for i, (p, t) in enumerate(self.b.tris):
            q = np.array([self.b.pos[v] for v in t])
            if p != "hair" or q[:, 1].mean() > -.10 or self.N[i, 1] > -.2:
                continue
            a, b, c = q[:, [0, 2]]; s = lambda p, r: (r[0] - p[0]) * (z - p[1]) - (r[1] - p[1]) * (x - p[0]); d = s(a, b), s(b, c), s(c, a)
            hit |= (np.min(d, 0) >= 0) | (np.max(d, 0) <= 0)
        self.c[m[hit]] = rgb(color)

    def inner_ear(self, color):
        """耳の内側を、ひと回り小さく塗る。"""
        for left in (True, False):
            q = self.box("ear", left)
            if q:
                m = self.on("ear") & (self.x > 0 if left else self.x < 0); u = (abs(self.x) - min(abs(q[0]), abs(q[1]))) / (q[1] - q[0]); v = (self.z - q[2]) / (q[3] - q[2])
                self.c[m & (abs(u - .48) < .30) & (abs(v - .56) < .30)] = rgb(color)

    # ---- 仕上げ
    def tone(self):
        """面の向きごとの明るさを掛ける。"""
        t = np.ones(len(self.part)); n = self.n.copy(); n[(self.mid[self.i, 0] < 0) & ~np.isin(self.part, OWN), 0] *= -1; n = np.round(n, 2)      # 左右の写しの面は、同じ明るさにする
        r = np.sin(n @ np.array([12.99, 78.23, 37.72])) * 437.585; r = (r - np.floor(r)) * 2 - 1
        for p, (ud, lr, rnd) in self.facet.items():
            m = self.part == p; t[m] = 1 + ud * n[m, 2] + lr * (-n[m, 0] * .7 - n[m, 1] * .5) + rnd * r[m]
        t[(self.part == "face") & (self.n[:, 2] < -.6)] = .84; t[(self.part == "leg") & (self.n[:, 0] * self.x < 0) & (abs(self.n[:, 0]) > .5)] *= .90      # あごの底と、脚の内側は暗く
        t *= self.gain; lift = np.zeros(len(t))
        for p in np.unique(self.part):           # 明るい色の部品は、全体を少し下げて、明るい面どうしの差が消えないようにする
            m = self.part == p; room = 255 / max(np.median(self.c[m], 0).max(), 1); hi = np.quantile(t[m], .95); t[m] *= min(1, room / hi) ** .75
            lift[m] = max(0, 70 - np.median(self.c[m].mean(1)))      # 黒に近い色は、掛けるだけでは差が見えないので、足し引きもする
        c = self.c; warm = np.clip(.15 + (c[:, 0] - c[:, 2]) / np.maximum(c.max(1), 1) * 6, 0, 1)[:, None]; g = t[:, None] * np.ones(3); m = t < 1; g[m] = 1 - (1 - t[m])[:, None] * (1 + (WARM - 1) * warm[m])
        c = np.maximum(c * g + ((t - 1) * lift)[:, None], 0); over = np.maximum(c.max(1) / 255, 1)[:, None]; c = c / over
        return np.clip(c + (255 - c) * np.minimum((over - 1) * 1.5, 1), 0, 255)      # それでも明るすぎる所は、白へ寄せる


def paint(b, fn, log=print):
    """fn(p) で色を置き、(面ごとの画素の位置, 色画像) を返す。"""
    where = {frozenset(t): i for i, (_, t) in enumerate(b.tris)}; pair = {}
    for i, (p, t) in enumerate(b.tris):
        j = where.get(frozenset(flip(v) for v in t))
        if p not in OWN and j not in (None, i) and sum(b.pos[v][0] for v in t) < 0 and b.tris[j][0] == p:
            pair[i] = j
    g = [(a, c, 1 - a - c) for a in np.linspace(.004, .992, 60) for c in np.linspace(.004, .992, 60) if a + c < .996]; G = np.array(g)      # 左右で同じ色になる面を調べる
    P, F = [], []
    for r, l in pair.items():
        q = np.array([b.pos[v] for v in b.tris[r][1]]); m = np.array([b.pos[flip(v)] for v in b.tris[r][1]])
        if np.abs(q * (-1, 1, 1) - m).max() < 1e-6:
            P += [G @ q, G @ m]; F += [np.full(len(G), r), np.full(len(G), l)]
    share = {}; first = None
    if P:
        first = Paint(b, np.concatenate(F), np.concatenate(P)); fn(first); c = np.nan_to_num(first.c * first.gain[:, None], nan=-1).reshape(-1, 2, len(G), 3); F = np.array(F)[:, 0].reshape(-1, 2)
        share = {int(r): int(l) for (r, l), same in zip(F, np.abs(c[:, 0] - c[:, 1]).max((1, 2)) < 1) if same}
    uv, n, k = unwrap.layout(b, share); S = unwrap.SIZE; pos, face, at = [], [], []
    for i, (_, t) in enumerate(b.tris):
        if i in share:
            continue
        q = uv[i] * SS; x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 2, 0); x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, S * SS - 1); gy, gx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        d = (q[1, 1] - q[2, 1]) * (q[0, 0] - q[2, 0]) + (q[2, 0] - q[1, 0]) * (q[0, 1] - q[2, 1]); X, Y = gx + .5, gy + .5
        a = ((q[1, 1] - q[2, 1]) * (X - q[2, 0]) + (q[2, 0] - q[1, 0]) * (Y - q[2, 1])) / d; c = ((q[2, 1] - q[0, 1]) * (X - q[2, 0]) + (q[0, 0] - q[2, 0]) * (Y - q[2, 1])) / d; L = np.stack([a, c, 1 - a - c], -1)
        m = L.min(-1) >= -.004; pos.append(L[m] @ np.array([b.pos[v] for v in t])); face.append(np.full(m.sum(), i)); at.append(gy[m] * S * SS + gx[m])
    pos, face, at = map(np.concatenate, (pos, face, at)); p = Paint(b, face, pos); fn(p)
    if bare := sorted({PARTS[q][0] for q in p.part[np.isnan(p.c).any(1)]}):
        raise ValueError(f"色を置いていない所がある部品: {'、'.join(bare)}。paint.py で、はじめに p.fill(部品, 色) を書く")
    big = np.zeros((S * SS * S * SS, 3)); on = np.zeros(S * SS * S * SS, bool); big[at] = p.tone(); on[at] = True
    c = big.reshape(S, SS, S, SS, 3).sum((1, 3)); w = on.reshape(S, SS, S, SS).sum((1, 3)); ok = w > 0; img = np.zeros((S, S, 3)); img[ok] = c[ok] / w[ok][:, None]
    for _ in range(6):                        # 島の外へ色をのばす。縮んで表示されたとき、すき間の色がにじまないように
        s, n_ = np.zeros_like(img), np.zeros(ok.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m = np.roll(ok, (dy, dx), (0, 1)); s += np.roll(img, (dy, dx), (0, 1)) * m[..., None]; n_ += m
        new = ~ok & (n_ > 0); img[new] = s[new] / n_[new][:, None]; ok = ok | new
    img[~ok] = img[ok].mean(0)
    log(f"色画像 {S}×{S}: 面のまとまり {n}、左右でいっしょに使う面 {len(share)}")
    if miss := [s for i, (hit, s) in enumerate(p.notes) if not hit and not (first and first.notes[i][0])]: log("注意: paint.py に、立体のどこにも当たらない命令がある（位置か side を確かめる）: " + "、".join(dict.fromkeys(miss)))
    return uv, np.clip(np.round(img), 0, 255).astype(np.uint8)
