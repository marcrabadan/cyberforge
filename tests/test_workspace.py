import os
import tempfile
import unittest
from unittest.mock import patch
from cyberforge.workspace import load, save

class WorkspaceTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"CYBERFORGE_DATA":d}):
            self.assertEqual(load(),[])
            a=save([{"id":"a","name":"Router","type":"router"}])
            self.assertEqual(load(),a)
