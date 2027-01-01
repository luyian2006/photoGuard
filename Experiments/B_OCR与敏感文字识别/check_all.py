"""Run the offline evaluation checks without importing OCR inference dependencies."""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    for script in ("selection/check.py", "history/check.py", "ablation/check.py",
                   "ablation/replay.py", "verify.py", "tables.py"):
        print("Checking", script, flush=True)
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(Path(__file__).parent / script)],
                       check=True)
    print("All six offline checks passed.")
