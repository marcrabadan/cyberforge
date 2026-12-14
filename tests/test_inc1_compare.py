"""Increment 1, slice 9: run comparison (AC-1.41, FR-121)."""
import unittest

from cyberforge.model import entities as E
from cyberforge.temporal.compare import compare
from cyberforge.temporal.kernel import Kernel

from test_inc1_temporal import HA, asset, model, rel, scenario


def without_standby():
    items = [asset("svc", "service", 5), asset("fw-a"), asset("db"), asset("app", "service", 4), asset("x"),
             rel("svc", "fw-a"), rel("app", "svc"), rel("app", "db")]
    return model(*items)


class AC_1_41(unittest.TestCase):
    def test_two_revisions_show_differing_intervals_with_the_causing_changes(self):
        b = without_standby()
        sa, sb = scenario(manifest_id="sha256:a"), scenario(manifest_id="sha256:b")
        ra, rb = Kernel(sa, HA).run(), Kernel(sb, b).run()
        out = compare(sa, HA, ra, sb, b, rb)
        self.assertEqual((out["comparable"], out["verdict"]), (True, "different"))
        by = {d["asset"]: d for d in out["differences"]}
        self.assertEqual(by["svc"]["intervals_a"], [(0, 100, "UP"), (100, 130, "DOWN"), (130, 700, "DEGRADED"), (700, None, "UP")])
        self.assertEqual(by["svc"]["intervals_b"], [(0, 100, "UP"), (100, 700, "DOWN"), (700, None, "UP")])
        self.assertEqual(by["svc"]["downtime_delta"], 600 - 30)
        self.assertIn("asset:fw-b", by["svc"]["causes"])
        self.assertIn("relationship:" + E.relationship_id("svc", "fw-b", "depends_on"), by["svc"]["causes"])
        self.assertNotIn("asset:x", by["svc"]["causes"])   # an unrelated change is not a cause
        self.assertIn("asset:fw-b", by["app"]["causes"])
        self.assertNotIn("db", by)
        self.assertEqual((out["only_in_a"], out["only_in_b"]), (["fw-b"], ["x"]))

    def test_the_same_revision_compares_as_same(self):
        s = scenario()
        self.assertEqual(compare(s, HA, Kernel(s, HA).run(), s, HA, Kernel(s, HA).run())["verdict"], "same")

    def test_non_comparable_denominators_say_not_comparable(self):
        sa, sb = scenario(), scenario(horizon=500)
        out = compare(sa, HA, Kernel(sa, HA).run(), sb, HA, Kernel(sb, HA).run())
        self.assertEqual((out["comparable"], out["verdict"]), (False, "not comparable"))
        self.assertIn("horizon differs", out["reasons"])
        self.assertNotIn("differences", out)
        bounded = scenario(bounds={"max_events": 1})
        rb = Kernel(bounded, HA).run()
        out = compare(bounded, HA, rb, bounded, without_standby(), Kernel(bounded, without_standby()).run())
        self.assertFalse(out["comparable"])
        self.assertTrue(any(r.startswith("run A is INCOMPLETE") for r in out["reasons"]))


if __name__ == "__main__":
    unittest.main()
