"""必要な物がそろっているかを調べる。何も入れず、いまあるファイルは書きかえない。

python tools/ready.py
"""
import importlib, pathlib, shutil, sys, tempfile

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    need = []; v = sys.version_info
    print(f"Python {v.major}.{v.minor}（{sys.executable}）: " + ("よい" if v >= (3, 10) else "古い。3.10 以上が要る"))
    if v < (3, 10): need.append("Python 3.10 以上を https://www.python.org/downloads/ から入れる")
    miss = []
    for name, pip in (("numpy", "numpy"), ("PIL", "pillow")):
        try:
            m = importlib.import_module(name); print(f"{pip} {m.__version__}: よい")
        except Exception as e:
            miss.append(pip); print(f"{pip}: 使えない（{type(e).__name__}）")
    exe = pathlib.Path(sys.executable).as_posix(); exe = f'"{exe}"' if " " in exe else exe
    if miss: need.append(f"{' と '.join(miss)} を入れる: {exe} -m pip install {' '.join(miss)}" + ("（PowerShell では、先頭に & を付ける）" if " " in exe else "") + "\n    入れられないと出たら、仮想環境（python -m venv .venv）を作り、その中の Python で同じことをする。そのあとの命令も、全部その Python で打つ（Windows は .venv/Scripts/python、Mac と Linux は .venv/bin/python）")
    for f in ("base/shape.py", "base/paint.py", "layouts/2.9_skirt_short.png", "prompts/reference.txt", "sample/shape.py", "tools/lib/body.py"):
        if not (ROOT / f).is_file(): need.append(f"{f} がない。このフォルダを取り直す")
    try:
        (ROOT / "characters").mkdir(exist_ok=True)
        with tempfile.TemporaryFile(dir=ROOT / "characters") as t: t.write(b"ok")      # 閉じると消える
        print("characters/ への書きこみ: よい")
    except OSError as e:
        need.append(f"characters/ に書きこめない（{e.strerror}）")
    print("Blender: " + ("ある" if shutil.which("blender") else "見つからない。なくてもよい（できた .glb を開いて見るときに使う）"))
    if need:
        print("\n足りない物:"); [print(f"  - {n}") for n in need]; return 1
    print("\n準備はできている"); return 0


if __name__ == "__main__":
    sys.exit(main())
