"""Launch the priority queue GUI with python gui.py."""

import csv
import json
import statistics
import webbrowser
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import mkdtemp

from run_algorithm import checksum, measure
from src import bench
from src.opfile import parse_ops
from src.pq import ALGORITHMS, make
from src.workloads import FAMILIES, WORKLOADS


ROOT = Path(__file__).resolve().parent


def live(data):
    queue = make(data["algorithm"])
    log = []
    for kind, *args in parse_ops(data["text"].splitlines()):
        if kind == "B":
            queue.build(args[0])
            log.append(f"Built queue with {len(queue)} entries")
        elif kind == "I":
            queue.insert(*args)
            log.append(f"Inserted priority {args[0]}" + (f" · {args[1]}" if args[1] else ""))
        else:
            peek = kind == "P"
            entry = queue.peek_min() if peek else queue.extract_min()
            log.append(f"{'Peeked at' if peek else 'Removed'} priority {entry[0]} · arrival {entry[1]}"
                       + (f" · {entry[2]}" if entry[2] else ""))
    size = len(queue)
    return {"size": size, "entries": [queue.extract_min() for _ in range(min(50, size))], "log": log}


def selected(data, key, choices):
    names = data[key]
    if not isinstance(names, list) or not names or any(x not in choices for x in names):
        raise ValueError(f"Choose at least one valid option for {key}.")
    return list(dict.fromkeys(names))


def integer(data, key, minimum=None):
    value = int(data[key])
    if minimum is not None and value < minimum:
        raise ValueError(f"{key.capitalize()} must be at least {minimum}.")
    return value


def compare(data):
    ops = parse_ops(data["text"].splitlines())
    reps, show = integer(data, "repetitions", 1), integer(data, "show", 0)
    rows = []
    for name in selected(data, "algorithms", ALGORITHMS):
        out, size, elapsed, peak = measure(name, ops, reps)
        rows.append([name, len(out), size, checksum(out), f"{elapsed:.3f}", f"{peak / 1024:.1f}"])
    return {"rows": rows, "entries": out[:show], "operations": len(ops)}


def benchmark(data):
    algorithms = selected(data, "algorithms", ALGORITHMS)
    workloads = selected(data, "workloads", WORKLOADS)
    families = selected(data, "families", FAMILIES)
    size, reps, seed = integer(data, "size", 1), integer(data, "repetitions", 1), integer(data, "seed")
    folder = ROOT / "data" / "demo_runs"
    folder.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix="gui-", dir=folder))
    bench.main(["--algorithms", *algorithms, "--workloads", *workloads, "--families", *families,
                "--memory-families", *families, "--sizes", str(size), "--seed", str(seed),
                "--reps", str(reps), "--out", str(out)])
    groups = defaultdict(list)
    keys = ("algorithm", "workload", "family", "n")
    with (out / "bench_times.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            groups[tuple(row[k] for k in keys)].append(int(row["time_ns"]))
    with (out / "bench_memory.csv").open(newline="") as f:
        rows = []
        for row in csv.DictReader(f):
            key = tuple(row[k] for k in keys)
            times = groups[key]
            rows.append([*key, len(times), f"{statistics.median(times)/1e6:.3f}",
                         f"{int(row['peak_bytes'])/1024:.1f}"])
    return {"rows": rows, "folder": str(out)}


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.reply((ROOT / "gui.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/options":
            options = dict(algorithms=list(ALGORITHMS), workloads=WORKLOADS, families=FAMILIES,
                           sample=(ROOT / "tests/inputs/sample_mixed.txt").read_text(encoding="utf-8"))
            self.reply(json.dumps(options).encode(), "application/json")
        else:
            self.send_error(404)

    def do_POST(self):
        routes = {"/live": live, "/compare": compare, "/benchmark": benchmark}
        if self.path not in routes:
            return self.send_error(404)
        if (self.headers.get("Origin") != self.server.origin or
                self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            result = routes[self.path](data)
        except (ValueError, TypeError, KeyError, IndexError, OSError) as error:
            return self.reply(json.dumps({"error": str(error)}).encode(), "application/json", 400)
        self.reply(json.dumps(result).encode(), "application/json")


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.origin = f"http://127.0.0.1:{server.server_port}"
        print(f"Priority Queue Lab: {server.origin}\nPress Ctrl+C here to close.", flush=True)
        webbrowser.open(server.origin)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
