"""手机交付时降精度，原料、UV、惯性分组和 TR01 布局保持不变。"""
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

from tray_core import pack


class MobileTraysTest(unittest.TestCase):
    def test_import_as_package_without_official_sources_or_blender(self):
        code = """
import sys
for module in ("tray_mesh", "recipes", "bpy", "mathutils"):
    sys.modules[module] = None
from tools.breakfast.kitchen import Kitchen
from tools.breakfast.tray_core import from_kitchen, pack
from tools.breakfast.mobile_trays import candidate
from tools.breakfast.tray_quality import assess, failures
k = Kitchen()
k.plate()
k.ell("点心", (0, 0, 1), (3, 3, 1), "c98145")
source = pack(*from_kitchen(k))
bad = failures(assess(source, candidate(source, 1, "sweet")))
if bad:
    raise ValueError(bad)
"""
        subprocess.run([sys.executable, "-B", "-c", code], cwd=Path(__file__).resolve().parents[2],
                       check=True)

    def test_texture_policy_is_explicit_not_inferred_from_model_name(self):
        from mobile_trays import palette
        source = BytesIO()
        Image.new("RGB", (16, 8), (215, 177, 105)).save(source, "PNG")
        png = source.getvalue()
        # 第三方的同名模型不应被要求提供某个包的特定拼版。
        self.assertEqual(palette(png, "tea_egg"), palette(png, "custom"))
        policies = {"custom": lambda atlas: atlas.copy()}
        with Image.open(BytesIO(palette(png, "custom", palettes=policies))) as result:
            self.assertEqual((result.size, result.mode), ((16, 8), "RGB"))
            self.assertEqual(result.getpixel((0, 0)), (215, 177, 105))

    def test_batch_palette_cannot_shrink_or_add_alpha_to_a_solid_texture(self):
        from kitchen import Kitchen
        from mobile_trays import run
        from tray_core import from_kitchen

        k = Kitchen()
        k.plate()
        v, f = from_kitchen(k)
        v[:, 12:] = .5
        source = BytesIO()
        Image.new("RGB", (16, 8), "white").save(source, "PNG")
        raw = pack(v, f, source.getvalue())
        # 纯色图缩小也能通过逐像素对照，必须另查图集契约。
        for mode, fn in (("缩小", lambda im: im.resize((4, 2))), ("透明", lambda im: im.convert("RGBA"))):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                mesh = Path(temp) / "solid.tray"
                report = Path(temp) / "quality.json"
                mesh.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "图集"):
                    run(mesh.parent, report, palettes={"solid": fn})
                self.assertEqual(mesh.read_bytes(), raw)
                self.assertFalse(report.exists())

    def test_back_off_then_fail_closed_without_overwriting_input(self):
        from unittest.mock import patch
        import mobile_trays as m
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "new_dish.tray"
            source = b"original"
            path.write_bytes(source)
            with patch.object(m, "candidate", side_effect=[b"high", b"balanced"]) as pick, \
                    patch.object(m, "assess", side_effect=[{"error": 9}, {"error": 1}]), \
                    patch.object(m, "failures", side_effect=[["轮廓偏差"], []]):
                row = m.finish(path)
                self.assertEqual(b"balanced", path.read_bytes())
                self.assertEqual([3, 2], [args.args[1] for args in pick.call_args_list])
                self.assertEqual(2, row["level"])
                self.assertEqual([source, source], [args.args[0] for args in pick.call_args_list])
            path.write_bytes(source)
            with patch.object(m, "candidate", return_value=b"broken"), \
                    patch.object(m, "assess", return_value={}), \
                    patch.object(m, "failures", return_value=["轮廓偏差"]):
                with self.assertRaisesRegex(ValueError, "new_dish.*轮廓偏差"):
                    m.finish(path)
                self.assertEqual(source, path.read_bytes())

    def test_candidate_is_repeatable(self):
        from mobile_trays import candidate
        v = np.array([[-.5, 0., 0.], [.5, 0., 0.], [0., .28, .37]])
        v = np.column_stack([v, np.tile([0., 1., 0., .351, .275, .843, .62, .799, 0., -1., -1.], (3, 1))])
        raw = pack(v, np.array([[0, 2, 1]]))
        self.assertEqual(candidate(raw, 2, "new"), candidate(raw, 2, "new"))

    def test_mesh_envelope_and_slots_survive_delivery(self):
        from mobile_trays import finish
        v = np.array([[-.5, 0., 0.], [.5, 0., 0.], [0., .28, .37]])
        v = np.column_stack([v, np.tile([0., 1., 0., .351, .275, .843, .62, .799, 0., -1., -1.], (3, 1))])
        faces = np.array([[0, 2, 1]])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plain.tray"
            path.write_bytes(pack(v, faces))
            finish(path)
            data = path.read_bytes()
            self.assertEqual((b"TR01", 3, 3, 0), struct.unpack_from("<4sIII", data))
            pts = np.frombuffer(data, "<f4", 42, 16).reshape(-1, 14)
            np.testing.assert_allclose(pts[:, :3], v[:, :3], atol=1e-4)
            np.testing.assert_allclose(pts[:, 6:11], v[:, 6:11], atol=1/255)
            self.assertNotEqual(float(pts[0, 6]), float(np.float32(v[0, 6])))
            np.testing.assert_array_equal(pts[:, 11:], v[:, 11:])
            np.testing.assert_array_equal(np.frombuffer(data, "<u4", 3, 16+56*3), faces.ravel())

    def test_compatible_png_preserves_uv_and_visible_detail(self):
        from mobile_trays import finish
        rng = np.random.default_rng(31)
        rgb = rng.integers(139, 148, size=(128, 128, 3), dtype=np.uint8)
        rgb[20:23, :, :] = [80, 36, 28]
        image = BytesIO()
        Image.fromarray(rgb).save(image, format="PNG")
        uv = [[0., 0.], [.85, .12], [.25, .81]]
        v = np.column_stack([[[-.5, 0., 0.], [.5, 0., 0.], [0., .28, .37]],
                             np.tile([0., 1., 0., .6, .5, .4, .62, .79, 0.], (3, 1)), uv])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "braise.tray"
            raw = pack(v, np.array([[0, 2, 1]]), image.getvalue())
            path.write_bytes(raw)
            finish(path)
            data = path.read_bytes()
            self.assertLess(len(data), len(raw))
            count = struct.unpack_from("<I", data, 12)[0]
            self.assertEqual(len(data), 16+3*56+12+count)
            np.testing.assert_array_equal(np.frombuffer(data, "<f4", 42, 16).reshape(-1, 14)[:, 12:],
                                          np.array(uv, dtype="<f4"))
            with Image.open(BytesIO(data[-count:])) as result:
                self.assertEqual(result.size, (128, 128))
                self.assertLess(np.abs(np.asarray(result.convert("RGB"), float)-rgb).mean(), 4.)
