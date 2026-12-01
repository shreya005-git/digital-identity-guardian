"""
Person 5 - check the metrics code against the ground truth (validation only).

It builds fake "systems" whose correct answers we already know, runs the metrics on them,
and checks every number. If all lines say PASS, the metrics code is correct.
Run:  python test_metrics.py
"""
import numpy as np
import pandas as pd

from metrics import evaluate, load_truth

SENSITIVE = {"download_sensitive", "change_settings", "export_sensitive"}


def decide(level, action):
    """Final decision table (no blocking): view always allowed; sensitive LOW/MEDIUM/HIGH = ALLOW/VERIFY/REAUTH."""
    if action not in SENSITIVE or level == "LOW":
        return "ALLOW"
    return "VERIFY" if level == "MEDIUM" else "REAUTH"


def fake_system(ev, name, level_fn, deny_fn=lambda r: False):
    d = ev[["session_id", "seq", "action", "is_suspicious", "onset_seq", "target_seq", "session_type"]].copy()
    d["level"] = [level_fn(r) for r in d.itertuples()]
    d["decision"] = [decide(l, a) for l, a in zip(d.level, d.action)]
    d["outcome"] = ["DENIED" if (dec != "ALLOW" and deny_fn(r)) else "EXECUTED"
                    for dec, r in zip(d.decision, d.itertuples())]
    d["system"] = name
    d["risk"] = d.level.map({"LOW": 10, "MEDIUM": 50, "HIGH": 80})
    return d[["session_id", "seq", "system", "risk", "level", "decision", "outcome"]]


def close(a, b):
    return abs(a - b) < 1e-9


def main():
    truth = load_truth("sessions.csv", "validation")
    ev = pd.read_csv("events.csv", usecols=["session_id", "seq", "action", "split", "is_suspicious",
                                            "onset_seq", "target_seq", "session_type"])
    ev = ev[(ev.split == "validation") & (ev.seq > 0)]
    n_sus = int(truth.is_suspicious.sum())
    n_all = len(truth)
    checks = []

    # 1. Perfect system: MEDIUM from the onset, HIGH 3 events later, denies every suspicious sensitive action
    perfect = fake_system(
        ev, "perfect",
        lambda r: "LOW" if not r.is_suspicious or r.seq < r.onset_seq else ("HIGH" if r.seq >= r.onset_seq + 3 else "MEDIUM"),
        deny_fn=lambda r: bool(r.is_suspicious and r.seq >= r.onset_seq))
    # 2. Silent system: never raises risk
    silent = fake_system(ev, "silent", lambda r: "LOW")
    # 3. Paranoid system: MEDIUM everywhere
    paranoid = fake_system(ev, "paranoid", lambda r: "MEDIUM")
    # 4. Late system: only raises risk AFTER the sensitive action -> must NOT count as detected
    late = fake_system(ev, "late", lambda r: "MEDIUM" if (r.target_seq > 0 and r.seq > r.target_seq) else "LOW")
    # 5. Honest-users-punished system: HIGH for every legitimate session, denies everything there
    harsh = fake_system(ev, "harsh", lambda r: "LOW" if r.is_suspicious else "HIGH",
                        deny_fn=lambda r: not r.is_suspicious)

    dec = pd.concat([perfect, silent, paranoid, late, harsh])
    summary, scenarios, table = evaluate(dec, truth)
    s = summary.set_index("system")

    legit_sensitive = ev[(ev.is_suspicious == 0) & ev.action.isin(SENSITIVE)]

    checks += [
        ("perfect: recall = precision = F1 = 1", close(s.loc["perfect", "recall"], 1) and close(s.loc["perfect", "precision"], 1) and close(s.loc["perfect", "F1"], 1)),
        ("perfect: latency 0 events", close(s.loc["perfect", "latency_mean_events"], 0)),
        ("perfect: containment = 100%", close(s.loc["perfect", "containment"], 1)),
        ("perfect: no false positives / drift escalations / unnecessary re-auths", s.loc["perfect", "FP"] == 0 and s.loc["perfect", "drift_escalation_rate"] == 0 and s.loc["perfect", "unnecessary_reauths"] == 0),
        ("silent: recall = 0, precision = 0, containment = 0", s.loc["silent", "recall"] == 0 and s.loc["silent", "precision"] == 0 and s.loc["silent", "containment"] == 0),
        (f"paranoid: recall = 1, precision = {n_sus}/{n_all}", close(s.loc["paranoid", "recall"], 1) and close(s.loc["paranoid", "precision"], n_sus / n_all)),
        ("paranoid: every normal and drift session flagged", close(s.loc["paranoid", "false_positive_rate_normal"], 1) and close(s.loc["paranoid", "drift_escalation_rate"], 1)),
        ("late: flags after the sensitive action do not count", s.loc["late", "TP"] == 0),
        (f"harsh: unnecessary re-auths = {len(legit_sensitive)} legit sensitive actions", s.loc["harsh", "unnecessary_reauths"] == len(legit_sensitive)),
        ("harsh: unnecessary denials = re-auths (all denied)", s.loc["harsh", "unnecessary_denials"] == len(legit_sensitive)),
        ("every system scored every validation session", (summary.sessions == n_all).all()),
    ]

    # 6. The checker must refuse a wrong file
    try:
        evaluate(perfect.drop(columns=["outcome"]), truth)
        refused = False
    except ValueError:
        refused = True
    checks.append(("a file with a missing column is refused", refused))

    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} checks passed")
    print("\nExample summary (fake systems):")
    print(summary.set_index("system")[["recall", "precision", "F1", "containment", "latency_mean_events"]].round(3).to_string())


if __name__ == "__main__":
    main()
