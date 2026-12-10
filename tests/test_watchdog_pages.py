"""Test senza chiamate alla rete per il watchdog GitHub."""
import unittest
from datetime import datetime, timedelta, timezone
from watchdog_pages import parsed_at, should_dispatch


NOW = datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc)


def run(created_hours_ago, *, status="completed", conclusion="success"):
    when = (NOW - timedelta(hours=created_hours_ago)).isoformat()
    return {"created_at": when, "updated_at": when,
            "status": status, "conclusion": conclusion}


class WatchdogTests(unittest.TestCase):
    def test_recent_success_does_not_dispatch(self):
        enabled, reason = should_dispatch([run(5)], NOW)
        self.assertFalse(enabled)
        self.assertIn("14 ore", reason)

    def test_missing_success_can_dispatch(self):
        enabled, _ = should_dispatch([run(18)], NOW)
        self.assertTrue(enabled)

    def test_recent_failed_attempt_is_cooldown(self):
        enabled, _ = should_dispatch([run(22), run(1, conclusion="failure")], NOW)
        self.assertFalse(enabled)

    def test_running_job_is_not_duplicated(self):
        enabled, _ = should_dispatch([run(19), run(1, status="in_progress", conclusion=None)], NOW)
        self.assertFalse(enabled)

    def test_no_runs_and_timestamp(self):
        self.assertTrue(should_dispatch([], NOW)[0])
        self.assertIsNone(parsed_at("not-a-date"))


if __name__ == "__main__":
    unittest.main()
