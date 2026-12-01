# Digital Identity Guardian – Risk-Adaptive Session Authorization

A security prototype that keeps checking whether an authenticated employee session still deserves trust, action by action, after MFA. Built as a 5-person team project for COE444 Computer Security at the American University of Sharjah (2026).

## Try the demo (no installation)
Download this repository (**Code → Download ZIP**), extract it, and open **`1_auth_and_demo/OPEN_DEMO.html`** in your browser. Pick a scenario and click **Jump to key event** to see the system allow, re-verify or re-authenticate a session.

To recompute the decisions in Python, see [`1_auth_and_demo/RUN_GUIDE.md`](1_auth_and_demo/RUN_GUIDE.md).

## How it works
Each event in a session gets a risk score from 0–100, combining:
- **ML Risk** – a per-user Isolation Forest that learns each user's normal behaviour
- **Rule Risk** – security rules (e.g. new device, unusual location, repeated failed privileged actions)
- **Hybrid** – 0.65 × ML Risk + 0.35 × Rule Risk, with trust and anti-flapping logic

The risk level decides each action:
- **LOW** → allow
- **MEDIUM** → verify before sensitive actions (download, change settings, export)
- **HIGH** → re-authenticate before sensitive actions; viewing stays allowed

## Results (test set: 1,500 sessions, run once with frozen settings)

| | Rules-only | ML-only | Hybrid |
|---|---|---|---|
| F1 | 0.759 | 0.749 | **0.791** |
| Normal sessions wrongly flagged | 8.0% | 7.3% | **3.7%** |
| Legitimate behaviour changes flagged | 66.7% | **33.3%** | 39.7% |
| Strong attacks caught | **100%** | 93% | **100%** |

**Key finding:** ML halves false alarms on legitimate behaviour changes, rules catch obvious attacks, and the hybrid performs best overall.

**Real-world check (RBA login dataset):** on login-only data, ML alone performed near chance (ROC AUC 0.53, 95% CI 0.36–0.70, 13 takeovers scored), and location was the strongest takeover signal, so rules cover the login moment and ML covers behaviour after login. Results are indicative because of the small number of takeovers.

## Repository structure

| Folder | Component |
|---|---|
| [`1_auth_and_demo`](1_auth_and_demo) | Authentication and MFA simulation, session security guard, audit log, browser demo |
| [`2_data_generator`](2_data_generator) | Synthetic data generator (50 users, 4,000 sessions) and realism checks against real RBA data |
| [`3_ml_anomaly_detection`](3_ml_anomaly_detection) | Per-user Isolation Forest, ML Risk scale, tuning, locked test run, real-data check, factor importance |
| [`4_rules_and_hybrid`](4_rules_and_hybrid) | Security rules, hybrid risk engine, trust and anti-flapping, final three-system test |
| [`5_evaluation`](5_evaluation) | Evaluation metrics, results dashboard |

## Team and my role
Each team member owned one component. **I built the ML anomaly-detection component (`3_ml_anomaly_detection`)**: per-user Isolation Forest models trained on normal behaviour only, the 0–100 ML Risk scale with session-level cross-validation to avoid leakage, tuning under a shared budget, the locked test run, the real-world RBA check, and the drop-one-signal and permutation factor-importance analysis. The other components were built by my teammates.

## Data
- The synthetic dataset used by the demo is included in `1_auth_and_demo/data/` and can be regenerated with `2_data_generator/generate_synthetic_data.py`.
- The real-world RBA dataset is not included; it is available from [das-group/rba-dataset](https://github.com/das-group/rba-dataset).

## Limitations
- The main evaluation uses synthetic session data.
- Subtle attacks remain hard to detect for all three systems (under 40% recall).
- MFA, verification and re-authentication are simulated; this is a classroom prototype, not a production authentication service.
- The real-world dataset covers only the login moment, not behaviour after login.
