"""Independent parity check with original Person 4 notebook ON VALIDATION ONLY.

Usage: python verify_person4_parity.py --person4-notebook /path/to/DIG_Person4_Final_Test.ipynb
Do not run or re-tune any notebook test-set cell: this runs only cells defining
configuration, profile, risk, and decision functions (4, 6, 8, 10).
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from demo_validation import prepare_validation
from session_security import RiskEngineAdapter, SessionGuard, build_baseline_profiles, load_config


def check(notebook_path, events_path, sessions_path, ml_path, config_path):
    nb = json.loads(Path(notebook_path).read_text(encoding="utf-8"))
    # execute only source *definitions*, never the notebook's test run
    namespace = {"np": np, "pd": pd, "json": json, "os": __import__("os")}
    for cell in (6, 8, 10):
        exec("".join(nb["cells"][cell]["source"]), namespace)
    # The original definitions reference these Person 4 constants; get them
    # from the reference snapshot rather than execute the file-writing cell.
    cfg = load_config(config_path)
    namespace.update(dict(
        SD_FLOOR=cfg["sd_floor"], FAMILIAR_MIN=cfg["familiar_min"],
        HARD_FAILS=cfg["hard_rule"]["failed_privileged_at_least"],
        HARD_FLOOR=cfg["hard_rule"]["risk_floor"],
        POINT_SETS=cfg["points"], RULES=list(cfg["points"]["default"]),
        MEDIUM_AT=cfg["levels"]["medium_at"], HIGH_AT=cfg["levels"]["high_at"],
        HIGH_RUN=cfg["levels"]["high_after_events"],
        CALM_RUN=cfg["levels"]["step_down_after_calm_events"],
        TRUST_FLOOR=cfg["levels"]["trust_floor_keeps_medium"],
        TRUST_DROP_FROM=30, TRUST_RECOVER=cfg["trust"]["recover_per_calm_event"],
        VERIFY_BONUS=cfg["trust"]["pass_bonus"],
        VERIFY_CEILING=cfg["trust"]["ceiling_after_pass"],
        CEILING_EVENTS=cfg["trust"]["ceiling_events"],
        PASS_RISK_ADJ=cfg["risk_adjust"]["after_pass"],
        FAIL_RISK_ADJ=cfg["risk_adjust"]["after_fail"],
        ADJ_DECAY=cfg["risk_adjust"]["decay_per_event"],
        P_PASS_LEGIT=cfg["verify_pass"]["legit"],
        P_PASS_SUSPICIOUS=cfg["verify_pass"]["suspicious"],
        P_REAUTH_LEGIT=cfg["reauth_pass"]["legit"],
        P_REAUTH_SUSPICIOUS=cfg["reauth_pass"]["suspicious"],
        SENSITIVE=list(__import__("session_security").SENSITIVE_ACTIONS),
        MATRIX=cfg["decision_matrix"], RANK={"LOW":0,"MEDIUM":1,"HIGH":2},
        NAMES=["LOW","MEDIUM","HIGH"],
    ))

    all_events, sessions, validation = prepare_validation(events_path, sessions_path, ml_path)
    all_events["hard_case"] = all_events["hard_case"].fillna("")
    validation["hard_case"] = validation["hard_case"].fillna("")
    profiles_orig = namespace["build_profiles"](
        all_events, sessions.loc[sessions.split == "baseline", "session_id"])
    rule, hard, _ = namespace["rule_risk"](
        validation, profiles_orig, cfg["hybrid"]["k"],
        cfg["points"][cfg["hybrid"]["points"]])
    hybrid = namespace["hybrid_risk"](
        validation.ml_risk.to_numpy(), rule, hard, cfg["hybrid"]["w1"])
    ref = namespace["run_system"](
        validation, hybrid, hard, validation.verification_draw.to_numpy())
    profiles = build_baseline_profiles(all_events, sessions, cfg["sd_floor"])
    guard = SessionGuard(RiskEngineAdapter(cfg, profiles), cfg)
    obtained = [guard.process_event(event, event.ml_risk,
                                    random_draw=event.verification_draw)
                for _, event in validation.iterrows()]
    result = pd.DataFrame(obtained)
    for actual, expected in (("risk", "risk"), ("trust", "trust"),
                             ("level", "level"), ("decision", "decision")):
        equal = result[actual].to_numpy() == ref[expected].to_numpy()
        if not equal.all():
            bad = int(np.flatnonzero(~equal)[0]); row = validation.iloc[bad]
            raise AssertionError(f"{actual} mismatches at {row.session_id} seq {row.seq}: "
                                 f"P1 {result.iloc[bad][actual]} vs P4 {ref.iloc[bad][expected]}")
    print(f"PASS: Person 1 risk/level/trust/decision identical to Person 4 on "
          f"{len(validation):,} VALIDATION events and {validation.session_id.nunique()} sessions.")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--person4-notebook", required=True, type=Path)
    a.add_argument("--events", default=here / "data" / "events.csv", type=Path)
    a.add_argument("--sessions", default=here / "data" / "sessions.csv", type=Path)
    a.add_argument("--ml-validation", default=here / "data" / "ml_risk_validation_new.csv", type=Path)
    a.add_argument("--config", default=here / "person4_config_reference.json", type=Path)
    args = a.parse_args()
    check(args.person4_notebook, args.events, args.sessions, args.ml_validation, args.config)
