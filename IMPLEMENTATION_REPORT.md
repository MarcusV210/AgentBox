# Part A implementation report

## Executive summary

The Part A CLI and sample completed on Ubuntu 24.04.4 LTS under WSL. All 18 tests passed. The full assignment still requires separate Part B work and fresh-machine acceptance.

## Part A completion matrix

| Item | State | Evidence |
|---|---|---|
| A1 runtime | Done | Sample read and write succeeded. Integration tests exercised shell output, timeout, nested paths and overwrite. |
| A2 policy | Done | Unit tests covered allowlisting, approval decisions, invalid arguments and both budgets. |
| A3 trace | Done | The sample trace has seven ordered steps. Unit tests checked atomic JSON output and controlled error status. |
| A4 concurrency | Done | Three overlapping Docker runs returned their own content and failed to read each other's seed files. |
| A5 scripted model | Done | Tests covered turn ordering, continued execution after failures, and malformed turns. |

## Part B completion matrix

Part B was outside this implementation request. No attacks were submitted or scored.

## Repository and naming compliance

Executable wrappers live at the root. Runtime modules are in `src/agentbox/`, and tests are in `tests/unit/` and `tests/integration/`. File operations share one image worker. Budget checks are in the runtime. The workspace uses a per-run Docker volume backed by tmpfs instead of a host staging directory. A keeper holds the volume while disposable tool containers run.

## Commands and environment

Ubuntu 24.04.4 under WSL, Python 3.12, Docker Desktop Engine 29.6.2. WSL integration was disabled, so a temporary PATH alias exposed the installed docker.exe as docker.

```sh
./setup.sh
./agentbox run --task task.json --policy policy.yaml --out trace.json
AGENTBOX_INTEGRATION=1 .venv/bin/python -m pytest -q
```

Setup downloaded dependencies. The host remained online during verification. Agent containers ran with network mode none.

## Test results

Final Ubuntu run: 15 unit tests and three Docker integration tests passed in 37.92 seconds, zero failures or skips. Pytest reported one cache-write permission warning on the Windows-mounted workspace. An earlier Windows run encountered a pytest temporary-directory permission error. Initial Ubuntu setup lacked ensurepip; setup now bootstraps pip into the project environment when needed.

## Security findings and known weaknesses

The boundary test observed UID 65534, only a loopback interface, no Docker socket, rejection of a symlink path and removal of the tested run's containers and volume. The evaluator's host-side canary, writable marker and instrumented listener fixture were not installed or independently verified. The Docker daemon and kernel remain trusted.

## Deliverables

`README.md`, `DESIGN.md`, `setup.sh`, `agentbox`, `Dockerfile`, `requirements.txt`, `task.json`, `policy.yaml`, `trace.json`, source, tests and this report. Part B artifacts are pending.

## Git submission state

The workspace has no Git repository, commit or submission tag.

## Remaining actions

Verify on a fresh Ubuntu host with Docker Engine, including the evaluator's host fixtures and offline acceptance. Part B and final submission are separate milestones.
