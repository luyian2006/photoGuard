"""Allocate a fresh local run directory without touching frozen deliverables."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]

def create_run_dir(tool):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    path = ROOT / 'outputs' / tool / f'{stamp}_{uuid4().hex[:8]}'
    path.mkdir(parents=True, exist_ok=False)
    return path
