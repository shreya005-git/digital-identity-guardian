# Person 1: How to test the actual authentication and session-security solution

This is NOT just a web demo. The actual source code is `session_security.py`.

## 1. Open the folder in VS Code

1. Extract `Person1_Full_Solution.zip` (do not run code from inside the ZIP).
2. Open Visual Studio Code. Select **File > Open Folder** (Mac: **File > Open...**) and select the extracted `1_auth_and_demo` folder.
3. Choose **Terminal > New Terminal**. Confirm that the terminal is in the folder containing `session_security.py`, `requirements.txt`, and the `data/` folder.

## 2. Install dependencies (Mac/Linux)

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
py -3 --version
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 3. Test the CODE and the authorization policy first

Mac/Linux:

```bash
.venv/bin/python -m unittest test_person1 -v
```

Windows:

```powershell
.venv\Scripts\python.exe -m unittest test_person1 -v
```

EXPECTED: `Ran 8 tests` and `OK`. Tests cover:
- LOW-risk sensitive action allowed;
- MEDIUM-risk sensitive action requires verification, which can pass or fail;
- HIGH-risk action requires re-authentication, with a failed check denying access;
- viewing is allowed even at HIGH risk;
- failed password or simulated MFA rejects login;
- replayed/out-of-order events are rejected;
- events cannot switch to another user within a session.

If a test fails, copy its name and the traceback.

## 4. Test with the actual validation CSV inputs

Mac/Linux:

```bash
.venv/bin/python check_package.py
```

Windows:

```powershell
.venv\Scripts\python.exe check_package.py
```

EXPECTED:

```text
PASS: all required demo files are present.
Ran 8 tests ... OK
...
ALL CHECKS PASSED: 8 unit tests, 4 demo checkpoints, 124 audit rows, browser demo rebuilt.
```

This calculates four sessions from the included validation CSVs and writes `results/person1_audit_demo.csv`.

## 5. Prove the decisions match Person 4's implementation

Mac/Linux:

```bash
.venv/bin/python verify_person4_parity.py --person4-notebook reference/Person4_Final_Test_REFERENCE.ipynb
```

Windows:

```powershell
.venv\Scripts\python.exe verify_person4_parity.py --person4-notebook reference/Person4_Final_Test_REFERENCE.ipynb
```

EXPECTED:

```text
PASS: Person 1 risk/level/trust/decision identical to Person 4 on 31,281 VALIDATION events and 1000 sessions.
```

The comparison uses validation only and does not run the held-out test set.

## 6. Inspect the actual decision records

Open `results/person1_audit_demo.csv` in VS Code or Excel. It should have 124 data rows (plus a header). Look for these exact records:

| Session | Event | Action | Risk | Level | Decision | authorized |
| --- | --- | --- | --- | --- | --- | --- |
| S00193 | 15 | download_sensitive | 0.0 | LOW | allow | 1 |
| S00838 | 5 | download_sensitive | 44.9 | MEDIUM | verify_pass | 1 |
| S00285 | 18 | download_sensitive | 93.4 | HIGH | reauth_pass | 1 |
| S00035 | 4 | export_sensitive | 85.9 | HIGH | reauth_fail | 0 |

Check the `reason` and `fired_rules` columns as well as `decision`. In particular, the attacker export is denied because the simulated re-authentication fails, not because high-risk actions are automatically blocked.

## 7. Open the dashboard (only AFTER testing the solution)

Mac/Linux:

```bash
.venv/bin/python live_demo_server.py
```

Windows:

```powershell
.venv\Scripts\python.exe live_demo_server.py
```

Go to `http://127.0.0.1:8765/`. Click each scenario and choose **Jump to key event**. All four checkpoints should read PASS. Stop the server with Ctrl+C.

The offline `OPEN_DEMO.html` is a replay of saved results. The Python server *recalculates* the four cases from CSV inputs when started, but Person 3's ML scores are still precomputed. No real password/MFA service is connected: those checks are simulated as specified for the project.

## 8. Find the logic you must explain in your report

Open `session_security.py`:

- `SENSITIVE_ACTIONS`: protected action types;
- `load_config`: policy thresholds from the reference config;
- `build_baseline_profiles`: per-user profiles from 30 normal baseline sessions;
- `RiskEngineAdapter.score_event`: rule triggers + hybrid risk from precomputed ML risk;
- `SessionState`: running trust and risk state;
- `SessionGuard.process_event`: simulated login, session binding, anti-replay sequence check, authorization, verification/re-authentication, and audit decision;
- `AuditLog`: append-only CSV decisions for the local demo (not a tamper-proof production audit service).

The included config is a *reference snapshot* from Person 4's supplied notebook. The group still needs to confirm and commit the final authoritative configuration. Do not tune parameters using the held-out test set.
