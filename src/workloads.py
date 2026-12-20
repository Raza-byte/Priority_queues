"""Deterministic (seeded) workload generators for the experiments.

A workload is a pair ``(build_items, ops)``:
  build_items - list of priorities passed to build(), or None (no build)
  ops         - list of operations; an int p means insert(p), None means extract_min()

Every algorithm receives the identical workload object, so all comparisons use
equivalent input data.  Generation happens before timing starts.

Priority families (how inserted priorities are ordered):
  random      uniform integers in [1, 1_000_000]
  increasing  1, 2, 3, ...            (adverse for the sorted array: every new
                                       entry is the largest -> inserted at the
                                       front -> every element shifts)
  decreasing  ..., 3, 2, 1            (adverse for the heap: every new entry
                                       is the smallest -> sifts up to the root)
  repeated    uniform integers in [1, 5] (many ties, like ER triage levels)
"""

import random
import zlib

FAMILIES = ["random", "increasing", "decreasing", "repeated"]
WORKLOADS = ["build", "build_by_insert", "insert_heavy", "extract_heavy", "mixed", "stress"]
BASE_SEED = 251


def seed_for(workload, family, n, base=BASE_SEED):
    """Stable seed per (workload, family, n) - independent of the algorithm."""
    return base * 1_000_003 + zlib.crc32(f"{workload}|{family}|{n}".encode())


def priority_stream(family, m, rng):
    """m priorities in the given family."""
    if family == "random":
        return [rng.randint(1, 1_000_000) for _ in range(m)]
    if family == "increasing":
        return list(range(1, m + 1))
    if family == "decreasing":
        return list(range(m, 0, -1))
    if family == "repeated":
        return [rng.randint(1, 5) for _ in range(m)]
    raise ValueError(f"unknown family {family!r}")


def make_workload(workload, family, n, base_seed=BASE_SEED):
    rng = random.Random(seed_for(workload, family, n, base_seed))

    if workload == "build":
        # bulk construction of n items
        return priority_stream(family, n, rng), []

    if workload == "build_by_insert":
        # the same idea, but n individual inserts into an empty queue
        return None, priority_stream(family, n, rng)

    if workload == "insert_heavy":
        # n inserts, then n/10 extracts
        return None, priority_stream(family, n, rng) + [None] * (n // 10)

    if workload == "extract_heavy":
        # build n items, then extract all of them
        return priority_stream(family, n, rng), [None] * n

    if workload == "mixed":
        # build n/2 items, then n operations: insert or extract with prob 1/2
        stream = priority_stream(family, n // 2 + n, rng)
        build_items = stream[: n // 2]
        nxt = n // 2
        size = len(build_items)
        ops = []
        for _ in range(n):
            if size == 0 or rng.random() < 0.5:
                ops.append(stream[nxt])
                nxt += 1
                size += 1
            else:
                ops.append(None)
                size -= 1
        return build_items, ops

    if workload == "stress":
        # 3n operations in bursts: an insert surge of k in [1, n/50] followed by a
        # partial drain of d in [0, k] extracts
        # (models arrival spikes and recovery periods)
        total = 3 * n
        stream = priority_stream(family, total, rng)
        nxt = 0
        size = 0
        ops = []
        max_burst = max(1, n // 50)
        while len(ops) < total:
            k = min(rng.randint(1, max_burst), total - len(ops))
            ops.extend(stream[nxt:nxt + k])
            nxt += k
            size += k
            # partial drain of at most the surge just added: the queue grows
            # steadily (about k/2 per burst) instead of randomly emptying, so
            # the typical queue size scales with n and runs are comparable
            d = min(rng.randint(0, k), size, total - len(ops))
            ops.extend([None] * d)
            size -= d
        return None, ops

    raise ValueError(f"unknown workload {workload!r}")


def run_workload(pq, build_items, ops):
    """Execute a workload on a queue (this is the timed region)."""
    if build_items is not None:
        pq.build(build_items)
    ins = pq.insert
    ext = pq.extract_min
    for op in ops:
        if op is None:
            ext()
        else:
            ins(op)
    return pq
