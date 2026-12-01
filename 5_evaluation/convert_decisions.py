"""
Person 5 - convert Person 4's decisions file into the format metrics.py reads.

Person 4's file has one row per event with the three systems side by side:
    risk_rules, level_rules, decision_rules, risk_ml, ..., decision_hybrid
    decision values: allow / verify_pass / verify_fail / reauth_pass / reauth_fail
metrics.py needs one row per event per system:
    session_id, seq, system, risk, level, decision (ALLOW/VERIFY/REAUTH), outcome (EXECUTED/DENIED)

Run:  python convert_decisions.py decisions_test.csv decisions_test_long.csv
"""
import sys

import pandas as pd

DECISION = {"allow": ("ALLOW", "EXECUTED"),
            "verify_pass": ("VERIFY", "EXECUTED"), "verify_fail": ("VERIFY", "DENIED"),
            "reauth_pass": ("REAUTH", "EXECUTED"), "reauth_fail": ("REAUTH", "DENIED")}


def convert(wide):
    parts = []
    for system in ["rules", "ml", "hybrid"]:
        d = wide[["session_id", "seq", f"risk_{system}", f"level_{system}", f"decision_{system}"]].copy()
        d.columns = ["session_id", "seq", "risk", "level", "raw"]
        unknown = set(d.raw.unique()) - set(DECISION)
        if unknown:
            raise ValueError(f"[{system}] unknown decision values: {unknown}")
        d["decision"] = d.raw.map(lambda x: DECISION[x][0])
        d["outcome"] = d.raw.map(lambda x: DECISION[x][1])
        d["system"] = system
        parts.append(d[["session_id", "seq", "system", "risk", "level", "decision", "outcome"]])
    return pd.concat(parts, ignore_index=True)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    out = convert(pd.read_csv(src))
    out.to_csv(dst, index=False)
    print(f"Converted {src} -> {dst}: {len(out)} rows, systems = {sorted(out.system.unique())}")
