"""Binary min-heap priority queue (our own implementation).

Representation: a Python list used as a complete binary tree, 0-indexed:
    parent(i) = (i - 1) // 2,  left(i) = 2i + 1,  right(i) = 2i + 2.
Heap-order invariant: a[parent(i)] < a[i] for every i > 0, so a[0] is the minimum.

* peek_min     - a[0]                                            O(1)
* insert       - append, then sift_up along one leaf-to-root path  O(log n)
* extract_min  - save a[0], move the last entry to the root, sift_down  O(log n)
* build        - bottom-up heapify: sift_down every internal node from
                 n//2 - 1 down to 0                                O(n)
Space: Theta(n) entries; all operations work in place (O(1) extra).
"""

from .base import PriorityQueue


class BinaryHeapPQ(PriorityQueue):
    name = "heap"

    def __init__(self):
        super().__init__()
        self._a = []

    # ---- internal helpers -------------------------------------------------
    def _sift_up(self, i):
        """Move a[i] up until its parent is smaller (hole technique)."""
        a = self._a
        e = a[i]
        while i > 0:
            p = (i - 1) // 2
            parent = a[p]
            if e < parent:
                a[i] = parent   # move parent down into the hole
                i = p
            else:
                break
        a[i] = e

    def _sift_down(self, i):
        """Move a[i] down until both children are larger (hole technique)."""
        a = self._a
        n = len(a)
        e = a[i]
        child = 2 * i + 1
        while child < n:
            right = child + 1
            if right < n and a[right] < a[child]:
                child = right           # pick the smaller child
            if a[child] < e:
                a[i] = a[child]         # move smaller child up into the hole
                i = child
                child = 2 * i + 1
            else:
                break
        a[i] = e

    # ---- public interface -------------------------------------------------
    def build(self, priorities, payloads=None):
        self._a = self._entries(priorities, payloads)
        for i in range(len(self._a) // 2 - 1, -1, -1):
            self._sift_down(i)

    def insert(self, priority, payload=None):
        self._a.append(self._entry(priority, payload))
        self._sift_up(len(self._a) - 1)

    def peek_min(self):
        if not self._a:
            raise IndexError("peek from empty priority queue")
        return self._a[0]

    def extract_min(self):
        a = self._a
        if not a:
            raise IndexError("extract from empty priority queue")
        last = a.pop()
        if not a:               # it was the only element
            return last
        top = a[0]
        a[0] = last
        self._sift_down(0)
        return top

    def __len__(self):
        return len(self._a)

    def check_invariant(self):
        a = self._a
        for i in range(1, len(a)):
            assert a[(i - 1) // 2] < a[i], f"heap order violated at index {i}"
        return True
