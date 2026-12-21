# Repository Guidelines

## Project structure

AgentBox is currently in the planning stage. Read [the implementation blueprint](AgentBox_Part_A_and_B_Implementation_Plan.md) for the runtime contract and acceptance criteria. Its proposed layout places Python modules in `src/agentbox/`, unit and integration tests in `tests/`, and Part B fixtures in `redteam/`. Develop the Part A runtime and trace format first so later checks can rely on stable output.

## Development commands

The blueprint targets Ubuntu 24.04 with Docker installed and recommends Python 3.12 or newer. The following commands describe the intended workflow once the corresponding files exist.

- Run `./setup.sh` on a fresh target machine to verify noninteractive setup.
- Run `./agentbox run --task task.json --policy policy.yaml --out trace.json` with a task and policy fixture. Inspect the resulting trace for the sequence of calls and their outcomes.
- Run `python -m pytest tests/` from the repository root for the planned unit and integration suite.

## Coding style and tests

Use four spaces for Python indentation and descriptive snake_case names for functions and modules. Name pytest files `test_*.py` and test functions after observable behavior, such as `test_tool_failure_is_recorded_in_trace`. Cover policy decisions and budget limits with unit tests. Exercise the CLI in integration tests and verify that three concurrent runs use separate workspaces.

## Commits and pull requests

This workspace has no Git history to establish a commit convention. Use short imperative subjects, such as `Record tool failures in traces`. In a pull request, identify the blueprint requirement addressed, list the commands run, and include a short trace excerpt when runtime behavior changes.