"""
Person 5 - run the metrics on a decisions file.

Validation (as often as needed):
    python run_metrics.py decisions_validation.csv --split validation
Test (ONCE, only after the settings are frozen):
    python run_metrics.py decisions_test.csv --split test --final

The test run writes results/TEST_RUN.lock. A second test run is refused,
so the test set really is used only once.
"""
import argparse
import datetime
import os

import pandas as pd

from metrics import evaluate, load_truth

LOCK = "results/TEST_RUN.lock"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("decisions")
    p.add_argument("--split", choices=["validation", "test"], required=True)
    p.add_argument("--sessions", default="sessions.csv")
    p.add_argument("--final", action="store_true", help="required for the one test run")
    a = p.parse_args()

    os.makedirs("results", exist_ok=True)
    if a.split == "test":
        if not a.final:
            raise SystemExit("Refused: the test set needs --final, and only after the settings are frozen.")
        if os.path.exists(LOCK):
            raise SystemExit(f"Refused: the test set was already used ({open(LOCK).read().strip()}).")

    truth = load_truth(a.sessions, a.split)
    dec = pd.read_csv(a.decisions)
    summary, scenarios, table = evaluate(dec, truth)

    pd.set_option("display.width", 200)
    print(f"\n=== Results on {a.split} ({len(truth)} sessions) ===")
    print(summary.round(3).T.to_string())
    print("\n=== Share of sessions flagged, by scenario ===")
    print(scenarios.to_string())

    summary.to_csv(f"results/summary_{a.split}.csv", index=False)
    scenarios.to_csv(f"results/by_scenario_{a.split}.csv")
    table.to_csv(f"results/per_session_{a.split}.csv", index=False)
    print(f"\nSaved results/summary_{a.split}.csv, by_scenario_{a.split}.csv, per_session_{a.split}.csv")

    if a.split == "test":
        with open(LOCK, "w") as f:
            f.write(f"test run on {datetime.datetime.now():%Y-%m-%d %H:%M} from {a.decisions}\n")
        print(f"Test set now locked: {LOCK}")


if __name__ == "__main__":
    main()
