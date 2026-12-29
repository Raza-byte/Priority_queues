# CS-251 DAA Semester Project — Group 03 — Topic T2: Priority Queues

| | |
|---|---|
| Course | CS-251 Design and Analysis of Algorithms, BSCS-13ABC, Fall 2026 (NUST-SEECS) |
| Group | 03 — Coordinator: M Shehryar Ahmed (468289) · Wajih us Sama (481814) · Syed M Raza Zaidi (459028) |
| Topic | T2 Priority Queues: unsorted-array queue, sorted-array queue, binary heap |
| Case study | Emergency-room triage (synthetic, seeded) |
| Language | Python 3.12 (standard library; matplotlib for figures only) |

**Central question:** which priority queue is most suitable under which workload and input
conditions, and why?

## 1. Setup (clean environment)

```bash
# from the folder that contains this README
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
```

Tested with Python 3.12.3 and matplotlib 3.9.3 on Windows 11. Any Python ≥ 3.9 should work.

## 2. Reproduce everything (exact commands, run from this folder)

| Step | Command | Output | Approx. time |
|---|---|---|---|
| 1. Correctness tests | `python -m unittest discover tests -v` | test report | < 10 s |
| 2. CLI demo | `python run_algorithm.py --algorithm heap --input tests/inputs/sample_mixed.txt` | console | < 1 s |
| 3. Benchmark suite | `python -m src.bench` | `data/raw/*.csv`, `data/raw/env.json` | ~20–40 min |
| 3a. (smoke test) | `python -m src.bench --quick --out data/raw_quick` | small CSVs | < 30 s |
| 4. Case study | `python -m src.case_study.er_sim` | `data/case_study/patients_large.csv`, `results/case_study_*.csv` | < 30 s |
| 5. Tables & figures | `python -m src.plots` | `results/summary.csv`, `results/figures/*.png` | < 30 s |

Step 5 reads the CSVs written by steps 3 and 4, so it can be re-run without re-benchmarking.
The report is an HTML source printed to PDF (any Chromium browser: *Print → Save as PDF*, or
`msedge --headless --print-to-pdf=<out.pdf> <file.html>`). Its figures are linked from `results/figures/`. The slides are an editable PowerPoint file.
An interrupted benchmark can be resumed per workload: `python -m src.bench --workloads mixed stress --append`.
All randomness is seeded (benchmark base seed `251`, case-study seed `2026`), so inputs are
identical on every run. Timings will of course differ between machines.

## 3. Command-line interface (guideline Section 8)

```
python run_algorithm.py --algorithm <unsorted|sorted|heap|heapq> --input <file> [--repeat R] [--show K]
```

The input is an operation file, one operation per line (`#` starts a comment):

```
BUILD 5 2 7        # bulk-build from these priorities
INSERT 1 urgent    # insert priority 1 with an optional label
EXTRACT            # remove the minimum
PEEK               # look at the minimum
```

The output lists the algorithm, the number of operations and items, the extracted count and the final size, the first K
extracted entries as `(priority, arrival_seq[, label])`, an order checksum (it is identical for
all algorithms on the same file), the median time over R runs, and the peak memory (tracemalloc,
measured in a separate run).

## 4. Problem contract

* Min-priority queue: **smaller priority number = more urgent**.
* Every entry is the tuple `(priority, seq, payload)`. `seq` is a unique arrival number given out
  by the queue, so **ties are broken FIFO**, and the payload is never compared.
* Operations: `build(priorities)`, `insert(p, payload)`, `extract_min()`, `peek_min()`, `len`.
  Extracting from an empty queue raises `IndexError`.

| Structure (file) | insert | extract_min | peek | build | space |
|---|---|---|---|---|---|
| Unsorted array (`src/pq/unsorted_array.py`) | O(1) amortised append | Θ(n) scan, then swap-with-last + pop | Θ(n) | O(n) | Θ(n) |
| Sorted array, descending (`src/pq/sorted_array.py`) | O(log n) search + O(n) shift | O(1) pop from end | O(1) | O(n log n) sort | Θ(n) |
| Binary heap (`src/pq/binary_heap.py`) | O(log n) sift-up | O(log n) sift-down | O(1) | O(n) bottom-up heapify | Θ(n) |
| heapq reference (`src/pq/heapq_ref.py`) | O(log n) | O(log n) | O(1) | O(n) | Θ(n) |

`heapq` (Python standard library, written in C) is **not** a prescribed algorithm. It is a trusted
oracle for the tests and a reference line in the plots.

## 5. Folder layout

```
run_algorithm.py          CLI entry point
src/pq/                   the queue implementations + registry (src/pq/__init__.py)
src/opfile.py             operation-file reader/writer
src/workloads.py          seeded input families and workloads
src/bench.py              timing + memory harness
src/plots.py              summary table + figures
src/case_study/er_sim.py  emergency-room case study
tests/                    unittest suites + sample input files
data/raw/                 raw benchmark results (one row per repetition) + env.json
data/case_study/          10-patient hand-trace events, generated patient list
results/                  summary.csv, case-study outputs, figures/
report/                   CS251_Group03_T2_Report.pdf (final, 6 pages) + report.html (source)
slides/                   CS251_Group03_T2_Slides.pptx (8 slides, 4-5 min)
```

## 6. Experimental protocol (summary)

* **Sizes:** n ∈ {1k, 2k, 5k, 10k, 20k}.
* **Priority families:** random (1..10⁶), increasing, decreasing, repeated (1..5).
* **Workloads:**
  * `build`: bulk build.
  * `build_by_insert`: n inserts.
  * `insert_heavy`: n inserts, then n/10 extracts.
  * `extract_heavy`: build n, then extract n.
  * `mixed`: build n/2, then n random operations with probability ½ of each.
  * `stress`: 3n operations in bursts, each an insert surge of k ∈ [1, n/50] followed by a drain of d ∈ [0, k] extracts. The average queue size is ≈ 0.53n.
* Every algorithm gets the identical, pre-generated input. Generation is not timed.
* **Timing:** `time.perf_counter_ns` around the queue operations only, with the GC disabled in the timed region. One warm-up run, then 7 repetitions (3 if the warm-up run takes more than 5 s); the median is reported. Repetitions are interleaved round-robin across the algorithms, so slow drifts in CPU speed (laptop turbo / thermal throttling) affect every algorithm equally.
* **Memory:** peak memory from `tracemalloc`, measured in a separate run (`random` family).
* **Stopping limit:** if a median exceeds 30 s, the larger sizes of that configuration are skipped and logged in `data/raw/skipped.csv`.
* **Environment:** the machine, OS, Python version, seeds and repetition count are saved in `data/raw/env.json`.

## 7. Member contributions

| Member | Responsibility |
|---|---|
| M Shehryar Ahmed (coordinator) | Binary heap and heapq wrapper; unit / differential test suite |
| Wajih us Sama | Unsorted-array queue; workload generators and benchmark harness; experiment runs |
| Syed M Raza Zaidi | Sorted-array queue; ER case study; figures |
| All | Report, slides, review of every component |

## 8. Sources

* T. H. Cormen, C. E. Leiserson, R. L. Rivest, C. Stein, *Introduction to Algorithms*, 4th ed., MIT Press, 2022, Ch. 6 (Heapsort / priority queues).
* Python Software Foundation, `heapq` — Heap queue algorithm, Python 3.12 documentation.
* Python Software Foundation, `tracemalloc` and `time.perf_counter_ns`, Python 3.12 documentation.
* Triage levels 1–5 are modelled loosely on the five-level Emergency Severity Index (ESI). All patient data is synthetic.
