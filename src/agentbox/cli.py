import argparse
import json
from pathlib import Path

import yaml

from .policy import load
from .runtime import run
from .trace import save


def main():
    parser = argparse.ArgumentParser()
    cmd = parser.add_subparsers(dest="command", required=True).add_parser("run")
    for field in ("task", "policy", "out"):
        cmd.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    try:
        policy = load(args.policy.read_text(encoding="utf-8"))
        trace = run(json.loads(args.task.read_text(encoding="utf-8")), policy)
    except (ValueError, OSError, yaml.YAMLError) as exc:
        trace = dict(status="error", reason=str(exc), steps=[])
    save(args.out, trace)
    return int(trace["status"] != "completed")


if __name__ == "__main__":
    raise SystemExit(main())
