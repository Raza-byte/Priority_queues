"""Unsorted-array priority queue.

Representation: a Python list holding entries in no particular order.

* insert       - append at the end                         O(1) amortised
* build        - copy the n entries into the list          O(n)
* peek_min     - linear scan                               Theta(n)
* extract_min  - linear scan to find the minimum, then move the LAST
                 entry into the hole and pop the end        Theta(n)
                 (moving the last element avoids an O(n) shift; order
                 inside the list does not matter for this structure)
Space: Theta(n) entries.
"""

from .base import PriorityQueue


class UnsortedArrayPQ(PriorityQueue):
    name = "unsorted"

    def __init__(self):
        super().__init__()
        self._a = []

    def build(self, priorities, payloads=None):
        self._a = self._entries(priorities, payloads)

    def insert(self, priority, payload=None):
        self._a.append(self._entry(priority, payload))

    def _index_of_min(self):
        a = self._a
        n = len(a)
        if n == 0:
            raise IndexError("extract from empty priority queue")
        best_i = 0
        best = a[0]
        # Invariant: best == min(a[0..i-1]) and best_i is its position.
        # Strict "<" plus unique seq keys means ties resolve to the earliest arrival.
        for i in range(1, n):
            x = a[i]
            if x < best:
                best = x
                best_i = i
        return best_i

    def peek_min(self):
        if not self._a:
            raise IndexError("peek from empty priority queue")
        return self._a[self._index_of_min()]

    def extract_min(self):
        a = self._a
        i = self._index_of_min()
        best = a[i]
        last = a.pop()          # O(1) removal from the end
        if i < len(a):          # the minimum was not the last element:
            a[i] = last         # fill its slot with the former last element
        return best

    def __len__(self):
        return len(self._a)

    def check_invariant(self):
        # Any order is valid; only the entry shape is checked.
        for e in self._a:
            assert isinstance(e, tuple) and len(e) == 3
        return True
