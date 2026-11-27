import os
import tempfile
import unittest
from unittest.mock import patch
from cyberforge import store
class StoreTest(unittest.TestCase):
    def test_persistence_and_rollback(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db"}):
            store.create("one","First")
            def update(p): p["assets"].append({"asset_id":"a"})
            store.change("one",update)
            def fail(p):
                p["assets"].clear()
                raise ValueError("rollback")
            with self.assertRaises(ValueError): store.change("one",fail)
            self.assertEqual(store.get("one")["assets"],[{"asset_id":"a"}])
