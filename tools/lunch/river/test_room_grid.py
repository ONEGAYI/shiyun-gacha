"""茶室坐标以 1/8 像素为单位。只换存储，不重新估计或删减采样。"""
from io import BytesIO
import struct
import unittest

import numpy as np

from tools.lunch.river.room_grid import write_view, write_header


class RoomGridTest(unittest.TestCase):
    def test_machine_fixture_matches_android(self):
        dst = BytesIO()
        write_header(dst, 1, 1, [258, 259])
        for a, b in [
            ([8,-8,24,0,10,24,16,32], [12,-6,24,8,12,32,20,40]),
            ([32767,-32768,8,0,-32768,32767,16,16], [-32768,32767,16,4,-32767,32766,24,20]),
        ]:
            write_view(dst, np.array([a,b], dtype='<i2').reshape(2,2,2,2))
        self.assertEqual(dst.getvalue(), struct.pack('<4s5i32h', b'NRM1', 1,1,2,258,259,
            8,-8,24,0,2,32,-8,32, 4,2,0,8,-2,6,4,0,
            32767,-32768,8,0,1,-1,8,16, 1,-1,8,4,0,0,0,0))

    def test_complete_non_square_view_is_reversible(self):
        a = np.random.default_rng(8).integers(-32768, 32768, (44,61,28,2), dtype='<i2')
        dst = BytesIO()
        write_view(dst, a.copy())
        d = np.frombuffer(dst.getvalue(), '<i2').reshape(a.shape)
        restored = d.cumsum(1, dtype='<i2').cumsum(0, dtype='<i2')
        np.testing.assert_array_equal(restored, a)
