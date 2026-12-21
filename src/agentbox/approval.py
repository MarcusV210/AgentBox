import json
import select
import sys
import threading
import time

_lock = threading.Lock()


def approve(name, args, deadline):
    if not sys.stdin.isatty() or not _lock.acquire(timeout=max(0, deadline - time.monotonic())):
        return False
    try:
        print("Policy requires approval for", name, json.dumps(args, ensure_ascii=True),
              "Type yes to allow:", file=sys.stderr, flush=True)
        ready, _, _ = select.select([sys.stdin], [], [], max(0, deadline - time.monotonic()))
        return bool(ready) and sys.stdin.readline().strip() == "yes"
    finally:
        _lock.release()
