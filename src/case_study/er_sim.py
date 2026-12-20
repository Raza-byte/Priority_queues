"""Case study: emergency-room (ER) triage with a priority queue.

Model
-----
* A patient is (id, triage level 1..5, arrival minute); triage 1 is the most
  urgent (resuscitation), 5 the least (non-urgent) - smaller = higher priority.
* A patient arriving             -> insert(triage, patient)
* A clinician becoming available -> extract_min()  (most urgent; ties FIFO)
* Arrival numbers (seq) are assigned by the queue on insert, so equal-triage
  patients are seen in arrival order.

Two parts:
1. ``hand``  - the 10-patient event file data/case_study/er_10_events.txt whose
               treatment order was traced by hand (also asserted in tests).
2. ``large`` - a seeded 24-hour scenario (~2000 synthetic patients) with an
               evening surge; reports waiting time per triage level and the
               queue length over time, and times every implementation on the
               recorded operation sequence.

Assumptions (stated for the report): synthetic data with a fixed seed; Poisson
arrivals per minute; triage mix 5/15/35/30/15 % for levels 1..5; fixed
treatment time per triage level; C identical clinicians; no patient leaves
without treatment; no re-triage while waiting.

    python -m src.case_study.er_sim            # both parts, writes data/ and results/
"""

import argparse
import csv
import math
import os
import random
import statistics
import time

from src.pq import ALGORITHMS, make
from src.workloads import run_workload

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CASE_DIR = os.path.join(ROOT, "data", "case_study")
RES_DIR = os.path.join(ROOT, "results")

TRIAGE_MIX = [0.05, 0.15, 0.35, 0.30, 0.15]        # share of levels 1..5
TREAT_MINUTES = {1: 30, 2: 20, 3: 10, 4: 7, 5: 4}   # treatment duration per level


# ---------------------------------------------------------------- part 1: hand
def read_events(path):
    events = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].split()
            if not line:
                continue
            if line[0].upper() == "ARRIVE":
                events.append(("ARRIVE", line[1], int(line[2])))
            elif line[0].upper() == "TREAT":
                events.append(("TREAT",))
            else:
                raise ValueError(f"bad event line: {raw!r}")
    return events


def run_events(algorithm, events):
    """Replay ARRIVE/TREAT events; return the list of treated patient ids."""
    pq = make(algorithm)
    treated = []
    for ev in events:
        if ev[0] == "ARRIVE":
            pq.insert(ev[2], ev[1])
        else:
            treated.append(pq.extract_min()[2])
    return treated


# --------------------------------------------------------------- part 2: large
def poisson(rng, lam):
    """Knuth's method; fine for the small rates used here."""
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1


def generate_patients(seed=2026, minutes=1440, base_rate=1.0,
                      surge=(1080, 1200), surge_rate=3.5):
    """Synthetic arrivals for one day; surge = [start, end) minute window."""
    rng = random.Random(seed)
    patients = []
    for t in range(minutes):
        lam = surge_rate if surge[0] <= t < surge[1] else base_rate
        for _ in range(poisson(rng, lam)):
            triage = rng.choices([1, 2, 3, 4, 5], weights=TRIAGE_MIX)[0]
            patients.append((f"P{len(patients) + 1:04d}", triage, t))
    return patients


def write_patients(path, patients):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patient_id", "triage", "arrival_minute"])
        w.writerows(patients)


def read_patients(path):
    with open(path, newline="") as f:
        return [(r["patient_id"], int(r["triage"]), int(r["arrival_minute"]))
                for r in csv.DictReader(f)]


def simulate(algorithm, patients, clinicians=16):
    """Minute-by-minute simulation.

    Each minute: (1) all arrivals of that minute are inserted, (2) every free
    clinician extracts the most urgent waiting patient.  The simulation runs
    until all patients are treated.

    Returns (treatments, queue_len_per_minute, op_trace) where op_trace is the
    exact insert/extract sequence (same format as workloads) for timing.
    """
    pq = make(algorithm)
    busy_until = [0] * clinicians
    by_minute = {}
    for p in patients:
        by_minute.setdefault(p[2], []).append(p)
    treatments = []
    qlen = []
    trace = []
    t, i_done, total = 0, 0, len(patients)
    while i_done < total:
        for pid, triage, arr in by_minute.get(t, ()):
            pq.insert(triage, (pid, arr))
            trace.append(triage)
        for c in range(clinicians):
            if busy_until[c] <= t and not pq.is_empty():
                triage, seq, (pid, arr) = pq.extract_min()
                trace.append(None)
                busy_until[c] = t + TREAT_MINUTES[triage]
                treatments.append((pid, triage, arr, t, t - arr, c + 1))
                i_done += 1
        qlen.append((t, len(pq)))
        t += 1
    return treatments, qlen, trace


def summarize(treatments):
    rows = []
    for level in range(1, 6):
        waits = [w for _, tr, _, _, w, _ in treatments if tr == level]
        if waits:
            rows.append({"triage": level, "patients": len(waits),
                         "mean_wait_min": round(statistics.mean(waits), 2),
                         "median_wait_min": statistics.median(waits),
                         "p90_wait_min": sorted(waits)[int(0.9 * (len(waits) - 1))],
                         "max_wait_min": max(waits)})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="ER triage case study")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--clinicians", type=int, default=16)
    ap.add_argument("--reps", type=int, default=7)
    args = ap.parse_args(argv)
    os.makedirs(CASE_DIR, exist_ok=True)
    os.makedirs(RES_DIR, exist_ok=True)

    # ---- part 1
    events = read_events(os.path.join(CASE_DIR, "er_10_events.txt"))
    print("Part 1 - 10-patient hand trace")
    orders = {alg: run_events(alg, events) for alg in ALGORITHMS}
    for alg, order in orders.items():
        print(f"  {alg:8s}: {' '.join(order)}")
    assert len({tuple(o) for o in orders.values()}) == 1, "implementations disagree!"

    # ---- part 2
    path = os.path.join(CASE_DIR, "patients_large.csv")
    patients = generate_patients(seed=args.seed)
    write_patients(path, patients)
    patients = read_patients(path)
    print(f"\nPart 2 - {len(patients)} synthetic patients, {args.clinicians} clinicians, seed {args.seed}")

    results = {alg: simulate(alg, patients, args.clinicians) for alg in ALGORITHMS}
    ref = results["heapq"][0]
    for alg, (tr, _, _) in results.items():
        assert tr == ref, f"{alg} treatment schedule differs from reference"
    treatments, qlen, trace = results["heap"]
    print("  all implementations produced the identical treatment schedule")

    with open(os.path.join(RES_DIR, "case_study_output.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["patient_id", "triage", "arrival_minute", "start_minute", "wait_minutes", "clinician"])
        w.writerows(treatments)
    with open(os.path.join(RES_DIR, "case_study_queue_length.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["minute", "waiting_patients"])
        w.writerows(qlen)
    summary = summarize(treatments)
    with open(os.path.join(RES_DIR, "case_study_wait_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    print("  waiting time by triage level (minutes):")
    for r in summary:
        print(f"    level {r['triage']}: n={r['patients']:4d} mean={r['mean_wait_min']:7.2f} "
              f"median={r['median_wait_min']:6.1f} p90={r['p90_wait_min']:5d} max={r['max_wait_min']:5d}")
    peak_t, peak_q = max(qlen, key=lambda x: x[1])
    print(f"  peak queue length: {peak_q} patients at minute {peak_t}; "
          f"simulation ended at minute {qlen[-1][0]}")

    # timing on the recorded operation sequence (queue operations only)
    n_ins = sum(1 for op in trace if op is not None)
    timing = []
    for alg, cls in ALGORITHMS.items():
        run_workload(cls(), None, trace)  # warm-up
        ts = []
        for _ in range(args.reps):
            pq = cls()
            t0 = time.perf_counter_ns()
            run_workload(pq, None, trace)
            ts.append(time.perf_counter_ns() - t0)
        timing.append({"algorithm": alg, "operations": len(trace), "inserts": n_ins,
                       "extracts": len(trace) - n_ins,
                       "median_ms": round(statistics.median(ts) / 1e6, 3)})
    with open(os.path.join(RES_DIR, "case_study_timing.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(timing[0]))
        w.writeheader()
        w.writerows(timing)
    print(f"  queue-operation time on the recorded trace ({len(trace)} ops, median of {args.reps}):")
    for r in timing:
        print(f"    {r['algorithm']:8s} {r['median_ms']:8.3f} ms")


if __name__ == "__main__":
    main()
