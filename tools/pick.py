"""絵の中の場所を指定して、色番号を取る。

python tools/pick.py 名前 120,340 200,500 …   source.png の、左から 120・上から 340 の所と、左から 200・上から 500 の所の色
python tools/pick.py 名前                     絵の大きさだけを出す
場所は画素の数（左上が 0,0）。縮めて表示された絵で読んだ数は、元の絵の大きさに直してから書く。まわり 9×9 画素のまん中の色を取るので、線や小さなごみには引きずられない。
characters/名前/picked.png に、取った場所へ番号と印を付けた図ができる。思った所に印があるかを見てから、色番号を使う。
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "lib"))
import kit


def main(name, spots):
    import numpy as np
    from PIL import Image, ImageDraw
    d = kit.folder(name)
    if not (d / "source.png").is_file(): kit.stop("元の絵 source.png がない")
    im = kit.picture(d / "source.png"); a = np.asarray(im); W, H = im.size; print(f"source.png の大きさ: 横 {W}、縦 {H}"); draw = ImageDraw.Draw(im); r = max(W, H) // 90; text = []
    for i, s in enumerate(spots, 1):
        try:
            x, y = (int(float(v)) for v in s.split(","))
        except ValueError:
            kit.stop(f"場所の書き方が違う: {s}（120,340 のように、横,縦 で書く。あいだに空白を入れない）")
        if not (0 <= x < W and 0 <= y < H): kit.stop(f"{s} は絵の外。横は 0〜{W - 1}、縦は 0〜{H - 1}")
        c = np.median(a[max(y - 4, 0):y + 5, max(x - 4, 0):x + 5].reshape(-1, 3), 0).astype(int); print(f"  {i}: {x},{y} → " + "".join(f"{v:02x}" for v in c))
        draw.ellipse((x - r, y - r, x + r, y + r), outline=(255, 0, 80), width=max(r // 5, 2)); text.append((x + r * 2, y, str(i)))
    if spots: kit.save(kit.label(np.array(im), text, max(r * 2, 14), (255, 0, 80), centre=True), d / "picked.png"); print(f"印を付けた図: {d / 'picked.png'}")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
