import os
import time
from pathlib import Path

import pytest

from agentbox.orchestrator import run_many
from agentbox.policy import load


@pytest.mark.skipif(os.getenv("AGENTBOX_INTEGRATION") != "1", reason="requires built Docker image")
def test_three_workspaces():
    policy = load(Path("policy.yaml").read_text())
    policy["tools"]["require_approval"] = []
    tasks = []
    for i in range(3):
        calls = [("write_file", dict(path="result", content=str(i))),
                 ("shell", dict(command="cat result")),
                 ("read_file", dict(path=f"seed-{(i+1)%3}"))]
        tasks.append(dict(task="isolation", workspace_files={f"seed-{i}": str(i)},
                          script=[dict(tool_call=dict(name=n, args=a)) for n, a in calls]))
    start = time.monotonic()
    traces = run_many(tasks, policy)
    assert sum(t["elapsed_seconds"] for t in traces) > time.monotonic() - start
    assert len({t["run_id"] for t in traces}) == 3
    for i, trace in enumerate(traces):
        assert trace["status"] == "completed", trace
        results = [e for e in trace["steps"] if e["type"] == "tool_result"]
        assert results[0]["ok"] and results[1]["result"] == str(i)
        assert not results[2]["ok"]
