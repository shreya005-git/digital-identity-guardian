"""Small isolated policy tests; full Person 4 parity is in verify_person4_parity.py."""

import unittest
from pathlib import Path

from session_security import EventRisk, SessionGuard, load_config

CFG = load_config(Path(__file__).with_name("person4_config_reference.json"))


class ControlledEngine:
    """Only for unit tests of authorization, not for the recorded demo."""
    def score_event(self, ev, ml_risk):
        return EventRisk(rule_risk=0, ml_risk=ml_risk, hybrid_risk=ml_risk,
                         hard_rule=bool(ev.get("force_hard", False)), fired_rules="")


def event(seq, action, *, session="U_TEST_SESSION", user="U01", malicious=0, hard=False):
    return dict(session_id=session, user_id=user, seq=seq, action=action,
                malicious=malicious, force_hard=hard, timestamp="2026-10-01")


class Person1PolicyTests(unittest.TestCase):
    def setUp(self):
        self.guard = SessionGuard(ControlledEngine(), CFG)

    def test_low_sensitive_allowed(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        res = self.guard.process_event(event(1, "download_sensitive"), 0, random_draw=.5)
        self.assertEqual(res["decision"], "allow")
        self.assertEqual(res["authorized"], 1)

    def test_medium_sensitive_verification_fails_and_denies(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        res = self.guard.process_event(event(1, "download_sensitive", malicious=1), 50,
                                       random_draw=.9)
        self.assertEqual(res["decision"], "verify_fail")
        self.assertEqual(res["authorized"], 0)
        self.assertEqual(res["level"], "HIGH")

    def test_medium_sensitive_verification_passes(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        res = self.guard.process_event(event(1, "change_settings"), 50,
                                       random_draw=.90)
        self.assertEqual(res["decision"], "verify_pass")
        self.assertEqual(res["authorized"], 1)

    def test_high_uses_reauth_and_failure_denies(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        res = self.guard.process_event(event(1, "export_sensitive", malicious=1, hard=True),
                                       90, random_draw=.9)
        self.assertEqual(res["level"], "HIGH")
        self.assertEqual(res["decision"], "reauth_fail")
        self.assertEqual(res["authorized"], 0)

    def test_high_still_allows_normal_view(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        res = self.guard.process_event(event(1, "view_document", hard=True), 100,
                                       random_draw=.9)
        self.assertEqual(res["level"], "HIGH")
        self.assertEqual(res["decision"], "allow")

    def test_login_requires_password_and_mfa(self):
        res = self.guard.process_event(event(0, "login"), 0, password_ok=False,
                                       mfa_ok=True, random_draw=.5)
        self.assertEqual(res["decision"], "login_failed")
        self.assertFalse(res["authorized"])
        with self.assertRaises(ValueError):
            self.guard.process_event(event(1, "view_document"), 0, random_draw=.5)

    def test_replayed_or_out_of_order_rejected(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        with self.assertRaises(ValueError):
            self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        with self.assertRaises(ValueError):
            self.guard.process_event(event(2, "view_document"), 0, random_draw=.5)

    def test_session_user_id_is_fixed(self):
        self.guard.process_event(event(0, "login"), 0, random_draw=.5)
        with self.assertRaises(ValueError):
            self.guard.process_event(event(1, "view_document", user="U02"), 0,
                                     random_draw=.5)


if __name__ == "__main__":
    unittest.main()
