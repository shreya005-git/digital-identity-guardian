"""
Build real_logins.csv from rba_small.csv, following the team recipe (Split_Security-2, Part 3).

- Every login attempt of a user, sorted by timestamp; first H = history (normal), the rest = evaluated.
- H = 30 leaves only 4 takeover logins, so the recipe's fallback H = 10 is used (stated in the report).
- Users: at least H + 1 logins; all takeover users + all other available users (rba_small holds
  fewer than the recipe's 5,000 others).
- device_familiarity   = share of history logins with the same Device Type + OS + Browser (version numbers ignored)
- location_familiarity = share of history logins with the same Country
  (for a history login itself: share among the OTHER history logins, so it is not counted against itself)
- failed_before        = 1 if this user's previous attempt failed, else 0
- is_ato               = Is Account Takeover (1/0). Login hour is NOT used (timestamps are randomised).
"""
import sys
import numpy as np
import pandas as pd

SRC = sys.argv[1] if len(sys.argv) > 1 else "rba_small.csv"
H = 10

d = pd.read_csv(SRC, parse_dates=["Login Timestamp"])
d = d.sort_values(["User ID", "Login Timestamp"], kind="stable").reset_index(drop=True)
truth = lambda s: s.astype(str).str.lower().isin(["true", "1"])
d["ok"] = truth(d["Login Successful"])
d["is_ato"] = truth(d["Is Account Takeover"]).astype(int)
no_version = lambda s: s.fillna("").astype(str).map(lambda v: " ".join(t for t in v.split() if not t[0].isdigit()))
d["device"] = (d["Device Type"].astype(str) + "|" + no_version(d["OS Name and Version"])
               + "|" + no_version(d["Browser Name and Version"]))       # versions ignored: an update is not a new device
d["login_no"] = d.groupby("User ID").cumcount()
d = d[d.groupby("User ID").login_no.transform("size") >= H + 1].copy()

rows = []
for uid, u in d.groupby("User ID", sort=False):
    hist = u.iloc[:H]
    dev_counts, loc_counts = hist.device.value_counts(), hist.Country.value_counts()
    is_hist = u.login_no.to_numpy() < H
    dev_n = u.device.map(dev_counts).fillna(0).to_numpy()
    loc_n = u.Country.map(loc_counts).fillna(0).to_numpy()
    dev_f = np.where(is_hist, (dev_n - 1) / (H - 1), dev_n / H)
    loc_f = np.where(is_hist, (loc_n - 1) / (H - 1), loc_n / H)
    failed_before = np.r_[0, (~u.ok.to_numpy()[:-1]).astype(int)]
    rows.append(pd.DataFrame({"user_id": uid, "login_no": u.login_no.to_numpy(),
                              "part": np.where(is_hist, "history", "eval"),
                              "device_familiarity": dev_f.round(3), "location_familiarity": loc_f.round(3),
                              "failed_before": failed_before, "is_ato": u.is_ato.to_numpy()}))
out = pd.concat(rows, ignore_index=True)
out.to_csv("real_logins.csv", index=False)
ev = out[out.part == "eval"]
print(f"real_logins.csv: {out.user_id.nunique():,} users, {len(out):,} logins "
      f"({len(ev):,} evaluated) | takeovers evaluated: {int(ev.is_ato.sum())} "
      f"in {ev[ev.is_ato == 1].user_id.nunique()} users | takeovers in history: "
      f"{int(out[out.part == 'history'].is_ato.sum())}")
