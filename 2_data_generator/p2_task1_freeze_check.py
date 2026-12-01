"""Person 2 - Task 1: freeze check for the synthetic data.

Regenerates the data with seed 444 into a temp folder and checks that
  (1) it has 4,000 sessions and 124,127 events, and
  (2) it is byte-identical to the team's shared data/ files.
Writes results/DATA_FREEZE.txt with the checksums to commit / share.

Run:  python p2_task1_freeze_check.py
"""
import hashlib
import os
import tempfile

import pandas as pd

import generate_synthetic_data as gen

EXPECTED_SESSIONS, EXPECTED_EVENTS = 4000, 124127
FILES = ["users.csv", "sessions.csv", "events.csv"]


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


assert gen.SEED == 444, f"Generator seed is {gen.SEED}, must be 444"

with tempfile.TemporaryDirectory() as tmp:
    gen.generate(out_dir=tmp, seed=444)
    ev = pd.read_csv(f"{tmp}/events.csv")
    n_sess, n_ev = ev.session_id.nunique(), len(ev)
    assert n_sess == EXPECTED_SESSIONS, f"sessions: {n_sess}"
    assert n_ev == EXPECTED_EVENTS, f"events: {n_ev}"
    fresh = {f: md5(f"{tmp}/{f}") for f in FILES}

shared = {f: md5(f"data/{f}") for f in FILES}
for f in FILES:
    assert fresh[f] == shared[f], f"{f} differs from the shared copy - do NOT use it until resolved"

os.makedirs("results", exist_ok=True)
with open("results/DATA_FREEZE.txt", "w") as out:
    out.write("Synthetic data FROZEN - generator seed 444\n")
    out.write(f"{n_sess:,} sessions | {n_ev:,} events | regenerated copy is identical to shared data/\n\n")
    for f in FILES:
        out.write(f"md5  {shared[f]}  {f}\n")
    out.write(f"md5  {md5('generate_synthetic_data.py')}  generate_synthetic_data.py\n")
print(open("results/DATA_FREEZE.txt").read())
