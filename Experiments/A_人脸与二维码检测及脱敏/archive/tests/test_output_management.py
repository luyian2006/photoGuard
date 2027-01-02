import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from tools.run_outputs import create_run_dir

class OutputManagement(unittest.TestCase):
    def test_new_run_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as td, patch('tools.run_outputs.ROOT',Path(td)):
            first=create_run_dir('acceptance')
            sentinel=first/'unit.json';sentinel.write_text('frozen',encoding='utf-8')
            second=create_run_dir('acceptance')
            self.assertNotEqual(first,second)
            self.assertEqual(first.parent,Path(td)/'outputs/acceptance')
            self.assertTrue(second.is_dir())
            self.assertEqual(sentinel.read_text(encoding='utf-8'),'frozen')

    def test_tools_have_separate_output_roots(self):
        with tempfile.TemporaryDirectory() as td, patch('tools.run_outputs.ROOT',Path(td)):
            acceptance=create_run_dir('acceptance');inventory=create_run_dir('check_models')
            self.assertNotEqual(acceptance.parent,inventory.parent)
            self.assertEqual(inventory.parent,Path(td)/'outputs/check_models')
