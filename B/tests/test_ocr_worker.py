import os
import sys
from pathlib import Path
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ocr_worker import ProcessDetector


def fake_worker(connection):
    connection.send(('ready', .01))
    while True:
        message = connection.recv()
        if message == 'hang':
            time.sleep(30)
        elif message == 'crash':
            os._exit(2)
        else:
            connection.send(('ok', [message]))


class WorkerTests(unittest.TestCase):
    def test_timeout_crash_and_restart(self):
        detector = ProcessDetector(timeout=.2, startup_timeout=20, worker_target=fake_worker)
        try:
            self.assertEqual(detector.detect('first'), ['first'])
            with self.assertRaises(TimeoutError):
                detector.detect('hang')
            self.assertIsNone(detector.process)
            self.assertEqual(detector.detect('second'), ['second'])
            with self.assertRaises(RuntimeError):
                detector.detect('crash')
            self.assertIsNone(detector.process)
            self.assertEqual(detector.detect('third'), ['third'])
        finally:
            detector.close()
        self.assertIsNone(detector.process)


if __name__ == '__main__':
    unittest.main()
