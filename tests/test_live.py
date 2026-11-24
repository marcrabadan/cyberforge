import unittest
from unittest.mock import patch
from cyberforge.live import Live

class LiveTests(unittest.TestCase):
    def test_disabled(self):
        live=Live({"demo":{}})
        with patch.object(live,"enabled",return_value=False):
            with self.assertRaises(ValueError):
                live.submit("start","demo")
    def test_unknown_scenario(self):
        live=Live({"demo":{}})
        with patch.object(live,"enabled",return_value=True), patch.object(live,"state",return_value=None):
            with self.assertRaises(ValueError):
                live.submit("start","other")
    def test_existing_cluster(self):
        live=Live({"demo":{}})
        with patch.object(live,"enabled",return_value=True), patch.object(live,"state",return_value={"cluster":"cf-lab-123456789abc","scenario":"demo"}):
            with self.assertRaises(ValueError):
                live.submit("start","demo")
