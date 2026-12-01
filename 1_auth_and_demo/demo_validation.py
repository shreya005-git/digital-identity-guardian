"""Run four genuine validation sessions, without touching the frozen test split.

Demo risk is calculated from each session's actual eight event signals, Person 3's
validation ML scores, and Person 4's policy. No risk levels are hardcoded.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from session_security import (
    AuditLog, RiskEngineAdapter, SessionGuard, build_baseline_profiles, load_config
)

DEMO_CASES = {
    "normal_sensitive_allowed": ("S00193", 15, "allow"),
    "new_device_medium_verify": ("S00838", 5, "verify_pass"),
    "burst_high_reauthentication": ("S00285", 18, "reauth_pass"),
    "attacker_reauthentication_denied": ("S00035", 4, "reauth_fail"),
}


def prepare_validation(events_path, sessions_path, ml_path):
    events = (pd.read_csv(events_path, parse_dates=["timestamp"])
              .sort_values(["session_id", "seq"]).reset_index(drop=True))
    sessions = pd.read_csv(sessions_path)
    assert len(events) == 124127 and len(sessions) == 4000, "Unexpected dataset version"
    assert not events.duplicated(["session_id", "seq"]).any()
    # Person 4 samples exactly one random draw per event across ALL 124,127
    # sorted events. Use the identical seed and ordering even for the demo.
    events["verification_draw"] = np.random.default_rng(444).random(len(events))
    validation = events.loc[events["split"] == "validation"].copy()
    ml = pd.read_csv(ml_path)
    assert not ml.duplicated(["session_id", "seq"]).any()
    validation = validation.merge(
        ml[["session_id", "seq", "ml_risk"]], on=["session_id", "seq"],
        how="left", validate="one_to_one", sort=False
    )
    assert len(validation) == len(ml) and validation.ml_risk.notna().all(), \
        "Person 3's validation file must have exactly one score per validation event"
    return events, sessions, validation


def run_demo(events_path, sessions_path, ml_path, config_path, output_dir):
    outdir = Path(output_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    events, sessions, validation = prepare_validation(events_path, sessions_path, ml_path)
    config = load_config(config_path)
    profiles = build_baseline_profiles(events, sessions, config["sd_floor"])
    guard = SessionGuard(RiskEngineAdapter(config, profiles), config,
                         AuditLog(outdir / "person1_audit_demo.csv"))
    sample = []
    for session_id, _, _ in DEMO_CASES.values():
        sample.append(validation.loc[validation.session_id == session_id])
    selected = pd.concat(sample, ignore_index=True)
    results = []
    for _, event in selected.iterrows():
        record = guard.process_event(event, event.ml_risk,
                                     random_draw=event.verification_draw)
        results.append(record)
    audit = pd.DataFrame(results)
    audit.to_csv(outdir / "person1_demo_trace.csv", index=False)
    highlights = []
    for scenario, (session_id, seq, expected) in DEMO_CASES.items():
        found = audit.loc[(audit.session_id == session_id) & (audit.event == seq)]
        assert len(found) == 1
        r = found.iloc[0]
        assert r.decision == expected, f"Unexpected {scenario}: {r.decision}"
        highlights.append(dict(scenario=scenario, session_id=session_id,
                               seq=int(seq), action=str(r.action),
                               hybrid_risk=float(r.risk), level=str(r.level),
                               trust=float(r.trust), decision=str(r.decision),
                               authorized=bool(r.authorized),
                               fired_rules=str(r.fired_rules)))
    (outdir / "person1_demo_highlights.json").write_text(
        json.dumps(highlights, indent=2), encoding="utf-8"
    )
    print("\nFour cases from genuine VALIDATION sessions (no test-set scoring):")
    print(pd.DataFrame(highlights)[[
        "scenario", "session_id", "seq", "hybrid_risk", "level", "decision",
        "authorized"
    ]].to_string(index=False))
    print(f"\nSaved {len(audit)} audit/trace events to {outdir}")
    return audit, highlights


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--events", default=here / "data" / "events.csv", type=Path)
    p.add_argument("--sessions", default=here / "data" / "sessions.csv", type=Path)
    p.add_argument("--ml-validation", default=here / "data" / "ml_risk_validation_new.csv", type=Path)
    p.add_argument("--config", default=here / "person4_config_reference.json", type=Path)
    p.add_argument("--output", default=here / "results", type=Path)
    a = p.parse_args()
    run_demo(a.events, a.sessions, a.ml_validation, a.config, a.output)
