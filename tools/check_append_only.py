# -*- coding: utf-8 -*-
"""
Fails if any already-published row of track/picks.csv was changed or removed.

    python tools/check_append_only.py [base-ref]   # default base: HEAD~1

New rows may only be appended. Used by continuous integration on every push.
"""

import csv
import io
import subprocess
import sys

PATH = "track/picks.csv"


def rows_at(ref):
    try:
        text = subprocess.check_output(["git", "show", "{}:{}".format(ref, PATH)], text=True, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return []  # the file did not exist yet
    return list(csv.reader(io.StringIO(text)))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "HEAD~1"
    before = rows_at(base)
    try:
        after = list(csv.reader(open(PATH, encoding="utf-8")))
    except FileNotFoundError:
        after = []
    if before and after[:len(before)] != before:
        sys.exit("track/picks.csv: published rows were changed or removed since {}. The record is append-only.".format(base))
    print("track/picks.csv is append-only: {} published rows kept, {} new.".format(
        max(len(before) - 1, 0), max(len(after) - max(len(before), 1), 0)))


if __name__ == "__main__":
    main()
