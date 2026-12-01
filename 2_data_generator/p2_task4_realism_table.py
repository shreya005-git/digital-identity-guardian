"""Person 2 - Task 4: realism table, our synthetic data vs real RBA data.

Rates for normal vs attack:
  - new device   : device_familiarity   < 0.10 (same cut-off as the rules)
  - new location : location_familiarity < 0.10
  - failed       : synthetic = failed login (seq 0) / any failed action; real = previous attempt failed
Synthetic: TEST split, two columns - at login (seq 0) and at any point in the session.
           normal = normal + drift sessions, attack = subtle + moderate + strong.
Real:      evaluated logins (part == eval) of real_logins.csv. Login moment only.

Run:  python p2_task4_realism_table.py
"""
import json

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

FAM = json.load(open("data/config_frozen.json"))["familiar_min"]   # 0.10

ev = pd.read_csv("data/events.csv")
ev = ev[ev.split == "test"].copy()
ev["new_dev"] = ev.device_familiarity < FAM
ev["new_loc"] = ev.location_familiarity < FAM
ev["failed"] = ev.success == 0

login = ev[ev.seq == 0].set_index("session_id")
anyp = ev.groupby("session_id")[["new_dev", "new_loc", "failed"]].any()
lab = ev.groupby("session_id").is_suspicious.first()

real = pd.read_csv("data/real_logins.csv")
real = real[real.part == "eval"].copy()
real["new_dev"] = real.device_familiarity < FAM
real["new_loc"] = real.location_familiarity < FAM
real["failed"] = real.failed_before == 1

rows = []
for name, col in (("New device", "new_dev"), ("New location", "new_loc"), ("Failed attempt", "failed")):
    for grp, flag in (("Normal", 0), ("Attack", 1)):
        ids = lab[lab == flag].index
        rows.append({
            "Signal": name, "Group": grp,
            "Ours: at login (seq 0) %": 100 * login.loc[ids, col].mean(),
            "Ours: any point in session %": 100 * anyp.loc[ids, col].mean(),
            "Real RBA: at login %": 100 * real.loc[real.is_ato == flag, col].mean(),
        })
tab = pd.DataFrame(rows).round(1)
n_norm, n_att = int((lab == 0).sum()), int((lab == 1).sum())
n_rn, n_ra = int((real.is_ato == 0).sum()), int((real.is_ato == 1).sum())
tab.to_csv("results/realism_table.csv", index=False)
print(tab.to_string(index=False))
print(f"\nn: ours test normal = {n_norm} sessions, attack = {n_att} | real eval normal = {n_rn:,} logins, ATO = {n_ra}")
print("Note: our 'failed' at login is 0% by design (Limitation a). 'Any point' counts failed ACTIONS, not logins.")

# chart: grouped bars, one panel per signal
fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
cols = ["Ours: at login (seq 0) %", "Ours: any point in session %", "Real RBA: at login %"]
colors = ["#9ecae1", "#3182bd", "#e6550d"]
for ax, sig in zip(axes, ["New device", "New location", "Failed attempt"]):
    sub = tab[tab.Signal == sig].set_index("Group").loc[["Normal", "Attack"], cols]
    x = range(len(sub))
    for i, (c, colr) in enumerate(zip(cols, colors)):
        bars = ax.bar([xi + (i - 1) * 0.27 for xi in x], sub[c], width=0.27, color=colr, label=c)
        ax.bar_label(bars, fmt="%.0f", fontsize=8)
    ax.set_xticks(list(x), sub.index)
    ax.set_title(sig)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].set_ylabel("% of sessions / logins")
axes[0].legend(fontsize=8, frameon=False, loc="upper left")
fig.suptitle("Realism check: our synthetic data vs real RBA logins (test split / evaluated logins)")
fig.tight_layout()
fig.savefig("results/realism_chart.png", dpi=160)
print("Saved results/realism_table.csv and results/realism_chart.png")
