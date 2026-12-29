"""骨と動きを付けて、動く .glb を書き出す。骨の定義は rig.py（完成例は sample/rig.py）。

python tools/rig.py sample       （--no-gif を付けると、動画を作らないぶん速い）
できる物:
  名前_rig.glb      骨・まばたき・動き入りの立体
  rig_poses.png     大きく曲げた姿勢。左から、正面・本人の右前・本人の右。blink は顔の拡大
  rig_frames.png    動きを8コマに分けた図。1つの動きにつき、上の段が本人の右前から、下の段が本人の右から
  rig_motions.gif   動きを並べた動画
全部のコマで、突き抜け・スカートの縮み・くり返しのつなぎ目を数え、書いたファイルを読み直して、計算した形と同じか確かめる。
"""
import sys, pathlib, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "lib"))
import kit

FPS = 30
_kept = {}


def load(d):
    """体と骨を組む。同時に動かすときも、読みこみは1回で済ませる。"""
    if d not in _kept:
        import bones
        b, m = kit.shape(d), kit.module(d / "rig.py")
        try:
            _kept[d] = bones.Rig(b, m)
        except Exception as e:
            kit.stop(f"rig.py: {reason(e, d)}")
    return _kept[d]


def reason(e, d):
    """まちがいの理由。キャラの rig.py の中なら、行の番号も付ける。"""
    n = [f.lineno for f in traceback.extract_tb(e.__traceback__) if pathlib.Path(f.filename) == d / "rig.py"]
    return str(e) if type(e).__name__ == "RigError" else (f"{n[-1]} 行目: " if n else "") + f"{type(e).__name__}: {e}"


def part(a, k):
    """姿勢を k（0〜1）だけ取った角度。"""
    return {n: tuple(k * x for x in v) if isinstance(v, (tuple, list)) else k * v for n, v in a.items()}


def angles(r, kind, name, t): return r.m.MOVES[name][1](t) if kind == "move" else part(r.m.POSES[name], t)
def when(kind, t): return f"{'1周' if kind == 'move' else '曲げ'}の {t * 100:.0f}%"


def look(job):
    """1コマを調べる。(突き抜けている組, スカートの長さの比)"""
    import numpy as np
    d, kind, name, t = job; r = load(d); q = r.pose(angles(r, kind, name, t))[0]
    way = [(r.at[v], r.at["hem" + v[5:]]) for v in r.vs if v.startswith("waist") and "hem" + v[5:] in r.at]; long = lambda P, a, z: np.linalg.norm(P[a] - P[z])
    return r.crossing(q), min((long(q, *w) / long(r.rest, *w) for w in way), default=1)


def draw(job):
    import render
    d, a, uv, tex, view = job; r = load(d); q = r.pose(a)[0]
    return render.draw(dict(parts=list(r.parts), tri=q[r.tris], uv=uv, tex=tex, mode="color", ss=2, **view))


def main(name, gif=True):
    import numpy as np
    from PIL import Image
    import bones, painter, render
    d = kit.folder(name); title = d.name
    if not (d / "rig.py").is_file(): kit.stop("rig.py がない。骨と動きがあるのは完成例だけ。ほかのキャラで試すときは guide/rig.md を読む")
    r = load(d); m = r.m; bad = []
    try:
        uv, tex = painter.paint(r.b, kit.module(d / "paint.py").paint)
    except Exception as e:
        kit.stop(f"{kit.where(e, 'paint.py')}: " + (str(e) if type(e) is ValueError else f"{type(e).__name__}: {e}"))

    # 全部の姿勢と動きを、1コマずつ調べる
    count = {k: max(12, round(sec * FPS)) for k, (sec, _) in m.MOVES.items()}; jobs = [(d, "pose", k, i / 10) for k in m.POSES for i in range(11)] + [(d, "move", k, i / n) for k, n in count.items() for i in range(n)]
    for _, kind, k, t in jobs:      # 書きまちがいは、手分けして動かす前に見つける
        try:
            r.pose(angles(r, kind, k, t) if kind == "move" else m.POSES[k])
        except Exception as e:
            kit.stop(f"rig.py の{'動き' if kind == 'move' else '姿勢'} {k}（{when(kind, t)}）: {reason(e, d)}")
    print("突き抜けを数える組: " + "、".join(bones.PAIRS)); found = {}
    for (_, kind, k, t), (h, c) in zip(jobs, render.run(look, jobs)):
        f = found.setdefault((kind, k), [{}, 1, 0]); f[1] = min(f[1], c); f[2] += 1
        for p, side in h.items(): (x := f[0].setdefault(p, [set(), []]))[0].update(side); x[1].append(t)
    for (kind, k), (h, c, n) in found.items():
        print(f"{'姿勢' if kind == 'pose' else '動き'} {k}（{n}コマ）: " + ("、".join(f"{p}が突き抜け（{'本人の' + 'と'.join(sorted(s, reverse=True)) + '、' if s else ''}{len(t)}コマ。最初は{when(kind, t[0])}）" for p, (s, t) in h.items()) or "突き抜けなし") + f"、スカートの長さ {c:.2f}")
        w = f"{'姿勢' if kind == 'pose' else '動き'} {k}"
        if h: bad.append(f"{w} の突き抜け")
        if c < .90: bad.append(f"{w} でスカートが縮む（{c:.2f}。0.90 以上にする）")
    for k, (_, fn) in m.MOVES.items():
        if (gap := np.abs(r.pose(fn(1 - 1e-6))[0] - r.pose(fn(0))[0]).max()) > .002: bad.append(f"{k} の終わりと始めがつながらない（{gap:.3f} ずれる）")

    # 書き出して、読み直す
    out, new = d / f"{title}_rig.glb", d / f"{title}_rig.part.glb"; bones.write(new, title, r, uv, tex, m.MOVES, FPS); film = bones.replay(new); off = 0      # 調べ終わるまでは、別の名前で置く
    for k, (sec, fn) in m.MOVES.items():
        n = round(sec * FPS); off = max(off, *(np.abs(film[k][i] - r.pose(fn(i / n % 1))[0][r.tris]).max() for i in range(n + 1)))
    if off > 1e-4: bad.append(f"読み直した形が、計算した形と違う（{off:.4f}）")

    # 図
    looks = [(a, g) for a in m.POSES.values() if set(a) != {"blink"} for g in (0, -32, -90)]; clips = [fn(i / 8) for _, fn in m.MOVES.values() for i in range(8)]; steps = 60; turns = [fn(i * .05 / sec % 1) for i in range(steps) for sec, fn in m.MOVES.values()]
    def fit(v, deg, cx, poses):      # 髪や手がはみ出すときだけ、図の枠を広げる
        q = np.concatenate([r.pose(a)[0] for a in poses]); x = q @ render.camera(deg)[0] * v["ppu"]; left = max(cx, int(np.ceil(6 - x.min()))); return {**v, "deg": deg, "cx": left, "size": (left + max(v["size"][0] - cx, int(np.ceil(x.max() + 6))), max(v["size"][1], int(np.ceil(q[:, 2].max() * v["ppu"] + v["floor"] + 4))))}
    big = dict(size=(256, 330), ppu=205, floor=14); near = dict(size=(256, 330), ppu=370, floor=-int(370 * .65)); small = dict(size=(150, 215), ppu=132, floor=10); mid = dict(size=(200, 270), ppu=166, floor=12)
    big = {g: fit(big, g, 97 if g == -90 else 128, [a for a, h in looks if h == g]) for g in (0, -32, -90)}; small = {g: fit(small, g, 54 if g == -90 else 75, clips) for g in (-32, -90)}; mid = fit(mid, -32, 100, turns)
    jobs = [(d, a, uv, tex, {**near, "deg": g, "cx": 97 if g == -90 else 128} if set(a) == {"blink"} else big[g]) for a in m.POSES.values() for g in (0, -32, -90)] + [(d, fn(i / 8), uv, tex, small[g]) for _, fn in m.MOVES.values() for g in (-32, -90) for i in range(8)]
    if gif: jobs += [(d, a, uv, tex, mid) for a in turns]
    im = render.run(draw, jobs); p, w = 3 * len(m.POSES), 16 * len(m.MOVES)
    poses = [kit.label(kit.row(im[i:i + 3]), [(8, 6, k)], 18) for i, k in zip(range(0, p, 3), m.POSES)]; kit.save(kit.column([kit.row(poses[i:i + 3], 6) for i in range(0, len(poses), 3)]), d / "rig_poses.png")
    kit.save(kit.column([kit.label(kit.row(im[p + 8 * i:p + 8 * i + 8]), [(6, 4, k)] if k else [], 16) for i, k in enumerate(x for k in m.MOVES for x in (k, ""))]), d / "rig_frames.png")
    if gif:
        k = len(m.MOVES); g = [kit.column([kit.label(kit.row(x[j:j + 3]), [(mid["size"][0] * i + 8, 6, n) for i, n in enumerate(list(m.MOVES)[j:j + 3])], 16) for j in range(0, k, 3)]) for x in (im[p + w + k * i:p + w + k * i + k] for i in range(steps))]
        g = [Image.fromarray(x).quantize(128, method=Image.Quantize.FASTOCTREE) for x in g]; g[0].save(d / "rig_motions.gif", save_all=True, append_images=g[1:], duration=50, loop=0)
    if not bad:
        try:
            new.replace(out)
        except PermissionError:
            new.unlink(); kit.stop(f"{out.name} を、ほかのソフトが開いている。閉じてから、もう一度動かす")
    print(f"{new if bad else out}\nポリゴン {len(r.tris)}、骨 {len(r.names)}本、動き {len(m.MOVES)}つ（{'、'.join(m.MOVES)}）、ファイルの大きさ {(new if bad else out).stat().st_size / 1024:.0f} KB")
    if not gif and (d / "rig_motions.gif").is_file(): print("注意: 動画 rig_motions.gif は作り直していない。使う人に見せる前に、--no-gif を付けずにもう一度動かす")
    print("合格: どのコマでも、数えた組に突き抜けがない。書き出したファイルを読み直した形も、計算と同じだった。目の閉じ方と、動きが自然かは、図を見て決める" if not bad else "不合格: " + "、".join(bad)); return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], "--no-gif" not in sys.argv))
