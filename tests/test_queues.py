"""Correctness tests for all priority queues.

Run from the project root:  python -m unittest discover tests -v

Layers of evidence:
 1. small hand-checkable cases (expected output written by hand),
 2. boundary cases (empty, single element, duplicates, sorted / reverse input),
 3. structural invariant checked after EVERY operation,
 4. randomised differential tests: long random operation sequences whose
    output must match the heapq reference exactly (this is also the
    operation-sequence stress test for correctness).
"""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.opfile import apply_ops, read_ops  # noqa: E402
from src.pq import ALGORITHMS, make  # noqa: E402

ALL = list(ALGORITHMS)
HERE = os.path.dirname(__file__)


def drain(pq):
    out = []
    while not pq.is_empty():
        out.append(pq.extract_min())
        pq.check_invariant()
    return out


def key(entries):
    """(priority, seq) pairs - the part of an entry that defines its order."""
    return [(p, s) for p, s, _ in entries]


class TestBoundaryCases(unittest.TestCase):

    def test_empty_queue(self):
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                self.assertEqual(len(pq), 0)
                self.assertTrue(pq.is_empty())
                with self.assertRaises(IndexError):
                    pq.extract_min()
                with self.assertRaises(IndexError):
                    pq.peek_min()
                pq.build([])
                self.assertTrue(pq.is_empty())

    def test_single_element(self):
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                pq.insert(42, "only")
                self.assertEqual(pq.peek_min(), (42, 0, "only"))
                self.assertEqual(len(pq), 1)
                self.assertEqual(pq.extract_min(), (42, 0, "only"))
                self.assertTrue(pq.is_empty())
                with self.assertRaises(IndexError):
                    pq.extract_min()

    def test_hand_checked_small(self):
        # priorities 5 3 8 1 3 inserted in that order (seq 0..4).
        # By hand: 1(seq3), 3(seq1), 3(seq4), 5(seq0), 8(seq2)
        expected = [(1, 3), (3, 1), (3, 4), (5, 0), (8, 2)]
        for name in ALL:
            for use_build in (False, True):
                with self.subTest(algorithm=name, build=use_build):
                    pq = make(name)
                    if use_build:
                        pq.build([5, 3, 8, 1, 3])
                    else:
                        for p in [5, 3, 8, 1, 3]:
                            pq.insert(p)
                    pq.check_invariant()
                    self.assertEqual(key(drain(pq)), expected)

    def test_all_equal_priorities_are_fifo(self):
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                for i in range(50):
                    pq.insert(7, f"job{i}")
                out = drain(pq)
                self.assertEqual([x for _, _, x in out], [f"job{i}" for i in range(50)])

    def test_sorted_and_reverse_input(self):
        for name in ALL:
            for prios in (list(range(100)), list(range(99, -1, -1))):
                with self.subTest(algorithm=name, first=prios[0]):
                    pq = make(name)
                    for p in prios:
                        pq.insert(p)
                        pq.check_invariant()
                    self.assertEqual([p for p, _, _ in drain(pq)], list(range(100)))

    def test_negative_and_duplicate_priorities(self):
        prios = [0, -5, 3, -5, 3, 0, 10, -1]
        expected = sorted((p, i) for i, p in enumerate(prios))
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                pq.build(prios)
                pq.check_invariant()
                self.assertEqual(key(drain(pq)), expected)

    def test_payload_is_never_compared(self):
        # Payloads that cannot be compared must not break any queue.
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                for i in range(20):
                    pq.insert(i % 3, object())
                drain(pq)

    def test_peek_does_not_remove(self):
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                pq.build([4, 2, 9])
                self.assertEqual(pq.peek_min()[0], 2)
                self.assertEqual(len(pq), 3)
                self.assertEqual(pq.extract_min()[0], 2)

    def test_interleaved_hand_checked(self):
        # Interleaved inserts and extracts, expected values traced by hand.
        pq_ops = [("I", 4), ("I", 2), ("E", (2, 1)), ("I", 3), ("I", 1),
                  ("E", (1, 3)), ("I", 3), ("E", (3, 2)), ("E", (3, 4)), ("E", (4, 0))]
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                for op, val in pq_ops:
                    if op == "I":
                        pq.insert(val)
                    else:
                        self.assertEqual(pq.extract_min()[:2], val)
                    pq.check_invariant()
                self.assertTrue(pq.is_empty())

    def test_sample_file_from_cli(self):
        ops = read_ops(os.path.join(HERE, "inputs", "sample_mixed.txt"))
        expected = [(1, 3), (2, 1), (2, 5), (3, 4), (5, 0), (7, 2), (9, 6)]
        for name in ALL:
            with self.subTest(algorithm=name):
                self.assertEqual(key(apply_ops(make(name), ops)), expected)


class TestBuild(unittest.TestCase):

    def test_build_equals_repeated_insert(self):
        rng = random.Random(1)
        for name in ALL:
            for n in (0, 1, 2, 3, 7, 64, 500):
                with self.subTest(algorithm=name, n=n):
                    prios = [rng.randint(0, 20) for _ in range(n)]
                    a, b = make(name), make(name)
                    a.build(prios)
                    a.check_invariant()
                    for p in prios:
                        b.insert(p)
                    self.assertEqual(key(drain(a)), key(drain(b)))
                    self.assertEqual(key(drain(a)), [])

    def test_build_replaces_contents_then_insert_continues_seq(self):
        for name in ALL:
            with self.subTest(algorithm=name):
                pq = make(name)
                pq.build([3, 1])          # seq 0, 1
                pq.insert(1)              # seq 2 (ties with seq 1)
                self.assertEqual(key(drain(pq)), [(1, 1), (1, 2), (3, 0)])


class TestDifferentialAgainstHeapq(unittest.TestCase):
    """Random operation sequences; every extract must equal heapq's."""

    def run_sequence(self, seed, n_ops, prio_range, p_insert):
        rng = random.Random(seed)
        queues = {name: make(name) for name in ALL}
        # optional initial build
        if rng.random() < 0.5:
            init = [rng.randint(*prio_range) for _ in range(rng.randint(0, 30))]
            for q in queues.values():
                q.build(init)
        for step in range(n_ops):
            if rng.random() < p_insert or queues["heapq"].is_empty():
                p = rng.randint(*prio_range)
                for q in queues.values():
                    q.insert(p, step)
            else:
                ref = queues["heapq"].extract_min()
                for name, q in queues.items():
                    if name != "heapq":
                        got = q.extract_min()
                        self.assertEqual(got, ref, f"seed={seed} step={step} algo={name}")
            sizes = {len(q) for q in queues.values()}
            self.assertEqual(len(sizes), 1)
        for q in queues.values():
            q.check_invariant()
        ref = drain(queues["heapq"])
        for name, q in queues.items():
            if name != "heapq":
                self.assertEqual(drain(q), ref, f"final drain seed={seed} algo={name}")

    def test_random_sequences(self):
        # 200 seeded sequences: mixed sizes, narrow and wide priority ranges.
        for seed in range(200):
            prio_range = (1, 5) if seed % 2 else (-1000, 1000)
            p_insert = (0.5, 0.65, 0.8)[seed % 3]
            with self.subTest(seed=seed):
                self.run_sequence(seed, n_ops=300, prio_range=prio_range, p_insert=p_insert)

    def test_long_stress_sequence(self):
        # One long burst-style sequence (insert surges followed by drains).
        rng = random.Random(2026)
        queues = {name: make(name) for name in ALL}
        for burst in range(60):
            for _ in range(rng.randint(1, 200)):
                p = rng.randint(1, 50)
                for q in queues.values():
                    q.insert(p)
            for _ in range(rng.randint(0, len(queues["heapq"]))):
                ref = queues["heapq"].extract_min()
                for name, q in queues.items():
                    if name != "heapq":
                        self.assertEqual(q.extract_min(), ref, f"burst={burst} algo={name}")
        for q in queues.values():
            q.check_invariant()


if __name__ == "__main__":
    unittest.main()
