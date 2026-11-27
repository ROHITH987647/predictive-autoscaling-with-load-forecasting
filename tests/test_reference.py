import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
class ReferenceTests(unittest.TestCase):
    def test_reference_is_labeled_simulated(self):
        d=json.loads((ROOT/"results/reference/paper_reference.json").read_text())
        self.assertEqual(d["provenance"],"paper_reference_simulated")
        self.assertEqual(len(d["slo_by_pattern"]),5)
        burst=[x for x in d["slo_by_pattern"] if x["profile"]=="Sudden burst"][0]
        self.assertAlmostEqual(burst["delta_pp"],11.2)

if __name__ == "__main__": unittest.main()
