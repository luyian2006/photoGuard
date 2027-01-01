"""Model-free fixtures for C development; only Python standard library imports."""
import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / 'contracts' / 'fixtures'


class MockDetectionError(RuntimeError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def load_case(name='candidate'):
    index = json.loads((FIXTURES / 'index.json').read_text(encoding='utf-8'))
    if name not in index['cases']:
        raise ValueError('Unknown mock case')
    case = index['cases'][name]
    if 'error' in case:
        error = case['error']
        raise MockDetectionError(error['code'], error['message'])
    # Whitelist comes from the controlled index, never interpolate user paths.
    display = json.loads((FIXTURES / case['display']).read_text(encoding='utf-8'))
    regions = json.loads((FIXTURES / case['regions']).read_text(encoding='utf-8'))
    return {'display': display, 'regions': regions}
