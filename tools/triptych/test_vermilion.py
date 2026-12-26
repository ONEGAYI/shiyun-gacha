"""朱砂完整片复用两条已验收的 V16.1 原声，不按目录顺序猜配乐。"""
import tempfile
import unittest
from pathlib import Path

import vermilion


class Pair(unittest.TestCase):
    def test_two_sources_are_bound_to_the_expected_versions(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            morning=folder/'V16.1-morning.mp4'
            cloud=folder/'V16.1-skyguest.mp4'
            (folder/'V16.1-for-you.mp4').touch()
            morning.touch()
            with self.assertRaises(FileNotFoundError):
                vermilion.tracks(folder)
            cloud.touch()
            self.assertEqual(vermilion.tracks(folder),
                             [('morning', morning), ('skyguest', cloud)])

    def test_refuse_stale_or_incomplete_frames_and_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for f in range(683): (folder/f'{f:04}.png').touch()
            with self.assertRaises(ValueError): vermilion.check_inputs(folder,folder)
            (folder/'0683.png').touch()
            vermilion.check_inputs(folder,folder)
            (folder/'V18-skyguest.mp4').touch()
            with self.assertRaises(FileExistsError): vermilion.check_inputs(folder,folder)

if __name__ == '__main__':
    unittest.main()
