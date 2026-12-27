"""キャラのフォルダを作る。もとになる形と色、特徴の表のひな形、返事を書くメモ、元の絵を入れる。

python tools/new.py 名前 絵のファイル
名前は英数字がよい（できあがるファイルの名前になる）。同じ名前のフォルダがあるときは、足りないファイルだけを足す。
"""
import re, shutil, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "lib"))
import kit


def main(name, picture=None):
    if not re.fullmatch(r"[\w\-]+", name): kit.stop("名前に使えない文字がある。英字・数字・_・- で付ける")
    d = kit.ROOT / "characters" / name; d.mkdir(parents=True, exist_ok=True); made = []
    if picture:
        p = pathlib.Path(picture).expanduser()
        if not p.is_file(): kit.stop(f"絵のファイルがない: {p}。会話に貼った絵はファイルではないので、フォルダへ保存してもらう")
        if (d / "source.png").exists():
            print("注意: source.png はもうあるので、入れかえていない")
        else:
            kit.picture(p).save(d / "source.png"); made.append("source.png")
    for src, dst in (("base/shape.py", "shape.py"), ("base/paint.py", "paint.py"), ("prompts/features_blank.json", "features.json")):
        if not (d / dst).exists(): shutil.copyfile(kit.ROOT / src, d / dst); made.append(dst)
    if not (d / "notes.md").exists(): (d / "notes.md").write_text("お手本: まだ\n形: まだ\n", encoding="utf-8", newline="\n"); made.append("notes.md")
    print(f"{d}\n作った: {'、'.join(made) or 'なし（全部そろっている）'}")
    if not (d / "source.png").exists(): print("注意: 元の絵 source.png がまだない")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    main(*sys.argv[1:3])
