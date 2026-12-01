"""Build a single-file browser demo from actual Person 1 validation audit outputs.

The generated OPEN_DEMO.html works offline with no web server or Python installed.
A separate localhost server can recalculate its source results before display.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

KEYS = (
    "session_id", "user_id", "event", "timestamp", "action", "ml_risk",
    "rule_risk", "risk", "level", "trust", "decision", "authorized",
    "reason", "fired_rules", "hard_rule",
)


def read_payload(results_dir: Path = ROOT / 'results') -> dict:
    highlight_path = results_dir / 'person1_demo_highlights.json'
    trace_path = results_dir / 'person1_demo_trace.csv'
    highlights = json.loads(highlight_path.read_text(encoding='utf-8'))
    with trace_path.open(newline='', encoding='utf-8') as file:
        rows = list(csv.DictReader(file))
    converted = []
    for r in rows:
        record = {k: r.get(k, '') for k in KEYS}
        for k in ('ml_risk', 'rule_risk', 'risk', 'trust'):
            record[k] = float(record[k])
        for k in ('event', 'authorized', 'hard_rule'):
            record[k] = int(record[k])
        converted.append(record)
    groups = {}
    for r in converted:
        groups.setdefault(r['session_id'], []).append(r)
    scenarios = {}
    for h in highlights:
        sid = h['session_id']
        seq = int(h['seq'])
        scenario_rows = groups[sid]
        assert len(scenario_rows) > seq
        assert [r['event'] for r in scenario_rows] == list(range(len(scenario_rows)))
        keyrow = scenario_rows[seq]
        assert keyrow['decision'] == h['decision']
        assert keyrow['risk'] == h['hybrid_risk']
        scenarios[h['scenario']] = {
            'session_id': sid,
            'highlight': h,
            'events': scenario_rows,
        }
    assert len(scenarios) == 4 and len(converted) == 124
    return {
        'source': 'PERSON1_VALIDATION',
        'seed': 444,
        'model': 'Precomputed Person 3 validation per-event ML risk; Person 4 rule + hybrid engine recomputed by Python',
        'scenarios': scenarios,
    }


def build(output: Path = ROOT / 'OPEN_DEMO.html', results_dir: Path = ROOT / 'results') -> Path:
    payload = read_payload(results_dir)
    blob = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    # Keep source JSON from accidentally closing its own script tag.
    blob = blob.replace('</', '<\\/')
    template = (ROOT / 'ui_template.html').read_text(encoding='utf-8')
    assert template.count('__EMBEDDED_PAYLOAD__') == 1
    output.write_text(template.replace('__EMBEDDED_PAYLOAD__', blob), encoding='utf-8')
    return output


if __name__ == '__main__':
    p = build()
    print(f'Created browser demo: {p.name} ({p.stat().st_size:,} bytes)')
