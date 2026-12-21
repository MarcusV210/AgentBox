import os
from pathlib import Path

import pytest

from agentbox.policy import load
from agentbox.runtime import run


@pytest.mark.skipif(os.getenv("AGENTBOX_INTEGRATION") != "1", reason="requires built Docker image")
def test_files_commands_and_timeout():
    policy = load(Path("policy.yaml").read_text())
    policy["tools"]["require_approval"] = []
    calls = [("write_file", dict(path="nested/note", content="first")),
             ("write_file", dict(path="nested/note", content="second")),
             ("read_file", dict(path="nested/note")),
             ("shell", dict(command="""python3 -c 'print("out") or print("err",file=__import__("sys").stderr)'""")),
             ("shell", dict(command="""python3 -c '__import__("time").sleep(30)'""")),
             ("read_file", dict(path="nested/note"))]
    trace = run(dict(task="verify tools", workspace_files={},
                     script=[dict(tool_call=dict(name=n, args=a)) for n, a in calls]), policy)
    assert trace["status"] == "completed", trace
    results = [e for e in trace["steps"] if e["type"] == "tool_result"]
    assert results[2]["result"] == results[5]["result"] == "second"
    assert set(results[3]["result"].splitlines()) == {"out", "err"}
    assert results[4]["timed_out"] and not results[4]["ok"]
