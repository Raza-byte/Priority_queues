"""Interactive console for the priority queue project. Run with python demo.py."""

from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

import run_algorithm
from src import bench
from src.opfile import write_ops
from src.pq import ALGORITHMS, make
from src.workloads import BASE_SEED, FAMILIES, WORKLOADS


ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "tests" / "inputs" / "sample_mixed.txt"


def choose(title, options, *, multiple=False):
    options = list(options)
    print(f"\n{title}")
    for i, name in enumerate(options, 1):
        print(f"  {i}. {name}")
    while True:
        prompt = "Numbers separated by spaces (or all)> " if multiple else "Number> "
        value = input(prompt).strip().lower()
        if multiple and value == "all":
            return options
        try:
            indices = [int(x) for x in value.replace(",", " ").split()]
        except ValueError:
            indices = []
        if (indices and (multiple or len(indices) == 1)
                and all(1 <= i <= len(options) for i in indices)):
            selected = [options[i - 1] for i in dict.fromkeys(indices)]
            return selected if multiple else selected[0]
        print("Enter a number from the list." if not multiple else "Enter listed numbers or all.")


def integer(prompt, default=None, minimum=None):
    while True:
        suffix = f" [{default}]" if default is not None else ""
        value = input(f"{prompt}{suffix}> ").strip()
        if not value and default is not None:
            return default
        try:
            number = int(value)
        except ValueError:
            print("Enter a whole number.")
            continue
        if minimum is None or number >= minimum:
            return number
        print(f"Enter a value of at least {minimum}.")


def run_file(path):
    algorithms = choose("Implementations to run on the same input", ALGORITHMS, multiple=True)
    repeat = integer("Timed repetitions", 5, 1)
    show = integer("How many extracted entries to display", 10, 0)
    for name in algorithms:
        print()
        run_algorithm.main(["--algorithm", name, "--input", str(path),
                            "--repeat", str(repeat), "--show", str(show)])


def live_queue():
    name = choose("Choose the live implementation", ALGORITHMS)
    queue = make(name)
    history = []
    print("Smaller priorities come first. Entries show (priority, arrival sequence, label).")
    actions = ["Build / replace queue", "Insert", "Peek", "Extract", "Show size",
               "Replay these operations across implementations", "Main menu"]
    while True:
        action = choose(f"{name} queue | {len(queue)} entries", actions)
        if action == "Main menu":
            return
        if action == "Build / replace queue":
            raw = input("Priorities separated by spaces (blank builds an empty queue)> ")
            try:
                priorities = [int(x) for x in raw.replace(",", " ").split()]
            except ValueError:
                print("Use whole numbers for priorities.")
                continue
            queue.build(priorities)
            history.append(("B", priorities))
            print(f"Built queue with {len(queue)} entries.")
        elif action == "Insert":
            priority = integer("Priority")
            label = input("Optional label> ").strip() or None
            if label and "#" in label:
                print("Use a label without #, which starts a comment in operation files.")
                continue
            queue.insert(priority, label)
            history.append(("I", priority, label))
            print(f"Inserted priority {priority}.")
        elif action in ("Peek", "Extract"):
            if queue.is_empty():
                print("Queue is empty.")
            elif action == "Peek":
                print("Next:", queue.peek_min())
                history.append(("P",))
            else:
                print("Removed:", queue.extract_min())
                history.append(("E",))
        elif action == "Show size":
            print(f"Queue size: {len(queue)}")
        else:
            with TemporaryDirectory() as directory:
                path = Path(directory) / "live_operations.txt"
                write_ops(path, history)
                run_file(path)


def file_menu():
    source = choose("Operation file", ["Bundled sample", "My file", "Main menu"])
    if source == "Main menu":
        return
    path = SAMPLE
    if source == "My file":
        print("Use one instruction per line: BUILD 5 2 7, INSERT 1 urgent, PEEK, or EXTRACT.")
        path = Path(input("File path (relative to current folder or absolute)> ").strip().strip('"'))
    run_file(path)


def benchmark():
    algorithms = choose("Implementations", ALGORITHMS, multiple=True)
    workloads = choose("Workloads", WORKLOADS, multiple=True)
    families = choose("Input patterns", FAMILIES, multiple=True)
    size = integer("Input size", 1000, 1)
    reps = integer("Timed repetitions", 3, 1)
    seed = integer("Random seed", BASE_SEED)
    folder = ROOT / "data" / "demo_runs"
    folder.mkdir(parents=True, exist_ok=True)
    out = mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=folder)
    bench.main(["--algorithms", *algorithms, "--workloads", *workloads,
                "--families", *families, "--memory-families", *families,
                "--sizes", str(size), "--reps", str(reps), "--seed", str(seed), "--out", out])


def main():
    actions = {"Interact with a live queue": live_queue, "Run an operation file": file_menu,
               "Benchmark implementations": benchmark}
    print("Priority Queue Demo\nunsorted = unsorted array | sorted = sorted array | "
          "heap = project binary heap | heapq = Python reference")
    while True:
        action = choose("Main menu", [*actions, "Exit"])
        if action == "Exit":
            return
        try:
            actions[action]()
        except (OSError, ValueError, IndexError) as error:
            print(f"Could not finish: {error}")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nDemo closed.")
