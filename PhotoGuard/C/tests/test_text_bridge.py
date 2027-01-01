"""No model weights required. Run with python -m unittest discover -s C/tests."""
import os
import sys
import unittest
from unittest.mock import patch

import numpy as np

from C import text_bridge as bridge


# Exercise real pipes, process exits and retries without triggering native crashes.
WORKER = """
import json, struct, sys, time
mode = sys.argv[1]
fast = '--recognition-mkldnn' in sys.argv
while header := sys.stdin.buffer.read(8):
    h, w = struct.unpack('>II', header)
    pixels = sys.stdin.buffer.read(h*w*3)
    if fast and mode == 'exit':
        sys.exit(3)
    if fast and mode == 'timeout':
        time.sleep(5)
    if mode == 'fail' or (fast and mode == 'error'):
        print(json.dumps({'error': 'failed'}), flush=True)
    else:
        print(json.dumps({'fast': fast, 'sum': sum(pixels)}), flush=True)
"""


class BridgeTests(unittest.TestCase):
    image = np.ones((2, 3, 3), dtype=np.uint8)

    def worker(self, mode):
        child = bridge.ChildService(sys.executable, '.', accelerated=True)
        child.command = [sys.executable, '-B', '-c', WORKER, mode]
        self.addCleanup(child.close)
        return child

    def test_auto_requires_windows_x64_worker(self):
        with patch.dict(os.environ, {'PHOTOGUARD_B_PYTHON': sys.executable}):
            os.environ.pop('PHOTOGUARD_OCR_MKLDNN', None)
            with patch.object(bridge.sys, 'platform', 'win32'), patch.object(
                    bridge.platform, 'machine', return_value='AMD64'):
                self.assertTrue(bridge.create_service('.', None).accelerated)
                with patch.object(bridge, '_worker_python', return_value=None):
                    self.assertFalse(bridge.recognition_acceleration_enabled())
                with patch.object(bridge.platform, 'machine', return_value='ARM64'):
                    self.assertFalse(bridge.recognition_acceleration_enabled())
                with patch.object(bridge.sys, 'platform', 'linux'):
                    self.assertFalse(bridge.recognition_acceleration_enabled())

    def test_explicit_settings(self):
        with patch.dict(os.environ, {'PHOTOGUARD_B_PYTHON': sys.executable,
                                     'PHOTOGUARD_OCR_MKLDNN': '0'}):
            self.assertFalse(bridge.create_service('.', None).accelerated)
            os.environ['PHOTOGUARD_OCR_MKLDNN'] = '1'
            self.assertTrue(bridge.create_service('.', None).accelerated)

    def test_success(self):
        child = self.worker('ok')
        self.assertTrue(child.detect_bgr(self.image)['fast'])
        self.assertEqual(child.backend, 'mkldnn')

    def test_failure_retries_same_pixels_and_stays_on_paddle(self):
        for mode in ('exit', 'error', 'timeout'):
            with self.subTest(mode=mode), patch.object(bridge, 'ACCELERATED_TIMEOUT',
                                                       0.25 if mode == 'timeout' else 5):
                child = self.worker(mode)
                with self.assertLogs('uvicorn.error', 'WARNING'):
                    self.assertEqual(child.detect_bgr(self.image), {'fast': False, 'sum': 18})
                self.assertEqual(child.backend, 'fallback')
                process = child.process
                self.assertFalse(child.detect_bgr(self.image)['fast'])
                self.assertIs(child.process, process)
                child.close()

    def test_failed_retry_is_reported(self):
        child = self.worker('fail')
        with patch.object(child, '_attempt', wraps=child._attempt) as attempt:
            with self.assertLogs('uvicorn.error', 'WARNING'), self.assertRaises(RuntimeError):
                child.detect_bgr(self.image)
            self.assertEqual(attempt.call_count, 2)
            self.assertIsNone(child.process)
