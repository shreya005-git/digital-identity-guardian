"""Person 2 - Task 7: where did the 141 real ATO logins go?

Uses the same rules as make_real_logins.py: logins sorted by time per user,
users need >= 11 logins (10 history + 1 eval), first 10 = history.

Run:  python p2_task7_ato_breakdown.py data/rba_small.csv
"""
import sys

import pandas as pd

SRC = sys.argv[1] if len(sys.argv) > 1 else "data/rba_small.csv"
H = 10

d = pd.read_csv(SRC, parse_dates=["Login Timestamp"])
d = d.sort_values(["User ID", "Login Timestamp"], kind="stable")
d["ato"] = d["Is Account Takeover"].astype(str).str.lower().isin(["true", "1"])
d["login_no"] = d.groupby("User ID").cumcount()
d["n_logins"] = d.groupby("User ID").login_no.transform("size")

a = d[d.ato]
too_short = a[a.n_logins < H + 1]
history = a[(a.n_logins >= H + 1) & (a.login_no < H)]
evaluated = a[(a.n_logins >= H + 1) & (a.login_no >= H)]
assert len(too_short) + len(history) + len(evaluated) == len(a)

rows = [
    ("Total ATO logins", len(a), a["User ID"].nunique()),
    ("In history (first 10 logins)", len(history), history["User ID"].nunique()),
    ("Evaluated (login 11+)", len(evaluated), evaluated["User ID"].nunique()),
    (f"Not used: user has < {H + 1} logins", len(too_short), too_short["User ID"].nunique()),
]
tab = pd.DataFrame(rows, columns=["Group", "ATO logins", "Users"])
tab.to_csv("results/ato_breakdown.csv", index=False)
print(tab.to_string(index=False))
print("\nLogins per user, for users dropped as too short:")
print(too_short.groupby("User ID").n_logins.first().describe()[["min", "50%", "max"]].to_string())
print(f"\nReport line: Of the {len(a)} account-takeover logins ({a['User ID'].nunique()} users), "
      f"{len(history)} fell in users' 10-login history, {len(evaluated)} were evaluated, and "
      f"{len(too_short)} were not used because their {too_short['User ID'].nunique()} users had fewer "
      f"than {H + 1} logins in total (too short to build a history).")
