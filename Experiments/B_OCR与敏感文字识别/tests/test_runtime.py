import os
import unittest
from unittest.mock import patch

from photoguard_b.runtime import configured_service
from photoguard_b.service import TextService
from photoguard_b.inline import InlineService
from photoguard_b.prose import ProseService


class RuntimeTests(unittest.TestCase):
    @patch.dict(os.environ, {"PHOTOGUARD_B_LINEAR_MODEL": "", "PHOTOGUARD_B_CONTEXT": "7"})
    def test_no_weights_preserves_v2(self):
        self.assertIs(type(configured_service()), TextService)
        self.assertIsNone(configured_service().classify)

    @patch.dict(os.environ, {"PHOTOGUARD_B_LINEAR_MODEL": "unused.json"})
    def test_default_and_rollback(self):
        os.environ.pop("PHOTOGUARD_B_CONTEXT", None)
        os.environ.pop("PHOTOGUARD_B_PROFILE", None)
        self.assertIsInstance(configured_service(), InlineService)
        os.environ["PHOTOGUARD_B_PROFILE"] = "017"
        self.assertIs(type(configured_service()), InlineService)
        os.environ["PHOTOGUARD_B_CONTEXT"] = "6"
        self.assertIs(type(configured_service()), ProseService)
        os.environ["PHOTOGUARD_B_CONTEXT"] = "invalid"
        with self.assertRaises(ValueError):
            configured_service()

    @patch.dict(os.environ)
    def test_bundled_model_and_explicit_v2(self):
        os.environ.pop("PHOTOGUARD_B_LINEAR_MODEL", None)
        os.environ.pop("PHOTOGUARD_B_CONTEXT", None)
        service = configured_service()
        self.assertIsInstance(service, InlineService)
        model = service.classify._load()
        self.assertEqual(model["feature_encoding"], "sha256")
        self.assertEqual(len(model["address"]["weights"]), 60488)
        os.environ["PHOTOGUARD_B_CONTEXT"] = "v2"
        self.assertIsNone(configured_service().classify)
