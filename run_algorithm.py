"""Command-line entry point (guideline section 8).

    python run_algorithm.py --algorithm <unsorted|sorted|heap|heapq> --input <file>

Reads an operation file (see src/opfile.py), runs it on the chosen queue and
prints: algorithm, input size, result summary, execution time and peak memory.
Time and memory are measured in two separate runs because tracemalloc slows
execution down; parsing the file is excluded from both.
"""

import argparse
import gc
import hashlib
import sys
import time
import tracemalloc

from src.opfile import apply_ops, read_ops
from src.pq import ALGORITHMS, make


def checksum(entries):
    """Short fingerprint of an extraction order (priority, seq of each entry)."""
    h = hashlib.sha1()
    for p, s, _ in entries:
        h.update(f"{p},{s};".encode())
    return h.hexdigest()[:12]


def measure(algorithm, ops, repeat):
    # --- timing runs (median of --repeat) ---
    times = []
    out = None
    for _ in range(max(1, repeat)):
        pq = make(algorithm)
        gc.collect()
        gc.disable()
        try:
            t0 = time.perf_counter_ns()
            out = apply_ops(pq, ops)
            t1 = time.perf_counter_ns()
        finally:
            gc.enable()
        times.append(t1 - t0)
    times.sort()
    median_ms = times[len(times) // 2] / 1e6
    final_size = len(pq)

    # --- separate memory run ---
    pq = make(algorithm)
    tracemalloc.start()
    apply_ops(pq, ops)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return out, final_size, median_ms, peak


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--algorithm", required=True, choices=list(ALGORITHMS))
    ap.add_argument("--input", required=True, help="operation file")
    ap.add_argument("--show", type=int, default=10,
                    help="how many extracted entries to print (default 10)")
    ap.add_argument("--repeat", type=int, default=5,
                    help="timed repetitions; the median is reported (default 5)")
    args = ap.parse_args(argv)

    ops = read_ops(args.input)
    n_ops = len(ops)
    n_items = sum(len(op[1]) if op[0] == "B" else (1 if op[0] == "I" else 0) for op in ops)

    out, final_size, median_ms, peak = measure(args.algorithm, ops, args.repeat)

    print(f"algorithm      : {args.algorithm}")
    print(f"input file     : {args.input}")
    print(f"operations     : {n_ops}  (items inserted/built: {n_items})")
    print(f"extracted      : {len(out)}   final queue size: {final_size}")
    shown = ", ".join(f"({p},{s}{',' + str(x) if x is not None else ''})"
                      for p, s, x in out[:args.show])
    print(f"first {min(args.show, len(out))} out    : {shown}")
    print(f"order checksum : {checksum(out)}")
    print(f"time (median)  : {median_ms:.3f} ms over {max(1, args.repeat)} runs")
    print(f"peak memory    : {peak / 1024:.1f} KiB (tracemalloc, separate run)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
