import unittest
from analyze_cadence import inspect_layer, repeated, source_ids


class Provenance(unittest.TestCase):
    def test_cover_includes_pipeline_end_but_excludes_unrelated_buffers(self):
        # 首帧 0 已预载，末次呈现晚于音轨结束约 5ms。相邻快照含同一点。
        samples = ["8333333\n0 0 0\n10 90 50\n990 1010000000 995\n998 1027000000 999",
                   "8333333\n998 1027000000 999\n1001 1044000000 1002\n1001 9223372036854775807 1011"]
        d=inspect_layer(samples,1_000_000_000,1_039_000_000,True)
        self.assertEqual(d["within"],2)
        self.assertEqual(d["intervals"],[17,17])
        self.assertEqual(d["presents"],3)
        self.assertEqual(d["breaks"],0)
        self.assertEqual(inspect_layer(samples,1_000_000_000,1_039_000_000,False)["presents"],2)

    def test_uncovered_gap_is_not_reported_as_continuous(self):
        d=inspect_layer(["1 100 5\n2 110 9", "3 120 13\n4 130 14"],80,160,False)
        self.assertEqual(d["breaks"],1)

    def test_only_accepted_source_submissions_count(self):
        self.assertEqual(source_ids([(1,1,1,1,0),(3,1,1,2,1),(4,4,3,3,1)]),[0,1,4])
        self.assertEqual(source_ids([(1,0,1,1,1),(3,2,1,2,1)]),[0,2])

    def test_repeated_poll_gap_and_title_hold_are_separate(self):
        data="""requestNs,doneNs,status,frame,ui,preDrawNs
99,100,0,1,3,90
101,102,0,2,4,100
103,104,0,2,4,100
110,113,0,2,5,110
120,122,0,2,7,120
130,134,0,683,8,130
140,141,0,683,9,140
151,152,0,683,10,150"""
        got=repeated(data,100,150)
        self.assertEqual((got["pairs"],got["holds"],got["heldInside"]),(3,2,1))
        self.assertEqual(got["unique"],2)


if __name__=="__main__":
    unittest.main()
