import unittest
from cyberforge.core import import_csv, simulate, assess

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.assets=import_csv("id,name,type,depends_on\na,Router,router,\nb,Server,server,a\nc,PC,endpoint,b\n")
    def test_propagation(self):
        self.assertEqual([a["state"] for a in simulate(self.assets,["a"])],["offline","degraded","degraded"])
    def test_recovery(self):
        self.assertTrue(all(a["state"]=="healthy" for a in simulate(self.assets,[])))
    def test_unknown_dependency(self):
        with self.assertRaises(ValueError):
            import_csv("id,name,type,depends_on\na,A,router,b\n")
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            import_csv("id,name,type\na,A,router\na,B,server\n")
    def test_cycle(self):
        assets=import_csv("id,name,type,depends_on\na,A,server,b\nb,B,server,a\n")
        self.assertEqual(simulate(assets,["a"])[1]["state"],"degraded")
    def test_assessment(self):
        s={"assets":self.assets,"objectives":["b","c"]}
        self.assertEqual(assess(s,["a"])["score"],0)
        self.assertEqual(assess(s,[])["score"],100)
