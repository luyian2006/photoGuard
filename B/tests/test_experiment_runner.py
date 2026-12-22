"""Safety and replay regression tests without loading OCR weights."""
import importlib.util
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import experiment_runner as runner


class FakeDetector:
    load_seconds = 0.1

    def detect(self, bgr):
        return [{'id': 'T0001', 'text': 'Ａ', 'category': 'text',
                 'corners': [[0, 0], [10, 0], [10, 10], [0, 10]], 'bbox': [0, 0, 10, 10],
                 'hits': [], 'confidence': .9, 'source': 'test'}]


class RunnerTests(unittest.TestCase):
    def test_output_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            with patch.object(runner, 'WORKSPACE', base), patch.object(runner, 'RUNS', base / 'OCR_Privacy_B/experiments/runs'):
                for forbidden in (base / 'OCR_Privacy_B/final/data/new',
                                  base / 'OCR_Privacy_B/experiments/snapshots/new',
                                  runner.RUNS, runner.RUNS / '../escape', runner.RUNS / 'old/nested'):
                    with self.subTest(path=forbidden), self.assertRaises(ValueError):
                        runner.reserve_output(forbidden)
                    self.assertFalse(forbidden.exists())
                destination = runner.reserve_output(runner.RUNS / 'new')
                with self.assertRaises(FileExistsError):
                    runner.reserve_output(destination)

    def test_preprocessing_is_independent_and_preserves_coordinates(self):
        image = np.random.default_rng(3).integers(0, 256, (50, 80, 3), dtype=np.uint8)
        original = image.copy()
        expected = cv2.threshold(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), 0, 255,
                                 cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        for name in runner.PARAMETERS:
            processed = runner.preprocess(image, name)
            self.assertEqual(processed.shape, image.shape)
            self.assertEqual(processed.dtype, np.uint8)
        np.testing.assert_array_equal(runner.preprocess(image, 'otsu3')[:, :, 0], expected)
        np.testing.assert_array_equal(image, original)

    def test_complete_predictions_repeats_hashes_and_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            image = base / 'input.png'
            Image.new('RGB', (20, 20), 'white').save(image)
            with patch.object(runner, 'WORKSPACE', base), patch.object(runner, 'RUNS', base / 'OCR_Privacy_B/experiments/runs'), patch.object(runner, 'provenance', return_value={'rule_version': 'test'}):
                result = runner.run(image, runner.RUNS / 'ok', repeats=2, warmup=1,
                                    names=['raw', 'gray3'], detector_factory=FakeDetector)
                self.assertEqual(result['status'], 'completed')
                self.assertEqual(len(result['records']), 4)
                for record in result['records']:
                    path = runner.RUNS / 'ok' / record['prediction_file']
                    self.assertEqual(record['prediction_sha256'], runner.sha256(path))
                    prediction = json.loads(path.read_text(encoding='utf-8'))
                    self.assertIn('corners', prediction['regions'][0])
                    self.assertIn('hits', prediction['regions'][0])
                    self.assertEqual(prediction['image_sha256'], runner.sha256(image))
                    self.assertGreaterEqual(record['total_seconds'], record['inference_seconds'])
                class Broken(FakeDetector):
                    def detect(self, bgr):
                        raise RuntimeError('simulated')
                result = runner.run(image, runner.RUNS / 'failed', names=['raw'], repeats=2,
                                    detector_factory=Broken)
                self.assertEqual(result['status'], 'completed_with_failures')
                self.assertEqual(len(result['records']), 2)
                self.assertTrue(all(r['failure']['stage'] == 'warmup' for r in result['records']))
                prediction = json.loads((runner.RUNS / 'failed/raw/predictions/single_image.json').read_text())
                self.assertEqual(prediction['regions'], [])
                self.assertEqual(prediction['status'], 'failed')

    def test_snapshot_hash_validation_and_split(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'data'
            data.mkdir()
            Image.new('RGB', (20, 20)).save(data / 'image.png')
            manifest = {'images': [{'id': 'dev1', 'image': 'image.png', 'split': 'dev',
                                    'sha256': runner.sha256(data / 'image.png')}]}
            runner.write_json(data / 'manifest.json', manifest)
            runner.write_json(data.parent / 'snapshot.json', {'valid': True, 'file_hashes': {
                'manifest.json': runner.sha256(data / 'manifest.json'), 'image.png': runner.sha256(data / 'image.png')}})
            entries, _ = runner.snapshot_inputs(data, 'dev')
            self.assertEqual(len(entries), 1)
            with self.assertRaises(ValueError):
                runner.snapshot_inputs(data, 'heldout')
            (data / 'image.png').write_bytes(b'tampered')
            with self.assertRaises(ValueError):
                runner.snapshot_inputs(data, 'dev')


@unittest.skipUnless((ROOT.parents[1] / 'OCR_Privacy_B/final/dataset_tools/analyze_dataset.py').is_file(),
                     'Local experiment analyzer is not distributed in the team repository')
class JointMetricTests(unittest.TestCase):
    def test_analyzer_counts_missing_predictions_and_rejects_stale_hash(self):
        analyzer_path = ROOT.parents[1] / 'OCR_Privacy_B/final/dataset_tools/analyze_dataset.py'
        spec = importlib.util.spec_from_file_location('isolated_analyzer', analyzer_path)
        analyzer = importlib.util.module_from_spec(spec)
        previous_path = sys.path.copy()
        try:
            spec.loader.exec_module(analyzer)
        finally:
            sys.path[:] = previous_path
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data, predictions = base / 'data', base / 'predictions'
            predictions.mkdir()
            runner.write_json(data / 'manifest.json', {'images': [
                {'id': 'one', 'split': 'dev', 'source': 'test', 'sha256': 'expected'}]})
            runner.write_json(data / 'annotations/one.json', {'status': 'reviewed', 'regions': [
                {'id': 't1', 'text': 'A', 'category': 'ordinary', 'polygon': [[0,0],[10,0],[10,10],[0,10]]}]})
            output = base / 'experiments/runs/first'
            argv = ['analyze', '--data', str(data), '--labels', 'reviewed', '--split', 'dev',
                    '--predictions', str(predictions), '--output', str(output)]
            with patch.object(analyzer, 'ROOT', base / 'final'), patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.StringIO()):
                analyzer.main()
            report = json.loads((output / 'report.json').read_text(encoding='utf-8'))
            self.assertEqual(report['summary']['images'], 1)
            self.assertEqual(report['summary']['prediction_failures'], 1)
            self.assertEqual(report['summary']['joint_ocr']['success_rate'], 0)
            self.assertEqual(report['skipped'], [])
            runner.write_json(predictions / 'one.json', {'status': 'ok', 'image_sha256': 'stale', 'regions': []})
            argv[-1] = str(base / 'experiments/runs/second')
            with patch.object(analyzer, 'ROOT', base / 'final'), patch.object(sys, 'argv', argv), self.assertRaises(ValueError):
                analyzer.main()

    def test_joint_denominator_includes_misses(self):
        analyzer_path = ROOT.parents[1] / 'OCR_Privacy_B/final/dataset_tools/analyze_dataset.py'
        spec = importlib.util.spec_from_file_location('experiment_analyzer', analyzer_path)
        analyzer = importlib.util.module_from_spec(spec)
        previous_path = sys.path.copy()
        try:
            spec.loader.exec_module(analyzer)
        finally:
            sys.path[:] = previous_path
        def truth(identifier, text, x):
            return {'id': identifier, 'text': text, 'category': 'ordinary',
                    'polygon': [[x, 0], [x+10, 0], [x+10, 10], [x, 10]]}
        regions = [truth('one', 'A', 0), truth('two', 'B', 30)]
        analysis = analyzer.analyze(regions, FakeDetector().detect(None))
        result = analyzer.summarize([{'analysis': analysis, 'prediction_status': 'ok'}])
        self.assertEqual(result['joint_ocr']['truth_regions'], 2)
        self.assertEqual(result['joint_ocr']['success_rate'], .5)
        self.assertEqual(result['recognition_on_matched_regions']['normalized_exact_accuracy'], 1.)
        empty = analyzer.summarize([{'analysis': analyzer.analyze(regions, []), 'prediction_status': 'failed'}])
        self.assertEqual(empty['joint_ocr']['success_rate'], 0)
        self.assertEqual(empty['prediction_failures'], 1)


if __name__ == '__main__':
    unittest.main()
