import json
import os
import tempfile
from pathlib import Path


def event(trace, kind, **fields):
    steps = trace["steps"]
    steps.append(dict(step=len(steps) + 1, type=kind, **fields))


def save(path, trace):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=Path(path).parent, delete=False) as f:
        try:
            json.dump(trace, f, indent=2)
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)
