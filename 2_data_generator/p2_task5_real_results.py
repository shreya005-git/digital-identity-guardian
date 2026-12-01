"""Person 2 - Task 5: real-data results (Rules vs ML vs Hybrid on RBA logins).

Inputs
  data/real_logins.csv      (Person 2)
  data/ml_risk_real.csv     (Person 3)
  data/rules_real.csv       (Person 4)  - if missing, it is rebuilt here with Person 4's
                                          exact Part C logic and the frozen config, and marked
                                          as a PREVIEW until Person 4 sends the official file.
  data/config_frozen.json   (Person 4)

Reports per system, evaluated logins only:
  ROC AUC + 95% bootstrap interval (1,000 resamples, seed 444, same method as Person 3),
  % of real ATO logins with risk >= 40, % of normal logins with risk >= 40 (asked to verify).
Two views:
  A. Same logins for all three systems (logins with an ML score) - main, fair comparison
  B. All evaluated logins (Rules + Hybrid; Hybrid = Rules where there is no ML model)
Nothing is tuned here.

Run:  python p2_task5_real_results.py
"""
import json
import os

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

SEED, N_BOOT = 444, 1000
cfg = json.load(open("data/config_frozen.json"))
MED = cfg["levels"]["medium_at"]

real = pd.read_csv("data/real_logins.csv", dtype={"user_id": str})
ml = pd.read_csv("data/ml_risk_real.csv", dtype={"user_id": str})


def build_rules_real():
    """Person 4, Remaining Tasks notebook, Part C - same formula, frozen config."""
    pts = cfg["points"][cfg["hybrid"]["points"]]
    fam, w1 = cfg["familiar_min"], cfg["hybrid"]["w1"]
    s = real.merge(ml[["user_id", "login_no", "ml_risk"]], on=["user_id", "login_no"],
                   how="left", validate="one_to_one")
    s["rules_risk"] = ((s.device_familiarity < fam) * pts["new_device"]
                       + (s.location_familiarity < fam) * pts["new_location"]
                       + (s.failed_before == 1) * pts["failed_any"]).astype(float)
    s["has_ml"] = s.ml_risk.notna().astype(int)
    s["hybrid_risk"] = np.where(s.has_ml == 1, np.minimum(100, w1 * s.ml_risk + (1 - w1) * s.rules_risk),
                                s.rules_risk).round(2)
    return s


official = os.path.exists("data/rules_real.csv")
mine = build_rules_real()
if official:
    p4 = pd.read_csv("data/rules_real.csv", dtype={"user_id": str})
    chk = mine.merge(p4[["user_id", "login_no", "rules_risk", "hybrid_risk"]],
                     on=["user_id", "login_no"], suffixes=("", "_p4"))
    assert len(chk) == len(mine), "rules_real.csv does not cover every login in real_logins.csv"
    assert np.allclose(chk.rules_risk, chk.rules_risk_p4), "Person 4's rules_risk differs from the frozen formula"
    assert np.allclose(chk.hybrid_risk, chk.hybrid_risk_p4, atol=0.01), "Person 4's hybrid_risk differs"
    print("Using Person 4's rules_real.csv (matches the frozen formula).")
else:
    print("!! data/rules_real.csv not found - rebuilt with Person 4's Part C formula. PREVIEW ONLY until "
          "Person 4 sends the official file; then re-run this script.")
    mine.to_csv("results/rules_real_PREVIEW.csv", index=False)

ev = mine[mine.part == "eval"].copy()


def evaluate(y, risk):
    y, risk = np.asarray(y), np.asarray(risk, dtype=float)
    rng, boots = np.random.default_rng(SEED), []
    for _ in range(N_BOOT):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() != y[i].max():
            boots.append(roc_auc_score(y[i], risk[i]))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"ATO logins": int(y.sum()), "Normal logins": int((y == 0).sum()),
            "ROC AUC": roc_auc_score(y, risk), "95% CI low": lo, "95% CI high": hi,
            "% ATO with risk >= 40": 100 * (risk[y == 1] >= MED).mean(),
            "% normal asked to verify": 100 * (risk[y == 0] >= MED).mean()}


rows = []
same = ev[ev.has_ml == 1]
for name, col in (("Rules-only", "rules_risk"), ("ML-only", "ml_risk"), ("Hybrid", "hybrid_risk")):
    rows.append({"View": "A. Same logins (ML-scored)", "System": name, **evaluate(same.is_ato, same[col])})
for name, col in (("Rules-only", "rules_risk"), ("Hybrid (rules where no ML)", "hybrid_risk")):
    rows.append({"View": "B. All evaluated logins", "System": name, **evaluate(ev.is_ato, ev[col])})

tab = pd.DataFrame(rows)
for c in ("ROC AUC", "95% CI low", "95% CI high"):
    tab[c] = tab[c].round(3)
for c in ("% ATO with risk >= 40", "% normal asked to verify"):
    tab[c] = tab[c].round(1)
out = "results/real_data_results.csv" if official else "results/real_data_results_PREVIEW.csv"
tab.to_csv(out, index=False)
pd.set_option("display.width", 200)
print(tab.to_string(index=False))
print(f"\nRules risk values seen: {sorted(ev.rules_risk.unique())} (max 45 -> HIGH impossible at login)")
print(f"Evaluated: {len(ev):,} logins, {int(ev.is_ato.sum())} ATO | without an ML model: "
      f"{int((ev.has_ml == 0).sum()):,} logins, {int(ev[ev.has_ml == 0].is_ato.sum())} ATO")
print("All results are INDICATIVE: fewer than 20 ATO logins evaluated.")
print(f"Saved {out}")
