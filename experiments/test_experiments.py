import tempfile
import unittest
from pathlib import Path
from .live import run, sequence_analysis

class SequenceTests(unittest.TestCase):
    def analyse(self, replies):
        tx = [("TX",i,i*100,1024) for i in range(3)]
        rx = [("RX",i,400+j*10,1024) for j,i in enumerate(replies)]
        return sequence_analysis(tx+rx)

    def test_middle_missing(self):
        d=self.analyse([0,2])
        self.assertEqual(d["lost"],[1])
        self.assertEqual(d["rtt_ms"],{0:.4,2:.21})

    def test_reversed(self):
        d=self.analyse([2,1,0])
        self.assertEqual(d["reordered"],2)
        self.assertEqual(d["rtt_ms"][0],.42)

    def test_duplicate_keeps_first_timestamp(self):
        d=self.analyse([1,1,2])
        self.assertEqual(d["duplicates"],1)
        self.assertEqual(d["rtt_ms"][1],.3)

    def test_unsent_reply(self):
        self.assertEqual(self.analyse([99])["unexpected"],1)

    def test_parameters_fail_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            for values in ({"k":True},{"k":0},{"other":5},[3]):
                with self.assertRaises(ValueError):
                    run("iris",Path(tmp)/"output",values)
            self.assertFalse((Path(tmp)/"output").exists())

if __name__=="__main__":
    unittest.main()
