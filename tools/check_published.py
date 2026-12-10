# -*- coding: utf-8 -*-
"""
Fails the update workflow when this month's list is still not published on or after day 3.

    python tools/check_published.py [publish.log]

publish.py stops without error when the data is not ready (prices short of the month-end, or
the second vendor not confirming them), so a month could otherwise be skipped in silence.
From day ALERT_FROM_DAY to day 7 this check turns the run red, which makes GitHub email the
repository owner, and prints the reason publish.py gave. Lists are skipped after day 5.
"""

import os
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
import publish  # noqa: E402

NOISE = ("findfont:",)  # library warnings that would push the real reason out of the message


def alarm(today, published, reason=""):
    """The alarm message for `today`, or None when there is nothing to report."""
    month = pd.Period(today, "M")
    if month < publish.FIRST_LIST or not publish.ALERT_FROM_DAY <= today.day <= 7 or published:
        return None
    when = ("it can still be published until day {}".format(publish.PUBLISH_BY_DAY) if today.day <= publish.PUBLISH_BY_DAY
            else "the publication window closed on day {}, so this month is skipped".format(publish.PUBLISH_BY_DAY))
    msg = "The {} list is not published on day {}: {}.".format(month, today.day, when)
    if reason.strip():
        lines = [l for l in reason.strip().splitlines() if not l.startswith(NOISE)]  # keep the reason readable
        msg += "\nLast attempt (publish.py):\n" + "\n".join(lines[-12:])
    return msg


def main():
    today = publish.today()
    month = pd.Period(today, "M")
    published = os.path.exists(os.path.join(publish.TRACK, "{}.md".format(month)))
    log = sys.argv[1] if len(sys.argv) > 1 else "publish.log"
    reason = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    msg = alarm(today, published, reason)
    if msg:
        sys.exit(msg)
    print("{}: {}".format(month, "published" if published else "nothing to check today"))


if __name__ == "__main__":
    main()
