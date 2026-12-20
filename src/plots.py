"""Summary tables and figures from the raw benchmark / case-study CSVs.

    python -m src.plots [--raw data/raw] [--out results]

Reads   data/raw/bench_times.csv, data/raw/bench_memory.csv,
        results/case_study_*.csv (if present)
Writes  results/summary.csv            median / min / max / IQR per configuration
        results/figures/*.png           every figure used in the report
No timing happens here (plotting is outside every measured region).
"""

import argparse
import csv
import os
import statistics
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---- visual roles (categorical slots in fixed order; heapq = neutral reference)
ALG_STYLE = {
    "unsorted": dict(color="#257de0", marker="o", linestyle="-", label="Unsorted array"),
    "sorted":   dict(color="#f47230", marker="s", linestyle="-", label="Sorted array"),
    "heap":     dict(color="#00b894", marker="^", linestyle="-", label="Binary heap (ours)"),
    "heapq":    dict(color="#8a8a8a", marker="D", linestyle="--", label="heapq (C reference)"),
}
FAM_STYLE = {
    "random":     dict(color="#257de0", marker="o", label="random"),
    "increasing": dict(color="#f47230", marker="s", label="increasing"),
    "decreasing": dict(color="#00b894", marker="^", label="decreasing"),
    "repeated":   dict(color="#f2a600", marker="D", label="repeated (1-5)"),
}
WL_TITLE = {
    "build": "Bulk build (n items)",
    "build_by_insert": "Build by n inserts",
    "insert_heavy": "Insert-heavy (n ins + n/10 ext)",
    "extract_heavy": "Extract-heavy (build n, extract n)",
    "mixed": "Mixed (build n/2, n random ops)",
    "stress": "Stress (3n ops in bursts)",
}
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "font.size": 9,
    "axes.edgecolor": "#bdbdbd", "axes.labelcolor": TEXT, "axes.titlesize": 9.5,
    "axes.titleweight": "bold", "axes.titlecolor": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "lines.linewidth": 1.6, "lines.markersize": 5,
    "legend.frameon": False, "legend.fontsize": 8.5,
})


def size_fmt(x, _):
    return f"{int(x/1000)}k" if x >= 1000 else f"{int(x)}"


def style_log_axes(ax, sizes):
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(sizes)
    ax.xaxis.set_major_formatter(FuncFormatter(size_fmt))
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda *_: ""))


# ------------------------------------------------------------------ loading
def load_times(path):
    groups = defaultdict(list)
    meta = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            k = (r["algorithm"], r["workload"], r["family"], int(r["n"]))
            groups[k].append(int(r["time_ns"]))
            meta[k] = int(r["n_ops"])
    summary = {}
    for k, ts in groups.items():
        ts.sort()
        q = statistics.quantiles(ts, n=4) if len(ts) >= 2 else [ts[0]] * 3
        summary[k] = dict(median_ms=statistics.median(ts) / 1e6, min_ms=ts[0] / 1e6,
                          max_ms=ts[-1] / 1e6, iqr_ms=(q[2] - q[0]) / 1e6,
                          reps=len(ts), n_ops=meta[k])
    return summary


def load_memory(path):
    mem = {}
    if os.path.exists(path):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                mem[(r["algorithm"], r["workload"], r["family"], int(r["n"]))] = int(r["peak_bytes"])
    return mem


def write_summary(summary, mem, path):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["workload", "family", "n", "algorithm", "n_ops", "reps", "median_ms",
                    "min_ms", "max_ms", "iqr_ms", "us_per_op", "peak_KiB"])
        for k in sorted(summary, key=lambda k: (k[1], k[2], k[3], k[0])):
            s = summary[k]
            alg, wl, fam, n = k
            ops = s["n_ops"] if wl != "build" else n
            m = mem.get(k)
            w.writerow([wl, fam, n, alg, s["n_ops"], s["reps"], f"{s['median_ms']:.4f}",
                        f"{s['min_ms']:.4f}", f"{s['max_ms']:.4f}", f"{s['iqr_ms']:.4f}",
                        f"{1000 * s['median_ms'] / max(ops, 1):.4f}",
                        f"{m / 1024:.1f}" if m is not None else ""])


def series(summary, alg, wl, fam, sizes, value=lambda s, n: s["median_ms"]):
    xs, ys = [], []
    for n in sizes:
        s = summary.get((alg, wl, fam, n))
        if s:
            xs.append(n)
            ys.append(value(s, n))
    return xs, ys


def save(fig, out, name):
    path = os.path.join(out, name)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("  wrote", os.path.relpath(path, ROOT))


# ------------------------------------------------------------------ figures
def fig_time_grid(summary, family, sizes, algs, wls, out):
    fig, axes = plt.subplots(2, 3, figsize=(10, 6), sharex=True)
    for ax, wl in zip(axes.flat, wls):
        for alg in algs:
            xs, ys = series(summary, alg, wl, family, sizes)
            if xs:
                ax.plot(xs, ys, **ALG_STYLE[alg])
        style_log_axes(ax, sizes)
        ax.set_title(WL_TITLE[wl])
    for ax in axes[:, 0]:
        ax.set_ylabel("median time (ms, log)")
    for ax in axes[-1]:
        ax.set_xlabel("n (log)")
    h, l = axes.flat[0].get_legend_handles_labels()
    fig.suptitle(f"Median runtime vs n, '{family}' priorities", y=0.995, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.legend(h, l, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 0.955))
    save(fig, out, f"time_vs_n_{family}.png")


def fig_per_op(summary, sizes, algs, out, wl="mixed", family="random"):
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    for alg in algs:
        xs, ys = series(summary, alg, wl, family, sizes,
                        value=lambda s, n: 1000 * s["median_ms"] / s["n_ops"])
        if xs:
            ax.plot(xs, ys, **ALG_STYLE[alg])
    style_log_axes(ax, sizes)
    ax.set_xlabel("n (log)")
    ax.set_ylabel("median time per operation (µs, log)")
    ax.set_title(f"Cost per operation - {WL_TITLE[wl]}, {family} priorities")
    ax.legend(loc="upper left")
    save(fig, out, f"per_op_{wl}_{family}.png")


def fig_family_panels(summary, sizes, out):
    """Adverse cases: how the priority family changes each structure's cost."""
    panels = [("sorted", "build_by_insert", "Sorted array - n inserts"),
              ("heap", "build_by_insert", "Binary heap - n inserts"),
              ("unsorted", "extract_heavy", "Unsorted array - build + extract all")]
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.4))
    for ax, (alg, wl, title) in zip(axes, panels):
        for fam, st in FAM_STYLE.items():
            xs, ys = series(summary, alg, wl, fam, sizes)
            if xs:
                ax.plot(xs, ys, **st)
        style_log_axes(ax, sizes)
        ax.set_title(title)
        ax.set_xlabel("n (log)")
    axes[0].set_ylabel("median time (ms, log)")
    h, l = axes[0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0, 1, 0.84))
    fig.legend(h, l, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.0),
               title="priority family", title_fontsize=8.5)
    save(fig, out, "adverse_cases_by_family.png")


def fig_build_ratio(summary, sizes, algs, out, family="random"):
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    for alg in algs:
        xs, ys = [], []
        for n in sizes:
            a = summary.get((alg, "build_by_insert", family, n))
            b = summary.get((alg, "build", family, n))
            if a and b:
                xs.append(n)
                ys.append(a["median_ms"] / b["median_ms"])
        if xs:
            ax.plot(xs, ys, **ALG_STYLE[alg])
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(sizes)
    ax.xaxis.set_major_formatter(FuncFormatter(size_fmt))
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda *_: ""))
    ax.axhline(1, color="#bdbdbd", linewidth=1)
    ax.set_xlabel("n (log)")
    ax.set_ylabel("time(n inserts) / time(bulk build)  (log)")
    ax.set_title(f"How much slower is building by repeated insert? ({family})")
    ax.legend(loc="upper left")
    save(fig, out, "build_vs_insert_ratio.png")


def fig_memory(mem, sizes, algs, out, family="random"):
    wls = ["build_by_insert", "extract_heavy"]
    if not mem:
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for ax, wl in zip(axes, wls):
        for alg in algs:
            xs = [n for n in sizes if (alg, wl, family, n) in mem]
            ys = [mem[(alg, wl, family, n)] / 1024 for n in xs]
            if xs:
                ax.plot(xs, ys, **ALG_STYLE[alg])
        style_log_axes(ax, sizes)
        ax.set_title(f"Peak traced memory - {WL_TITLE[wl]}")
        ax.set_xlabel("n (log)")
    axes[0].set_ylabel("peak memory (KiB, log)")
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    save(fig, out, "memory_vs_n.png")


def fig_family_dots(summary, n, algs, wls, out):
    """Effect of the priority family at the largest size, per structure."""
    fams = list(FAM_STYLE)
    fig, axes = plt.subplots(1, len(algs), figsize=(11, 3.6), sharey=True)
    for ax, alg in zip(axes, algs):
        for j, fam in enumerate(fams):
            xs, ys = [], []
            for i, wl in enumerate(wls):
                s = summary.get((alg, wl, fam, n))
                if s:
                    xs.append(i + (j - 1.5) * 0.15)
                    ys.append(s["median_ms"])
            ax.scatter(xs, ys, color=FAM_STYLE[fam]["color"], marker=FAM_STYLE[fam]["marker"],
                       s=26, label=FAM_STYLE[fam]["label"], edgecolor="white", linewidth=0.8, zorder=3)
        ax.set_yscale("log")
        ax.set_xticks(range(len(wls)))
        ax.set_xticklabels([w.replace("_", "\n") for w in wls], fontsize=7.5)
        ax.set_title(ALG_STYLE[alg]["label"])
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel(f"median time at n={n:,} (ms, log)")
    h, l = axes[0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0, 1, 0.84))
    fig.legend(h, l, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.0),
               title="priority family", title_fontsize=8.5)
    save(fig, out, f"family_effect_n{n}.png")


def fig_case_study(res, out):
    wpath = os.path.join(res, "case_study_wait_summary.csv")
    qpath = os.path.join(res, "case_study_queue_length.csv")
    if not (os.path.exists(wpath) and os.path.exists(qpath)):
        return
    with open(wpath, newline="") as f:
        rows = list(csv.DictReader(f))
    with open(qpath, newline="") as f:
        q = [(int(r["minute"]), int(r["waiting_patients"])) for r in csv.DictReader(f)]

    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    lv = [int(r["triage"]) for r in rows]
    mean = [float(r["mean_wait_min"]) for r in rows]
    p90 = [float(r["p90_wait_min"]) for r in rows]
    ax.bar(lv, mean, width=0.55, color="#257de0", zorder=3, label="mean wait")
    ax.scatter(lv, p90, marker="_", s=260, color=TEXT, linewidth=2, zorder=4, label="90th percentile")
    for x, m, p in zip(lv, mean, p90):
        # mean value beside the bar (right side) so it never collides with the p90 tick
        ax.annotate(f"{m:.1f}", (x + 0.3, m), xytext=(2, 0), textcoords="offset points",
                    ha="left", va="bottom", fontsize=8, color=TEXT)
    ax.set_xticks(lv)
    ax.set_xticklabels([f"{x}\n(n={r['patients']})" for x, r in zip(lv, rows)])
    ax.set_xlabel("triage level (1 = most urgent)")
    ax.set_ylabel("waiting time (minutes)")
    ax.set_title("ER case study - waiting time by triage level")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left")
    save(fig, out, "er_wait_by_triage.png")

    fig, ax = plt.subplots(figsize=(6.5, 3.0))
    ax.plot([m / 60 for m, _ in q], [v for _, v in q], color="#257de0", linewidth=1.4)
    ax.axvspan(18, 20, color="#f47230", alpha=0.12, linewidth=0)
    ax.text(17.7, max(v for _, v in q) * 0.95, "arrival surge\n18:00-20:00", ha="right",
            va="top", fontsize=8, color=TEXT)
    ax.set_xlabel("hours since 00:00 (values > 24 are after midnight)")
    ax.set_ylabel("patients waiting")
    ax.set_title("ER case study - queue length over the simulated day")
    ax.set_xlim(0, max(24, q[-1][0] / 60))
    save(fig, out, "er_queue_length.png")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=os.path.join(ROOT, "data", "raw"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    args = ap.parse_args(argv)
    figdir = os.path.join(args.out, "figures")
    os.makedirs(figdir, exist_ok=True)

    summary = load_times(os.path.join(args.raw, "bench_times.csv"))
    mem = load_memory(os.path.join(args.raw, "bench_memory.csv"))
    write_summary(summary, mem, os.path.join(args.out, "summary.csv"))
    print("  wrote", os.path.relpath(os.path.join(args.out, "summary.csv"), ROOT))

    algs = [a for a in ALG_STYLE if any(k[0] == a for k in summary)]
    wls = [w for w in WL_TITLE if any(k[1] == w for k in summary)]
    fams = [f for f in FAM_STYLE if any(k[2] == f for k in summary)]
    sizes = sorted({k[3] for k in summary})

    for fam in fams:
        fig_time_grid(summary, fam, sizes, algs, wls, figdir)
    fig_per_op(summary, sizes, algs, figdir, "mixed")
    fig_per_op(summary, sizes, algs, figdir, "extract_heavy")
    fig_family_panels(summary, sizes, figdir)
    fig_build_ratio(summary, sizes, algs, figdir)
    fig_memory(mem, sizes, algs, figdir)
    fig_family_dots(summary, sizes[-1], algs, wls, figdir)
    fig_case_study(args.out, figdir)


if __name__ == "__main__":
    main()
