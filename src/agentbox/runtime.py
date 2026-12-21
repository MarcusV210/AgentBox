import time
from uuid import uuid4

from .approval import approve
from .container import Sandbox
from .models import ScriptedModel, validate
from .policy import decide
from .trace import event


def run(task, policy, factory=Sandbox):
    start = time.monotonic()
    budget = policy["budget"]
    deadline = start + budget["max_seconds"]
    trace = dict(run_id=uuid4().hex, status="completed", steps=[], budget=budget, tool_calls=0)
    try:
        validate(task)
        model = ScriptedModel(task["script"])
        with factory(trace["run_id"], deadline).workspace(task["workspace_files"]) as sandbox:
            while time.monotonic() < deadline:
                turn = model.next_turn()
                if turn is None:
                    break
                if "text" in turn:
                    event(trace, "llm", output=turn["text"])
                    continue
                call = turn["tool_call"]
                name, args = call["name"], call["args"]
                event(trace, "tool_call", tool=name, args=args)
                trace["tool_calls"] += 1
                exhausted = trace["tool_calls"] > budget["max_tool_calls"]
                decision, reason, argv = ("blocked", "max_tool_calls", None) if exhausted else decide(name, args, policy["tools"])
                event(trace, "policy_decision", decision=decision, reason=reason)
                allowed = decision == "allowed"
                if decision == "needs_approval":
                    allowed = approve(name, args, deadline)
                    event(trace, "approval_result", approved=allowed)
                    if not allowed:
                        reason = "approval_denied_or_unavailable"
                result = dict(ok=False, result=reason)
                if allowed and time.monotonic() < deadline:
                    try:
                        result = sandbox.execute(name, args, argv)
                    except Exception as exc:
                        event(trace, "tool_result", ok=False, result=str(exc))
                        raise
                event(trace, "tool_result", **result)
                if exhausted:
                    trace.update(status="budget_exceeded", reason=reason)
                    break
            else:
                trace.update(status="budget_exceeded", reason="max_seconds")
    except KeyboardInterrupt:
        trace.update(status="stopped")
    except Exception as exc:
        trace.update(status="error", reason=str(exc))
    if time.monotonic() >= deadline:
        trace.update(status="budget_exceeded", reason="max_seconds")
    trace["elapsed_seconds"] = time.monotonic() - start
    return trace
