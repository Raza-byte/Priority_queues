"""Sorted-array priority queue.

Representation: a Python list kept in DESCENDING order of entry, so the
minimum (most urgent) entry is always at the END of the list.

* extract_min  - list.pop() from the end                    O(1)
* peek_min     - read a[-1]                                 O(1)
* insert       - binary search for the position, O(log n) comparisons,
                 then list.insert(pos, e) which shifts the n - pos entries
                 to its right one place (a C-level memmove)  O(n) worst case
* build        - sort the n entries in descending order (Timsort) O(n log n)
Space: Theta(n) entries.

Worst case for insert: the new entry is LARGER than everything stored
(e.g. increasing priorities, or many equal priorities - a later arrival with
the same priority is a larger tuple), so pos = 0 and every entry shifts.
"""

from .base import PriorityQueue


class SortedArrayPQ(PriorityQueue):
    name = "sorted"

    def __init__(self):
        super().__init__()
        self._a = []

    def build(self, priorities, payloads=None):
        self._a = self._entries(priorities, payloads)
        self._a.sort(reverse=True)  # Timsort, O(n log n)

    def _position(self, e):
        """First index i with a[i] < e (a is descending).

        Invariant: every a[j] with j < lo is > e and every a[j] with j >= hi is < e.
        (No a[j] equals e because seq numbers are unique.)
        """
        a = self._a
        lo, hi = 0, len(a)
        while lo < hi:
            mid = (lo + hi) // 2
            if a[mid] > e:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def insert(self, priority, payload=None):
        e = self._entry(priority, payload)
        self._a.insert(self._position(e), e)

    def peek_min(self):
        if not self._a:
            raise IndexError("peek from empty priority queue")
        return self._a[-1]

    def extract_min(self):
        if not self._a:
            raise IndexError("extract from empty priority queue")
        return self._a.pop()

    def __len__(self):
        return len(self._a)

    def check_invariant(self):
        a = self._a
        for i in range(len(a) - 1):
            assert a[i] > a[i + 1], "sorted array is not strictly descending"
        return True
