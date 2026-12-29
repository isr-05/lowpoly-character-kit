"""完成例の骨・重み・動き。python tools/rig.py sample で、骨と動き入りの .glb になる。

骨    名前: (親, 付け根の位置)。名前の終わりが .L の骨は、右（.R）の写しが自動でできる
重み  ("骨:割合 骨:割合", "その割合で動く点の名前")。合計は 1、骨は4本まで。左だけ書けば、右は写す
角度  {"骨の名前": (x, y, z)} の度。立ち姿が 0。x は + で、体なら前かがみ、腕と脚なら後ろへ。y は + で、上の端が本人の左へ傾く向き（左腕は − で外へ上がる）。z は + で、本人の左側が後ろへ回る向き
      骨のほかに書ける物: blink（まばたき。0 で開く、1 で閉じる）、pin（1 で、足を元の場所に残す。両足を床につけた動きだけで使う）、lift（床から浮かせる高さ）、seat（座るとき、スカートの後ろと横を持ち上げる角度）
"""
import math

BONES = {
    "Hips": (None, (0, 0, .540)), "Spine": ("Hips", (0, 0, .620)), "Chest": ("Spine", (0, 0, .740)), "Neck": ("Chest", (0, 0, .938)), "Head": ("Neck", (0, 0, 1.000)),
    "HairFront": ("Head", (0, -.180, 1.300)), "HairBack": ("Head", (0, .220, 1.150)), "HairSide.L": ("Head", (.250, -.060, 1.160)),
    "Clavicle.L": ("Chest", (.040, 0, .902)), "UpperArm.L": ("Clavicle.L", (.125, 0, .860)), "Forearm.L": ("UpperArm.L", (.222, 0, .745)), "Hand.L": ("Forearm.L", (.300, 0, .630)),
    "Thigh.L": ("Hips", (.090, 0, .500)), "Shin.L": ("Thigh.L", (.090, 0, .312)), "Foot.L": ("Shin.L", (.091, 0, .095)),
    "SkirtF.L": ("Hips", (.070, -.112, .640)), "SkirtF2.L": ("SkirtF.L", (.070, -.170, .490)), "SkirtS.L": ("Hips", (.178, 0, .610)), "SkirtB.L": ("Hips", (.070, .130, .610)),      # 横と後ろは、上着のすその高さで曲げる。スカートが上着から突き出ない
}

WEIGHTS = [
    ("Head:1", "whorl_a whorl_b crown_f crown_fs_l crown_s_l crown_bs_l crown_b upper_s_l upper_b wide_f_l wide_s_l wide_bs_l wide_b bang_top_l bang_gap lock_top_l under"),
    ("Head:.55 HairSide.L:.45", "low_f_l low_s_l"), ("Head:.55 HairBack:.45", "low_bs_l low_b"), ("Head:.3 HairSide.L:.7", "tip_f_l flick_t flick_f flick_b flick_tip"), ("Head:.3 HairBack:.7", "tip_s_l tip_b_l"),
    ("Head:.2 HairFront:.8", "bang_tip_a bang_tip_b bang_tip_l"), ("Head:.15 HairSide.L:.85", "lock_tip_l"),
    ("Head:1", "forehead nose temple_l cheek_l jaw_l chin chin_b mouth_l mouth_top mouth_low ear_tf_l ear_tb_l ear_mid_l ear_low_l ear_back_l"),
    ("Head:1", "white_ti_l white_bi_l white_bo_l white_to_l iris_ti_l iris_bi_l iris_bo_l iris_to_l lash_ti_l lash_bi_l lash_tm_l lash_bm_l lash_to_l lash_bo_l lash_end_l brow_i_l brow_o_l brow_t_l"),
    ("Neck:.5 Head:.5", "neck_tf_l neck_tb"), ("Neck:.5 Chest:.5", "neck_bf_l neck_bb"), ("Chest:1", "collar_f_l collar_b_l"),
    ("Chest:.80 Clavicle.L:.12 UpperArm.L:.08", "shoulder_f_l shoulder_b_l"), ("Chest:1", "armpit_f_l armpit_b_l"),      # 腕の骨に強く付けると、腕を上げたとき胸の模様が引っぱられる
    ("Hips:.2 Spine:.3 SkirtF.L:.5", "hem_top_f_l"), ("Hips:.6 Spine:.4", "hem_top_b_l"),      # 上着の前のすそは、しゃがむとスカートに少し押し上げられる
    ("UpperArm.L:.1 Forearm.L:.9", "elbow_of_l elbow_if_l"), ("UpperArm.L:.4 Forearm.L:.6", "elbow_ob_l elbow_ib_l"), ("Forearm.L:1", "cuff_of_l cuff_ob_l cuff_ib_l cuff_if_l"),
    ("Hand.L:1", "wrist_of_l wrist_ob_l wrist_ib_l wrist_if_l finger_o_l finger_i_l finger_b_l"),
    ("Hips:.6 Spine:.4", "waist0_l waist1_l"), ("SkirtS.L:1", "waist2_l"), ("SkirtB.L:.7 SkirtS.L:.3", "waist3_l"), ("SkirtB.L:1", "waist4_l"),
    ("SkirtF.L:.75 SkirtF.R:.25", "fold0_l"), ("SkirtF2.L:.75 SkirtF2.R:.25", "hem0_l"), ("SkirtF.L:.35 SkirtF2.L:.35 SkirtS.L:.3", "hem1_l"), ("SkirtS.L:1", "hem2_l"), ("SkirtB.L:.7 SkirtS.L:.3", "hem3_l"), ("SkirtB.L:.75 SkirtB.R:.25", "hem4_l"),
    ("Hips:.3 Thigh.L:.7", "thigh_i_l thigh_o_l thigh_b_l"), ("Thigh.L:.4 Shin.L:.6", "knee_i_l knee_o_l"), ("Shin.L:1", "knee_b_l"),
    ("Foot.L:1", "ankle_i_l ankle_o_l ankle_b_l ankle_top_i_l ankle_top_o_l ankle_top_b_l toe_i_l toe_o_l sole_fi_l sole_fo_l sole_bo_l sole_bi_l"),
]

# 目を閉じたときの、点の行き先（正面から見た x, z）。瞳と白目は、まつ毛の線の後ろへたたむ
BLINK = dict(
    lash_ti_l=(.052, 1.1265), lash_bi_l=(.047, 1.1165), lash_tm_l=(.086, 1.1165), lash_bm_l=(.084, 1.1015), lash_to_l=(.130, 1.1175), lash_bo_l=(.124, 1.1040), lash_end_l=(.161, 1.1235),
    white_ti_l=(.062, 1.1140), white_bi_l=(.064, 1.1125), white_bo_l=(.120, 1.1090), white_to_l=(.128, 1.1105), iris_ti_l=(.064, 1.1140), iris_bi_l=(.066, 1.1125), iris_bo_l=(.115, 1.1090), iris_to_l=(.118, 1.1105))


# ---- スカート。脚の角度から、スカートの骨の角度を決める。動きの側に Skirt… を書くと、その分が足される
FRONT, BACK = 1, 1      # 脚が布から出たら、前か後ろを 1.08、1.16 と少しずつ上げる。上の服とスカートが当たったら、逆に .92 くらいまで下げる
FOLD, SIDE, SPREAD = .8, 14, 8      # しゃがんだとき前の布を折り返す割合（FRONT_FOLD = False の体と、すその細いスカートでは .5 以下）、横へ広げる角度、前の布を左右へ開く角度


def skirt(a):
    up = [-a.get("Thigh." + s, (0,))[0] for s in "LR"]; bend = [a.get("Shin." + s, (0,))[0] for s in "LR"]; out = {}
    f, r = [front(u, k) for u, k in zip(up, bend)], [back(u, k) for u, k in zip(up, bend)]
    for i, s in enumerate("LR"):
        F, B = max(f[i], f[1 - i] / 2), max(r[i], r[1 - i] / 2, a.get("seat", 0)); m = 1 if s == "L" else -1
        fold = FOLD * F * min(1, max(0, bend[i] / 60)); side = SIDE * min(1, max(0, up[i] / 90)) * min(1, max(0, bend[i] / 60)) + .3 * a.get("seat", 0)
        out["SkirtF." + s] = (-F, -SPREAD * min(1, F / 30) * m, 0); out["SkirtF2." + s] = (fold, 0, 0); out["SkirtB." + s] = (B, 0, 0); out["SkirtS." + s] = (.3 * (B - F), -side * m, 0)
    return out


# 布を持ち上げる角度。up は脚を前へ上げた角度、bend はひざを曲げた角度。数字は、脚が布から出ない所を、角度を変えながら探した値
def front(up, bend): return 0 if up <= 0 else FRONT * (max(.14 * up, .74 * up - .11 * bend - 25, 1.15 * up - .18 * bend - 49.5) + 3.7 * min(1, max(0, (up - 35) / 20)))
def back(up, bend): return BACK * 1.1 * max(0, -.2 * up, -1.65 * up + 1.07 * bend - 80)


# ---- 動き
c = lambda t: math.cos(2 * math.pi * t)
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def hold(t, a, b, d, e): return ease((t - a) / (b - a)) * (1 - ease((t - d) / (e - d)))      # a〜b で入り、d〜e で戻る
def times(k, a): return {n: tuple(k * v for v in x) for n, x in a.items()}
def both(**k): return {f"{n}.{s}": (x, 0, 0) for n, x in k.items() for s in "LR"}


def add(*ds):
    out = {}
    for d in ds:
        for n, v in d.items(): out[n] = tuple(x + y for x, y in zip(out.get(n, (0, 0, 0)), v))
    return out


def curve(keys, t):
    """1周 0〜1 のあいだの (時刻, 値) を、角のない線でつなぐ。"""
    n = len(keys); k = max(i for i in range(-1, n) if keys[i][0] - (i < 0) <= t); at = lambda i: (keys[i % n][0] + i // n, keys[i % n][1])
    (a, p), (b, q), (d, r), (e, s) = (at(k + i) for i in (-1, 0, 1, 2)); u = (t - b) / (d - b); m, w = (r - p) / (d - a) * (d - b), (s - q) / (e - b) * (d - b)
    return (2 * u ** 3 - 3 * u * u + 1) * q + (u ** 3 - 2 * u * u + u) * m + (3 * u * u - 2 * u ** 3) * r + (u ** 3 - u * u) * w


def blink(t, *at, sec=3.0):
    """at の時刻（0〜1）に1回ずつ、まばたきする。"""
    return max(hold((t - x) * sec, 0, .09, .13, .27) for x in at)


def idle(t):
    b = .5 - .5 * c(t)
    return {"Chest": (-2.4 * b, 0, 0), "Head": (1.2 * b, 1.6 * c(t + .25), 0), "Spine": (0, .8 * c(t + .25), 0), "UpperArm.L": (0, 4 - 2.5 * b, 0), "UpperArm.R": (0, -4 + 2.5 * b, 0), "Forearm.L": (-6, 10, 0), "Forearm.R": (-6, -10, 0),
            "HairSide.L": (0, -1.5 * c(t + .15), 0), "HairSide.R": (0, -1.5 * c(t + .15), 0), "HairBack": (1.5 * b, 0, 0)}


# 脚の前後の角度。(1周 0〜1 の時刻, 角度)。0 のとき、その足がいちばん前
WALK = dict(thigh=[(0, -27), (.25, 0), (.5, 20), (.62, 13), (.80, -28)], shin=[(0, 8), (.12, 8), (.35, 11), (.52, 25), (.70, 63), (.86, 26)], sole=[(0, -14), (.10, -1), (.36, 5), (.54, 29), (.70, 14), (.9, -10)])
RUN = dict(thigh=[(0, -49), (.18, -12), (.34, 19), (.5, 10), (.70, -40), (.86, -62)], shin=[(0, 31), (.14, 33), (.34, 18), (.5, 54), (.66, 90), (.84, 64)], sole=[(0, -5), (.16, 0), (.36, 38), (.55, 56), (.8, 16)])


def gait(t, run=False):
    """歩き・走り。1周 0〜1 で、0 のとき本人の左足が前。"""
    a = {}; keys = RUN if run else WALK
    for s, u, m in (("L", t % 1, 1), ("R", (t + .5) % 1, -1)):
        th, sh, fl = (curve(keys[k], u) for k in ("thigh", "shin", "sole"))
        a["Thigh." + s], a["Shin." + s], a["Foot." + s] = (th, 0, 0), (sh, 0, 0), (fl - th - sh, 0, 0)
        k = c(u - .02)      # 腕は、同じ側の脚と逆に振る。後ろへ引くとき、ひじも後ろへ引く
        near = (2 - 3 * max(0, -k)) * m      # 前へ振るときは、上着に当たらないように少し開く
        a["UpperArm." + s] = (36 * k + 21, near, 0) if run else (26 * k + 11, near, 0); a["Forearm." + s] = (-74 - 6 * k, 7 * m, 0) if run else (-22 - 6 * max(0, k), 7 * m, 0)
        a["HairSide." + s] = (3 * c(2 * t + .2), 3 * c(t + .1), 0)
        for n in ("SkirtF.", "SkirtS.", "SkirtB."): a[n + s] = (0, (3 if run else 4) * c(t + .12), 0)      # すそは、腰より少し遅れて左右に揺れる
    w = 1.5 if run else 1
    a["Hips"] = (2 if run else 0, 2.2 * c(t + .25), -5 * w * c(t)); a["Spine"] = (7 if run else 1, -1.2 * c(t + .25), 3 * w * c(t)); a["Chest"] = (0, -1.5 * c(t + .25), 6 * w * c(t))      # 腰は前へ出す脚の側を前に、胸はその逆へねじる
    a["Head"] = (-6 if run else -1 + .8 * c(2 * t), 1.2 * c(t + .3), -4 * w * c(t)); a["HairBack"] = (4 * w * c(2 * t + .15) + 2 * w, 0, 0)
    if run: a["lift"] = LIFT[0] * math.sin(math.pi * x) ** 2 if (x := ((2 * t - LIFT[1]) % 1) / LIFT[2]) < 1 else 0      # 着地の前後は、両足が床から離れる
    return a


LIFT = .035, .64, .60      # 高さ、離れ始める時刻、離れている長さ（どちらも1歩を 1 とする）


RAISE = {"Clavicle.R": (0, 10, 0), "UpperArm.R": (-12, 40, 0), "Forearm.R": (-9, 41, 0), "Head": (0, 6, 0)}      # 手を上げる。手が髪に当たらない角度
SQUAT = {"Spine": (16, 0, 0), "Head": (-12, 0, 0), **both(Thigh=-94, Shin=134, Foot=-40, UpperArm=-34)}      # Hips + Thigh + Shin + Foot が 0 だと、足の裏が床と平らになる
BOW = {"Hips": (14, 0, 0), "Spine": (36, 0, 0), "Head": (6, 0, 0), **both(Thigh=-23, Foot=9, Forearm=-8), "UpperArm.L": (-38, -2, 0), "UpperArm.R": (-38, 2, 0)}      # 腰から曲げる。頭を深く下げると、首の後ろにすき間が開く


def stay(t, **k): return {**add(idle(t), *k.pop("more", ())), "pin": 1, **k}      # その場の動き。両足を床につけたまま、足は動かさない
def wave(t): return stay(t, more=[times(hold(t, .04, .20, .82, .98), RAISE), {"Forearm.R": (0, 24 * (1 - c((t - .2) * 5)) * hold(t, .18, .24, .74, .80), 0)}], blink=blink(t, .30))


MOVES = {      # .glb の中の名前: (1周の長さ 秒, 0〜1 → 角度)。どれもくり返す動きなので、1 で始めの姿勢に戻す
    "idle": (3.0, lambda t: stay(t, blink=blink(t, .30, .40))),
    "walk": (1.0, gait),
    "run": (.60, lambda t: gait(t, True)),
    "wave": (3.0, wave),
    "crouch": (3.0, lambda t: stay(t, more=[times(hold(t, .08, .32, .66, .90), SQUAT)], blink=blink(t, .45))),
    "bow": (3.0, lambda t: stay(t, more=[times(hold(t, .10, .34, .62, .88), BOW)], blink=hold(t, .16, .30, .66, .80))),      # 頭を下げているあいだ、目を閉じる
}

POSES = {      # 動きを作る前に、大きく曲げて、こわれないかを見る姿勢
    "crouch": SQUAT,
    "sit": {**both(Thigh=-84, Shin=80, UpperArm=-16), "seat": 14},
    "kick": {"Thigh.L": (-75, 0, 0), "Shin.L": (10, 0, 0), "UpperArm.R": (-20, 0, 0), "UpperArm.L": (24, 0, 0)},
    "leg back": {"Spine": (10, 0, 0), "Thigh.R": (30, 0, 0), "Shin.R": (80, 0, 0), "UpperArm.L": (-14, 0, 0), "UpperArm.R": (14, 0, 0)},
    "arm up": RAISE,
    "bow": BOW,
    "blink": {"blink": 1},
}
