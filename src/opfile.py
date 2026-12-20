"""Operation-sequence files: the common input format for every algorithm.

Format (one operation per line, '#' starts a comment, blank lines ignored):

    BUILD p1 p2 p3 ...      bulk-build the queue from these priorities
    INSERT p [label]        insert priority p with an optional text label
    EXTRACT                 remove the minimum
    PEEK                    look at the minimum without removing it

Parsed operations are tuples:
    ("B", [p1, p2, ...])   ("I", p, label)   ("E",)   ("P",)
"""


def parse_ops(lines):
    ops = []
    for lineno, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        cmd = parts[0].upper()
        try:
            if cmd == "BUILD":
                ops.append(("B", [int(x) for x in parts[1:]]))
            elif cmd == "INSERT":
                label = " ".join(parts[2:]) or None
                ops.append(("I", int(parts[1]), label))
            elif cmd == "EXTRACT":
                ops.append(("E",))
            elif cmd == "PEEK":
                ops.append(("P",))
            else:
                raise ValueError(f"unknown command {parts[0]!r}")
        except (ValueError, IndexError) as exc:
            raise ValueError(f"line {lineno}: {raw.rstrip()!r}: {exc}") from None
    return ops


def read_ops(path):
    with open(path, encoding="utf-8") as f:
        return parse_ops(f)


def write_ops(path, ops):
    with open(path, "w", encoding="utf-8") as f:
        for op in ops:
            if op[0] == "B":
                f.write("BUILD " + " ".join(map(str, op[1])) + "\n")
            elif op[0] == "I":
                f.write(f"INSERT {op[1]}" + (f" {op[2]}" if op[2] else "") + "\n")
            elif op[0] == "E":
                f.write("EXTRACT\n")
            elif op[0] == "P":
                f.write("PEEK\n")


def apply_ops(pq, ops):
    """Run parsed operations on a queue; return the list of extracted entries.

    EXTRACT on an empty queue is an error in the input, so IndexError propagates.
    """
    out = []
    for op in ops:
        kind = op[0]
        if kind == "I":
            pq.insert(op[1], op[2])
        elif kind == "E":
            out.append(pq.extract_min())
        elif kind == "B":
            pq.build(op[1])
        elif kind == "P":
            pq.peek_min()
    return out
