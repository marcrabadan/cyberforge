import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from cyberforge.controller import reconcile_run

class LifecycleTest(unittest.TestCase):
    def test_expired_request_cleans_possible_job(self):
        r={"id":"abc","state":"requested","created":(datetime.now(timezone.utc)-timedelta(minutes=31)).isoformat()}
        with patch("cyberforge.labs.stop") as stop:
            reconcile_run(r)
            stop.assert_called_once()
        self.assertEqual(r["job"],"cf-abc")
        self.assertEqual(r["state"],"expired")
    def test_completed_cleanup_idempotent(self):
        r={"id":"abc","state":"completed","job":"cf-abc"}
        with patch("cyberforge.labs.stop") as stop:
            reconcile_run(r)
            reconcile_run(r)
            stop.assert_called_once()
        self.assertTrue(r["cleaned"])
