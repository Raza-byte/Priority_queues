"""Case-study validation: the 10-patient ER trace checked by hand."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.case_study.er_sim import (generate_patients, read_events,  # noqa: E402
                                   run_events, simulate)
from src.pq import ALGORITHMS  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
EVENTS = os.path.join(ROOT, "data", "case_study", "er_10_events.txt")

# Derived by hand - see the comments in er_10_events.txt and the report.
EXPECTED = ["P02", "P04", "P06", "P01", "P09", "P05", "P07", "P10", "P03", "P08"]


class TestERCaseStudy(unittest.TestCase):

    def test_hand_trace_10_patients(self):
        events = read_events(EVENTS)
        self.assertEqual(sum(1 for e in events if e[0] == "ARRIVE"), 10)
        for alg in ALGORITHMS:
            with self.subTest(algorithm=alg):
                self.assertEqual(run_events(alg, events), EXPECTED)

    def test_simulation_schedules_agree_and_are_valid(self):
        patients = generate_patients(seed=7, minutes=240)
        schedules = {alg: simulate(alg, patients, clinicians=4)[0] for alg in ALGORITHMS}
        ref = schedules["heapq"]
        for alg, s in schedules.items():
            self.assertEqual(s, ref, alg)
        # every patient treated exactly once, never before arrival
        self.assertEqual(sorted(r[0] for r in ref), sorted(p[0] for p in patients))
        for pid, triage, arr, start, wait, _ in ref:
            self.assertGreaterEqual(start, arr)
            self.assertEqual(wait, start - arr)


if __name__ == "__main__":
    unittest.main()
