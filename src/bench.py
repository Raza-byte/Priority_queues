"""Controlled experiment harness.

    python -m src.bench                 # full suite (sizes 1k..20k, 7 reps)
    python -m src.bench --quick         # smoke test (small sizes, 3 reps)

Measurement rules (guideline section 7):
* identical seeded input for every algorithm; generation is NOT timed;
* time.perf_counter_ns (monotonic, high resolution) around the queue
  operations only; garbage collector disabled inside the timed region;
* one untimed warm-up run, then R timed repetitions (R = 7, or 3 for runs
  longer than 5 s); the median is reported;
* repetitions are interleaved round-robin across the algorithms, so drifts in
  CPU clock speed (laptop turbo / thermal throttling) hit every algorithm equally;
* peak memory is measured in a SEPARATE run with tracemalloc (it slows code
  down, so it must not share a run with timing);
* stopping limit: if a configuration's median exceeds --limit seconds, the
  larger sizes of that (algorithm, workload, family) are skipped and logged.

Outputs (data/raw/):
  bench_times.csv   one row per timed repetition
  bench_memory.csv  one row per configuration (peak bytes)
  skipped.csv       configurations skipped by the stopping limit
  env.json          machine / interpreter / parameters
"""

import argparse
import csv
import datetime
import gc
import json
import os
import platform
import statistics
import sys
import time
import tracemalloc

from src.pq import ALGORITHMS
from src.workloads import BASE_SEED, FAMILIES, WORKLOADS, make_workload, run_workload, seed_for

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def time_once(cls, build_items, ops):
    pq = cls()
    gc.collect()
    gc.disable()
    try:
        t0 = time.perf_counter_ns()
        run_workload(pq, build_items, ops)
        t1 = time.perf_counter_ns()
    finally:
        gc.enable()
    return t1 - t0


def peak_memory(cls, build_items, ops):
    """Peak bytes allocated while the workload runs (inputs already exist)."""
    gc.collect()
    tracemalloc.start()
    tracemalloc.reset_peak()
    pq = cls()
    run_workload(pq, build_items, ops)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del pq
    return peak


def env_info(args):
    try:
        import matplotlib
        mpl = matplotlib.__version__
    except ImportError:
        mpl = None
    return {
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "processor": os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "matplotlib": mpl,
        "timer": "time.perf_counter_ns",
        "base_seed": args.seed,
        "repetitions": args.reps,
        "warmup_runs": 1,
        "sizes": args.sizes,
        "algorithms": args.algorithms,
        "workloads": args.workloads,
        "families": args.families,
        "memory_families": args.memory_families,
        "stop_limit_seconds": args.limit,
        "long_run_seconds": args.long,
        "long_run_repetitions": args.long_reps,
        "repetition_order": "interleaved round-robin across algorithms",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Priority-queue benchmark suite")
    ap.add_argument("--sizes", type=int, nargs="+", default=[1000, 2000, 5000, 10000, 20000])
    ap.add_argument("--reps", type=int, default=7)
    ap.add_argument("--algorithms", nargs="+", default=list(ALGORITHMS), choices=list(ALGORITHMS))
    ap.add_argument("--workloads", nargs="+", default=WORKLOADS, choices=WORKLOADS)
    ap.add_argument("--families", nargs="+", default=FAMILIES, choices=FAMILIES)
    ap.add_argument("--memory-families", nargs="*", default=["random"], choices=FAMILIES,
                    help="families for the tracemalloc pass (memory is ~family-independent)")
    ap.add_argument("--seed", type=int, default=BASE_SEED)
    ap.add_argument("--limit", type=float, default=30.0, help="stopping limit (s) per median")
    ap.add_argument("--long", type=float, default=5.0,
                    help="a warm-up run longer than this many seconds counts as a long run")
    ap.add_argument("--long-reps", type=int, default=3, help="repetitions for long runs")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "raw"))
    ap.add_argument("--quick", action="store_true", help="smoke test: small sizes, 3 reps")
    ap.add_argument("--append", action="store_true",
                    help="rerun only --workloads, replacing their rows in existing CSVs "
                         "(e.g. to resume an interrupted run)")
    args = ap.parse_args(argv)
    if args.quick:
        args.sizes, args.reps = [200, 500, 1000], 3
    args.sizes = sorted(args.sizes)
    os.makedirs(args.out, exist_ok=True)

    headers = {
        "bench_times.csv": ["algorithm", "workload", "family", "n", "n_ops", "seed", "rep", "time_ns"],
        "bench_memory.csv": ["algorithm", "workload", "family", "n", "peak_bytes"],
        "skipped.csv": ["algorithm", "workload", "family", "n", "reason"],
    }
    env_path = os.path.join(args.out, "env.json")
    if args.append:
        # keep rows of OTHER workloads, drop (partial) rows of the ones being rerun
        for name, header in headers.items():
            path = os.path.join(args.out, name)
            kept = []
            if os.path.exists(path):
                with open(path, newline="") as f:
                    kept = [r for r in csv.DictReader(f) if r["workload"] not in args.workloads]
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=header)
                w.writeheader()
                w.writerows(kept)
        env = {}
        if os.path.exists(env_path):
            with open(env_path) as f:
                env = json.load(f)
        env.setdefault("appended_runs", []).append(env_info(args))
        with open(env_path, "w") as f:
            json.dump(env, f, indent=2)
    else:
        with open(env_path, "w") as f:
            json.dump(env_info(args), f, indent=2)

    mode = "a" if args.append else "w"
    tf = open(os.path.join(args.out, "bench_times.csv"), mode, newline="")
    mf = open(os.path.join(args.out, "bench_memory.csv"), mode, newline="")
    sf = open(os.path.join(args.out, "skipped.csv"), mode, newline="")
    tw, mw, sw = csv.writer(tf), csv.writer(mf), csv.writer(sf)
    if not args.append:
        tw.writerow(headers["bench_times.csv"])
        mw.writerow(headers["bench_memory.csv"])
        sw.writerow(headers["skipped.csv"])

    t_start = time.perf_counter()
    try:
        for workload in args.workloads:
            for family in args.families:
                slow = set()   # algorithms that hit the stopping limit
                for n in args.sizes:
                    seed = seed_for(workload, family, n, args.seed)
                    build_items, ops = make_workload(workload, family, n, args.seed)
                    n_ops = (1 if build_items is not None else 0) + len(ops)
                    active = []
                    for alg in args.algorithms:
                        if alg in slow:
                            sw.writerow([alg, workload, family, n, f"previous size exceeded {args.limit}s"])
                        else:
                            active.append(alg)
                    # untimed warm-up of every algorithm; it also decides the rep count:
                    # runs longer than --long seconds get --long-reps repetitions (timer
                    # noise is negligible at that length, and it limits CPU heating)
                    reps = {}
                    for alg in active:
                        first = time_once(ALGORITHMS[alg], build_items, ops)
                        reps[alg] = args.reps if first / 1e9 <= args.long else min(args.reps, args.long_reps)
                    # repetitions are INTERLEAVED round-robin across algorithms, so slow
                    # drifts in CPU speed (turbo / thermal throttling) affect all equally
                    ts = {alg: [] for alg in active}
                    for r in range(max(reps.values(), default=0)):
                        for alg in active:
                            if r < reps[alg]:
                                ts[alg].append(time_once(ALGORITHMS[alg], build_items, ops))
                    for alg in active:
                        for r, t in enumerate(ts[alg]):
                            tw.writerow([alg, workload, family, n, n_ops, seed, r, t])
                        med = statistics.median(ts[alg])
                        if family in args.memory_families:
                            mw.writerow([alg, workload, family, n,
                                         peak_memory(ALGORITHMS[alg], build_items, ops)])
                        if med / 1e9 > args.limit:
                            slow.add(alg)
                        print(f"[{time.perf_counter() - t_start:7.1f}s] {workload:15s} {family:10s} "
                              f"n={n:6d} {alg:8s} reps={len(ts[alg])} median={med / 1e6:10.3f} ms",
                              flush=True)
                    tf.flush(); mf.flush(); sf.flush()
    finally:
        tf.close(); mf.close(); sf.close()
    print(f"done in {time.perf_counter() - t_start:.1f}s -> {args.out}")


if __name__ == "__main__":
    main()
