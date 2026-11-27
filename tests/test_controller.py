import unittest
from unittest.mock import patch
from cyberforge.controller import reconcile_run

class ControllerTest(unittest.TestCase):
    def test_transitions(self):
        r={"id":"abc","state":"requested"}
        with patch("cyberforge.labs.start",return_value={"state":"provisioning","job":"cf-abc"}):
            reconcile_run(r)
        self.assertEqual(r["state"],"provisioning")
        with patch("cyberforge.labs.status",return_value="ready"):
            reconcile_run(r)
        self.assertEqual(r["state"],"ready")
        r["state"]="stopping"
        with patch("cyberforge.labs.stop") as stop:
            reconcile_run(r)
            stop.assert_called_once()
        self.assertEqual(r["state"],"stopped")
