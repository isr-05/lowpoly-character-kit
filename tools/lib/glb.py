"""完成ファイル（.glb）を書く・読む部品。Blender は使わない。

影は色画像に描いてあるので、光の影響を受けない材質（KHR_materials_unlit）で書く。
.glb の座標は、上が +Y、正面が +Z。書くときと読むときに向きを直す。
"""
import io, json, struct
import numpy as np
from PIL import Image


def write(path, name, tri, uv, tex):
    """tri (N, 3, 3) は面ごとの3点、uv (N, 3, 2) は色画像の画素の位置、tex は色画像。"""
    P = np.asarray(tri, float).reshape(-1, 3)[:, [0, 2, 1]] * (1, 1, -1); U = np.asarray(uv, float).reshape(-1, 2) / tex.shape[0]
    n = np.cross(P[1::3] - P[::3], P[2::3] - P[::3]); n = np.repeat(n / np.linalg.norm(n, axis=1)[:, None], 3, 0)
    png = io.BytesIO(); Image.fromarray(tex).save(png, "PNG", optimize=True)
    data = [P.astype("<f4").tobytes(), n.astype("<f4").tobytes(), U.astype("<f4").tobytes(), png.getvalue()]; view, body = [], b""
    for i, d in enumerate(data):
        view.append({"buffer": 0, "byteOffset": len(body), "byteLength": len(d), **({"target": 34962} if i < 3 else {})}); body += d + b"\0" * (-len(d) % 4)
    p32 = P.astype("<f4"); acc = lambda i, kind, **k: {"bufferView": i, "componentType": 5126, "count": len(P), "type": kind, **k}
    head = {"asset": {"version": "2.0", "generator": "lowpoly-character-kit"}, "extensionsUsed": ["KHR_materials_unlit"], "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
            "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "material": 0}]}],
            "accessors": [acc(0, "VEC3", min=p32.min(0).tolist(), max=p32.max(0).tolist()), acc(1, "VEC3"), acc(2, "VEC2")], "bufferViews": view, "buffers": [{"byteLength": len(body)}],
            "materials": [{"name": name, "doubleSided": True, "extensions": {"KHR_materials_unlit": {}}, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}}],
            "textures": [{"source": 0, "sampler": 0}], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}], "images": [{"bufferView": 3, "mimeType": "image/png"}]}
    j = json.dumps(head, ensure_ascii=False).encode("utf-8"); j += b" " * (-len(j) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(body)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(body), 0x004E4942) + body)


def read(path):
    """書いたファイルを読み直して (tri, uv, tex, 材質) を返す。"""
    raw = path.read_bytes(); magic, ver, size = struct.unpack_from("<4sII", raw)
    if magic != b"glTF" or ver != 2 or size != len(raw):
        raise ValueError(f"{path} は .glb として読めない")
    n = struct.unpack_from("<I", raw, 12)[0]; head = json.loads(raw[20:20 + n]); body = raw[28 + n:]
    def get(i, w):
        a = head["accessors"][i]; v = head["bufferViews"][a["bufferView"]]
        return np.frombuffer(body, "<f4", a["count"] * w, v.get("byteOffset", 0)).reshape(-1, w).astype(float)
    at = head["meshes"][0]["primitives"][0]["attributes"]; P = get(at["POSITION"], 3)[:, [0, 2, 1]] * (1, -1, 1); v = head["bufferViews"][head["images"][0]["bufferView"]]
    tex = np.array(Image.open(io.BytesIO(body[v["byteOffset"]:v["byteOffset"] + v["byteLength"]])).convert("RGB"))
    return P.reshape(-1, 3, 3), (get(at["TEXCOORD_0"], 2) * tex.shape[0]).reshape(-1, 3, 2), tex, head["materials"][0]
