"""見本の色。base/paint.py から作った例。"""
C = dict(
    hair="6b4f4c", hair_shade="50393a", hair_light="a57667", skin="fed3ba", skin_shade="ecb59a", blush="f9a48f",
    eye_white="fff4ec", eye_shade="ecd2c6", iris_top="43271f", iris_mid="63392a", iris_low="cf8a35", iris_glow="e0a549", pupil="3a2019", light="fffaf4", glow="f3c98a", lash="3b2522", brow="5a3f3a", mouth="7a4a40",
    cream="fce6cc", cream_shade="dfc19a", white="fbf6f0", teal="3d6266", teal_shade="304f54", shoe="7a5146", sole="5c3d35", button="b97f45", red="e2583f", green="5c8a4a", sock_line="dfc19a")


def paint(p):
    hair(p); skin(p); face(p); clothes(p)


def hair(p):
    p.fill("hair", C["hair"]); p.fill("hairin", C["hair_shade"])
    p.fade("hair", [(.98, .78), (1.07, .85), (1.20, .93), (1.45, 1.10)])
    for z in (1.281, 1.234):                                                   # 本人の右のこめかみの、2本のピン
        p.line("hair", [(-.256, z + .010), (-.180, z - .011)], .025, C["red"])


def skin(p):
    p.fill("face hand ear", C["skin"]); p.fill("neck", C["skin_shade"]); p.inner_ear(C["skin_shade"])


def face(p):
    p.hair_shadow("f2bfa5")
    p.crease("e6ae93")
    p.eyes(white=C["eye_white"], shade=C["eye_shade"], iris=[(.80, C["iris_top"]), (.38, C["iris_mid"]), (.14, C["iris_low"]), (0, C["iris_glow"])], pupil=C["pupil"], light=C["light"], glow=C["glow"])
    p.fill("lash", C["lash"]); p.fill("brow", C["brow"]); p.fill("mouth", C["mouth"])
    p.blush(C["blush"], style="lines")


def clothes(p):
    p.fill("body", C["cream"]); p.band("body", .608, .640, "eed4b3")
    p.poly("body", [(-.086, .60), (-.060, .765), (-.050, .905), (-.070, .97), (.070, .97), (.050, .905), (.060, .765), (.086, .60)], C["teal"])      # 上着のあいだに見える服
    p.line("body", [(-.066, .742), (.066, .742)], .008, C["teal_shade"])
    p.poly("body", [(-.030, .876), (-.030, .97), (.030, .97), (.030, .876)], "eee9e4")
    p.dots("body", [(.078, .822), (.086, .742), (.098, .668)], .015, C["button"])      # 本人の左にボタン3つ
    for r, c in ((.055, C["cream_shade"]), (.050, C["white"])):                # 丸いえり
        p.dots("body", [(.046, .952)], r, c, mirror=True)
    p.band("body", .945, 1, C["white"], side="back")
    p.fill("sleeve", C["cream"]); p.arm(.80, 1, "eed4b3")                       # 袖と、袖口
    p.fill("skirt", C["teal"]); p.sector("skirt", [(20, 58), (92, 126), (162, 180)], C["teal_shade"])
    p.poly("sleeve", [(-.309, .688), (-.309, .655), (-.267, .655), (-.267, .688), (-.277, .674), (-.288, .688), (-.299, .674)], C["red"])      # 本人の右の袖口だけのチューリップ
    p.poly("sleeve", [(-.309, .655), (-.303, .634), (-.288, .627), (-.273, .634), (-.267, .655)], C["green"])
    p.fill("leg", C["skin"]); p.band("leg", .335, .6, C["skin_shade"]); p.band("leg", 0, .190, C["cream"]); p.band("leg", .150, .164, C["sock_line"])
    p.fill("shoe", C["shoe"]); p.band("shoe", 0, .018, C["sole"])
    p.poly("shoe", [(.058, .066), (.058, .090), (.130, .090), (.130, .066)], "f7e9d2", side="front", mirror=True)      # ストラップの上に見える靴下
