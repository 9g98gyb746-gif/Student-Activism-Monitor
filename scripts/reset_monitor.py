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
              2027 (01:00 in Oslo, because GDELT works in UTC). When AUTO is
              on and this is left empty, it becomes midnight on 1 January of
              the current year, so the same workflow works every year.
  DRY_RUN     "1" (the default) only says what would happen. "0" does it.
  AUTO        "1" when a schedule started this, not a person. It adds two
              refusals, so that an unattended run cannot lose anything:

                * It will not reset until the monitor has actually finished
                  scanning the old year. The monitor usually runs several
                  hours behind real time, so at midnight on 1 January it has
                  normally only reached the evening of 31 December. Resetting
                  then would skip those last hours for good. Instead the run
                  says how far the monitor has got and stops; the next
                  scheduled attempt tries again.
                * It will not reset twice. If the archive for that year is
                  already there, the work has been done and the run stops.
                  (A person running it by hand is not stopped: a second
                  archive is numbered rather than overwritten.)
"""
import csv
import importlib.util
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "hits.csv"
STATE_PATH = ROOT / "data" / "ngrams_state.txt"
FETCH_PATH = ROOT / "scripts" / "fetch_ngrams.py"

START_FROM = os.environ.get("START_FROM", "").strip()
DRY_RUN = os.environ.get("DRY_RUN", "1") != "0"
AUTO = os.environ.get("AUTO", "0") == "1"

# A scheduled run will only reset to a 1 January that is within this many days
# of the moment it runs. Without it, a schedule that fired at the wrong time of
# year would reset to the START of the year already in progress and rewind the
# monitor by twelve months. The schedule only fires in the first days of
# January, so this never bites in normal use; it is here because the cost of
# getting it wrong is a year of scanning redone.
AUTO_WINDOW_DAYS = 7


def auto_start(now):
    """Midnight on 1 January of the year `now` falls in, or None if that is
    not recent enough to be the New Year reset this schedule is meant for."""
    start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    return start if 0 <= (now - start).days <= AUTO_WINDOW_DAYS else None


def fieldnames():
    """The column names the monitor writes, read from fetch_ngrams.py itself."""
    spec = importlib.util.spec_from_file_location("fetch_ngrams", FETCH_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    names = list(mod.FIELDNAMES)
    if not names or names[0] != "fetched_at":
        sys.exit("ERROR: could not read FIELDNAMES from scripts/fetch_ngrams.py; stopping.")
    return names


def archive_path(stamp, numbered=True):
    """data/archive_<year>.csv, with a number added if that name is taken."""
    base = DATA_PATH.parent / f"archive_{stamp.year}.csv"
    if not base.exists() or not numbered:
        return base
    n = 2
    while True:
        alt = DATA_PATH.parent / f"archive_{stamp.year}_{n}.csv"
        if not alt.exists():
            return alt
        n += 1


def main():
    start_from = START_FROM
    if not start_from:
        # A scheduled run resets to 1 January of the year it runs in, so the
        # same workflow still works in 2028 and after. A run started by hand
        # with the box left empty keeps the original default.
        if AUTO:
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            auto = auto_start(now)
            if auto is None:
                print(f"Nothing to do: it is {now:%Y-%m-%d} UTC, which is not the "
                      f"New Year. A scheduled reset only runs in the first "
                      f"{AUTO_WINDOW_DAYS} days of January.")
                return
            start_from = auto.strftime("%Y%m%d%H%M")
        else:
            start_from = "202701010000"
    try:
        start = datetime.strptime(start_from, "%Y%m%d%H%M")
    except ValueError:
        sys.exit(f"ERROR: START_FROM must be 12 digits, YYYYMMDDHHMM in UTC. Got: {start_from!r}")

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
    target = archive_path(start - timedelta(days=1), numbered=not AUTO)

    if AUTO:
        if target.exists():
            print(f"Nothing to do: data/{target.name} is already there, so the "
                  f"reset for this year has been done.")
            return
        if old_state < state:
            scanned = f"{old_state[:4]}-{old_state[4:6]}-{old_state[6:8]} {old_state[8:10]}:{old_state[10:12]}"
            print(f"Not yet: the monitor has only scanned up to {scanned} UTC and needs "
                  f"to reach {start - timedelta(minutes=1):%Y-%m-%d %H:%M} before the year "
                  f"is complete. Leaving everything alone; the next scheduled run will "
                  f"try again.")
            return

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
