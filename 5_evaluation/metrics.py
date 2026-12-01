"""
Person 5 - Evaluation metrics (Digital Identity Guardian)

Input 1: a decisions file from Person 4, one row per event per system:
    session_id, seq, system, risk, level, decision, outcome
      system   : rules / ml / hybrid
      level    : LOW / MEDIUM / HIGH
      decision : ALLOW / VERIFY / REAUTH            (no blocking in the final design)
      outcome  : EXECUTED / DENIED                  (DENIED = a verify or re-auth failed)
Input 2: sessions.csv (Person 2) - the ground truth. The systems never see it.

Definitions (per session, as agreed in the plan):
  positive        = suspicious session (subtle / moderate / strong)
  negative        = legitimate session (normal / drift)
  flagged (suspicious) = reached MEDIUM or HIGH after the suspicious behavior started (onset)
                    and at or before the sensitive (target) action
  flagged (legitimate) = reached MEDIUM or HIGH anywhere in the session (any alarm on an honest
                    user is a false alarm)
  detected        = a suspicious session that is flagged
  latency         = events from the onset of suspicious behavior to the first flag (0 if flagged before onset)
  contained       = a suspicious session whose sensitive action was DENIED   <-- confirm with the team
  drift escalation= a drift session that is flagged
  unnecessary re-auth / denial = a REAUTH decision / DENIED outcome in a legitimate session
"""
import numpy as np
import pandas as pd

LEVEL_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
REQUIRED = ["session_id", "seq", "system", "risk", "level", "decision", "outcome"]
SYSTEMS = ["rules", "ml", "hybrid"]


def load_truth(sessions_path, split):
    s = pd.read_csv(sessions_path)
    s = s[s.split == split]
    cols = ["session_id", "user_id", "session_type", "hard_case", "is_suspicious", "onset_seq", "target_seq"]
    s = s[cols].copy()
    s["hard_case"] = s.hard_case.fillna("")
    return s.reset_index(drop=True)


def check_decisions(dec, truth):
    """Stops with a clear message if the decisions file is not in the agreed format."""
    missing = [c for c in REQUIRED if c not in dec.columns]
    if missing:
        raise ValueError(f"decisions file is missing columns: {missing}")
    bad = set(dec.level.unique()) - set(LEVEL_RANK)
    if bad:
        raise ValueError(f"unknown risk levels: {bad} (expected LOW / MEDIUM / HIGH)")
    bad = set(dec.decision.unique()) - {"ALLOW", "VERIFY", "REAUTH"}
    if bad:
        raise ValueError(f"unknown decisions: {bad} (expected ALLOW / VERIFY / REAUTH)")
    bad = set(dec.outcome.unique()) - {"EXECUTED", "DENIED"}
    if bad:
        raise ValueError(f"unknown outcomes: {bad} (expected EXECUTED / DENIED)")
    for sysname, g in dec.groupby("system"):
        extra = set(g.session_id) - set(truth.session_id)
        missing = set(truth.session_id) - set(g.session_id)
        if extra:
            raise ValueError(f"[{sysname}] {len(extra)} sessions are not in this split, e.g. {sorted(extra)[:3]}")
        if missing:
            raise ValueError(f"[{sysname}] {len(missing)} sessions are missing, e.g. {sorted(missing)[:3]}")
    if dec.duplicated(["system", "session_id", "seq"]).any():
        raise ValueError("duplicate (system, session_id, seq) rows")


def session_table(dec, truth):
    """One row per (system, session) with everything the metrics need."""
    d = dec.merge(truth[["session_id", "onset_seq", "target_seq", "is_suspicious"]], on="session_id")
    d["rank"] = d.level.map(LEVEL_RANK)
    # suspicious: only alarms between the onset and the sensitive action count as detection
    # legitimate: every alarm in the session counts as a false alarm
    in_window = np.where(d.is_suspicious == 1,
                         (d.seq >= d.onset_seq) & (d.seq <= d.target_seq),
                         True)

    flags = d[in_window & (d["rank"] >= 1)].groupby(["system", "session_id"]).seq.min().rename("first_flag_seq")
    high = d[in_window & (d["rank"] >= 2)].groupby(["system", "session_id"]).seq.min().rename("first_high_seq")
    agg = d.groupby(["system", "session_id"]).agg(
        n_events=("seq", "size"),
        n_reauth=("decision", lambda x: int((x == "REAUTH").sum())),
        n_verify=("decision", lambda x: int((x == "VERIFY").sum())),
        n_denied=("outcome", lambda x: int((x == "DENIED").sum())),
    )
    tgt = d[d.seq == d.target_seq].set_index(["system", "session_id"]).outcome.eq("DENIED").rename("target_denied")

    first_seq = d.groupby(["system", "session_id"]).seq.min().rename("first_seq")
    t = agg.join([flags, high, tgt, first_seq]).reset_index()
    t["flagged"] = t.first_flag_seq.notna()
    t["reached_high"] = t.first_high_seq.notna()
    t["target_denied"] = t.target_denied.astype("boolean").fillna(False).astype(bool)
    t = t.merge(truth, on="session_id")
    # if suspicious behavior starts at login (seq 0) but the file starts at seq 1, the earliest
    # possible flag is seq 1, so latency is measured from the first event the system could act on
    start = np.maximum(t.onset_seq, t.first_seq)
    t["latency"] = np.where(t.flagged & (t.is_suspicious == 1),
                            np.maximum(0, t.first_flag_seq - start), np.nan)
    return t


def _ratio(a, b):
    return float(a) / float(b) if b else 0.0


def summarize(t):
    """Main results table: one row per system."""
    rows = []
    for sysname in [s for s in SYSTEMS if s in set(t.system)] + sorted(set(t.system) - set(SYSTEMS)):
        g = t[t.system == sysname]
        sus, legit = g[g.is_suspicious == 1], g[g.is_suspicious == 0]
        normal, drift = g[g.session_type == "normal"], g[g.session_type == "drift"]
        tp, fp, fn = int(sus.flagged.sum()), int(legit.flagged.sum()), int((~sus.flagged).sum())
        recall, precision = _ratio(tp, tp + fn), _ratio(tp, tp + fp)
        rows.append(dict(
            system=sysname,
            sessions=len(g),
            TP=tp, FP=fp, FN=fn,
            recall=recall,
            precision=precision,
            F1=_ratio(2 * precision * recall, precision + recall),
            false_positive_rate_normal=_ratio(normal.flagged.sum(), len(normal)),
            drift_escalation_rate=_ratio(drift.flagged.sum(), len(drift)),
            drift_to_high_rate=_ratio(drift.reached_high.sum(), len(drift)),
            containment=_ratio(sus.target_denied.sum(), len(sus)),
            unnecessary_reauths=int(legit.n_reauth.sum()),
            unnecessary_denials=int(legit.n_denied.sum()),
            legit_sessions_reauthed_pct=_ratio((legit.n_reauth > 0).sum(), len(legit)),
            legit_sessions_denied_pct=_ratio((legit.n_denied > 0).sum(), len(legit)),
            latency_mean_events=float(sus.latency.mean()) if sus.latency.notna().any() else np.nan,
            latency_median_events=float(sus.latency.median()) if sus.latency.notna().any() else np.nan,
        ))
    return pd.DataFrame(rows)


def by_scenario(t):
    """Share of sessions flagged, per system and scenario (and hard case)."""
    g = t.copy()
    g["scenario"] = g.session_type + np.where(g.hard_case != "", " (hard " + g.hard_case + ")", "")
    out = g.groupby(["scenario", "system"]).flagged.mean().unstack("system")
    return out[[s for s in SYSTEMS if s in out.columns]].round(3)


def evaluate(dec, truth):
    check_decisions(dec, truth)
    t = session_table(dec, truth)
    return summarize(t), by_scenario(t), t
