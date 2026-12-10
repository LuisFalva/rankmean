# -*- coding: utf-8 -*-
"""
Fails if any already-recorded row of track/picks.csv or track/shadow_markov.csv was changed or removed.

    python tools/check_append_only.py [base-ref]   # default base: HEAD~1

New rows may only be appended. Used by continuous integration on every push.
"""

import csv
import io
import subprocess
import sys

PATHS = ["track/picks.csv", "track/shadow_markov.csv"]


def rows_at(ref, path):
    try:
        text = subprocess.check_output(["git", "show", "{}:{}".format(ref, path)], text=True, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return []  # the file did not exist yet
    return list(csv.reader(io.StringIO(text)))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "HEAD~1"
    for path in PATHS:
        before = rows_at(base, path)
        try:
            after = list(csv.reader(open(path, encoding="utf-8")))
        except FileNotFoundError:
            after = []
        if before and after[:len(before)] != before:
            sys.exit("{}: recorded rows were changed or removed since {}. The record is append-only.".format(path, base))
        print("{} is append-only: {} recorded rows kept, {} new.".format(
            path, max(len(before) - 1, 0), max(len(after) - max(len(before), 1), 0)))


if __name__ == "__main__":
    main()
