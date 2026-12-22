"""Killable local OCR worker; no network or dataset writes."""
import multiprocessing
import time


def worker(connection):
    try:
        from photoguard_b.ocr import TextDetector
        detector = TextDetector()
        connection.send(('ready', detector.load_seconds))
        while True:
            image = connection.recv()
            try:
                connection.send(('ok', detector.detect(image)))
            except Exception as exc:
                connection.send(('error', {'type': type(exc).__name__, 'message': str(exc)}))
    except (EOFError, BrokenPipeError):
        pass
    except Exception as exc:
        try:
            connection.send(('error', {'type': type(exc).__name__, 'message': str(exc)}))
        except (EOFError, BrokenPipeError):
            pass
    finally:
        connection.close()


class ProcessDetector:
    """One model per worker; timeout/crash kills only the owned worker.

    Workers restart lazily on the next call. Transport/startup overhead is
    included in runner wall time; do not compare it to older in-process timings.
    """
    def __init__(self, timeout=120, startup_timeout=180, worker_target=worker):
        if timeout <= 0 or startup_timeout <= 0:
            raise ValueError('Timeouts must be positive')
        self.timeout = timeout
        self.startup_timeout = startup_timeout
        self.worker_target = worker_target
        self.process = None
        self.connection = None
        self.load_seconds = 0.0
        self.events = []

    def close(self):
        if self.process is not None:
            if self.process.is_alive():
                self.process.terminate()
            self.process.join(timeout=5)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=5)
            self.process.close()
            self.process = None
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def receive(self, seconds, stage):
        try:
            if not self.connection.poll(seconds):
                raise TimeoutError(f'OCR {stage} exceeded {seconds} seconds')
            kind, payload = self.connection.recv()
            if kind == 'error':
                raise RuntimeError(f"Worker {payload['type']}: {payload['message']}")
            return kind, payload
        except TimeoutError:
            raise
        except (EOFError, BrokenPipeError, OSError) as exc:
            raise RuntimeError('OCR worker exited without a result') from exc

    def start(self):
        context = multiprocessing.get_context('spawn')
        self.connection, child = context.Pipe()
        self.process = context.Process(target=self.worker_target, args=(child,), daemon=True)
        self.process.start()
        child.close()
        kind, seconds = self.receive(self.startup_timeout, 'startup')
        if kind != 'ready':
            raise RuntimeError('Invalid worker handshake')
        self.load_seconds += seconds
        self.events.append({'kind': 'loaded', 'load_seconds': seconds})

    def detect(self, image):
        started = time.perf_counter()
        try:
            if self.process is None:
                self.start()
            self.connection.send(image)
            kind, regions = self.receive(self.timeout, 'inference')
            if kind != 'ok':
                raise RuntimeError('Invalid worker result')
            return regions
        except (Exception, KeyboardInterrupt) as exc:
            self.events.append({'kind': 'worker_stopped', 'type': type(exc).__name__,
                                'seconds': time.perf_counter()-started})
            self.close()
            raise
