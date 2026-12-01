"""Independent quick acceptance check for the self-contained Person 1 package.

Usage: python check_package.py
"""
from pathlib import Path
import csv
import unittest

from build_browser_demo import ROOT, build, read_payload
from demo_validation import run_demo


def main():
    files = [
        'data/events.csv', 'data/sessions.csv', 'data/ml_risk_validation_new.csv',
        'person4_config_reference.json', 'session_security.py',
        'demo_validation.py', 'OPEN_DEMO.html',
    ]
    for file in files:
        assert (ROOT / file).is_file(), f'Missing required file: {file}'
    print('PASS: all required demo files are present.', flush=True)
    suite = unittest.defaultTestLoader.discover(str(ROOT), pattern='test_person1.py')
    r = unittest.TextTestRunner(verbosity=2).run(suite)
    assert r.wasSuccessful(), 'Unit tests failed'
    _, highlights = run_demo(
        ROOT / 'data/events.csv', ROOT / 'data/sessions.csv',
        ROOT / 'data/ml_risk_validation_new.csv',
        ROOT / 'person4_config_reference.json', ROOT / 'results'
    )
    expected = {
        'normal_sensitive_allowed': ('allow', 'LOW'),
        'new_device_medium_verify': ('verify_pass', 'MEDIUM'),
        'burst_high_reauthentication': ('reauth_pass', 'HIGH'),
        'attacker_reauthentication_denied': ('reauth_fail', 'HIGH'),
    }
    for entry in highlights:
        assert (entry['decision'], entry['level']) == expected[entry['scenario']], entry
    assert len(highlights) == 4
    p = read_payload()
    assert sum(len(s['events']) for s in p['scenarios'].values()) == 124
    with (ROOT / 'results/person1_audit_demo.csv').open(newline='',encoding='utf-8') as f:
        assert len(list(csv.DictReader(f))) == 124
    build()
    assert (ROOT/'OPEN_DEMO.html').stat().st_size > 50000
    print('\nALL CHECKS PASSED: 8 unit tests, 4 demo checkpoints, 124 audit rows, browser demo rebuilt.')
    print('Next: double-click OPEN_DEMO.html or run python live_demo_server.py')


if __name__ == '__main__':
    main()
