# Digital Identity Guardian — Complete Person 1 demo guide

## What this package is

This is a self-contained **Person 1: Authentication & Session Security** demonstration for the COE444 *Digital Identity Guardian* group project. It follows the **newer** `Split_Security-2.docx`: sensitive actions at LOW are allowed, at MEDIUM require verification, and at HIGH require re-authentication. A sensitive action is denied only when the required check fails. Regular `view_document` activity remains allowed even when risk is HIGH.

There are two ways to show the demo:

| Mode | How to open | What is actually running |
| --- | --- | --- |
| **Offline browser demo** | Double-click `OPEN_DEMO.html` | Plays back 124 previously calculated **validation**-session event decisions. No software installation required. |
| **Python recalculation + browser dashboard** | Run `live_demo_server.py`, then open http://127.0.0.1:8765/ | Reprocesses the included original CSV data through Person 1's Python guard and Person 4's rule/hybrid parameters at server startup. Then serves the events to the dashboard. The ML risk input is still precomputed by Person 3; there is no deployed inference API. |

**Important:** Both modes are classroom simulations, **not** a real authentication service. Initial password/MFA checks and risk-triggered verification/re-authentication are simulated using deterministic seed-444 decisions. Ground-truth suspicious labels are only used for simulating verification success, never for determining ML/rule risk. This package uses **validation** data, not the held-out test set, and does not tune the model or thresholds.

## A. Simplest method — works on Windows and Mac

1. Download this repository from GitHub (**Code → Download ZIP**).
2. Find it in **Downloads** using **Finder (Mac)** or **File Explorer (Windows)**.
3. **Extract it completely**: on Mac double-click the ZIP, on Windows right-click → **Extract All**. Then open the `1_auth_and_demo` folder inside it.
4. Open that extracted folder and find the file **`OPEN_DEMO.html`**.
5. Double-click `OPEN_DEMO.html`. If asked, choose **Google Chrome, Microsoft Edge, Safari, or Firefox**. The file opens as a local webpage; you do not need to upload it anywhere.
6. You should see the title **Digital Identity Guardian**, the four scenario cards, risk/trust numbers, a graph, event controls, and an audit-log table.
7. Pick **Scenario 01**, then press **Jump to key event**. You should see a green **PASS — expected outcome verified** box. Repeat for **Scenario 02**, **03**, and **04**.
8. For a presentation, use **▶ Play** to advance automatically, **Previous/Next** to inspect events one by one, **Speed** to control playback, and **Reset** to restart. **Export displayed audit CSV** saves the decisions observed in the current scenario.

This option is perfect if installing Python isn't convenient. **Do not call it live ML inference**: it's an interactive replay of verified decisions.

## B. Run the actual Python code (recommended for the graded live demo)

### Mac (macOS)

1. Open **Finder → Downloads → 1_auth_and_demo**.
2. Open **Terminal** (Applications → Utilities → Terminal).
3. Type `cd ` (including the trailing space), drag the extracted project **folder** from Finder onto the Terminal window, and press Enter. You can type `pwd` to verify your working folder.
4. Check Python 3 is installed:

```bash
python3 --version
```

If it says command not found, install a current Python 3 version from https://www.python.org/downloads/ .

5. Create an isolated virtual environment and install the two dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The initial dependency installation requires internet access. After it completes, running the local demo does **not** require the internet.

6. Run the verification tests:

```bash
.venv/bin/python check_package.py
```

7. Start the local Python server:

```bash
.venv/bin/python live_demo_server.py
```

8. A browser window normally opens automatically. If it doesn't, manually visit **http://127.0.0.1:8765/**. The green header badge should say **Python engine recalculated at startup**. Keep the Terminal window open during the demo; press `Ctrl+C` to stop.

**Alternative:** `START_MAC.command` is included for convenience. If macOS blocks it or you see `Permission denied`, use the Terminal steps above rather than disabling Mac security protection.

### Windows 10/11

1. Extract the full ZIP to your Downloads folder.
2. If Python 3 is already installed, double-click **`START_WINDOWS.bat`** inside the extracted folder. It automatically creates `.venv`, installs NumPy and pandas, runs the server, and prints **http://127.0.0.1:8765/**.
3. Alternatively, open the folder in File Explorer, click in the address bar, type `powershell`, and press Enter to open a terminal in the correct folder. Enter:

```powershell
py -3 --version
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe check_package.py
.venv\Scripts\python.exe live_demo_server.py
```

If the `py -3` command doesn't exist, install Python 3 from python.org and enable the PATH/launcher option during setup. Once the server is running, open **http://127.0.0.1:8765/** in Chrome or Edge. Leave PowerShell/Command Prompt open until your presentation is finished. Stop it with `Ctrl+C`.

### Linux (or Kali)

```bash
cd /path/to/1_auth_and_demo
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_package.py
.venv/bin/python live_demo_server.py
```

Open **http://127.0.0.1:8765/**. If the environment has no `python3-venv`, install it using your distribution's package manager first.

## C. Exactly how to prove that the demo works

**Software verification:** Run `python check_package.py` (inside the installed environment) and look for:

```text
PASS: all required demo files are present.
Ran 8 tests ... OK
Four cases from genuine VALIDATION sessions (no test-set scoring):
...
ALL CHECKS PASSED: 8 unit tests, 4 demo checkpoints, 124 audit rows, browser demo rebuilt.
```

**Browser verification:** Each of the four scenario cards has an expected **checkpoint**. Use **Jump to key event** and check these exact values:

| Scenario | Session ID / Seq | Hybrid risk | Level | Action | Required result |
| --- | --- | ---: | --- | --- | --- |
| 01 Normal employee | `S00193 / 15` | **0.0** | LOW | `download_sensitive` | **allow** |
| 02 Unfamiliar device/context | `S00838 / 5` | **44.9** | MEDIUM | `download_sensitive` | **verify_pass** |
| 03 Suspicious burst | `S00285 / 18` | **93.4** | HIGH | `download_sensitive` | **reauth_pass** |
| 04 Attacker export | `S00035 / 4` | **85.9** | HIGH | `export_sensitive` | **reauth_fail**; **access denied** |

The dashboard should show **PASS — expected outcome verified** on *all four* checkpoints. When you play a scenario event by event, the hybrid risk, rule risk, session trust, fired rule flags and decision should change in response to the processed events. **The graph only traces the events already revealed.**

**Audit verification:** After running the Python demo, open `results/person1_audit_demo.csv` in Excel or any text editor. It must contain **124 decision rows** (plus one header), with session IDs, event numbers, risk, level, action, decision, reason, and trust values. The final high-risk attacker checkpoint has `decision=reauth_fail` and `authorized=0`. `results/person1_demo_trace.csv` contains the UI-ready trace; `results/person1_demo_highlights.json` contains the scenario checks.

**Deep Person 4 parity (optional but recommended):**

```bash
python verify_person4_parity.py --person4-notebook reference/Person4_Final_Test_REFERENCE.ipynb
```

Expected:

```text
PASS: Person 1 risk/level/trust/decision identical to Person 4 on 31,281 VALIDATION events and 1000 sessions.
```

That cross-check executes **only notebook definition cells** on **validation** data. It does not run the held-out test-set evaluation.

## D. What each file does

```text
1_auth_and_demo/
│
├── START_HERE.txt                    Quickest instructions
├── RUN_GUIDE.md                      These full instructions
├── OPEN_DEMO.html                    Offline interactive browser dashboard
├── START_MAC.command                 Mac launcher
├── START_WINDOWS.bat                 Windows launcher
├── START_LINUX.sh                    Linux launcher
├── requirements.txt                  numpy, pandas only
│
├── live_demo_server.py               Python calculation + localhost dashboard
├── session_security.py               Authentication, session state, risk adapter, decisions, audit
├── demo_validation.py                Four validation sessions, computed from the CSV files
├── build_browser_demo.py             Regenerate the offline HTML from saved results
├── ui_template.html                  Dashboard source (HTML + CSS + JS)
├── check_package.py                  Full verification entry point
├── test_person1.py                   Eight isolated unit tests
├── verify_person4_parity.py          Comparison with original Person 4 notebook
├── person4_config_reference.json     Provided notebook's policy parameters (reference, not final group commit)
│
├── data/
│   ├── events.csv                    124,127 synthetic events
│   ├── sessions.csv                  4,000 sessions
│   ├── users.csv                     50 synthetic users
│   └── ml_risk_validation_new.csv    31,281 validation event ML scores
│
├── results/
│   ├── person1_audit_demo.csv        Audit decisions for the four full demo sessions
│   ├── person1_demo_trace.csv        Dashboard event stream
│   └── person1_demo_highlights.json  Four validated checkpoints
│
├── reference/
│   ├── Person4_Final_Test_REFERENCE.ipynb     Parity reference; don't run final-test cells
│   └── generate_synthetic_data-2.py           Group's synthetic-data generator
│
├── SECTION_3_ARCHITECTURE_DRAFT.md   Your report draft
├── PERSON1_SLIDE_AND_TALKING_POINTS.md       Your presentation notes
└── PERSON1_TASK_CHECKLIST.md         Responsibilities and integration checklist
```

## E. How the system works, in order

1. `SessionGuard` accepts a simulated successful login with `seq=0`; rejects an event without a prior valid login, a mismatched user or an out-of-order/replayed sequence.
2. Person 4-aligned `RiskEngineAdapter` evaluates eight event signals against per-user frozen baseline profiles, then mixes the provided per-event Person 3 `ml_risk` with rule risk using 0.65/0.35. Critical failed-privileged-action patterns impose a hard risk floor.
3. Session-level memory maintains risk state, high-risk persistence, recovery, verification adjustment, and trust.
4. Decision matrix: view/login → allow; sensitive LOW → allow; sensitive MEDIUM → simulated verify; sensitive HIGH → simulated re-authenticate.
5. A failed required check denies only that sensitive action; every decision creates one row in the audit log.

## F. Troubleshooting


**Double-clicking `OPEN_DEMO.html` displays source code:** Right-click → Open With → Chrome, Safari, Edge or Firefox. Make sure it ends in `.html`, not `.txt`.

**`python` not recognized:** On Mac/Linux use `python3`. On Windows use `py -3` or install Python and restart Terminal.

**`ModuleNotFoundError: No module named pandas/numpy`:** Use the exact `.venv/bin/python` (Mac/Linux) or `.venv\Scripts\python.exe` (Windows) commands above, after installing `requirements.txt`.

**`FileNotFoundError: events.csv`:** Extract the full ZIP, keep the `data/` directory beside the scripts, and run from the project root. Do not run a script directly from inside a ZIP.

**Browser cannot open `localhost`:** Check that the Python terminal shows `READY — Open this URL ...`. Type `http://127.0.0.1:8765/` exactly (not `https`). If port 8765 is busy, run `python live_demo_server.py --port 8766` and open `http://127.0.0.1:8766/`.

**Dashboard shows offline mode after starting the Python server:** Refresh the page using the `http://127.0.0.1:8765/` address instead of opening `OPEN_DEMO.html` directly. The badge should read `Python engine recalculated at startup`.

**Results don't match:** Check that the original `data/` CSVs and `person4_config_reference.json` were not edited, and rerun `check_package.py`. If your team supplies a different *authoritative* frozen config, align it with Person 4 and re-check on validation only. Don't adjust thresholds to improve the appearance of the demo.

**Mac blocks the `.command` launcher:** Use Terminal instructions from section B. You do not need to override Gatekeeper.

## G. Presentation flow (about 3–5 minutes)

**Start:** “Our system protects sensitive actions *after* login. It continually processes observed events, combines user-specific ML anomaly risk with security rules, and makes risk-adaptive authorization decisions.”

**Case 1:** “Normal activity: low risk, so the sensitive download is allowed.”

**Case 2:** “An unfamiliar device and context increase risk to MEDIUM. The system requires step-up verification before allowing the download.”

**Case 3:** “A suspicious burst drives risk to HIGH. The system requires re-authentication; here the simulated re-authentication succeeds.”

**Case 4:** “A suspicious export attempts a sensitive operation during a HIGH-risk session. The required re-authentication fails, so this action is denied and recorded in the audit log.”

**End:** “There is no unconditional blocking just because risk is high. Our policies apply proportionate checks. We validated the Person 1 implementation against Person 4 on 31,281 validation events.”

## H. Before you submit

The included `person4_config_reference.json` reproduces the configuration visible in the supplied Person 4 notebook. **It is not proof that the team committed an authoritative final frozen configuration.** Coordinate with Person 4 to confirm the final team config. For the official presentation, coordinate with Person 5 so their dashboard can consume the same trace/audit outputs. Final test-set metrics and real-dataset evaluation are owned by other team members; they are not presented here as Person 1's results.
