"""完成例の形。base/shape.py から作った。256 ポリゴン。

もとの形（base/shape.py）から変えた所: 本人の右の耳を出した / 本人の左だけに、外へはねる毛先（flick）を足した / つむじ（whorl_b）を .002 高くした。

座標   正面が -Y、上が +Z、キャラ本人の左が +X。床は z=0、全身の高さは 1.5
左右   名前の終わりが _l の点は、右（_r）の写しが自動でできる。mirror=False と書くと写さない
書き方
  b.v("hair", 名前=(x, y, z))            点を置く
  b.f("hair", "点 点 点", "点 点 点 点")   面を張る。点は、ふちに沿って順に並べる。4点以上は、1つ目の点からの扇に割る
  b.loft("leg", "輪の点…", "輪の点…")      2つの輪のあいだを筒に張る。closed=False で輪を閉じない。cut="1010" は、辺ごとに四角を割る向き
  b.move("wide_f_r", (x, y, z))          写した点を1つだけ動かす。いまの位置は b.pos["wide_f_r"]
  b.on_face("iris", .0036, 名前=(x, z))   顔のすぐ手前に置く（目・眉・口）
片側だけの物は、点（b.v）にも面（b.f）にも mirror=False を付け、点の名前の終わりを _l・_r にしない。面の表と裏は自動で決まるので、右回りでも左回りでもよい
点の名前は自由に変えてよい。部品の名前（"hair" など）は変えない。
"""
import math

BOTTOM = "skirt"      # "skirt" か "trousers"
HAIR = "short"        # "short"（肩まで）か "long"（肩より下）
TAILS = ""            # 結んだ髪: "twin"（左右に1つずつ） / "pony"（後ろに1つ） / ""（結ばない）
EARS = "right"            # 見える耳: "right"（本人の右） / "left"（本人の左） / "both" / ""（両方かくれる）
SIMPLE_HANDS = HAIR == "long" or TAILS != ""      # True: 両手 12 ポリゴン / False: 16
SIMPLE_SHOES = HAIR == "long" or TAILS != ""      # True: 両靴 18 ポリゴン / False: 26
FRONT_FOLD = True      # スカートの正面の板の折れ目。False にすると 4 ポリゴン空く
LIMIT = 280           # ポリゴンの合計がこれを超えると止まる。使う人が「増やしてよい」と言ったときだけ書きかえる
SLIM_SLEEVES = False      # True: 細くまっすぐな袖 / False: 袖口の上がふくらんだ袖。ポリゴンの数は同じ


def build(b):
    hair(b); tails(b); fringe(b); face(b); eyes(b); ears(b); neck(b); torso(b); arms(b)
    skirt(b) if BOTTOM == "skirt" else trousers(b)
    shoes(b)


# ---- 髪。上から順に whorl（つむじ）→ crown → upper → wide（いちばん広い所）→ low（あごの高さ）→ tip（毛先）
# 輪の点の高さは、少しずつずらす。全部そろえると、かぶり物に見える。頭のてっぺん 1.5 より上へ出る毛は、部品 "solid" で作る
# _f 前、_fs 斜め前、_s 横、_bs 斜め後ろ、_b 後ろ
def hair(b):
    b.v("hair", mirror=False, whorl_a=(-.045, -.035, 1.498), whorl_b=(.045, .095, 1.502))
    b.v("hair", crown_f=(0, -.160, 1.436), crown_fs_l=(.150, -.122, 1.426), crown_s_l=(.211, .035, 1.430), crown_bs_l=(.150, .195, 1.421), crown_b=(0, .225, 1.430))
    b.v("hair", upper_s_l=(.286, .045, 1.286), upper_b=(0, .310, 1.300))
    b.v("hair", wide_f_l=(.262, -.085, 1.140), wide_s_l=(.322, .050, 1.128), wide_bs_l=(.228, .265, 1.115), wide_b=(0, .328, 1.112))
    b.v("hair", low_f_l=(.240, -.070, 1.000), low_s_l=(.286, .045, 1.008), low_bs_l=(.185, .215, 1.008), low_b=(0, .240, .975))
    b.v("hair", tip_f_l=(.250, -.012, .955))
    b.f("hair", "whorl_a crown_s_r crown_fs_r", "whorl_a crown_fs_r crown_f", "whorl_a crown_f crown_fs_l", "whorl_a crown_fs_l whorl_b", "whorl_b crown_fs_l crown_s_l",
        "whorl_b crown_s_l crown_bs_l", "whorl_b crown_bs_l crown_b", "whorl_b crown_b crown_bs_r", "whorl_b crown_bs_r whorl_a", "whorl_a crown_bs_r crown_s_r", mirror=False)
    b.f("hair", "crown_fs_l wide_f_l upper_s_l", "crown_fs_l upper_s_l crown_s_l", "wide_f_l wide_s_l upper_s_l", "upper_s_l wide_s_l wide_bs_l", "upper_s_l wide_bs_l crown_bs_l",
        "crown_s_l upper_s_l crown_bs_l", "crown_bs_l wide_bs_l upper_b", "wide_bs_l wide_b upper_b", "crown_bs_l upper_b crown_b")
    b.f("hair", "wide_f_l low_f_l low_s_l wide_s_l", "wide_s_l low_s_l low_bs_l wide_bs_l", "wide_bs_l low_bs_l low_b wide_b", *([] if TAILS else ["low_f_l tip_f_l low_s_l"]))
    if TAILS:                              # 結ぶと、頭に残る髪は細くまとまる。同じ名前の点は、上の b.v の数字ではなく、ここの数字で合わせる
        for n, p in dict(wide_s_l=(.292, .050, 1.135), wide_bs_l=(.206, .236, 1.120), wide_b=(0, .292, 1.118), low_f_l=(.222, -.066, 1.012), low_s_l=(.228, .045, 1.030), low_bs_l=(.146, .164, 1.022), low_b=(0, .186, 1.004)).items():
            b.move(n, p)
            if n.endswith("_l"): b.move(n[:-1] + "r", (-p[0], *p[1:]))
    if HAIR == "short" and not TAILS:
        b.v("hair", tip_s_l=(.215, .130, .950), tip_b_l=(.085, .180, .936))
        b.f("hair", "low_s_l tip_s_l low_bs_l", "low_bs_l tip_b_l low_b")
    elif HAIR == "long":                   # 背中へ垂らす。腕の後ろ、背中より少し後ろを通す
        b.v("hair", long1_s_l=(.232, .128, .820), long1_bs_l=(.150, .205, .800), long1_b=(0, .222, .790), long2_s_l=(.190, .172, .585), long2_bs_l=(.100, .196, .545), long2_b=(0, .200, .580))
        b.loft("hair", "low_s_l low_bs_l low_b", "long1_s_l long1_bs_l long1_b", closed=False)
        b.loft("hair", "long1_s_l long1_bs_l long1_b", "long2_s_l long2_bs_l long2_b", closed=False)
    b.v("hair", mirror=False, flick_t=(.302, .010, 1.096), flick_f=(.278, -.010, 1.040), flick_b=(.292, .055, 1.056), flick_tip=(.360, .008, 1.110))      # 本人の左だけの、外へはねる毛先。根元は横の髪の中
    b.f("hair", "flick_t flick_f flick_tip", "flick_f flick_b flick_tip", "flick_b flick_t flick_tip", mirror=False)
    b.v("hairin", under=(0, .030, 1.030))      # 髪の底。下から見たとき、中が空に見えないようにする
    b.f("hairin", "low_f_l low_s_l under", "low_s_l low_bs_l under", "low_bs_l low_b under")


# ---- 結んだ髪。1つの房は、結び目 tie → いちばん太い所 full → 細くなる所 slim → 先 end の筒
# 結び目の輪は、頭の髪の中へ入れる。房は、頭からも腕からも離して下ろす。太さは輪の3点（4点）の間隔、長さは slim と end の高さで変える
def tails(b):
    if TAILS == "twin":                    # _f 前、_b 後ろ、_i 内側（頭の側）
        b.v("hair", tie_f_l=(.232, .044, 1.372), tie_b_l=(.228, .104, 1.370), tie_i_l=(.236, .074, 1.322),
            full_f_l=(.420, -.030, 1.225), full_b_l=(.408, .176, 1.212), full_i_l=(.334, .074, 1.150), slim_f_l=(.446, .000, .935), slim_b_l=(.434, .150, .920), slim_i_l=(.352, .076, .905), end_l=(.398, .090, .690))
        b.loft("hair", "tie_f_l tie_b_l tie_i_l", "full_f_l full_b_l full_i_l"); b.loft("hair", "full_f_l full_b_l full_i_l", "slim_f_l slim_b_l slim_i_l")
        b.f("hair", "slim_f_l slim_b_l end_l", "slim_b_l slim_i_l end_l", "slim_i_l slim_f_l end_l")
    elif TAILS == "pony":                  # _s 横、_t 外側（上）、_u 内側（頭の側）
        b.v("hair", tie_t=(0, .200, 1.412), tie_s_l=(.032, .215, 1.385), tie_u=(0, .240, 1.350), full_t=(0, .425, 1.325), full_s_l=(.112, .385, 1.250), full_u=(0, .340, 1.170),
            slim_t=(0, .455, 1.000), slim_s_l=(.084, .385, .975), slim_u=(0, .325, .950), end=(0, .350, .700))
        b.loft("hair", "tie_t tie_s_l tie_u tie_s_r", "full_t full_s_l full_u full_s_r", mirror=False); b.loft("hair", "full_t full_s_l full_u full_s_r", "slim_t slim_s_l slim_u slim_s_r", mirror=False)
        b.f("hair", "slim_t slim_s_l end", "slim_s_l slim_u end")


# ---- 前髪と、顔の横に落ちる房（lock）。房の数・太さ・長さは、キャラに合わせて作りかえる
# 横から見て浮かないように、房の先は、額の線（y=-.180〜-.203）より .010 を超えて前へ出さない。こめかみ側の房は、顔に沿って後ろへ下げる
def fringe(b):
    b.v("hair", bang_top_l=(.084, -.200, 1.292), bang_gap=(-.032, -.196, 1.240), lock_top_l=(.157, -.124, 1.192), bang_tip_l=(.136, -.150, 1.159), lock_tip_l=(.157, -.102, .972))
    b.v("hair", mirror=False, bang_tip_a=(-.042, -.191, 1.161), bang_tip_b=(.014, -.199, 1.150))
    b.f("hair", "crown_f bang_top_r bang_top_l", "bang_top_r bang_gap bang_top_l", "bang_top_r bang_tip_a bang_gap", "bang_gap bang_tip_b bang_top_l", mirror=False)
    b.f("hair", "crown_f bang_top_l crown_fs_l", "crown_fs_l bang_top_l lock_top_l", "bang_top_l bang_tip_l lock_top_l")
    b.f("hair", "crown_fs_l lock_top_l wide_f_l", "lock_top_l lock_tip_l wide_f_l", "wide_f_l lock_tip_l low_f_l")


# ---- 顔。中央の縦の線で左右に折り、目を置く面を片側ずつ外へ向ける
def face(b):
    b.v("face", forehead=(0, -.180, 1.330), nose=(0, -.203, 1.065), temple_l=(.180, -.088, 1.310), cheek_l=(.178, -.090, 1.075), jaw_l=(.128, -.114, 1.008), chin=(0, -.165, .9825), chin_b=(0, .020, .985))
    b.f("face", "forehead nose cheek_l temple_l", "nose chin jaw_l cheek_l", "chin chin_b jaw_l", "jaw_l chin_b cheek_l")


# ---- 目・眉・口。正面から見た (x, z)。t 上、b 下、i 鼻側、o 耳側、m 中ほど
# 顔から浮かせる長さは、白目 → 瞳 → まつ毛の順に大きくする。まつ毛の両端は小さくして、真横から見たとき飛び出さないようにする
# 顔は nose と cheek_l の高さ（z 1.065〜1.075）で折れている。目の下の端は 1.08 より上に置く。もっと大きい目にするときは、先に nose と cheek_l の z を下げる
def eyes(b):
    b.on_face("eyewhite", .0020, white_ti_l=(.056, 1.156), white_bi_l=(.063, 1.101), white_bo_l=(.120, 1.101), white_to_l=(.143, 1.136))
    b.f("eyewhite", "white_ti_l white_bi_l white_bo_l white_to_l")
    b.on_face("iris", .0036, iris_ti_l=(.058, 1.158), iris_bi_l=(.064, 1.102), iris_bo_l=(.115, 1.102), iris_to_l=(.121, 1.146))
    b.f("iris", "iris_ti_l iris_bi_l iris_bo_l iris_to_l")
    b.on_face("lash", .0050, lash_ti_l=(.054, 1.166), lash_bi_l=(.044, 1.151), lash_end_l=(.162, 1.130))
    b.on_face("lash", .0080, lash_tm_l=(.086, 1.170), lash_bm_l=(.084, 1.153), lash_to_l=(.130, 1.155), lash_bo_l=(.123, 1.142))
    b.f("lash", "lash_ti_l lash_bi_l lash_bm_l lash_tm_l", "lash_tm_l lash_bm_l lash_bo_l lash_to_l", "lash_to_l lash_bo_l lash_end_l")
    b.on_face("brow", .0030, brow_i_l=(.066, 1.234), brow_o_l=(.114, 1.226), brow_t_l=(.088, 1.2385))
    b.f("brow", "brow_i_l brow_t_l brow_o_l")
    b.on_face("mouth", .0040, mouth_l=(.021, 1.046), mouth_top=(0, 1.0405), mouth_low=(0, 1.0375))
    b.f("mouth", "mouth_l mouth_top mouth_low")


# ---- 見える耳（片耳 3 ポリゴン）。耳を出す側は、横の髪（wide_f と low_f）を耳の後ろへ引く。この2つの名前を変えたら、ここも直す
def ears(b):
    for s in {"right": "r", "left": "l", "both": "lr"}.get(EARS, ""):
        m = 1 if s == "l" else -1
        b.move(f"wide_f_{s}", b.pos[f"wide_f_{s}"] + (-.030 * m, .040, .010)); b.move(f"low_f_{s}", b.pos[f"low_f_{s}"] + (-.035 * m, .040, -.002))
        at = dict(tf=(.186, -.097, 1.122), tb=(.220, -.068, 1.126), mid=(.238, -.062, 1.092), low=(.184, -.090, 1.040), back=(.222, -.038, 1.054))
        b.v("ear", mirror=False, **{f"ear_{k}_{s}": (x * m, y, z) for k, (x, y, z) in at.items()})
        b.f("ear", f"ear_tf_{s} ear_low_{s} ear_mid_{s} ear_tb_{s}", f"ear_mid_{s} ear_low_{s} ear_back_{s}", mirror=False)


def neck(b):
    b.v("neck", neck_tf_l=(.050, -.045, 1.020), neck_tb=(0, .050, 1.035), neck_bf_l=(.055, -.050, .930), neck_bb=(0, .055, .930))
    b.f("neck", "neck_tf_l neck_tf_r neck_bf_r neck_bf_l", mirror=False); b.f("neck", "neck_tf_l neck_bf_l neck_bb neck_tb")


# ---- 胴。上から collar（えり）→ shoulder（肩）→ armpit（わき）→ hem_top（上の服のすそ）。_f 前、_b 後ろ
# 肩とわきの4点のあいだは、面を張らずに開けてある。arms() の袖が同じ4点から始まって、ふさぐ
def torso(b):
    b.v("body", collar_f_l=(.060, -.058, .960), collar_b_l=(.045, .056, .966), shoulder_f_l=(.126, -.082, .905), shoulder_b_l=(.126, .076, .908),
        armpit_f_l=(.134, -.108, .765), armpit_b_l=(.134, .102, .765), hem_top_f_l=(.184, -.140, .608), hem_top_b_l=(.184, .134, .608))
    b.f("body", "collar_f_l collar_f_r shoulder_f_r shoulder_f_l", "shoulder_f_l shoulder_f_r armpit_f_r armpit_f_l", "armpit_f_l armpit_f_r hem_top_f_r hem_top_f_l", mirror=False)
    b.f("body", "collar_b_r collar_b_l shoulder_b_l shoulder_b_r", "shoulder_b_r shoulder_b_l armpit_b_l armpit_b_r", "armpit_b_r armpit_b_l hem_top_b_l hem_top_b_r", mirror=False)
    b.f("body", "collar_f_l shoulder_f_l shoulder_b_l collar_b_l", "armpit_f_l hem_top_f_l hem_top_b_l armpit_b_l")


# ---- 腕と手。素肌の腕も "sleeve" で作り、色で分ける。_of 外の前、_ob 外の後ろ、_ib 内の後ろ、_if 内の前
# elbow の輪は、ふくらんだ袖では、いちばん太い所に置く。細い袖では、肩と袖口のまん中に置く。ここで腕が曲がるので、細い袖でも消さない
def arms(b):
    b.v("sleeve", elbow_of_l=(.318, -.070, .706), elbow_ob_l=(.318, .072, .706), elbow_ib_l=(.206, .070, .642), elbow_if_l=(.206, -.070, .642))
    b.v("sleeve", cuff_of_l=(.340, -.044, .640), cuff_ob_l=(.340, .048, .640), cuff_ib_l=(.262, .046, .594), cuff_if_l=(.262, -.044, .594))
    if SLIM_SLEEVES:                       # 肩の輪と袖口の輪のまん中へ、ひじの輪を移す
        for e, s, c in zip(("of", "ob", "ib", "if"), ("shoulder_f", "shoulder_b", "armpit_b", "armpit_f"), ("cuff_of", "cuff_ob", "cuff_ib", "cuff_if")):
            for side in "lr": b.move(f"elbow_{e}_{side}", (b.pos[f"{s}_{side}"] + b.pos[f"{c}_{side}"]) / 2)
    b.loft("sleeve", "shoulder_f_l shoulder_b_l armpit_b_l armpit_f_l", "elbow_of_l elbow_ob_l elbow_ib_l elbow_if_l", cut="1010")
    b.loft("sleeve", "elbow_of_l elbow_ob_l elbow_ib_l elbow_if_l", "cuff_of_l cuff_ob_l cuff_ib_l cuff_if_l")
    b.v("hand", wrist_of_l=(.3365, -.0412, .6415), wrist_ob_l=(.3365, .0450, .6415), wrist_ib_l=(.2625, .0432, .5980), wrist_if_l=(.2625, -.0412, .5980))
    if SIMPLE_HANDS:
        b.v("hand", finger_o_l=(.396, .002, .568), finger_i_l=(.342, .002, .522))
        b.f("hand", "wrist_of_l wrist_if_l finger_i_l finger_o_l", "wrist_ib_l wrist_ob_l finger_o_l finger_i_l", "wrist_of_l finger_o_l wrist_ob_l", "wrist_ib_l finger_i_l wrist_if_l")
    else:
        b.v("hand", finger_o_l=(.396, -.030, .568), finger_i_l=(.342, -.030, .522), finger_b_l=(.372, .034, .545))
        b.f("hand", "wrist_of_l wrist_if_l finger_i_l finger_o_l", "wrist_ob_l finger_b_l wrist_ib_l", "finger_b_l finger_i_l wrist_ib_l", "wrist_of_l finger_o_l wrist_ob_l",
            "finger_o_l finger_b_l wrist_ob_l", "wrist_ib_l finger_i_l wrist_if_l", "finger_o_l finger_i_l finger_b_l")


# ---- スカート（板10枚）と脚。waist は上の服の中へ入れる。すそ hem の (幅の半分, 奥行きの半分, 高さ) を変えると、広がりと丈が変わる
def skirt(b):
    waist, hem = (.156, .116, .640), (.292, .226, .366)
    for i, deg in enumerate((20, 58, 92, 126, 162)):      # 板の境目の向き。0 が正面、180 が真後ろ
        s, c = math.sin(math.radians(deg)), -math.cos(math.radians(deg))
        b.v("skirt", **{f"waist{i}_l": (waist[0] * s, waist[1] * c, waist[2]), f"hem{i}_l": (hem[0] * s, hem[1] * c + .004, hem[2])})
    b.f("skirt", "waist4_l waist4_r hem4_r hem4_l", mirror=False); b.f("skirt", *(f"waist{i}_l waist{i + 1}_l hem{i + 1}_l hem{i}_l" for i in (1, 2, 3)))
    if FRONT_FOLD:
        b.v("skirt", fold0_l=tuple(b.pos["waist0_l"] * .45 + b.pos["hem0_l"] * .55))
        b.f("skirt", "waist0_r waist0_l fold0_l fold0_r", "fold0_r fold0_l hem0_l hem0_r", mirror=False); b.f("skirt", "waist0_l waist1_l fold0_l", "fold0_l waist1_l hem1_l", "fold0_l hem1_l hem0_l")
    else:
        b.f("skirt", "waist0_r waist0_l hem0_l hem0_r", mirror=False); b.f("skirt", "waist0_l waist1_l hem1_l hem0_l")
    b.v("leg", thigh_i_l=(.030, -.056, .500), thigh_o_l=(.150, -.056, .500), thigh_b_l=(.090, .064, .490), knee_i_l=(.038, -.052, .312), knee_o_l=(.142, -.052, .312), knee_b_l=(.090, .056, .312),
        ankle_i_l=(.046, -.054, .090), ankle_o_l=(.139, -.054, .090), ankle_b_l=(.091, .060, .090))
    b.loft("leg", "thigh_i_l thigh_o_l thigh_b_l", "knee_i_l knee_o_l knee_b_l"); b.loft("leg", "knee_i_l knee_o_l knee_b_l", "ankle_i_l ankle_o_l ankle_b_l")


# ---- ズボン。股の前と後ろの中央の点を、左右の脚でいっしょに使い、すき間を作らない
# 半ズボン: 筒を cuff のかわりに z .33 ほどで止め、その中へ skirt() と同じ三角の細い脚（thigh・knee・ankle）を入れる。どちらも部品の名前は "leg"
def trousers(b):
    b.v("hips", belt_f_l=(.158, -.122, .640), belt_b_l=(.158, .116, .640), hip_f_l=(.186, -.112, .500), hip_b_l=(.186, .110, .500), crotch_f=(0, -.108, .490), crotch_b=(0, .106, .490))
    b.f("hips", "belt_f_r belt_f_l crotch_f", "belt_b_r belt_b_l crotch_b", mirror=False)
    b.f("hips", "belt_f_l hip_f_l crotch_f", "belt_b_l hip_b_l crotch_b", "belt_f_l belt_b_l hip_b_l hip_f_l")
    b.v("leg", knee_fi_l=(.026, -.080, .312), knee_fo_l=(.166, -.080, .312), knee_bo_l=(.166, .084, .312), knee_bi_l=(.026, .084, .312),
        cuff_fi_l=(.024, -.080, .072), cuff_fo_l=(.166, -.080, .072), cuff_bo_l=(.166, .090, .072), cuff_bi_l=(.024, .090, .072))
    b.loft("leg", "crotch_f hip_f_l hip_b_l crotch_b", "knee_fi_l knee_fo_l knee_bo_l knee_bi_l")
    b.loft("leg", "knee_fi_l knee_fo_l knee_bo_l knee_bi_l", "cuff_fi_l cuff_fo_l cuff_bo_l cuff_bi_l")


# ---- 靴。足首の口は脚と同じ形にして、見下ろしたときのすき間をなくす
# ブーツ: 口（ankle_top）を高く上げて少し広げる。つま先（toe_i・toe_o）の y も -.150 くらいまで前へ出すか、SIMPLE_SHOES = True にする。ズボンのすそを入れるときは、cuff の4点を口の内側まで細くして、口のすぐ下で止める
def shoes(b):
    b.v("shoe", ankle_top_i_l=(.043, -.057, .100), ankle_top_o_l=(.142, -.057, .100), ankle_top_b_l=(.091, .068, .100),
        sole_fi_l=(.028, -.160, 0), sole_fo_l=(.162, -.160, 0), sole_bo_l=(.160, .078, 0), sole_bi_l=(.030, .078, 0))
    if SIMPLE_SHOES:
        b.f("shoe", "ankle_top_i_l ankle_top_o_l sole_fo_l sole_fi_l", "ankle_top_o_l ankle_top_b_l sole_bo_l sole_fo_l", "ankle_top_i_l sole_fi_l sole_bi_l ankle_top_b_l")
    else:
        b.v("shoe", toe_i_l=(.026, -.128, .056), toe_o_l=(.164, -.128, .056))
        b.f("shoe", "ankle_top_i_l ankle_top_o_l toe_o_l toe_i_l", "toe_i_l toe_o_l sole_fo_l sole_fi_l", "ankle_top_o_l ankle_top_b_l sole_bo_l sole_fo_l toe_o_l",
            "ankle_top_i_l toe_i_l sole_fi_l sole_bi_l ankle_top_b_l")
    b.f("shoe", "ankle_top_b_l sole_bi_l sole_bo_l", "sole_fi_l sole_fo_l sole_bo_l sole_bi_l")
