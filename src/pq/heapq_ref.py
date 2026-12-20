"""Reference queue: Python's standard-library ``heapq`` (C implementation).

NOT one of the prescribed algorithms.  It is used (1) as a trusted oracle in
the correctness tests and (2) as a reference line in the experiments, to
separate algorithmic cost from pure-Python interpreter overhead.
"""

import heapq

from .base import PriorityQueue


class HeapqPQ(PriorityQueue):
    name = "heapq"

    def __init__(self):
        super().__init__()
        self._a = []

    def build(self, priorities, payloads=None):
        self._a = self._entries(priorities, payloads)
        heapq.heapify(self._a)

    def insert(self, priority, payload=None):
        heapq.heappush(self._a, self._entry(priority, payload))

    def peek_min(self):
        if not self._a:
            raise IndexError("peek from empty priority queue")
        return self._a[0]

    def extract_min(self):
        if not self._a:
            raise IndexError("extract from empty priority queue")
        return heapq.heappop(self._a)

    def __len__(self):
        return len(self._a)

    def check_invariant(self):
        a = self._a
        for i in range(1, len(a)):
            assert a[(i - 1) // 2] < a[i]
        return True
