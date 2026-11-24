import unittest
from cyberforge.intelligence import correlate, plan
from cyberforge.evidence import email_triage, behavior_triage

class IntelligenceTests(unittest.TestCase):
    def test_exact_match_and_impact(self):
        assets=[{"id":"a","name":"Router","type":"router","product":"Demo","version":"1"},{"id":"b","name":"App","type":"server","depends_on":["a"]}]
        advisory={"id":"DEMO","product":"Demo","affected_version":"1","source":"synthetic","severity":"high"}
        f=correlate(assets,[advisory])
        self.assertEqual(len(f),1)
        self.assertEqual(plan(assets,f)[0]["affected_if_offline"],["a","b"])
        self.assertEqual(correlate(assets,[advisory|{"affected_version":"2"}]),[])
    def test_email(self):
        self.assertTrue(email_triage("From: a@example.org\nReply-To: b@example.org\n\nHello")["signals"])
    def test_behavior(self):
        self.assertEqual(len(behavior_triage([{"type":"persistence"}])["signals"]),1)
