#!/usr/bin/env python3
"""
Start the monitor again from a clean slate, keeping everything collected so
far. Run from the Actions tab (see .github/workflows/reset-for-2027.yml),
not by hand.

What it does:
  1. Renames data/hits.csv to data/archive_<year>.csv, so the pilot's
     stories are kept and can be looked at later. Nothing is deleted.
  2. Writes a new, empty data/hits.csv containing only the header row. The
     header is read from scripts/fetch_ngrams.py, so the two can never
     disagree, even after a column is added.
  3. Writes data/ngrams_state.txt so that the next run starts at START_FROM.
     The state file records the last minute ATTEMPTED and the monitor
     continues from the minute after it, so the file is set to one minute
     before START_FROM. Getting this wrong by one minute is harmless; getting
     it wrong by a day means a day is never scanned, which is why it is
     worked out here rather than typed in.

Settings (environment variables):
  START_FROM  the first minute the new monitor should scan, as YYYYMMDDHHMM
              in UTC. Default 202701010000, i.e. midnight UTC on 1 January
              2027 (01:00 in Oslo, because GDELT works in UTC).
  DRY_RUN     "1" (the default) only says what would happen. "0" does it.
"""
import csv
import importlib.util
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "hits.csv"
STATE_PATH = ROOT / "data" / "ngrams_state.txt"
FETCH_PATH = ROOT / "scripts" / "fetch_ngrams.py"

START_FROM = os.environ.get("START_FROM", "202701010000").strip()
DRY_RUN = os.environ.get("DRY_RUN", "1") != "0"


def fieldnames():
    """The column names the monitor writes, read from fetch_ngrams.py itself."""
    spec = importlib.util.spec_from_file_location("fetch_ngrams", FETCH_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    names = list(mod.FIELDNAMES)
    if not names or names[0] != "fetched_at":
        sys.exit("ERROR: could not read FIELDNAMES from scripts/fetch_ngrams.py; stopping.")
    return names


def archive_path(stamp):
    """data/archive_<year>.csv, with a number added if that name is taken."""
    base = DATA_PATH.parent / f"archive_{stamp.year}.csv"
    if not base.exists():
        return base
    n = 2
    while True:
        alt = DATA_PATH.parent / f"archive_{stamp.year}_{n}.csv"
        if not alt.exists():
            return alt
        n += 1


def main():
    try:
        start = datetime.strptime(START_FROM, "%Y%m%d%H%M")
    except ValueError:
        sys.exit(f"ERROR: START_FROM must be 12 digits, YYYYMMDDHHMM in UTC. Got: {START_FROM!r}")

    names = fieldnames()
    state = (start - timedelta(minutes=1)).strftime("%Y%m%d%H%M")

    rows = 0
    if DATA_PATH.exists():
        # Counted with the CSV reader, not by lines: a headline can contain a
        # line break, so counting lines overstates the number of stories.
        with open(DATA_PATH, newline="", encoding="utf-8") as f:
            rows = max(0, sum(1 for _ in csv.reader(f)) - 1)
    old_state = STATE_PATH.read_text().strip() if STATE_PATH.exists() else "(none)"

    # The archive is named for the year the data ENDS in, which is the day
    # before the new start, not the year the new monitor begins.
    target = archive_path(start - timedelta(days=1))

    print(f"New monitor starts at : {start:%Y-%m-%d %H:%M} UTC")
    print(f"ngrams_state.txt      : {old_state} -> {state}")
    print(f"data/hits.csv         : {rows} rows -> 0 rows ({len(names)} columns, header only)")
    print(f"archive               : {'data/' + target.name}")

    if DRY_RUN:
        print("\nDRY RUN: nothing was changed.")
        return

    if DATA_PATH.exists():
        DATA_PATH.rename(target)
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_PATH, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(names)
    STATE_PATH.write_text(state)
    print(f"\nDone. {rows} rows archived to data/{target.name}; the monitor will "
          f"start again at {start:%Y-%m-%d %H:%M} UTC.")


if __name__ == "__main__":
    main()
