"""形とお手本を調べる。

python tools/check.py 名前           色を塗る前の形を調べて、お手本と並べる
python tools/check.py 名前 --sheet   お手本の絵だけを調べる（形を作る前に使う）
python tools/check.py 名前 --sheet reference_1.png   名前を決める前の候補の絵を調べる（parts_1.png も同じ）
python tools/check.py 名前 --all     寸法を全部出す
画面に出る物: 部品ごとのポリゴン数、突き抜けた所、お手本の頭身、お手本との寸法の差、お手本の色番号
characters/名前/ にできる物:
  shape.png          部品の色分けと面の線。左から 正面・本人の右前・本人の右・後ろ・本人の左
  shape_show.png     使う人に見せる図。上の段がお手本の絵、下の段が仮の色を付けた立体（お手本がなければ、元の絵と立体）
  shape_compare.png  上の段がお手本の色分けの絵、中の段が立体、下の段が重ねた形（お手本があるとき）
  shape_face.png     頭を拡大して、shape.py と同じ座標の目盛りを付けた図。左から お手本、色分け、立体（お手本があるとき）
  shape_inside.png   内側が見える所を赤く塗った図。上の段は水平、下の段は見下ろし
  sheet_compare.png  お手本の絵に、上の段は下敷きの輪郭を、下の段は色分けの絵を重ねた図（--sheet のとき）
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "lib"))
import kit

# 立っている姿で、突き抜けてはいけない組。首・腰・足首は、わざと中へ入れてあるので調べない。脚と靴は、左右どうしだけを調べる
APART = ((("hair",), ("body", "sleeve", "hand", "face", "skirt", "hips", "leg")), (("eyewhite", "iris", "lash", "brow", "mouth"), ("face",)), (("sleeve", "hand"), ("hair", "face", "ear", "skirt", "hips", "leg")),
         (("sleeve",), ("body",)), (("hand",), ("body",)), (("skirt",), ("leg", "shoe")), (("leg", "shoe"), ("leg", "shoe")))


def crossing(b):
    """突き抜けた面の組。[(部品, 面, 部品, 面)]"""
    import numpy as np
    vol = lambda a, b, c, d: np.einsum("...i,...i", np.cross(b - a, c - a), d - a); T = kit.mesh(b)["tri"]; part = [p for p, _ in b.tris]; out = set()
    def cut(E, B):                                   # 辺 E が、面 B を貫くか
        p, q = E[:, None, 0], E[:, None, 1]; a, b_, c = B[None, :, 0], B[None, :, 1], B[None, :, 2]; u, v, w = vol(p, q, a, b_), vol(p, q, b_, c), vol(p, q, c, a); e = 1e-12
        return (vol(a, b_, c, p) * vol(a, b_, c, q) < -1e-18) & (((u > e) & (v > e) & (w > e)) | ((u < -e) & (v < -e) & (w < -e)))
    edges = lambda X: np.stack([X[:, [0, 1]], X[:, [1, 2]], X[:, [2, 0]]], 1).reshape(-1, 2, 3)
    for A, B in APART:
        i, j = [k for k, p in enumerate(part) if p in A], [k for k, p in enumerate(part) if p in B]
        if not i or not j:
            continue
        x, y = T[i], T[j]; hit = cut(edges(x), y).reshape(len(i), 3, -1).any(1) | cut(edges(y), x).reshape(len(j), 3, -1).any(1).T
        for m, n in zip(*np.nonzero(hit)):
            s, t = i[m], j[n]
            if A == B and T[s][:, 0].mean() * T[t][:, 0].mean() > 0: continue
            if s != t and not set(b.tris[s][1]) & set(b.tris[t][1]):      # 点をいっしょに使う面は、つながっているだけ
                out.add((min(s, t), max(s, t)))
    return [(*b.tris[s], *b.tris[t]) for s, t in sorted(out)]


def head(b):
    """頭まわりの、図を見落としやすい所。(裏側が見える割合の一番大きい向き, 前髪にかくれる目の割合, 前髪が顔より前へ出る長さ)"""
    import numpy as np
    from render import trace, camera, IDS, part_map
    m = kit.mesh(b); W, H, ppu, floor = kit.frame(m["tri"], (0, 45, -90), 395, 400), 640, 395, 22; part = np.array(m["parts"]); T = m["tri"]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); z = (H - np.arange(H) - floor) / ppu; see = lambda keep, deg: part_map(list(part[keep]), T[keep], deg, W, H, ppu, floor, W / 2)
    back = []
    for deg, name in ((-32, "本人の右前"), (32, "本人の左前"), (-90, "本人の右"), (180, "後ろ"), (90, "本人の左")):
        who = trace(m["parts"], T, deg, W, H, ppu, floor)[0]; hit = who >= 0; away = (n @ camera(deg)[2] > 0) & ~np.isin(part, ("hairin", "eyewhite", "iris", "lash", "brow", "mouth"))
        back.append(((hit & np.append(away, False)[who])[z > 1.03].sum() / hit.sum(), name))
    eye = [IDS.index(p) for p in ("eyewhite", "iris", "lash")]; a, c = np.isin(see(part != "", 0), eye), np.isin(see(part != "hair", 0), eye); cover = max(1 - a[:, s].sum() / max(c[:, s].sum(), 1) if c[:, s].any() else 0 for s in (np.s_[:W // 2], np.s_[W // 2:]))
    hair, face = see(part == "hair", -90) >= 0, see(part == "face", -90) >= 0; far = lambda k, y: np.flatnonzero(k[y]).max() if k[y].any() else 0
    return max(back), cover, max((far(hair, y) - far(face, y)) / ppu for y in np.flatnonzero((z > 1.14) & (z < 1.26)))


def holes(b):
    """首から下で、裏側が見える部品。[(見える割合, 部品, 向き)]。正しい形では、どの部品も 0.001 より小さい。袖だけは、口の見えない正面・後ろと、ほかの向きに分ける。"""
    import numpy as np
    from render import trace, camera
    m = kit.mesh(b); T = m["tri"]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); part = np.append(m["parts"], ""); out = {}; W = kit.frame(T, (0, 45, -45, -90), 395, 400)
    for deg, name in ((0, "正面"), (-45, "本人の右前"), (-90, "本人の右"), (180, "後ろ"), (90, "本人の左"), (45, "本人の左前")):
        who = trace(m["parts"], T, deg, W, 640, 395, 22)[0]; hit = who >= 0; see = part[who[hit & np.append(n @ camera(deg)[2] > 0, False)[who]]]
        for p in ("body", "sleeve", "hand", "skirt", "hips", "leg", "shoe"): k = (p, p == "sleeve" and deg in (0, 180)); out[k] = max(out.get(k, (0,)), ((see == p).sum() / hit.sum(), p, name))
    return list(out.values())


def said(ear):
    """特徴の表の ear が言っている耳。"r"・"l"・両方なら "lr"。はっきりしなければ None。"""
    import re
    t = re.sub(r"\(.*?\)|image (left|right)", "", ear.lower()); right, left = "right" in t, "left" in t
    return "lr" if "both" in t else "r" if right and not left else "l" if left and not right else None


def problems(d, b):
    """形だけで分かる、不合格の理由と、見て決めてほしい所。finish.py も、書き出す前にこれを調べる。"""
    from body import PARTS, PLATES
    c, n = b.count(); bad, notes = [], []
    if gone := [PARTS[p][0] for p in ("hair", "face", "neck", "body", "sleeve", "shoe") if not c[p]] + ([] if c["skirt"] or c["hips"] else ["スカートかズボン"]): kit.stop(f"shape.py に、面が1枚もない部品がある: {'、'.join(gone)}")
    x = crossing(b); f = kit.features(d)
    if f and not str(f.get("bottom", "")).strip(): bad.append("段1がまだ。features.json が空のまま。いま調べたのは、もとになる形で、このキャラの形ではない")
    if d.name != "sample" and (d / "shape.py").read_text(encoding="utf-8").split() == (kit.ROOT / "base/shape.py").read_text(encoding="utf-8").split(): notes.append("shape.py が、もとになる形のまま、まだ1か所も変わっていない")
    if wild := [v for v, q in b.pos.items() if abs(q[0]) > .6 or abs(q[1]) > .5]: bad.append(f"体から遠く離れた点がある: {'、'.join(wild)}（座標の小数点を見る）")
    lift = {p: [y - b.pos[v][1] for q, t in b.tris if q == p for v in t if (y := b.front(("face",), b.pos[v][0], b.pos[v][2])) is not None] for p in PLATES}      # 目・眉・口が、顔から浮いている長さ
    if off := [PARTS[p][0] for p in PLATES if lift[p] and not 0 < min(lift[p]) <= max(lift[p]) < .015]: bad.append(f"顔から離れすぎているか、顔の中に入っている: {'、'.join(off)}（b.on_face の2つ目の値は .001〜.010 にする）")
    if lift["eyewhite"] and lift["iris"] and min(lift["iris"]) <= min(lift["eyewhite"]): bad.append("瞳が白目より奥にある（b.on_face の2つ目の値を、白目より大きくする）")
    if n > b.limit: bad.append(f"ポリゴンが上限の {b.limit} より {n - b.limit} 多い")
    elif n > b.target: notes.append(f"ポリゴンが目標の {b.target} より {n - b.target} 多い（上限 {b.limit} 以内）。髪や服の形に必要な分なら、このまま進めてよい。使う人に見せるとき、ポリゴンの合計と、何の形に足したかを伝える")
    if not 2.75 <= b.heads() <= 3.05:
        k = max((v for v in b.pos if b.part_of[v] == "hair"), key=lambda v: b.pos[v][2]); bad.append(f"頭身が約2.9から外れている（{b.heads():.2f}頭身。髪のいちばん高い点は {k} で z={b.pos[k][2]:.3f}。頭のてっぺん 1.5 より上へ出る毛は、部品 solid で作る）")
    z = [b.pos[v][2] for p, t in b.tris if p != "solid" for v in t]
    if abs(max(z) - min(z) - 1.5) > .03: bad.append(f"全身の高さが 1.5 から離れている（{max(z) - min(z):.3f}。床は 0、頭のてっぺんは 1.5）")
    if f.get("bottom") and (f["bottom"], f.get("hair_length")) != b.choice: bad.append("shape.py の BOTTOM・HAIR が features.json と違う")
    if f and str(f.get("tails") or "") != b.tails: bad.append("shape.py の TAILS が features.json の tails と違う")
    ear, have = str(f.get("ear", "")).strip(), "".join(sorted({"l" if b.pos[v][0] > 0 else "r" for p, t in b.tris if p == "ear" for v in t}))      # 立体にある耳
    if f and bool(ear) != bool(have) or (side := said(ear)) and side != have: bad.append("見える耳が features.json の ear と違う（お手本の絵で耳が見えるなら shape.py の EARS を、見えないなら features.json の ear を直す。両耳ともかくれるなら ear は空にする）")
    if x: bad.append(f"突き抜けている所が {len(x)} 組ある")
    (away, side), cover, out = head(b)
    if away > .015: bad.append(f"頭に穴か、裏返った面がある（{side}から見て {away * 100:.1f}%）。shape_inside.png の赤い所を見る")
    elif away > .005: notes.append(f"頭のまわりに、裏側の見える面がある（{side}から見て {away * 100:.1f}%）。shape_inside.png の赤い所を見る")
    for a, p, side in holes(b):                              # 袖口と靴の口は、広げた形なら中が見えてよい
        t = f"{PARTS[p][0]}に穴か、裏返った面がある（{side}から見て {a * 100:.1f}%）。shape_inside.png の赤い所を見る"
        if a > .005 and (p in ("body", "skirt", "hips", "leg") or p == "sleeve" and side in ("正面", "後ろ")): bad.append(t)
        elif a > .0012: notes.append(t.replace("がある", "があるかもしれない", 1) + ("。袖口を広げた形なら、そのままでよい" if p == "sleeve" else ""))
    if not c["iris"]: notes.append("瞳がない。閉じた目でなければ、eyes で作る")
    if cover > .20: notes.append(f"前髪が、片方の目を {cover * 100:.0f}% かくしている。お手本もそうかを見る")
    if out > .020: notes.append(f"横から見ると、前髪が額から {out:.3f} 浮いている。お手本もそうかを見る")
    return bad, notes, x


def pictures(d, b):
    import render
    m = kit.mesh(b); around = (0, -32, -90, 180, 90); W = kit.frame(m["tri"], (*around, -45), 395, 400); big = dict(size=(W, 640), ppu=395, floor=22)
    jobs = [{**m, **big, "deg": g, "lines": True} for g in around] + [{**m, **big, "deg": g, "mode": "inside", "el": e} for e in (0, 25) for g in (0, -45, -90, 180, 90)]
    im = render.run(render.draw, jobs); name = lambda t, y=618: [(W // 2 - 50 + W * i, y, s) for i, s in enumerate(t)]
    kit.save(kit.label(kit.row(im[:5]), [(16, 10, f"{len(b.tris)} triangles, {b.heads():.1f} heads tall")] + name(("front", "right front", "right side", "back", "left side"))), d / "shape.png")
    kit.save(kit.label(kit.column([kit.row(im[5:10]), kit.row(im[10:])]), [(16, 10, "red: you can see the inside")] + name(("front", "right front", "right side", "back", "left side"))), d / "shape_inside.png")


def show(d, b, s=None):
    """使う人に見せる図。形だけを見てもらえるように、部品ごとに仮の色を付ける。"""
    import re, render
    f = kit.features(d); c = f.get("colors") or {}; ok = lambda v: isinstance(v, str) and re.fullmatch(r"#?[0-9a-fA-F]{6}", v); tint = dict.fromkeys(("hair", "hairin", "face", "ear", "neck", "hand", "body", "sleeve", "skirt", "hips", "leg", "shoe", "solid"), "cfcfcf")      # 色の分からない部品は灰色
    for k, parts in (("hair", "hair hairin solid"), ("skin", "face ear neck hand leg"), ("top", "body sleeve"), ("bottom", "skirt hips" + (" leg" if f.get("bottom") == "trousers" else "")), ("shoes", "shoe"), ("iris_top", "iris"), ("lash", "lash brow")):
        if ok(c.get(k)): tint.update(dict.fromkeys(parts.split(), c[k]))
    if s is not None and s.ref is not None:
        for p, (a, _) in s.colours().items(): tint.update(dict.fromkeys({"hair": ("hair", "hairin", "solid"), "skirt": ("skirt", "hips")}.get(p, (p,)), a))
    m = kit.mesh(b)
    if s is not None: return s.show(m, tint, d / "shape_show.png")
    W = kit.frame(m["tri"], (0, -32, -90), 395, 400); im = render.run(render.draw, [{**m, "size": (W, 640), "ppu": 395, "floor": 22, "deg": g, "tint": tint} for g in (0, -32, -90, 180)])
    if (d / "source.png").is_file():
        import numpy as np
        x = kit.picture(d / "source.png"); x.thumbnail((700, 640)); im = [np.array(x)] + im
    kit.save(kit.row(im), d / "shape_show.png")


def named(s):
    """お手本の部品の呼び名。ズボンのときは、スカートの色の所が腰になる。"""
    from body import PARTS
    return {**{p: v[0] for p, v in PARTS.items()}, **({"skirt": PARTS["hips"][0]} if s.trousers else {})}


def makers(b, p, axis, at, z=None):
    """立体のその端を作っている点。shape.py に書いてある名前（左右の写しは _l）で返す。分からなければ空。
    axis は 0 左右、1 前後、2 高さ。at は立体の値。z は測った高さ（目のときは、本人の右なら -1、左なら 1）。"""
    import numpy as np
    from sheet import MERGE
    P = {q: {v: np.array(b.pos[v], float) for r, t in b.tris if r == q for v in t} for q in {q for q, _ in b.tris}}; own = [q for q in P if (q in ("iris", "lash") if p == "eye" else MERGE.get(q, q) == p and (p != "face" or q == "face"))]; found = []
    def ends(Q):                                             # いちばん端の点。同じ位置に並ぶ点は全部
        if not Q: return []
        mid = (min(Q.values()) + max(Q.values())) / 2; e = (max if at > mid else min)(Q.values()); return [(abs(e - at), (v,)) for v, x in Q.items() if abs(x - e) < .004]
    def cross(q):                                            # 高さ z を通る辺
        for u, v in {tuple(sorted(e)) for r, t in b.tris if r == q for e in zip(t, (*t[1:], t[0]))}:
            if p == "face" and q == "hair" and axis == 0 and max(P[q][u][1], P[q][v][1]) > 0: continue      # 頭の後ろの髪は、顔の幅を決めない
            lo, hi = P[q][u][2], P[q][v][2]
            if lo != hi and min(lo, hi) <= z <= max(lo, hi): k = (z - lo) / (hi - lo); found.append((abs(P[q][u][axis] * (1 - k) + P[q][v][axis] * k - at), tuple(n for n, w in ((u, 1 - k), (v, k)) if w > .12)))
    if p == "eye": found = [(0, v) for _, v in ends({v: x[axis] for q in own for v, x in P[q].items() if x[0] * z > 0})]      # 細くとがった先は測れないので、差は見ない
    elif z is None:
        found = ends({v: x[2] for q in own for v, x in P[q].items()})
        if p == "face" and at > 1.2: found = [(abs(x[2] - at), (v,)) for v, x in P["hair"].items() if x[1] < -.1 and abs(x[0]) < .15]      # 顔の上の端は、前髪のすき間で決まる
    else:
        for q in own + (["hair"] if p == "face" and at > (-9, -.17)[axis] else []): cross(q)      # 顔の左右と後ろの端は、髪の房で決まることが多い
    best = min(found, default=(9, ()))[0]; out = [v for d, w in sorted(found) if best < .02 and d < best + .004 for v in w]
    def plain(v): w = v[:-2] + "_l"; return w if v.endswith("_r") and w in b.pos and np.allclose(np.array(b.pos[w]) * (-1, 1, 1), b.pos[v]) else v
    return list(dict.fromkeys(plain(v) for v in out))[:6]


def sizes(s):
    """お手本との寸法の差。[(行の文字, 大きくずれているか)]"""
    name = named(s)
    rows = []
    def put(name, r, m, tol, *where):
        big = r is None or m is None or abs(m - r) > tol; v = makers(s.b, *where) if big and r is not None and m is not None else []
        rows.append((f"{name}: " + (f"お手本 {r:+.3f} / 立体 {m:+.3f} / 差 {m - r:+.3f}" if r is not None and m is not None else "お手本にはない" if r is None else "立体にはない") + (f"（いま、この端を作っている点: {'、'.join(v)}）" if v else ""), big))
    R, M = s.table(s.ref), s.table(s.mine); word = {"right_x": "本人の右の端 x", "left_x": "本人の左の端 x", "front_y": "前の端 y", "back_y": "後ろの端 y"}
    for k in dict.fromkeys([*R, *M]):
        p, what, z = k; n = name[p]
        if what in word:
            if k in R and k in M: put(f"{n}{'（髪のすき間から見える幅）' if p == 'face' else ''} 高さ {z:.2f} の{word[what]}", R[k], M[k], .036 if p == "hair" else .030, p, int(what.endswith("y")), M[k], z)
        else:
            put(n + {"low_z": " 下の端の高さ z", "top_z": " 上の端の高さ z", "back_low_z": " 後ろ姿の毛先の高さ z"}[what], R.get(k), M.get(k), .025, p, 2, M.get(k))
    for side, r, m in zip(("右", "左"), *s.eyes()):
        for i, (w, x, y) in enumerate(zip((*(("耳側の端 x", "鼻側の端 x") if side == "右" else ("鼻側の端 x", "耳側の端 x")), "下の端 z", "上の端 z"), r or [None] * 4, m or [None] * 4)): put(f"本人の{side}の目 {w}", x, y, .015, "eye", 0 if i < 2 else 2, y, -1 if side == "右" else 1)
    return rows


def sheet_report(s):
    """お手本の頭身と色番号を画面に出す。"""
    name = named(s)
    if s.heads: print(f"お手本: 約{s.heads:.1f}頭身")
    if s.ref is not None: print("お手本の色番号（明るい面 / 暗い面）: " + "、".join(f"{name[p]} {a} / {z}" for p, (a, z) in s.colours().items()))


def verdict(bad, notes, good):
    for t in notes: print(f"注意: {t}")
    print(f"合格: {good}" if not bad else "不合格: " + "。".join(bad)); return 1 if bad else 0


def only_sheet(name, pick=None):
    import sheet
    d = kit.folder(name); c = kit.features(d)
    if not c.get("bottom") or not c.get("hair_length"): kit.stop("先に features.json の bottom と hair_length を書く")
    if pick and not (d / pick).is_file(): kit.stop(f"{pick} が {d} にない")
    chart = bool(pick) and pick.startswith("parts"); ref = pick if pick and not chart else "reference.png"
    if not (d / ref).is_file(): kit.stop("お手本の絵 reference.png がない。名前を決める前の候補なら、--sheet reference_1.png のように、絵の名前も書く")
    s = sheet.Sheet(d, ref=ref, chart=pick if chart else None if pick else "parts.png"); sheet_report(s)
    if s.figs:
        same = s.overlay(d / "sheet_compare.png"); print("重ねた図: " + str(d / "sheet_compare.png") + (f"\nお手本と色分けの輪郭の重なり {same * 100:.1f}%" if same is not None else ""))
    if s.ref is None and not s.bad:
        for t in s.notes: print(f"注意: {t}")
        print(f"途中: お手本の絵 {ref} の" + ("背景はよい。人数は読み取れなかったので、4人ともいるかを自分で見る。頭身・向き・床の影も、まだ調べていない。" if any("見つからない" in t for t in s.notes) else "人数と背景はよい。頭身・向き・床の影は、まだ調べていない。") + "重ねた図を開いて、あごの高さと向きを見る。違っていれば描き直す。色分けの絵 parts.png を置くと、頭身と向きも調べる"); return 0
    return verdict(s.bad, s.notes, "人数・頭身・背景と、色分けの絵で調べた向きの順番。お手本の絵の向きと左右、そのキャラに見えるかは、絵を見て決める")


def main(name, full=False):
    from body import PARTS
    d = kit.folder(name); b = kit.shape(d, strict=False); c, n = b.count(); bad, notes, x = problems(d, b)
    print(f"ポリゴン {n}（目標 {b.target}、上限 {b.limit}）、{b.heads():.2f}頭身"); print("  " + "、".join(f"{PARTS[p][0]} {c[p]}" for p in PARTS if c[p]))
    print("突き抜け: なし" if not x else f"突き抜け: {len(x)} 組")
    for p, t, q, u in x[: None if full else 6]: print(f"  {PARTS[p][0]}（{' '.join(t)}）と {PARTS[q][0]}（{' '.join(u)}）")
    pictures(d, b)
    if not (d / "reference.png").is_file():
        show(d, b); return verdict(bad, notes, "ポリゴン数・頭身・突き抜け。お手本がないので、寸法と輪郭は比べていない")
    import sheet
    s = sheet.Sheet(d, b)
    if s.ref is None:
        if s.raw is not None: show(d, b, s); s.close_up(kit.mesh(b), d / "shape_face.png"); print(f"お手本と立体の輪郭の重なり {s.compare(kit.mesh(b), d / 'shape_compare.png', parts=True) * 100:.0f}%")
        return verdict(bad + s.bad, notes + s.notes, "ポリゴン数・頭身・突き抜け。色分けの絵 parts.png がないので、寸法は比べていない")
    show(d, b, s); s.close_up(kit.mesh(b), d / "shape_face.png"); sheet_report(s); rows = sizes(s); far = [r for r, big in rows if big]
    print(f"お手本との差（全身の高さ 1.5 の座標）: {len(rows)} か所のうち、離れている所 {len(far)}" + ("（※ の行）" if full else ""))
    for r in ([("※ " if big else "   ") + r for r, big in rows] if full else ["  " + r for r in far]): print(r)
    same = s.compare(kit.mesh(b), d / "shape_compare.png", parts=True); print(f"お手本と立体の輪郭の重なり {same * 100:.0f}%")
    if len(far) > len(rows) / 4 or same < .85: notes.append("離れている所が多い。まだ形を直していないなら、これから直す所。直したあとも多ければ、お手本の絵がおかしくないかを先に見る")
    elif far: notes.append("離れている所は、合格・不合格に入らない。1つずつ shape_face.png と shape_compare.png で見て、立体を直すか、お手本のほうの読みちがいや左右の食い違いなので残すかを決める（見本の完成形でも3か所残る）。読み方は guide/model.md の「数字の読み方」")
    return verdict(bad + s.bad, notes + s.notes, "ポリゴン数・頭身・突き抜け・お手本の向きと頭身。似ているかは、shape_compare.png を見て決める")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    sys.exit(only_sheet(sys.argv[1], next((a for a in sys.argv[2:] if not a.startswith("-")), None)) if "--sheet" in sys.argv else main(sys.argv[1], "--all" in sys.argv))
