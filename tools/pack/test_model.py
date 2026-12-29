"""从作者入口一直读到 ZIP 中的原始顶点、材质和贴图。"""
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image

CLI = Path(__file__).with_name("cli.py")
ID = "teahouse:food/egg"
DIR = "assets/teahouse/food/egg/"
FLAGS = ["--mobile", "egg", "--layout", "plate=plate-v1", "--layout", "egg=egg-v1"]


def glb(doc, binary):
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(body) + len(binary), len(body), b"JSON")
            + body + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def triangle():
    # 隔行属性、父节点、负缩放、无贴图/法线和非零承托面。
    v = [(-3., 2., 1., 0.), (0., 2., -1., 0.), (3., 2., 1., 0.)]
    buf = b"".join(struct.pack("<4f", *p) for p in v) + struct.pack("<3Hxx", 0, 2, 1)
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])],
               nodes=[dict(children=[1], translation=[2, 0, 3]), dict(mesh=0, scale=[-1, 1, 1])],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), indices=1, material=0)])],
               materials=[dict(name="plate", pbrMetallicRoughness=dict(baseColorFactor=[.5, .2, .1, 1]))],
               buffers=[dict(byteLength=len(buf))],
               bufferViews=[dict(buffer=0, byteLength=48, byteStride=16),
                            dict(buffer=0, byteOffset=48, byteLength=6)],
               accessors=[dict(bufferView=0, componentType=5126, count=3, type="VEC3",
                               min=[-3., 2., -1.], max=[3., 2., 1.]),
                          dict(bufferView=1, componentType=5123, count=3, type="SCALAR")])
    return doc, buf


def parse(model):
    magic, n, m, count = struct.unpack_from("<4sIII", model)
    assert magic == b"TR02"
    start = 16 + n*56
    points = list(struct.iter_unpack("<14f", model[16:start]))
    indices = struct.unpack_from(f"<{m}I", model, start)
    pos = start + m*4
    slots = {}
    first = 0
    for _ in range(count):
        size, a, b, mapped = struct.unpack_from("<IBBB", model, pos)
        pos += 7
        name = model[pos:pos+a].decode()
        layout = model[pos+a:pos+a+b].decode()
        pos += a+b
        slots[name] = layout, mapped, [points[i] for i in indices[first:first+size]]
        first += size
    assert first == m and pos == len(model)
    return slots


class ModelTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.src = self.out / "茶馆"
        self.model = self.src / DIR / "model.tray"
        self.glb = self.out / "菜.glb"

    def run_tool(self, *args, ok=True, script=CLI):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", script, *args],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(0 if ok else 1, p.returncode, p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout if ok else p.stderr

    def test_template_touches_the_plate_and_compiles_with_two_distinct_textures(self):
        self.run_tool(self.out, script=CLI.with_name("templates.py"))
        for editable in ("plate", "bowl", "tea-egg"):
            self.assertEqual(b"glTF", (self.out / (editable + ".glb")).read_bytes()[:4])
        source = self.out / "tea-pack"
        self.run_tool("import", self.out / "tea-egg.glb", source, ID, *FLAGS)
        archive = self.out / "tea.sypack"
        self.run_tool("validate", source)
        self.run_tool("build", source, "-o", archive)
        self.assertIn("@teahouse/egg", self.run_tool("validate", archive))
        with zipfile.ZipFile(archive) as z:
            self.assertFalse(any(name.endswith(".glb") for name in z.namelist()))
            slots = parse(z.read(DIR + "model.tray"))
            self.assertEqual({"egg", "plate"}, set(slots))
            for name, (layout, mapped, points) in slots.items():
                self.assertEqual(name + "-v1", layout)
                self.assertEqual(1, mapped)
                self.assertTrue(all(0 <= p[k] <= 1 for p in points for k in (12, 13)))
                self.assertEqual({float(name == "egg")}, {p[11] for p in points})
                with Image.open(BytesIO(z.read(DIR + "textures/" + name + ".png"))) as image:
                    self.assertEqual("PNG", image.format)
                    self.assertGreater(min(image.size), 256)
                    a, b = image.convert("L").getextrema()
                    self.assertGreater(b-a, 80)
        plate, egg = slots["plate"][2], slots["egg"][2]
        self.assertEqual(0., min(p[1] for p in plate))
        self.assertAlmostEqual(-.5, min(p[0] for p in plate), places=5)
        self.assertAlmostEqual(.5, max(p[0] for p in plate), places=5)
        self.assertAlmostEqual(max(p[1] for p in plate if abs(p[0])+abs(p[2]) < .01),
                               min(p[1] for p in egg), places=5)
        # 纯顶点色碗模板也能独立编译，不能带入上一份 GLB 的 PNG。
        self.run_tool("init", self.src)
        self.run_tool("import", self.out / "bowl.glb", self.src, ID)
        self.assertTrue(all(not s[1] for s in parse(self.model.read_bytes()).values()))

    def test_hierarchy_mirrored_indices_stride_and_vertex_fallback(self):
        self.run_tool("init", self.src)
        self.glb.write_bytes(glb(*triangle()))
        self.run_tool("import", self.glb, self.src, ID)
        layout, mapped, points = parse(self.model.read_bytes())["plate"]
        self.assertEqual(("", 0), (layout, mapped))
        self.assertEqual({-.5, 0, .5}, {p[0] for p in points})
        for p in points:
            self.assertEqual((0, 1., -1.), (p[1], p[4], p[12]))
            self.assertAlmostEqual(.73536, p[6], places=4)
        original = self.model.read_bytes()
        self.assertIn("model.tray", self.run_tool("import", self.glb, self.src, ID, ok=False))
        self.assertEqual(original, self.model.read_bytes())

    def test_bad_glbs_leave_no_generated_files(self):
        self.run_tool("init", self.src)
        doc, buf = triangle()
        good = glb(doc, buf)
        cases = [(good[:24], "GLB"), (glb(doc, buf[:-8] + struct.pack("<3Hxx", 0, 2, 3)), "索引"),
                 (glb(doc, struct.pack("<f", float("nan")) + buf[4:]), "有限")]
        for field, value, reason in [
            ("nodes", [dict(children=[0])], "节点"),
            ("materials", [dict(name="../escape")], "槽"),
            ("materials", [dict(name="plate", pbrMetallicRoughness=dict(roughnessFactor="0.4"))], "粗糙度"),
            ("materials", [dict(name="plate", pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))], "TEXCOORD_0"),
            ("buffers", [dict(uri="file:///secret", byteLength=len(buf))], "内嵌"),
            ("accessors", [dict(doc["accessors"][0], count=65536), doc["accessors"][1]], "65535"),
            ("bufferViews", [dict(doc["bufferViews"][0], byteLength=40), doc["bufferViews"][1]], "越界"),
        ]:
            cases.append((glb({**doc, field: value}, buf), reason))
        for blob, reason in cases:
            with self.subTest(reason=reason):
                self.glb.write_bytes(blob)
                self.assertIn(reason, self.run_tool("import", self.glb, self.src, ID, ok=False))
                self.assertFalse(self.model.exists())
        self.glb.write_bytes(good)
        for args in [("--mobile", "egg"), ("--mobile", "plate"), ("--layout", "plate=x")]:
            self.run_tool("import", self.glb, self.src, ID, *args, ok=False)
            self.assertFalse(self.model.exists())

    def test_both_versions_validate_geometry_and_slot_ranges_before_build(self):
        self.run_tool("init", self.src)
        self.model.parent.mkdir(parents=True)
        vertices = b"".join(struct.pack("<14f", x, i*.1, .5 if x else -.5, 0, 1, 0,
                                       1, .9, .8, .3, .88, i, x+.5, .6)
                            for i in range(2) for x in (-.5, 0., .5))
        indices = struct.pack("<6I", 0, 1, 2, 3, 4, 5)
        texture = BytesIO()
        Image.new("RGB", (8, 8), "yellow").save(texture, "PNG")
        png = texture.getvalue()
        legacy = struct.pack("<4sIII", b"TR01", 6, 6, len(png)) + vertices + indices + png
        self.model.write_bytes(legacy)
        self.run_tool("validate", self.src)
        for bad in [b"xxxx"+png[4:], png[:-1], png+b"junk"]:
            with self.subTest(png_length=len(bad)):
                self.model.write_bytes(struct.pack("<4sIII", b"TR01", 6, 6, len(bad)) + vertices + indices + bad)
                self.assertIn("PNG", self.run_tool("validate", self.src, ok=False))
        slots = struct.pack("<IBBB", 3, 5, 0, 1) + b"plate" + struct.pack("<IBBB", 3, 3, 6, 1) + b"eggegg-v1"
        new = struct.pack("<4sIII", b"TR02", 6, 6, 2) + vertices + indices + slots
        self.model.write_bytes(new)
        self.run_tool("validate", self.src)
        for offset, value in [(4, 65536), (8, 225003), (12, 17), (16, float("nan")), (20, -.2),
                              (32, 0.), (56, 2.), (60, 1.), (64, 2.), (352, 6), (352, 1), (376, 6)]:
            with self.subTest(offset=offset):
                broken = bytearray(new)
                struct.pack_into("<f" if type(value) is float else "<I", broken, offset, value)
                self.model.write_bytes(broken)
                self.assertIn("model.tray", self.run_tool("validate", self.src, ok=False))
