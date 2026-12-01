# ============================================================================
# PART 1 - SYNTHETIC DATA  (Person 2's area; matches the team plan)
#   50 users, 5 archetypes, 30 baseline + 50 evaluation sessions each = 4,000
#   Every EVENT carries the 8 signals (running values vs the frozen baseline)
#   Suspicious behaviour starts 3-5 events before the sensitive (target) action
#   subtle = 1 signal, moderate = 2-3, strong = 4+ ; hard cases A, B, C
#   Split per user BY DATE: baseline -> 20 validation -> 30 test, 1-day gaps, no overlap
# ============================================================================
import os
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

SEED = 444
N_USERS, N_BASELINE, N_PER_TYPE = 50, 30, 10
EVAL_TYPES = ["normal", "drift", "subtle", "moderate", "strong"]
N_VAL_PER_TYPE = 4                       # 4 x 5 types = 20 validation, 30 test per user
GAP_DAYS = 1                             # empty day between baseline / validation / test
DATA_DIR = "data"

RESOURCES = [f"R{i}" for i in range(1, 21)]
SENSITIVE_RES = [f"R{i}" for i in range(16, 21)]          # R16-R20
NON_SENSITIVE = [r for r in RESOURCES if r not in SENSITIVE_RES]
LOCATIONS = [f"LOC{i}" for i in range(1, 11)]
START_DATE = datetime(2026, 9, 1)

ACTIONS_SENSITIVE = ["download_sensitive", "change_settings", "export_sensitive"]
ACTIONS_PRIVILEGED = ["change_settings", "export_sensitive"]
SIGNALS = ["device_familiarity", "location_familiarity", "login_hour", "request_rate",
           "resource_deviation", "sensitive_access_count", "failed_action_count",
           "privileged_action_count"]

ARCHETYPES = {   # generation patterns only - NOT a model feature
    "day":      dict(start=(8, .7),  window=(8, .5), rate=(1.0, .2), n_res=(3, 4), sens_p=(.2, .4), n_dev=1, n_loc=1, hour_sd=.8),
    "night":    dict(start=(15, .7), window=(7, .5), rate=(1.2, .2), n_res=(3, 4), sens_p=(.2, .4), n_dev=1, n_loc=1, hour_sd=.8),
    "tech":     dict(start=(9, 1.),  window=(9, 1.), rate=(2.5, .4), n_res=(5, 7), sens_p=(.4, .7), n_dev=2, n_loc=1, hour_sd=1.2),
    "traveler": dict(start=(9, 1.),  window=(9, 1.), rate=(1.2, .3), n_res=(3, 5), sens_p=(.3, .5), n_dev=2, n_loc=3, hour_sd=2.2),
    "mixed":    dict(start=(8, .7),  window=(6, .5), rate=(1.4, .3), n_res=(4, 5), sens_p=(.2, .5), n_dev=1, n_loc=2, hour_sd=1.0),
}
SUSPICIOUS_SIGNALS = ["new_device", "new_location", "odd_hour", "rate_spike",
                      "resource_dev", "sensitive_burst", "privileged"]
DRIFT_SIGNALS = ["travel", "new_laptop", "schedule_shift", "new_project"]
STRENGTH = {
    "subtle":   dict(rate_mult=1.8, off_p=.45, sens_p=.35, priv_p=.30, fail_p=.35,
                     target=["download_sensitive", "download_sensitive", "change_settings"]),
    "moderate": dict(rate_mult=2.5, off_p=.60, sens_p=.50, priv_p=.45, fail_p=.50,
                     target=["download_sensitive", "change_settings", "export_sensitive"]),
    "strong":   dict(rate_mult=4.0, off_p=.80, sens_p=.70, priv_p=.60, fail_p=.60,
                     target=["change_settings", "export_sensitive", "export_sensitive"]),
}
# hard cases (per user: 1 in validation + 1 in test)
#   A = drift that LOOKS like an attack (travel + new laptop + new hours + a legit sensitive action)
#   B = subtle insider-style: familiar device/place/time, only a quiet sensitive-data grab
#   C = moderate where only the HARD RULE is strong: 3 failed privileged actions + mild resource deviation
HARD_CASES = {"drift": ("A", 2), "subtle": ("B", 2), "moderate": ("C", 2)}


def make_users(rng):
    users, names = [], list(ARCHETYPES)
    for i in range(N_USERS):
        arch = names[i % len(names)]
        a = ARCHETYPES[arch]
        n_res = rng.integers(a["n_res"][0], a["n_res"][1] + 1)
        starts = [rng.normal(*a["start"])]
        if arch == "mixed":
            starts.append(starts[0] + rng.uniform(5, 7))
        users.append(dict(
            user_id=f"U{i+1:02d}", archetype=arch,
            devices=[f"DEV-U{i+1:02d}-{k}" for k in range(a["n_dev"])],
            locations=list(rng.choice(LOCATIONS, a["n_loc"], replace=False)),
            starts=starts, window=max(4.0, rng.normal(*a["window"])), hour_sd=a["hour_sd"],
            rate=max(0.4, rng.normal(*a["rate"])),
            resources=list(rng.choice(NON_SENSITIVE, n_res, replace=False)),
            sens_res=str(rng.choice(SENSITIVE_RES)),           # the sensitive file this user legitimately uses
            sens_p=rng.uniform(*a["sens_p"]),                   # chance a normal session has a legit sensitive action
            legit_sensitive=str(rng.choice(["download_sensitive"] * 3 + ["change_settings"]
                                           + (["export_sensitive"] * 2 if arch in ("tech", "traveler") else []))),
        ))
    return users


def pick_signals(rng, kind, hard):
    if kind in ("baseline", "normal"):
        return []
    if hard == "A":
        return ["travel", "new_laptop", "schedule_shift"]
    if hard == "B":
        return ["sensitive_burst"]
    if hard == "C":
        return ["privileged", "resource_dev"]
    if kind == "drift":
        return list(rng.choice(DRIFT_SIGNALS, rng.integers(1, 3), replace=False))
    k = {"subtle": 1, "moderate": int(rng.integers(2, 4)), "strong": int(rng.integers(4, 7))}[kind]
    sig = list(rng.choice(SUSPICIOUS_SIGNALS, k, replace=False))
    if kind == "strong" and "privileged" not in sig:
        sig[-1] = "privileged"
    return sig


def gen_session(rng, u, kind, sid, day, hard=""):
    sig = pick_signals(rng, kind, hard)
    sus = kind in STRENGTH
    s = STRENGTH.get(kind)
    n = int(rng.integers(20, 41))                         # number of actions

    # ---- session context at login
    device, location = str(rng.choice(u["devices"])), str(rng.choice(u["locations"]))
    hour = float(rng.choice(u["starts"])) + rng.uniform(0, u["window"] - 1.5) + rng.normal(0, u["hour_sd"])
    if "travel" in sig:
        location = str(rng.choice([l for l in LOCATIONS if l not in u["locations"]]))
        hour += rng.choice([-1, 1]) * rng.uniform(2, 5)
    if "new_laptop" in sig:
        device = f"DEV-NEW-{sid}"
    if "schedule_shift" in sig:
        hour += rng.choice([-1, 1]) * rng.uniform(3, 6)
    if "odd_hour" in sig:
        hour += rng.uniform(7, 12)
    hour %= 24

    # ---- target (sensitive action) and onset
    if sus:
        if "odd_hour" in sig:                             # deviation visible from login
            onset = 0
            target = int(rng.integers(3, 6))
        else:
            target = int(rng.integers(8, n - 1))
            onset = target - int(rng.integers(3, 6))      # 3-5 events before target
        target_action = str(rng.choice(s["target"]))
    else:
        onset = -1
        legit = (rng.random() < u["sens_p"]) or hard == "A"
        target = int(rng.integers(5, n + 1)) if legit else -1
        target_action = u["legit_sensitive"]

    sus_device = f"DEV-UNK-{sid}" if "new_device" in sig else None
    sus_loc = str(rng.choice([l for l in LOCATIONS if l not in u["locations"]])) if "new_location" in sig else None
    if onset == 0:                                        # odd-hour attacker is on the bad context from login
        device = sus_device or device
        location = sus_loc or location
    new_proj = list(rng.choice([r for r in NON_SENSITIVE if r not in u["resources"]], 2, replace=False))

    t = START_DATE + timedelta(days=int(day), hours=hour)
    rows = [dict(session_id=sid, user_id=u["user_id"], seq=0, timestamp=t, action="login",
                 resource="", success=1, device=device, location=location, malicious=int(onset == 0))]
    forced_fails = 3 if hard == "C" else 0
    for seq in range(1, n + 1):
        bad = sus and seq >= onset
        if bad and onset > 0:                             # session context changes at onset
            device = sus_device or device
            location = sus_loc or location
        gap = rng.exponential(1 / u["rate"])
        if bad and "rate_spike" in sig:
            gap /= s["rate_mult"]
        t = t + timedelta(minutes=float(gap))
        success = 1
        if seq == target:
            action = target_action
            res = "SETTINGS" if action == "change_settings" else (u["sens_res"] if not sus else str(rng.choice(SENSITIVE_RES)))
        elif bad and forced_fails > 0 and seq > onset - 1:
            action, res, success = "change_settings", "SETTINGS", 0
            forced_fails -= 1
        elif bad and "privileged" in sig and hard != "C" and rng.random() < s["priv_p"]:
            action = str(rng.choice(ACTIONS_PRIVILEGED))
            res = "SETTINGS" if action == "change_settings" else str(rng.choice(SENSITIVE_RES))
            success = int(rng.random() > s["fail_p"])
        elif bad and "sensitive_burst" in sig and rng.random() < (0.30 if hard == "B" else s["sens_p"]):
            action, res = "download_sensitive", str(rng.choice(SENSITIVE_RES))
        elif bad and "resource_dev" in sig and rng.random() < (0.30 if hard == "C" else s["off_p"]):
            action, res = "view_document", str(rng.choice([r for r in NON_SENSITIVE if r not in u["resources"]]))
        elif "new_project" in sig and rng.random() < 0.3:
            action, res = "view_document", str(rng.choice(new_proj))
        elif rng.random() < 0.98:
            action, res = "view_document", str(rng.choice(u["resources"]))
        else:
            action, res = "view_document", str(rng.choice(NON_SENSITIVE))
        rows.append(dict(session_id=sid, user_id=u["user_id"], seq=seq, timestamp=t, action=action,
                         resource=res, success=success, device=device, location=location, malicious=int(bad)))

    meta = dict(session_id=sid, user_id=u["user_id"], session_type=kind, hard_case=hard,
                is_suspicious=int(sus), signals="|".join(sig), onset_seq=onset, target_seq=target,
                target_action=target_action if target > 0 else "", day=int(day))
    return meta, rows


def add_running_signals(events, base_ids):
    """The 8 signals at every event, computed against each user's FROZEN baseline profile.
    base_ids = the baseline sessions that form the profile (all 30, or fewer for the cold-start check)."""
    ev = events.sort_values(["session_id", "seq"]).reset_index(drop=True)
    base = ev[ev.session_id.isin(set(base_ids))]
    logins = base[base.seq == 0]
    n_base = logins.groupby("user_id").size()                       # baseline sessions per user
    dev_freq = (logins.groupby(["user_id", "device"]).size() / n_base.reindex(
        logins.groupby(["user_id", "device"]).size().index.get_level_values(0)).values).to_dict()
    loc_freq = (logins.groupby(["user_id", "location"]).size() / n_base.reindex(
        logins.groupby(["user_id", "location"]).size().index.get_level_values(0)).values).to_dict()
    rs = base[base.seq > 0].groupby(["user_id", "resource"]).session_id.nunique()
    rs = rs[rs >= 0.2 * n_base.reindex(rs.index.get_level_values(0)).values]
    known = set(rs.index)                                 # (user, resource) used in >= 20% of baseline sessions

    ev["device_familiarity"] = [dev_freq.get(k, 0.0) for k in zip(ev.user_id, ev.device)]
    ev["location_familiarity"] = [loc_freq.get(k, 0.0) for k in zip(ev.user_id, ev.location)]
    first = ev.groupby("session_id").timestamp.transform("first")
    ev["login_hour"] = (first.dt.hour + first.dt.minute / 60).round(2)

    g = ev.groupby("session_id")
    is_act = (ev.seq > 0).astype(int)
    mins = (ev.timestamp - first).dt.total_seconds() / 60
    t_back = g.timestamp.shift(5)
    win_cnt = np.where(t_back.isna(), ev.seq, 5)
    win_dt = np.where(t_back.isna(), mins, (ev.timestamp - t_back).dt.total_seconds() / 60)
    ev["request_rate"] = np.where(ev.seq == 0, 0, win_cnt / np.maximum(win_dt, 0.5)).round(3)

    off = np.array([(u, r) not in known for u, r in zip(ev.user_id, ev.resource)]) & (ev.seq > 0).values
    ev["resource_deviation"] = (pd.Series(off.astype(int)).groupby(ev.session_id).cumsum()
                                / (g.seq.cumcount() + 2)).round(3)
    ev["sensitive_access_count"] = ev.action.isin(ACTIONS_SENSITIVE).astype(int).groupby(ev.session_id).cumsum()
    ev["failed_action_count"] = ((ev.success == 0) & (is_act == 1)).astype(int).groupby(ev.session_id).cumsum()
    ev["privileged_action_count"] = ev.action.isin(ACTIONS_PRIVILEGED).astype(int).groupby(ev.session_id).cumsum()
    ev["failed_privileged_count"] = (ev.action.isin(ACTIONS_PRIVILEGED) & (ev.success == 0)).astype(int) \
        .groupby(ev.session_id).cumsum()
    ev["is_sensitive_action"] = ev.action.isin(ACTIONS_SENSITIVE).astype(int)
    return ev


def generate(out_dir=DATA_DIR, seed=SEED):
    rng = np.random.default_rng(seed)
    users = make_users(rng)
    metas, rows, n = [], [], 0
    for u in users:
        plan = [("baseline", d, "", "baseline") for d in range(N_BASELINE)]
        day = N_BASELINE + GAP_DAYS
        for split, per in (("validation", N_VAL_PER_TYPE), ("test", N_PER_TYPE - N_VAL_PER_TYPE)):
            kinds = []
            for k in EVAL_TYPES:
                hc, cnt = HARD_CASES.get(k, ("", 0))
                n_hc = cnt // 2                           # 1 hard case in validation, 1 in test
                kinds += [(k, hc)] * n_hc + [(k, "")] * (per - n_hc)
            order = rng.permutation(len(kinds))
            plan += [(kinds[j][0], day + i, kinds[j][1], split) for i, j in enumerate(order)]
            day += len(kinds) + GAP_DAYS
        for kind, day, hard, split in plan:
            n += 1
            m, r = gen_session(rng, u, kind, f"S{n:05d}", day, hard)
            m["split"] = split
            metas.append(m)
            rows += r
    sessions = pd.DataFrame(metas)
    events = pd.DataFrame(rows)

    events = add_running_signals(events, sessions.loc[sessions.session_type == "baseline", "session_id"])
    events = events.merge(sessions[["session_id", "session_type", "hard_case", "is_suspicious",
                                    "onset_seq", "target_seq", "split"]], on="session_id")
    events["is_target"] = (events.seq == events.target_seq).astype(int)
    final = events.groupby("session_id")[SIGNALS + ["failed_privileged_count"]].last()
    sessions = sessions.merge(final, left_on="session_id", right_index=True)

    os.makedirs(out_dir, exist_ok=True)
    pd.DataFrame([{**u, **{k: "|".join(map(str, u[k])) for k in ("devices", "locations", "resources", "starts")}}
                  for u in users]).to_csv(f"{out_dir}/users.csv", index=False)
    sessions.to_csv(f"{out_dir}/sessions.csv", index=False)
    events.to_csv(f"{out_dir}/events.csv", index=False)
    return users, sessions, events


if __name__ == "__main__":
    users, sessions, events = generate()
    print("sessions:", len(sessions), "events:", len(events))
    print(pd.crosstab(sessions.session_type, sessions.split))
    print(pd.crosstab(sessions.session_type, sessions.hard_case))
    s = sessions[sessions.is_suspicious == 1]
    print("target - onset:", (s.target_seq - s.onset_seq).value_counts().sort_index().to_dict())
    print(sessions.groupby("session_type")[SIGNALS + ["failed_privileged_count"]].mean().round(2).to_string())
