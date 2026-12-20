"""Priority-queue implementations for CS-251 Topic T2."""

from .base import PriorityQueue
from .unsorted_array import UnsortedArrayPQ
from .sorted_array import SortedArrayPQ
from .binary_heap import BinaryHeapPQ
from .heapq_ref import HeapqPQ

# name -> class.  The first three are the prescribed algorithms;
# "heapq" is the standard-library reference/oracle.
ALGORITHMS = {
    "unsorted": UnsortedArrayPQ,
    "sorted": SortedArrayPQ,
    "heap": BinaryHeapPQ,
    "heapq": HeapqPQ,
}
PRESCRIBED = ["unsorted", "sorted", "heap"]
REFERENCE = "heapq"


def make(name):
    """Create an empty queue by algorithm name."""
    try:
        return ALGORITHMS[name]()
    except KeyError:
        raise ValueError(f"unknown algorithm {name!r}; choose from {list(ALGORITHMS)}")


__all__ = ["PriorityQueue", "UnsortedArrayPQ", "SortedArrayPQ", "BinaryHeapPQ",
           "HeapqPQ", "ALGORITHMS", "PRESCRIBED", "REFERENCE", "make"]
