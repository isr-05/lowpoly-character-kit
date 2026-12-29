"""画像AIに頼む文と、渡す絵をそろえる。

python tools/prompt.py 名前
characters/名前/ask/ にできる物:
  1_reference.txt と 1-1_…png、1-2_…png   お手本の絵を頼む文と、渡す絵（番号の順に渡す）
  2_parts.txt と 2-1_…png、2-2_…png       色分けの絵を頼む文と、渡す絵（reference.png を決めたあと、もう一度動かすとできる）
  how_to_paste.md                         使う人が自分で画像AIに貼るときの手順
features.json の書きまちがいは、日本語で知らせて止まる。
--heads 2.4 / 4 / 5.2 で、ほかの頭身の下敷きと、ポリゴンの数の割り振りを使う（もとになる形があるのは 2.9 だけ）。
"""
import json, shutil, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "lib"))
import kit

BUILD = {"2.4": "a very large head on a very short body", "2.9": "a large head on a short body", "4": "a childlike figure with clearly visible legs", "5.2": "a slender figure with a small head and long legs"}
CHOICE = {"bottom": ("skirt", "trousers"), "hair_length": ("short", "long")}
TAILS = {"twin": "The hair is tied in two tails, one at each side of the head", "pony": "The hair is tied in one tail at the back of the head"}
TAIL = " {0}. Each tail is a separate closed tube of about {1} flat triangles: pinched narrow where it is tied, fullest just below that, then tapering to one sharp point. {2} It keeps the same length and the same height in every view that shows it. The chart does not show it; add it to the head at the place and with the length it has in the second image."
CLEAR = {"twin": "It hangs clear of the cheek, the shoulder and the arm, with a thin gap of white background between.", "pony": "In the side view it hangs clear of the back of the neck and the back of the top, with a thin gap of white background between. From the front, whatever lies behind the head and the body stays hidden."}
MUST = ("kind", "hair", "eyes", "mouth", "top", "sleeves", "bottom_look", "shoes")
MAY_BE_EMPTY = ("hair_side", "ear", "legs", "marks", "solid", "painted")


def numbers(h, bottom, hair, ear, solid, tails=""):
    """部品ごとのポリゴン数の割り振り。"""
    T = json.loads((kit.ROOT / "prompts/polygons.json").read_text(encoding="utf-8")); t = T[h]; n, f = dict(t["count"]), dict(t["words"])
    if bottom == "trousers": n.update(t["trousers"])
    if hair == "long": n.update(t["long"]); f.update(t.get("long_words", {}))
    if tails:      # 房の分を足し、後ろ髪が減る分を引く。手と靴は、簡単な形にする
        k = T["tails"]; n["hair"] += k[tails] - k["less"][hair]; n.update({p: t["long"][p] for p in ("hands", "shoes") if p in t["long"]}); f.update(t.get("long_words", {}))
    n["ear"] *= 0 if not ear else 2 if "both" in ear.lower() else 1
    if tails and bottom == "skirt" and sum(n.values()) > t["limit"]: n["skirt"] -= 4; f["skirt"] = f["skirt"].split(", with one extra fold")[0]      # 聞かずに使ってよい数に収まらないときは、スカートの折れ目を省く
    if solid: n["solid"] = T["solid"]
    if solid and sum(n.values()) > t["target"]:      # 両耳を出して目安を少し超えるのはよい。髪は減らさない
        kit.stop(f"features.json の solid は、約{h}頭身では使わないので空にする。角や羽など、体の外へ出る飾りは extras と left_out に書き、段3で立体にして足す（guide/extras.md）。平らな物は painted に書く")
    return n, f, t["heights"], t["target"]


def features(d):
    if not (d / "features.json").is_file(): kit.stop(f"features.json がない。python tools/new.py {d.name} で足す")
    c = kit.features(d); keys = (*CHOICE, *MUST, *MAY_BE_EMPTY)
    if miss := [k for k in keys if k not in c]: kit.stop(f"features.json に欄が足りない: {'、'.join(miss)}（ない物は \"\" と書く）")
    if odd := [k for k in keys if not isinstance(c[k], str)]: kit.stop(f"features.json の文字で書く欄に、文字でない物がある: {'、'.join(odd)}")
    for k, ok in CHOICE.items():
        if c[k] not in ok: kit.stop(f"features.json の {k} は {' か '.join(ok)}")
    if empty := [k for k in MUST if not c[k].strip()]: kit.stop(f"features.json の空にできない欄: {'、'.join(empty)}")
    if (c.get("tails") or "") not in ("", *TAILS): kit.stop("features.json の tails は " + " か ".join(TAILS) + "。結んでいなければ空にする")
    if str(c.get("extras") or "").strip() and not str(c.get("left_out") or "").strip(): kit.stop("features.json の extras に書いた飾りを、left_out にも英語で書く。お手本の絵を、飾りのない姿で描いてもらうため")
    if d.name != "sample":
        old = json.loads((kit.ROOT / "sample/features.json").read_text(encoding="utf-8"))
        if none := [k for k, v in (c.get("colors") or {"colors": ""}).items() if not str(v).strip()]: print(f"注意: features.json の colors に、空のままの欄がある: {'、'.join(none)}。色番号は tools/pick.py で絵から取れる")
        if same := [k for k in (*MUST[1:], *MAY_BE_EMPTY) if c[k] and c[k] == old[k]]: print(f"注意: 完成例の文のままの欄がある: {'、'.join(same)}")
    return {**{k: c[k].strip().rstrip(".") for k in keys}, "tails": c.get("tails") or "", "left_out": str(c.get("left_out") or "").strip().rstrip(".")}


def build(h, c):
    up = lambda s: s[:1].upper() + s[1:]; n, f, z, _ = numbers(h, c["bottom"], c["hair_length"], c["ear"], c["solid"], c["tails"]); skirt = c["bottom"] == "skirt"; also = f" {up(c['legs'])}." if c["legs"] else ""
    v = {**c, **{"n_" + k: x for k, x in n.items()}, **{"f_" + k: x for k, x in f.items()}, **{"h_" + k: x for k, x in z.items()},
         "KIND": c["kind"], "TAILS": TAIL.format(TAILS[c["tails"]], {"twin": 15, "pony": 20}[c["tails"]], CLEAR[c["tails"]]) if c["tails"] else "", "n_body": n["neck"] + n["torso"], "HEADS": h, "TOTAL": sum(n.values()), "HEAD": 100 - z["chin"], "BUILD": BUILD[h], "f_sleeves_up": up(f["sleeves"]), "sleeves": up(c["sleeves"]), "shoes": up(c["shoes"]),
         "EAR": c["ear"] or "both ears are hidden under the hair", "EAR_COLOUR": f"- ear: coral red, rim and inside alike. {up(c['ear'])}. Fill its whole outline from the first image in every view that shows it, the front view included; no hair colour inside that outline\n" if c["ear"] else "",
         "EAR_HIDDEN": " Which ear shows follows the list below, not the chart." if c["ear"] else " The coral ear on the chart is not part of this figure; hair covers its place.",
         "MARKS": (f"Also on the figure: {c['marks']}. " if c["marks"] else "") + (f"Flat painted colour on the facets, not extra geometry: {c['painted']}." if c["painted"] else "") + (f"{' ' if c['painted'] else ''}Left out of this figure on purpose: {c['left_out']}. Where the second image shows them, draw the plain hair, skin or cloth that lies underneath." if c.get("left_out") else "") + "\n",
         "SOLID": f"- Built as real folded geometry from about {n['solid']} triangles: {c['solid']}.\n" if c["solid"] else "", "SOLID_COLOUR": f"- {c['solid']}: magenta\n" if c["solid"] else "", "PAINTED": f"the {c['painted']} and " if c["painted"] else "", "hair_side": f" {up(c['hair_side'])}." if c["hair_side"] else ""}
    if skirt:
        v.update(CALM="On the skirt the tone changes in a clear step from panel to panel and again at every fold that runs across it, so each panel and each row can be told apart. On a leg the tone changes from one long side to the next and again at the knee.",
                 BOTTOM=f"- Skirt about {n['skirt']}: {f['skirt']}. It is {c['bottom_look']}.\n- Legs about {n['legs']}: {f['legs']}.{also}", BOTTOM_LINES=f"The skirt has {f['skirt']}. {up(f['legs'])}.",
                 BOTTOM_COLOURS="- skirt: violet, only below the hem line of the top. Cloth seen through an open front above that line, down to the hem line itself, is torso and stays blue\n- both legs, including any socks: green",
                 HEIGHTS=f"the knees at {z['knee']}, and, unless the second image shows them longer or shorter against the knees, the hem of the top at {z['jacket']} and the skirt hem at {z['skirt']}")
    else:
        v.update(CALM="On a trouser leg the tone changes in a clear step from one long side to the next and again at the knee.",
                 BOTTOM=f"- Trousers: the hips about {n['hips']}, {f['hips']}; then two separate trouser legs about {n['legs']} together: {f['trouser_legs']}. They are {c['bottom_look']}. In the front and the back view a clear white gap runs between the two trouser legs from the crotch down to the shoes.{also}",
                 BOTTOM_LINES=f"The hips are {f['hips']}. {up(f['trouser_legs'])}.", BOTTOM_COLOURS="- hips of the trousers, from the hem of the top down to the crotch: violet\n- both legs below the crotch, trousers, socks and bare skin alike: green",
                 HEIGHTS=f"the crotch at {z['crotch']}, the knees at {z['knee']}, and, unless the second image shows it longer or shorter against the hips, the hem of the top at {z['jacket']}")
    if c["hair_length"] == "long": v["HEIGHTS"] = "the tips of the long back hair as low as in the second image, " + v["HEIGHTS"]
    return [(kit.ROOT / f"prompts/{k}.txt").read_text(encoding="utf-8").format(**v) for k in ("reference", "parts")]


PASTE = """# 画像AIに貼る手順

いっしょに作業しているAIが絵を描けないときに、あなたが画像AIに頼むための手順です。渡した絵をもとに描き直せる画像AIを使います。たとえば、ブラウザで開く ChatGPT です。絵を2枚付けて文を送れる物なら、ほかでもかまいません。「作業のAI」は、キャラを作ってくれているAIのことです。

頼む絵は2種類で、先に A、あとで B です。迷ったら、作業のAIに「次に貼る絵と文、保存する名前と場所を教えて」と聞いてください。

使う絵と文は、この手順書と同じ `ask` フォルダに入っています。

    {ask}

できた絵は、その1つ上のフォルダに置きます。

    {up}

## A. お手本の絵

角ばった姿のキャラが、前・右前・右・後ろの4つの向きで、横に並んだ絵を描いてもらいます。角や羽、帽子などの飾りは、あとで足すので、わざと描かないように頼んでいます。なくても、まちがいではありません。描いた例は、キットの `sample` フォルダの `reference.png` です。

1. 画像AIで新しい会話を開く。
2. `1-1_layout.png` を付け、そのあとで `1-2_character.png` を付ける。1枚ずつ付けると、順番をまちがえにくい。順番が逆だと、頭の大きさがくずれる。
3. `1_reference.txt` を開き、文を全部貼って送る。英語の文は、読まなくてもよい。絵の形を選べるときは、横長（3:2）にする。選べなければ、そのまま送る。
4. できた絵を PNG で保存し、名前を `{ref}.png` に変えて、上に書いた「1つ上のフォルダ」に置く。名前の終わりの `.png` が見えない画面では、`{ref}` とだけ付ける。PNG を選べなければ、保存できた形のまま同じ場所に置く。作業のAIが PNG に変えます。
5. 作業のAIに「保存した」と伝える。使える絵かどうかは作業のAIが見るので、迷っても、そのまま保存してよい。そのキャラに見えないときは、「保存した。前髪が短い」のように、違う所もいっしょに伝える。

描き直しを頼まれたら、もう一度 1 から行います。前の絵は消さずに残し、新しい絵の名前は、フォルダにあるいちばん大きい番号の、次の番号にします（`reference_1.png` があれば `reference_2.png`）。

画像AIは毎回ちがう絵を描くので、うまくいかないことはよくあります。3回とも使えなければ、お手本の絵なしで進められます。使える回数がなくなったときは、回数が戻ってから続けられます。

## B. 色分けの絵

お手本が決まると、作業のAIが `ask` フォルダに `2_parts.txt` と絵2枚を足します。それから始めます。

色分けの絵は、髪や服の大きさを測るための絵です。髪は黄土色、服は青や紫のように、実際とは違う色で塗られます。めがねやボタン、模様も消えます。それで問題ありません。できあがりの3Dは、元のキャラの色になります。描いた例は、キットの `sample` フォルダの `parts.png` です。

1. 画像AIで新しい会話を開く。
2. `2-1_reference.png` を付け、そのあとで `2-2_layout.png` を付ける。
3. `2_parts.txt` を開き、文を全部貼って送る。絵の形を選べるときは、横長（3:2）にする。選べなければ、そのまま送る。
4. できた絵を PNG で保存し、名前を `{parts}.png` に変えて、A と同じフォルダに置く。名前の終わりの `.png` が見えない画面では、`{parts}` とだけ付ける。PNG を選べないときは、A と同じ。
5. 作業のAIに「保存した」と伝える。

描き直しを頼まれたら、もう一度 1 から行います。A と同じように、いちばん大きい番号の、次の番号にします（`parts_1.png` があれば `parts_2.png`）。
"""


def free(d, stem, end=""):
    """いちばん大きい番号の、次の名前。"""
    return f"{stem}_{max([0] + [int(n) for p in d.glob(f'{stem}_*{end}') if (n := p.name[len(stem) + 1:len(p.name) - len(end)]).isdecimal()]) + 1}"


def main(name, h="2.9"):
    d = kit.folder(name); c = features(d); lay = kit.ROOT / "layouts" / f"{h}_{c['bottom']}_{c['hair_length']}.png"
    if not (d / "source.png").is_file(): kit.stop("元の絵 source.png がない")
    if h != "2.9": print(f"注意: 約{h}頭身で用意できるのは、絵を頼む所まで。もとになる形と check.py は約2.9頭身だけ。もう一度動かすときも --heads {h} を付ける")
    o = d / "ask"; o.mkdir(exist_ok=True); first, second = build(h, c)
    if (d / "reference.png").is_file() and (o / "2-1_reference.png").is_file() and not kit.same_picture(o / "2-1_reference.png", d / "reference.png"):
        for p in sorted(d.glob("parts*.png")): new = free(d, "unused_parts", ".png") + ".png"; p.rename(d / new); print(f"注意: お手本の絵が変わったので、前の色分けの絵 {p.name} の名前を {new} に変えた。色分けの絵も描き直す")
    w = lambda f, s: (o / f).write_text(s, encoding="utf-8", newline="\n")
    w("1_reference.txt", first); shutil.copyfile(lay, o / "1-1_layout.png"); shutil.copyfile(d / "source.png", o / "1-2_character.png"); w("how_to_paste.md", PASTE.format(ask=o, up=d, ref=free(d, "reference", ".png"), parts=free(d, "parts", ".png")))
    if x := str(kit.features(d).get("extras") or "").strip(): print(f"飾り（extras）: {x}\nお手本の絵に描かない物（left_out）: {c['left_out']}\n  飾りが1つ残らず left_out にもあるかを見る。抜けていると、お手本の絵に描かれて、髪や服の寸法を測りまちがえる")
    ask = f"{o / '1_reference.txt'}\n  1枚目（直す絵）1-1_layout.png、2枚目（参考の絵）1-2_character.png\n  できた絵は {d / free(d, 'reference', '.png')}.png に。描き直すたびに、番号を増やす"
    if (d / "reference.png").is_file():
        print("お手本の絵は reference.png に決まっている。" + ("色分けの絵 parts.png もある" if (d / "parts.png").is_file() else "次は、色分けの絵"))
        w("2_parts.txt", second); shutil.copyfile(d / "reference.png", o / "2-1_reference.png"); shutil.copyfile(lay, o / "2-2_layout.png")
        print(f"色分けの絵: {o / '2_parts.txt'}\n  1枚目（直す絵）2-1_reference.png、2枚目（参考の絵）2-2_layout.png\n  できた絵は {d / free(d, 'parts', '.png')}.png に。描き直すたびに、番号を増やす")
        print(f"（お手本の絵を描き直すときだけ使う物: {ask}）")
    else:
        print(f"お手本の絵: {ask}\n色分けの絵を頼む文は、選んだお手本を reference.png という名前で置いてから、もう一度この命令を動かすとできる")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0].startswith("-"): raise SystemExit(__doc__)
    h = a[a.index("--heads") + 1] if "--heads" in a[:-1] else "2.9"
    if h not in BUILD: kit.stop("--heads は " + " / ".join(BUILD))
    main(a[0], h)
