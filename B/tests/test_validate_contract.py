import json
import unittest
from pathlib import Path

from photoguard_b.mock import load_case
from tools.validate_contract import validate_document


class ContractValidationTest(unittest.TestCase):
    def test_all_success_fixtures(self):
        root = Path(__file__).resolve().parents[1] / "contracts/fixtures"
        for path in root.glob("*.display.json"):
            result = validate_document(json.loads(path.read_text(encoding="utf-8")))
            self.assertGreaterEqual(result["detections"], 0)

    def test_adapter_output_and_failure(self):
        self.assertEqual(validate_document(load_case("mixed")["display"])["detections"], 2)
        with self.assertRaises(ValueError):
            validate_document({"image": {"width": 4, "height": 4}, "detections": [{
                "id": "T1", "category": "text", "bbox": [0, 0, 5, 2], "text": "x",
                "detectionType": None, "matchReason": None}]})
