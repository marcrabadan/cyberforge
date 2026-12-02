import unittest
from cyberforge import incidents,lab_quality
class LabQualityTest(unittest.TestCase):
    def test_alternative_and_debrief(self):
        for name in lab_quality.DETAILS:
            r=incidents.start(name,"id","operator","now")
            self.assertNotIn("targeted-containment",[x["id"] for x in incidents.view(r)["choices"]])
            with self.assertRaises(ValueError): incidents.decide(r,0,"targeted-containment")
            incidents.decide(r,0,"preserve")
            self.assertIn("targeted-containment",[x["id"] for x in incidents.view(r)["choices"]])
            seq=["targeted-containment","protect"]+([r["spec"]["gate"]] if r["spec"].get("gate") else [])+["restore","communicate"]
            for n,a in enumerate(seq,1): incidents.decide(r,n,a)
            self.assertEqual(r["state"],"completed",name)
            self.assertEqual(incidents.view(r)["debrief"]["strategy"],"Evidence-led targeted containment")
            self.assertEqual(incidents.view(r)["debrief"]["remaining"],[])
            self.assertEqual(incidents.metrics(r)["availability"],100)
    def test_unresolved_debrief(self):
        r=incidents.start("broken-update","id","operator","now")
        for n in range(12): incidents.decide(r,n,"wait")
        result=incidents.view(r)["debrief"]
        self.assertEqual(result["outcome"],"Unresolved")
        self.assertIn("restore",result["remaining"])
