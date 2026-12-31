"""食签墙素材清单的独立契约：同一行的双视角不能串位。"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_feast import write_bounds


class BoundsTest(unittest.TestCase):
    def test_full_and_low_share_an_identity_even_if_loaded_in_different_order(self):
        normal={'buns':(30,87,610,425), 'tea_egg':(31,73,609,439)}
        low={'tea_egg':(30,129,610,383), 'buns':(31,135,609,377)}
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'bounds.csv'
            write_bounds(path,normal,low)
            with path.open(encoding='utf-8',newline='') as f:
                rows=list(csv.reader(f))
            self.assertEqual(rows,[
                ['slug','left','top','right','bottom','lowLeft','lowTop','lowRight','lowBottom'],
                ['buns','30','87','610','425','31','135','609','377'],
                ['tea_egg','31','73','609','439','30','129','610','383']
            ])
            with self.assertRaises(FileExistsError):
                write_bounds(path,normal,low)

    def test_missing_low_view_cannot_create_a_partial_index(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'bounds.csv'
            with self.assertRaises(ValueError):
                write_bounds(path,{'buns':(30,87,610,425)}, {})
            self.assertFalse(path.exists())

    def test_historical_wall_keeps_its_twenty_meshes_when_the_phone_pack_grows(self):
        from check_feast import SHEET
        from recipes import MENU
        self.assertEqual(20, len(SHEET))
        self.assertEqual(len(SHEET), len(set(SHEET)))
        self.assertEqual({"tea_egg", "soy_milk"}, set(SHEET) - {r.slug for r in MENU})
        self.assertTrue(set(SHEET).isdisjoint({"coffee", "fried_meat_pie", "kao_leng_mian", "cheung_fun"}))

    def test_pitch_sweep_has_real_intermediate_camera_samples(self):
        from check_feast import sweep
        self.assertEqual([(i,25+2*i) for i in range(1,6)],list(sweep()))
