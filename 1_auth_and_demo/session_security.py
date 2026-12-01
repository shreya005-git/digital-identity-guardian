"""Digital Identity Guardian — Person 1 authentication and session security.

This module implements the action-sensitive authorization/state transitions specified
in Split_Security-2.docx. Its rule and trust mathematics intentionally follow the
provided Person 4 risk-engine notebook (not an independently tuned algorithm).

Inputs at event time: one event row + the corresponding Person 3 ML risk (0-100).
Ground-truth 'malicious' labels are used ONLY to simulate verification pass rates,
never to compute or assign risk. This is a classroom simulation, not real MFA.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

SENSITIVE_ACTIONS = frozenset({
    "download_sensitive", "change_settings", "export_sensitive"
})
RULE_NAMES = (
    "new_device", "new_location", "odd_hour", "rate_high",
    "resource_dev", "sensitive_high", "privileged_high", "failed_any"
)
LEVELS = ("LOW", "MEDIUM", "HIGH")


def load_config(path: str | Path) -> dict[str, Any]:
    """Read Person 4's frozen settings or a clearly labeled reference snapshot."""
    with open(path, encoding="utf-8") as handle:
        cfg = json.load(handle)
    assert cfg["seed"] == 444
    assert cfg["decision_matrix"]["sensitive"] == {
        "LOW": "allow", "MEDIUM": "verify", "HIGH": "reauth"
    }
    assert set(cfg["decision_matrix"]["normal"].values()) == {"allow"}
    assert set(cfg["decision_matrix"]["login"].values()) == {"allow"}
    return cfg


def hour_difference(a: Any, b: Any) -> Any:
    difference = np.abs(np.asarray(a, float) - np.asarray(b, float))
    return np.minimum(difference, 24 - difference)


def build_baseline_profiles(events: pd.DataFrame, sessions: pd.DataFrame,
                            sd_floor: Mapping[str, float]) -> dict[str, dict[str, Any]]:
    """Same per-user, 30-session baseline profile equations as Person 4.

    Validation and test rows are *never* used to fit profiles.
    """
    baseline_ids = set(sessions.loc[sessions["split"] == "baseline", "session_id"])
    base = events.loc[events["session_id"].isin(baseline_ids)]
    acts = base.loc[base["seq"] > 0]
    totals = base.groupby("session_id")[[
        "user_id", "sensitive_access_count", "privileged_action_count", "login_hour"
    ]].last()
    profiles: dict[str, dict[str, Any]] = {}
    for user_id, user_total in totals.groupby("user_id"):
        angles = user_total.login_hour.values / 24 * 2 * np.pi
        hour_mean = (np.arctan2(np.sin(angles).mean(), np.cos(angles).mean())
                     / (2 * np.pi) * 24) % 24
        hour_sd = max(
            np.sqrt((hour_difference(user_total.login_hour, hour_mean) ** 2).mean()),
            sd_floor["hour"]
        )
        user_acts = acts.loc[acts.user_id == user_id]
        profile: dict[str, Any] = {"hour_mu": hour_mean, "hour_sd": hour_sd}
        for feature in ("request_rate", "resource_deviation"):
            profile[feature] = (
                user_acts[feature].mean(),
                max(user_acts[feature].std(), sd_floor[feature]),
            )
        for feature in ("sensitive_access_count", "privileged_action_count"):
            profile[feature] = (
                user_total[feature].mean(),
                max(user_total[feature].std(ddof=0), sd_floor[feature]),
            )
        profiles[user_id] = profile
    return profiles


@dataclass(frozen=True)
class EventRisk:
    rule_risk: float
    ml_risk: float
    hybrid_risk: float
    hard_rule: bool
    fired_rules: str


class RiskEngineAdapter:
    """Per-event rules + hybrid score, matching Person 4's chosen parameters.

    Person 3 supplies one *per-event* ML score. The adapter recomputes rule
    flags and hybrid risk from that event; it does not infer ML scores itself.
    """

    def __init__(self, config: dict[str, Any], profiles: dict[str, dict[str, Any]]):
        self.config = config
        self.profiles = profiles
        hybrid = config["hybrid"]
        self.k = float(hybrid["k"])
        self.w1 = float(hybrid["w1"])
        self.points = config["points"][hybrid["points"]]

    def score_event(self, event: Mapping[str, Any], ml_risk: float) -> EventRisk:
        ml = float(ml_risk)
        if not np.isfinite(ml) or not (0 <= ml <= 100):
            raise ValueError("A valid per-event ML risk in [0, 100] is required")
        user_id = str(event["user_id"])
        if user_id not in self.profiles:
            raise KeyError(f"No frozen baseline profile for {user_id}")
        p = self.profiles[user_id]
        k = self.k

        def exceeds(feature: str) -> bool:
            mean, std = p[feature]
            return float(event[feature]) > mean + k * std

        flags = {
            "new_device": float(event["device_familiarity"]) < self.config["familiar_min"],
            "new_location": float(event["location_familiarity"]) < self.config["familiar_min"],
            "odd_hour": bool(hour_difference(float(event["login_hour"]), p["hour_mu"])
                             > k * p["hour_sd"]),
            "rate_high": exceeds("request_rate"),
            "resource_dev": exceeds("resource_deviation"),
            "sensitive_high": exceeds("sensitive_access_count"),
            "privileged_high": exceeds("privileged_action_count"),
            "failed_any": int(event["failed_action_count"]) >= 1,
        }
        rule = min(100, sum(self.points[name] for name in RULE_NAMES if flags[name]))
        hard = int(event["failed_privileged_count"]) >= int(
            self.config["hard_rule"]["failed_privileged_at_least"])
        floor = float(self.config["hard_rule"]["risk_floor"])
        if hard:
            rule = max(rule, floor)
        hybrid = min(100.0, self.w1 * ml + (1.0 - self.w1) * rule)
        if hard:
            hybrid = max(hybrid, floor)
        reasons = [f"{name}+{self.points[name]}" for name in RULE_NAMES if flags[name]]
        if hard:
            reasons.append("HARD:failed_privileged>=3")
        return EventRisk(float(rule), ml, float(hybrid), bool(hard), " | ".join(reasons))


@dataclass
class SessionState:
    user_id: str
    last_seq: int = -1
    level: str = "LOW"
    trust: float = 100.0
    ceiling: float = 100.0
    ceiling_left: int = 0
    high_run: int = 0
    calm_run: int = 0
    adjustment: float = 0.0


AUDIT_FIELDS = (
    "session_id", "user_id", "event", "timestamp", "action", "ml_risk",
    "rule_risk", "risk", "level", "trust", "decision", "authorized",
    "reason", "fired_rules", "hard_rule"
)


class AuditLog:
    """Write one CSV record for every authorization decision."""

    def __init__(self, filepath: str | Path):
        self.filepath = Path(filepath)
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        with self.filepath.open("w", newline="", encoding="utf-8") as handle:
            csv.DictWriter(handle, fieldnames=AUDIT_FIELDS).writeheader()

    def append(self, record: dict[str, Any]) -> None:
        with self.filepath.open("a", newline="", encoding="utf-8") as handle:
            csv.DictWriter(handle, fieldnames=AUDIT_FIELDS).writerow({
                name: record.get(name, "") for name in AUDIT_FIELDS
            })


class SessionGuard:
    """Simulated login gate + event-driven authorization + audit logging.

    Pass the same per-event uniform random draw as Person 4 for parity.
    If omitted, draws come from this instance's seed-444 RNG in process order.
    """

    def __init__(self, engine: RiskEngineAdapter, config: dict[str, Any],
                 audit: AuditLog | None = None):
        self.engine = engine
        self.cfg = config
        self.audit = audit
        self.sessions: dict[str, SessionState] = {}
        self.rng = np.random.default_rng(config["seed"])

    def process_event(self, event: Mapping[str, Any], ml_risk: float, *,
                      random_draw: float | None = None,
                      password_ok: bool = True,
                      mfa_ok: bool = True) -> dict[str, Any]:
        session_id, user_id = str(event["session_id"]), str(event["user_id"])
        seq, action = int(event["seq"]), str(event["action"])
        if session_id not in self.sessions:
            if seq != 0 or action != "login":
                raise ValueError("An authenticated login (seq=0) must precede session events")
            self.sessions[session_id] = SessionState(user_id=user_id)
        state = self.sessions[session_id]
        if user_id != state.user_id:
            raise ValueError("Event user does not match the authenticated session")
        if seq != state.last_seq + 1:
            raise ValueError(f"Out-of-order/replayed event {seq}; expected {state.last_seq + 1}")
        state.last_seq = seq

        if random_draw is None:
            random_draw = float(self.rng.random())
        if not (0 <= float(random_draw) < 1):
            raise ValueError("Verification random draw must be in [0, 1)")

        score = self.engine.score_event(event, ml_risk)
        cfg = self.cfg
        state.adjustment = float(state.adjustment)
        risk = float(np.clip(score.hybrid_risk + state.adjustment, 0, 100))
        decay = float(cfg["risk_adjust"]["decay_per_event"])
        state.adjustment = float(np.sign(state.adjustment) *
                                 max(abs(state.adjustment) - decay, 0))

        levels = cfg["levels"]
        high_at, medium_at = levels["high_at"], levels["medium_at"]
        state.high_run = state.high_run + 1 if risk >= high_at else 0
        target = ("HIGH" if (state.high_run >= levels["high_after_events"] or score.hard_rule)
                  else "MEDIUM" if risk >= medium_at else "LOW")
        if LEVELS.index(target) > LEVELS.index(state.level):
            state.level, state.calm_run = target, 0
        elif LEVELS.index(target) < LEVELS.index(state.level):
            state.calm_run += 1
            if state.calm_run >= levels["step_down_after_calm_events"]:
                new = LEVELS[LEVELS.index(state.level) - 1]
                if state.trust < levels["trust_floor_keeps_medium"] and new == "LOW":
                    new = "MEDIUM"
                state.level, state.calm_run = new, 0
        else:
            state.calm_run = 0

        if state.ceiling_left > 0:
            state.ceiling_left -= 1
            if state.ceiling_left == 0:
                state.ceiling = 100.0
        if risk >= medium_at:
            state.trust = max(0.0, state.trust - (risk - 30) / 4)
        elif risk < 20:
            state.trust = min(state.ceiling, state.trust + cfg["trust"]["recover_per_calm_event"])

        if seq == 0 and (not password_ok or not mfa_ok):
            # Classroom-only login gate; no credential storage or MFA provider.
            decision = "login_failed"
            reason = "initial password or simulated MFA was not verified"
            # Reject the session; no later authenticated actions should follow.
            del self.sessions[session_id]
        else:
            kind = ("login" if action == "login" else
                    "sensitive" if action in SENSITIVE_ACTIONS else "normal")
            decision = cfg["decision_matrix"][kind][state.level]
            reason = f"{kind} action; risk level {state.level}"
            if decision in ("verify", "reauth"):
                is_suspicious = bool(int(event.get("malicious", 0)))
                prob_key = "verify_pass" if decision == "verify" else "reauth_pass"
                chance = cfg[prob_key]["suspicious" if is_suspicious else "legit"]
                succeeded = float(random_draw) < chance
                decision += "_pass" if succeeded else "_fail"
                reason += f"; simulated {prob_key} {'passed' if succeeded else 'failed'}"
                if succeeded:
                    tcfg = cfg["trust"]
                    state.trust = min(tcfg["ceiling_after_pass"],
                                      state.trust + tcfg["pass_bonus"])
                    state.ceiling = float(tcfg["ceiling_after_pass"])
                    state.ceiling_left = int(tcfg["ceiling_events"])
                    state.adjustment += cfg["risk_adjust"]["after_pass"]
                else:
                    state.level, state.high_run, state.calm_run = "HIGH", 0, 0
                    state.adjustment += cfg["risk_adjust"]["after_fail"]

        authorized = decision in ("allow", "verify_pass", "reauth_pass")
        if score.fired_rules:
            reason += f"; flags: {score.fired_rules}"
        row = {
            "session_id": session_id,
            "user_id": user_id,
            "event": seq,
            "timestamp": str(event.get("timestamp", "")),
            "action": action,
            "ml_risk": float(np.round(score.ml_risk, 1)),
            "rule_risk": float(np.round(score.rule_risk, 1)),
            "risk": float(np.round(risk, 1)),
            "level": state.level,
            "trust": float(np.round(state.trust, 1)),
            "decision": decision,
            "authorized": int(authorized),
            "reason": reason,
            "fired_rules": score.fired_rules,
            "hard_rule": int(score.hard_rule),
        }
        if self.audit:
            self.audit.append(row)
        return row
