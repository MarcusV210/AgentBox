# AgentBox

AgentBox replays a JSON task in an isolated Linux workspace. On Ubuntu 24.04 install Docker Engine, Python 3 and python3-venv, and give the invoking user access to the local Docker daemon. Setup needs network access to build the image and install Python dependencies.

```sh
chmod +x setup.sh agentbox
./setup.sh
./agentbox run --task task.json --policy policy.yaml --out trace.json
.venv/bin/python -m pytest
AGENTBOX_INTEGRATION=1 .venv/bin/python -m pytest tests/integration
```

The sample seeds notes.txt, reads it and writes summary.md. Each invocation gets a fresh workspace that is discarded after the run. Use the trace to review tool results. For three concurrent jobs, call `agentbox.orchestrator.run_many(tasks, policy)` with three validated task objects and a loaded policy. It returns independent traces in input order.

Edit `policy.yaml` to select permitted tools and exact executable names. Shell accepts a single command with quoted arguments. The parser rejects shell metacharacters even inside quotes. Approval requires typing `yes` at a Linux terminal before the deadline. Every requested call consumes budget, including denied calls.

Trace steps have consecutive numbers. For example, a text turn produces `{"step": 1, "type": "llm", "output": "Starting"}`. Calls produce a tool request, policy decision and result. A completed script can contain failed tools. Terminal budget exhaustion, interruption and runtime errors produce a nonzero CLI exit code.
