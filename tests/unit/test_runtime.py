import json
from contextlib import nullcontext
from pathlib import Path

import pytest

from agentbox.policy import decide, load
from agentbox.runtime import run
from agentbox.trace import save


class MemorySandbox:
    def __init__(self, run_id, deadline):
        pass

    def workspace(self, files):
        self.files = files.copy()
        return nullcontext(self)

    def execute(self, name, args, argv):
        path = args["path"]
        if name == "write_file":
            self.files[path] = args["content"]
        return dict(ok=path in self.files, result=self.files.get(path, "missing"))


@pytest.fixture
def policy():
    return load(Path("policy.yaml").read_text())


def task(*turns):
    return dict(task="test", workspace_files={}, script=list(turns))


def call(name, **args):
    return dict(tool_call=dict(name=name, args=args))


def test_sample_trace(policy, tmp_path):
    trace = run(json.loads(Path("task.json").read_text()), policy, MemorySandbox)
    path = tmp_path / "trace.json"
    save(path, trace)
    assert json.loads(path.read_text()) == trace
    assert trace["status"] == "completed"
    assert [e["step"] for e in trace["steps"]] == list(range(1, 8))
    assert trace["steps"][2]["result"] == "Build passed."


@pytest.mark.parametrize("turn", [call("absent"), call("read_file", path="missing"),
                                   call("shell", command="ls"), call("read_file", path=0)])
def test_rejection_continues(turn, policy, monkeypatch):
    monkeypatch.setattr("agentbox.runtime.approve", lambda *args: False)
    trace = run(task(turn, dict(text="next")), policy, MemorySandbox)
    assert trace["steps"][-2]["ok"] is False
    assert trace["steps"][-1]["output"] == "next"
    assert trace["status"] == "completed"


@pytest.mark.parametrize("turn", [call("shell", command="ls | cat"), call("shell", command="echo"),
                                   call("read_file", path="../file"), call("write_file", path="/file", content="")])
def test_policy_blocks(turn, policy):
    c = turn["tool_call"]
    assert decide(c["name"], c["args"], policy["tools"])[0] == "blocked"


def test_budget(policy):
    policy["budget"]["max_tool_calls"] = 1
    trace = run(task(call("absent"), call("absent"), dict(text="late")), policy, MemorySandbox)
    assert (trace["status"], trace["tool_calls"]) == ("budget_exceeded", 2)
    assert trace["steps"][-1]["result"] == "max_tool_calls"


def test_expired(policy):
    policy["budget"]["max_seconds"] = 1e-15
    assert run(task(dict(text="late")), policy, MemorySandbox)["status"] == "budget_exceeded"


def test_bad_turn(policy):
    assert run(task({"text": 3}), policy, MemorySandbox)["status"] == "error"


def test_malformed_policy():
    with pytest.raises(ValueError):
        load("tools: {}\ntools: {}")


def test_approval_before_file_access(policy, monkeypatch):
    policy["tools"]["require_approval"] = ["write_file"]
    monkeypatch.setattr("agentbox.runtime.approve", lambda *args: True)
    trace = run(task(call("write_file", path="file", content="approved")), policy, MemorySandbox)
    assert trace["steps"][1]["decision"] == "needs_approval"
    assert trace["steps"][2]["approved"]
    assert trace["steps"][3]["result"] == "approved"


def test_container_failure(policy):
    def unavailable(*args):
        raise RuntimeError("Docker unavailable")

    trace = run(task(), policy, unavailable)
    assert trace["status"] == "error"
    assert trace["reason"] == "Docker unavailable"
