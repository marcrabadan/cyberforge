import unittest
from unittest.mock import patch
from cyberforge import orbstack

class OrbStackTests(unittest.TestCase):
    def test_context_is_explicit(self):
        self.assertEqual(orbstack.kubectl("get","pods"),["kubectl","--context","orbstack","get","pods"])
    @patch("cyberforge.orbstack.namespace_info")
    def test_refuse_foreign_namespace(self,info):
        info.return_value={"metadata":{"labels":{}}}
        with self.assertRaises(ValueError):
            orbstack.check_owned({"namespace":"cf-lab-123456789abc","owner":"123456789abc"})
    @patch("cyberforge.orbstack.namespace_info",return_value=None)
    def test_missing_namespace(self,info):
        self.assertFalse(orbstack.check_owned({"namespace":"cf-lab-123456789abc","owner":"123456789abc"}))
