"""どの道具でも使う、場所・読み込み・図の並べ方。"""
import importlib.util, json, pathlib, sys, traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
VIEWS = ((0, "front"), (-32, "three-quarter"), (-90, "right side"), (180, "back"))      # お手本と同じ4つの向き


def stop(text):
    raise SystemExit(f"止まりました: {text}")


def folder(name):
    """キャラのフォルダ。名前だけなら characters/ の中、場所を書けばそこ。"""
    for p in (ROOT / "characters" / name, pathlib.Path(name), ROOT / name):
        if (p / "shape.py").is_file():
            return p.resolve()
    stop(f"{name} の shape.py が見つからない。先に python tools/new.py {name} で作る")


def picture(path):
    """絵を読む。透明な所は白にする。"""
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    except OSError:
        stop(f"{path.name} を絵として開けない。PNG か JPEG で保存し直してもらう")
    back = Image.new("RGBA", im.size, "white"); back.alpha_composite(im); return back.convert("RGB")


def same_picture(a, b):
    """同じ絵か。大きさと、全部の画素で比べる。"""
    import numpy as np
    return np.array_equal(np.asarray(picture(a)), np.asarray(picture(b)))


def features(d):
    """特徴の表 features.json。無ければ空。"""
    p = d / "features.json"
    if not p.is_file(): return {}
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        stop("features.json の文字コードが UTF-8 でない。UTF-8 で保存し直す")
    except ValueError as e:
        stop(f"features.json の {e.lineno} 行目あたりを読めない。行の終わりのカンマと \" の数を見る（{e.msg}）")


def where(e, name):
    """まちがいのあった行。"""
    n = [f.lineno for f in traceback.extract_tb(e.__traceback__) if pathlib.Path(f.filename).name == name]
    return f"{name} の {n[-1]} 行目" if n else name


def module(path):
    if not path.is_file(): stop(f"{path.name} がない。python tools/new.py {path.parent.name} で足す")
    spec = importlib.util.spec_from_file_location(path.stem + "_" + path.parent.name, path); m = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(m)
    except SyntaxError as e:
        stop(f"{path.name} の文字コードが UTF-8 でない。UTF-8 で保存し直す" if "codec can't decode" in str(e) else f"{path.name} の {e.lineno} 行目の書き方が違う: {e.msg}")
    except Exception as e:
        stop(f"{where(e, path.name)}: {type(e).__name__}: {e}")
    finally:
        sys.dont_write_bytecode = old
    return m


def shape(d, strict=True):
    """shape.py を読んで、体を組む。"""
    from body import Body, ShapeError
    m = module(d / "shape.py"); t = json.loads((ROOT / "prompts/polygons.json").read_text(encoding="utf-8"))["2.9"]; top = getattr(m, "LIMIT", t["limit"])
    if type(top) is not int or top < t["limit"]: stop(f"shape.py の LIMIT は、{t['limit']} か、それより大きい整数で書く（いまは {top!r}）")
    b = Body(t["target"], top); b.free = t["limit"]      # free は、使う人に聞かずに使ってよい数
    for k, ok in (("BOTTOM", ("skirt", "trousers")), ("HAIR", ("short", "long")), ("EARS", ("", "right", "left", "both")), ("TAILS", ("", "twin", "pony"))):
        if (v := getattr(m, k, ok[0])) not in ok: stop(f"shape.py の {k} に書けるのは " + "、".join(f'"{x}"' for x in ok) + f"（いまは {v!r}）")
    try:
        m.build(b); b.finish(strict)
    except ShapeError as e:
        stop(f"{where(e, 'shape.py')}: {e}")
    except KeyError as e:
        stop(f"{where(e, 'shape.py')}: 点がない: {e.args[0]}。点の名前を変えたら、その名前を使っている所を全部直す")
    except Exception as e:
        stop(f"{where(e, 'shape.py')}: {type(e).__name__}: {e}")
    b.choice = (getattr(m, "BOTTOM", "skirt"), getattr(m, "HAIR", "short")); b.tails = getattr(m, "TAILS", "")
    return b


def mesh(b):
    """描くときに渡す形: 面ごとの部品名と、3点の位置。"""
    import numpy as np
    return dict(parts=[p for p, _ in b.tris], tri=np.array([[b.pos[v] for v in t] for _, t in b.tris]))


def frame(tri, degs, ppu, least):
    """図の横幅（画素）。ふだんは least。髪などが左右にはみ出すときだけ広げる。"""
    import numpy as np
    from render import camera
    P = np.asarray(tri).reshape(-1, 3); return max(least, 2 * int(np.ceil(max(np.abs(P @ camera(g)[0]).max() for g in degs) * ppu + 8)))


def tall(tri, ppu, floor, least):
    """図の縦の長さ（画素）。ふだんは least。飾りが上にはみ出すときだけ広げる。"""
    import numpy as np
    h = int(np.ceil(np.asarray(tri)[..., 2].max() * ppu + floor + 4)); return least if h <= least else h + 36      # 広げるときは、左上の文字の分も空ける


def layout(b_or_choice, heads="2.9"):
    """下敷きの絵と、絵の中の置き場所の表。"""
    bottom, hair = getattr(b_or_choice, "choice", b_or_choice); p = ROOT / "layouts" / f"{heads}_{bottom}_{hair}.png"
    return p, json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))


def row(images, gap=0, bg=236):
    import numpy as np
    h = max(i.shape[0] for i in images); out = []
    for i in images:
        out += [np.concatenate([i, np.full((h - i.shape[0], i.shape[1], 3), bg, np.uint8)], 0), np.full((h, gap, 3), bg, np.uint8)]
    return np.concatenate(out[:-1] if gap else [x for x in out if x.shape[1]], 1)


def column(rows, bg=236):
    import numpy as np
    w = max(r.shape[1] for r in rows)
    return np.concatenate([np.concatenate([r, np.full((r.shape[0], w - r.shape[1], 3), bg, np.uint8)], 1) for r in rows], 0)


def label(img, texts, size=22, ink=(52, 44, 50), centre=False):
    """[(x, y, 文字)] を書きこむ。書体が無くても止まらないように、英数字だけを使う。centre=True なら、(x, y) を文字のまん中にして、下地を白くする。"""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    im = Image.fromarray(img); d = ImageDraw.Draw(im)
    try:
        f = ImageFont.load_default(size)
    except TypeError:                       # 古い Pillow
        f = ImageFont.load_default()
    for x, y, t in texts:
        if centre:
            try:
                l, u, r, b = d.textbbox((0, 0), t, font=f)
            except ValueError:              # もっと古い Pillow は、この書体の大きさを測れない
                l, u, r, b = 0, 0, 6 * len(t), 11
            x, y = x - (l + r) / 2, y - (u + b) / 2; d.rectangle((x + l - 2, y + u - 2, x + r + 2, y + b + 2), fill="white")
        d.text((x, y), t, font=f, fill=ink)
    return np.array(im)


def save(img, path):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True); Image.fromarray(img).save(path)
