# 結んだ髪と長い髪の、骨・重み・動き。characters/名前/rig.py のいちばん最後に、このファイルの中身を全部、そのまま書き足して使う。
# 房は、体が傾いても先が下を向き、手を上げたり腕を後ろへ引いたりすると、腕をよける。使わない骨が残っていても害はない。
# 房の位置を shape.py で動かしたら、骨の位置も合わせる。TailA・PonyA は結び目、TailB・PonyB はいちばん太い所の少し下、LongA は首の後ろ、LongB は背中のまん中。
BONES.update({
    "TailA.L": ("Head", (.250, .074, 1.350)), "TailB.L": ("TailA.L", (.400, .074, 1.150)),      # ツインテール: 結び目と、いちばん太い所の少し下
    "PonyA": ("Head", (0, .225, 1.380)), "PonyB": ("PonyA", (0, .385, 1.180)),                  # ポニーテール
    "LongA": ("Head", (0, .200, 1.000)), "LongB": ("LongA", (0, .210, .800)),                   # 背中へ垂らした髪
})
WEIGHTS += [
    ("Head:1", "tie_f_l tie_b_l tie_i_l tie_t tie_s_l tie_u"),
    ("TailA.L:1", "full_f_l full_b_l full_i_l"), ("TailA.L:.3 TailB.L:.7", "slim_f_l slim_b_l slim_i_l"), ("TailB.L:1", "end_l"),
    ("PonyA:1", "full_t full_s_l full_u"), ("PonyA:.3 PonyB:.7", "slim_t slim_s_l slim_u"), ("PonyB:1", "end"),
    ("LongA:1", "long1_s_l long1_bs_l long1_b"), ("LongB:1", "long2_s_l long2_bs_l long2_b"),
]
HANG = .7                 # 房が下を向こうとする強さ。0 で頭といっしょに傾き、1 でいつも真下を向く
AWAY = .6, 12, .3         # 房が腕をよける強さ。手を上げたとき後ろへ、ひじを曲げたとき外へ、（長い髪が）腕を後ろへ引いたとき後ろへ

REST = 10, 10             # 前へかがんだとき、ポニーテールの根元と先が、背中のほうへ倒れる角度の上限。背中や首に当たるなら下げる


def hang(a, cloth):
    """体の傾きと、横の髪の揺れから、房の角度を決める。cloth はスカートの骨の角度。"""
    tilt = [sum(a.get(n, (0, 0, 0))[i] for n in ("Hips", "Spine", "Chest", "Neck", "Head")) for i in (0, 1)]; nod = a.get("Neck", (0,))[0] + a.get("Head", (0,))[0]; out = {}
    arm = lambda n, i: a.get(n, (0, 0, 0))[i]
    for s, m in (("L", 1), ("R", -1)):
        up, bend = max(0, -m * arm("UpperArm." + s, 1) - 8), min(1, max(0, -arm("Forearm." + s, 0) - 25) / 45)      # 手を上げた角度と、ひじの曲がり具合
        w = a.get("HairSide." + s, (0, 0, 0)); out["TailA." + s] = (1.5 * w[0] - HANG * tilt[0] + AWAY[0] * up, 1.5 * w[1] - HANG * tilt[1] - AWAY[1] * bend * m, 0); out["TailB." + s] = (2 * w[0] - .2 * HANG * tilt[0], 2 * w[1], 0)
    w = a.get("HairBack", (0, 0, 0))[0]; side = a.get("HairSide.L", (0, 0, 0))[1]
    out["PonyA"] = (1.2 * w + max(-REST[0], -HANG * tilt[0]), 1.5 * side - HANG * tilt[1], 0); out["PonyB"] = (1.5 * w + max(-REST[1], -HANG * tilt[0]), 1.5 * side, 0)      # 前へかがんだときは、背中に当たる手前まで倒す
    out["LongA"] = (max(0, w) - nod + AWAY[2] * max(0, arm("UpperArm.L", 0), arm("UpperArm.R", 0)), 0, 0); out["LongB"] = (max(cloth["SkirtB.L"][0], cloth["SkirtB.R"][0]), 0, 0)      # 背中に沿わせ、スカートの後ろが上がったら、その分だけ持ち上げる
    return out


if "_cloth" not in globals(): _cloth = skirt      # まちがえて2回書き足しても、止まらないようにする
def skirt(a): c = _cloth(a); return {**c, **hang(a, c)}
