"""Common interface ("data contract") shared by every priority queue.

Entry contract
--------------
Every stored element is a tuple ``(priority, seq, payload)``:

* ``priority`` - an int; a SMALLER number means MORE urgent (min-queue).
* ``seq``      - a unique, increasing arrival number assigned by the queue
                 itself on build/insert.  Because ``seq`` is unique, two
                 entries are never equal, Python's lexicographic tuple
                 comparison never reaches ``payload``, and entries with equal
                 priority come out in arrival (FIFO) order.
* ``payload``  - arbitrary data (e.g. a patient id); never compared.

All implementations therefore remove elements in exactly the same order,
which is what lets the tests cross-check them against each other.
"""

from abc import ABC, abstractmethod


class PriorityQueue(ABC):
    """Abstract min-priority queue with FIFO tie-breaking."""

    name = "base"

    def __init__(self):
        self._seq = 0  # next arrival number

    def _entry(self, priority, payload):
        """Wrap a priority into an entry with a fresh arrival number."""
        e = (priority, self._seq, payload)
        self._seq += 1
        return e

    def _entries(self, priorities, payloads):
        """Turn input priorities (and optional payloads) into entries, in order."""
        if payloads is None:
            return [self._entry(p, None) for p in priorities]
        return [self._entry(p, x) for p, x in zip(priorities, payloads)]

    @abstractmethod
    def build(self, priorities, payloads=None):
        """Replace the contents with the given items (bulk construction)."""

    @abstractmethod
    def insert(self, priority, payload=None):
        """Add one item."""

    @abstractmethod
    def extract_min(self):
        """Remove and return the minimum entry ``(priority, seq, payload)``.

        Raises IndexError if the queue is empty.
        """

    @abstractmethod
    def peek_min(self):
        """Return the minimum entry without removing it (IndexError if empty)."""

    @abstractmethod
    def __len__(self):
        """Number of stored entries."""

    def is_empty(self):
        return len(self) == 0

    def check_invariant(self):
        """Raise AssertionError if the internal representation is invalid.

        Used only by the tests (never inside timed code).
        """
        return True
