"""キャラの色。色の表と、塗る順番。作るキャラに合わせて、このファイルを書きかえる。

- あとに書いた物が、上に重なる。位置は shape.py と同じ座標で書く。
- 面の向きによる明るさの差は自動で付く。ここには、影でも光でもない所の色を書く。
- 真っ白と真っ黒は、面の折れ目が見えなくなる。白い服は e8e8e8、黒い服や髪は 2a2a30 くらいを置く。
- 使える塗り方: fill ひと色 / band 高さの帯 / arm 腕の割合 / poly 多角形 / dots 丸 / line 線 / sector 体のまわりの角度 / fade 高さで明暗 / shine 髪のつや
  くわしい書き方は guide/model.md の「段4 色」。
"""
C = dict(
    hair="9a9a9a", hair_shade="6e6e6e", skin="f4d3bf", skin_shade="e0b196", blush="f0a090",
    eye_white="fff6f0", eye_shade="e6d6d0", iris_top="4a4a4a", iris_mid="6a6a6a", iris_low="a0a0a0", pupil="2c2c2c", light="fffdf8", lash="3a3232", brow="5a5050", mouth="8a5048",
    top="d8d8d8", top_shade="b8b8b8", sleeve="d8d8d8", bottom="8a8a8a", bottom_shade="747474", sock="e8e8e8", shoe="6a6a6a", sole="505050")


def paint(p):
    hair(p); skin(p); face(p); clothes(p)


def hair(p):
    p.fill("hair", C["hair"]); p.fill("hairin", C["hair_shade"])
    p.fade("hair", [(.98, .80), (1.07, .87), (1.20, .95), (1.45, 1.08)])      # 毛先へ向けて暗くする


def skin(p):
    p.fill("face hand", C["skin"]); p.fill("neck", C["skin_shade"]); p.fill("ear", C["skin"]); p.inner_ear(C["skin_shade"])


def face(p):
    p.hair_shadow(C["skin_shade"])
    p.eyes(white=C["eye_white"], shade=C["eye_shade"], iris=[(.80, C["pupil"]), (.38, C["iris_top"]), (.14, C["iris_mid"]), (0, C["iris_low"])], pupil=C["pupil"], light=C["light"], round=.5)
    p.fill("lash", C["lash"]); p.fill("brow", C["brow"]); p.fill("mouth", C["mouth"])
    p.blush(C["blush"], style="lines")


def clothes(p):
    p.fill("body", C["top"]); p.band("body", .608, .640, C["top_shade"])      # 上の服と、すその線
    p.fill("sleeve", C["sleeve"])                                             # 半袖は p.arm(.45, 1, C["skin"]) を足す
    p.fill("skirt hips", C["bottom"])
    p.sector("skirt", [(20, 58), (92, 126), (162, 180)], C["bottom_shade"])   # 板1枚おきに暗くして、ひだに見せる
    if p.has("hips"):
        p.fill("leg", C["bottom"])                                            # ズボン。半ズボンなら、中の脚を p.band("leg", 0, すその高さ, C["skin"]) で肌の色にする
    else:
        p.fill("leg", C["skin"]); p.band("leg", .335, .6, C["skin_shade"])    # 素足と、スカートの影
        p.band("leg", 0, .190, C["sock"])                                     # 靴下
    p.fill("shoe", C["shoe"]); p.band("shoe", 0, .018, C["sole"])
