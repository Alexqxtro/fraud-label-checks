"""Check that a transactions file and a fraud-label file join one to one.

Usage: python check_labels.py transactions.csv labels.csv [--key transaction_id]
Exit code 0: all checks pass. 1: at least one check failed. 2: the files cannot be read.
Standard library only.
"""
import argparse
import csv
import sys
from collections import Counter


def read_ids(path, key):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        if not rows.fieldnames or key not in rows.fieldnames:
            raise ValueError(f"{path}: column '{key}' not found")
        return [(r[key] or "").strip() for r in rows]


def check(transactions, labels):
    """Return a list of (check name, passed, detail)."""
    t, l = Counter(transactions), Counter(labels)
    dup_t = sum(1 for i, n in t.items() if i and n > 1)
    dup_l = sum(1 for i, n in l.items() if i and n > 1)
    empty = t[""] + l[""]
    missing = sum(1 for i in t if i and i not in l)
    orphan = sum(1 for i in l if i and i not in t)
    joined = sum(n * l[i] for i, n in t.items() if i)
    return [
        ("files are not empty", bool(transactions) and bool(labels), f"{len(transactions)} transactions, {len(labels)} labels"),
        ("no empty IDs", empty == 0, f"{empty} empty"),
        ("transaction IDs are unique", dup_t == 0, f"{dup_t} repeated"),
        ("label IDs are unique", dup_l == 0, f"{dup_l} repeated"),
        ("every transaction has a label", missing == 0, f"{missing} without a label"),
        ("every label has a transaction", orphan == 0, f"{orphan} without a transaction"),
        ("the join keeps the row count", joined == len(transactions), f"{len(transactions)} before, {joined} after"),
    ]


def main(argv=None):
    p = argparse.ArgumentParser(description="Check a one-to-one join between transactions and fraud labels.")
    p.add_argument("transactions")
    p.add_argument("labels")
    p.add_argument("--key", default="transaction_id")
    a = p.parse_args(argv)
    try:
        results = check(read_ids(a.transactions, a.key), read_ids(a.labels, a.key))
    except (OSError, ValueError, csv.Error) as e:
        print(f"Cannot run the checks: {e}", file=sys.stderr)
        return 2
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
