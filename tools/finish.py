"""色を置いて、完成ファイル（.glb）を書き出す。

python tools/finish.py 名前             （--no-turn を付けると、動画を作らないぶん速い）
形かお手本の絵が不合格のときは、書き出さずに止まる。
characters/名前/ にできる物:
  名前.glb              完成した立体。色画像も中に入っている（調べ終わるまでは 名前.part.glb）
  finished.png          できあがりの図。上の段は色、下の段は面の線つき。書き出した .glb を読み直して描く
  finished_face.png     顔の拡大
  finished_compare.png  上の段がお手本、中の段が立体、下の段が重ねた形（お手本があるとき）
  finished_turn.gif     一周回した動画
  finished_turn.png     同じ動画から、30度おきの12コマを並べた図（動く絵を見られないとき用）
  texture.png           色画像
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "lib"))
import kit


def tint(s, uv, tex):
    """お手本と立体の、部品ごとの色の差を画面に出す。終わりの数は、明るい面の明るさの差（0〜255。プラスは立体のほうが明るい）。"""
    import numpy as np
    import check
    name = check.named(s); mine = {}
    for (p, _), q in zip(s.b.tris, uv):
        mine.setdefault(p, []).append(tex[tuple(np.clip(q.mean(0)[::-1].astype(int), 0, tex.shape[0] - 1))].astype(float))
    print("色の差（お手本の明るい面と暗い面 / 立体の明るい面と暗い面 / 明るい面の明るさの差。完成例でも 15 までの差がある）")
    for p, (a, z) in s.colours().items():
        if c := mine.get(p) or (mine.get("hips") if p == "skirt" else None):
            mid = np.median(c, 0); c = sorted([v for v in c if np.linalg.norm(v / max(v.mean(), 1) - mid / max(mid.mean(), 1)) < .25] or c, key=lambda v: v.sum()); h = lambda v: "".join(f"{int(x):02x}" for x in v); up = c[int(len(c) * .8)]; print(f"  {name[p]}: {a} {z} / {h(up)} {h(c[int(len(c) * .15)])} / {up.mean() - np.mean([int(a[i:i + 2], 16) for i in (0, 2, 4)]):+.0f}")


def main(name, turn=True):
    import numpy as np
    from PIL import Image
    import check, glb, painter, render, sheet
    d = kit.folder(name); b = kit.shape(d); m = kit.mesh(b); title = d.name
    wrong, notes, _ = check.problems(d, b); s = sheet.Sheet(d, b) if (d / "reference.png").is_file() else None
    if wrong := wrong + (s.bad if s else []): kit.stop(f"形かお手本の絵が不合格なので、書き出していない。python tools/check.py {title} を動かし、画面に出た理由と、新しくできた図を見て直す: " + "。".join(wrong))
    for t in notes: print(f"注意: {t}")
    if t := check.touching(b)[0]: print(f"注意: 飾りが、体やほかの飾りと重なっている所が {len(t)} ある。段3で1つずつ見てあれば、そのままでよい。shape.py を変えたあとなら、先に python tools/check.py {title} を動かして、新しい shape_extras.png を見る")
    try:
        uv, tex = painter.paint(b, kit.module(d / "paint.py").paint)
    except Exception as e:
        kit.stop(f"{kit.where(e, 'paint.py')}: " + (str(e) if type(e) is ValueError else f"{type(e).__name__}: {e}"))
    C, B = getattr(kit.module(d / "paint.py"), "C", {}), kit.module(kit.ROOT / "base/paint.py").C      # もとの灰色のまま残っている欄
    if grey := [k for k, v in B.items() if v[:2] == v[2:4] == v[4:] and k != "pupil" and C.get(k) == v]: print(f"注意: paint.py の C に、もとの灰色のままの欄がある: {'、'.join(grey)}（その灰色でよければ、そのままでよい）")
    if kept := [k for k in ("skin", "lash", "brow", "mouth") if k in C and C[k] == B[k]]: print(f"注意: paint.py の C に、はじめに入っていた色のままの欄がある: {'、'.join(kept)}（キャラの色と合っていれば、そのままでよい）")
    kit.save(tex, d / "texture.png"); out = d / f"{title}.glb"; new = d / f"{title}.part.glb"; glb.write(new, title, m["tri"], uv, tex)      # 調べ終わるまでは、別の名前で置く

    # 書き出したファイルを読み直して、数・高さ・色を確かめる
    tri, uv2, tex2, mat = glb.read(new); n = len(tri); z = tri[[p != "solid" for p in m["parts"]]][..., 2] if n == len(b.tris) else tri[..., 2]; tall = z.max() - z.min(); bad = []      # 高さは、立体の飾りを入れずに測る
    if n != len(b.tris): bad.append("ポリゴン数が shape.py と違う")
    if np.abs(tri - m["tri"]).max() > 1e-5: bad.append("点の位置が shape.py と違う")
    if abs(tall - 1.5) > .03: bad.append("全身の高さが 1.5 から離れている")
    if tex2.shape != tex.shape or (tex2 != tex).any() or np.abs(uv2 - uv).max() > .01: bad.append("色画像か、その貼り付け位置が違う")
    if "KHR_materials_unlit" not in mat.get("extensions", {}): bad.append("光の影響を受けない設定になっていない")

    m = dict(parts=m["parts"], tri=tri, uv=uv2, tex=tex2, mode="color"); around = (0, -32, -90, 180, 90); W = kit.frame(tri, around, 395, 400); H = kit.tall(tri, 395, 22, 640); big = dict(size=(W, H), ppu=395, floor=22); face = dict(size=(520, 520), ppu=760, floor=-int(760 * .855))
    jobs = [{**m, **big, "deg": g, "lines": l} for l in (False, True) for g in around] + [{**m, **face, "deg": g} for g in (0, -30, -60, 45)]
    if turn: jobs += [{**m, "size": (kit.frame(tri, [-7.5 * i for i in range(48)], 296, 300), kit.tall(tri, 296, 16, 480)), "ppu": 296, "floor": 16, "ss": 2, "deg": -7.5 * i} for i in range(48)]
    im = render.run(render.draw, jobs)
    kit.save(kit.label(kit.column([kit.row(im[:5]), kit.row(im[5:10])]), [(16, 10, f"{n} triangles, {b.heads():.1f} heads tall")] + [(W // 2 - 50 + W * i, H - 22, t) for i, t in enumerate(("front", "right front", "right side", "back", "left side"))]), d / "finished.png")
    kit.save(kit.row(im[10:14]), d / "finished_face.png")
    if turn:
        g = [Image.fromarray(x).quantize(256, method=Image.Quantize.FASTOCTREE) for x in im[14:]]; g[0].save(d / "finished_turn.gif", save_all=True, append_images=g[1:], duration=80, loop=0)
        kit.save(kit.column([kit.row(im[14 + i:14 + i + 24:4]) for i in (0, 24)]), d / "finished_turn.png")
    elif (d / "finished_turn.gif").is_file(): print("注意: finished_turn.gif と finished_turn.png は、前に作った物のまま。渡す前に、--no-turn を付けずにもう一度動かす")
    if s:
        s.compare(m, d / "finished_compare.png")
        if s.ref is not None:
            tint(s, uv2, tex2)
            if t := check.left(check.sizes(s)): print(f"残っている違いのまとめ（お手本とくらべて、立体が）: {t}\n  図で見て分かる物は、使う人に渡すときに、ふだんの言葉で伝える。お手本の左右の食い違いや読みちがい、使う人に頼まれて変えた所、もう伝えて「よい」と言われた所は、入れない。場所と数字は、python tools/check.py {title} で出る")
    if not bad:
        try:
            new.replace(out)
        except PermissionError:
            new.unlink(); kit.stop(f"{out.name} を、ほかのソフトが開いている。閉じてから、もう一度動かす")
    print(f"{out if not bad else new}\nポリゴン {n}（目安 {b.target}、{b.limit} まで）、{b.heads():.1f}頭身、高さ {tall:.2f}、ファイルの大きさ {(out if not bad else new).stat().st_size / 1024:.0f} KB")
    print("合格: 書き出したファイルを読み直して、ポリゴン数・点の位置・色が元と同じだった" if not bad else "不合格: " + "、".join(bad)); return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], "--no-turn" not in sys.argv))
