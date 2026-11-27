import unittest
from experiment.workload_profiles import PROFILES, build_profile

class ProfileTests(unittest.TestCase):
    def test_all_five_profiles_generate(self):
        self.assertEqual(len(PROFILES), 5)
        for name in PROFILES:
            d = build_profile(name, duration_seconds=120, step_seconds=5, seed=7)
            self.assertEqual(set(["elapsed_s","target_rps","profile","seed","step_seconds"]).issubset(d.columns), True)
            self.assertGreater(len(d), 10)
            self.assertTrue((d.target_rps > 0).all())

    def test_deterministic(self):
        a = build_profile("chaotic", 120, 5, 42)
        b = build_profile("chaotic", 120, 5, 42)
        self.assertTrue(a.equals(b))

if __name__ == "__main__": unittest.main()
