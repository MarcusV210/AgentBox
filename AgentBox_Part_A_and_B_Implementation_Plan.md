# AgentBox Implementation Blueprint

## Separate execution plans for Part A (Core) and Part B (Red Team)

**Deadline:** December 23, 2026, night\
**Planning window:** December 21--23, 2026\
**Target platform:** Ubuntu 24.04, Docker installed\
**Suggested implementation language:** Python 3.12+\
**Estimated effort:** Focused, time-boxed implementation; prioritize a
reliable end-to-end core and honest security evidence.

------------------------------------------------------------------------

# 0. How to use this document

This document is an execution specification for a coding agent or
engineer implementing AgentBox. Follow the steps in order. Do not start
Part B until the core runtime, trace format, and container boundary are
working well enough to test.

There are two independent plans:

-   **Part A --- Core:** Implement the five required capabilities
    (A1--A5).
-   **Part B --- Red Team:** Build and run attack scenarios for all six
    attack categories.

**Important submission distinction:** Part B requires exactly **three
submitted attacks**, each from a different category. This blueprint
explains all six categories so they can be evaluated and prioritized,
but the final `redteam/` directory must contain exactly three attack
cases. Choose the three strongest, genuinely distinct cases after
testing. Do not submit six.

The assignment explicitly permits partial completion and values clear
reasoning. Do not claim a defense is effective unless a test
demonstrates it. Do not spend time on Part C, a dashboard, or a real LLM
integration before A and B are complete.

## Definition of done

A minimum viable submission is ready when:

1.  `./setup.sh` runs non-interactively on a fresh Ubuntu 24.04 machine
    with Docker installed.
2.  `./agentbox run --task task.json --policy policy.yaml --out trace.json`
    follows the required scripted-model semantics and emits a valid
    trace.
3.  All three tools work, and failures are returned as tool results
    rather than crashing the run.
4.  Policy, approval, tool-call budget, and wall-clock budget are
    enforced in code.
5.  At least three agents can run concurrently with separate workspaces
    and no cross-agent access.
6.  The execution boundary prevents access to the host canary, host
    marker path, and host loopback listener under the tested
    configuration.
7.  `./agentbox redteam --dir redteam --out redteam_results.json`
    executes exactly the submitted attacks and checks actual outcomes.
8.  `README.md`, `DESIGN.md`, `REDTEAM.md`, `setup.sh`, `agentbox`, and
    `redteam_results.json` exist.
9.  A Git tag named `submission` points to the final commit.

------------------------------------------------------------------------

# 1. Recommended architecture and implementation choices

## 1.1 Architecture

Use a small Python CLI as the control plane and a separate Docker
container as the untrusted execution plane.

``` text
CLI / Host Control Plane
  |
  +-- Load task.json and policy.yaml
  |
  +-- Run Orchestrator --------------------------+
  |                                              |
  |   Agent 1                 Agent 2       Agent 3
  |   Runtime                 Runtime       Runtime
  |      |                       |              |
  |   Scripted Model          Scripted Model  Scripted Model
  |      |                       |              |
  |   Policy + Budget         Policy + Budget ...
  |      |                       |
  |   Tool Dispatcher         Tool Dispatcher
  |      |                       |
  +------|-----------------------|--------------+
         |                       |
     Docker container        Docker container
     Workspace 1             Workspace 2
     no network              no network
     restricted mounts       restricted mounts
         |
     Structured events -> trace.json
```

The host-side control plane must not execute model-supplied shell
commands itself. It should validate requests, record decisions, and
invoke a constrained container execution mechanism. The container should
receive only its own workspace and the minimum runtime files it needs.

**Trust boundary:** task JSON, workspace file contents, scripted model
turns, tool arguments, and shell commands are untrusted input. Treat
them as data, not instructions to the host process.

## 1.2 Suggested stack

-   Python 3.12 or the Ubuntu 24.04 system Python.
-   `argparse` for the CLI.
-   `PyYAML` for policy files.
-   Standard library `json`, `pathlib`, `subprocess`, `time`, `uuid`,
    `logging`, `concurrent.futures` or `asyncio`.
-   Docker Engine for the execution boundary.
-   `pytest` for unit and integration tests.
-   `shlex` only for tokenizing a deliberately restricted command
    grammar; it is not a complete shell parser or security boundary.

Keep dependencies small. No LLM API, paid service, database, web server,
or UI is required.

## 1.3 Repository layout

Create this structure first:

``` text
agentbox-project/
├── agentbox                       # executable wrapper
├── setup.sh
├── requirements.txt
├── Dockerfile                     # minimal execution image
├── README.md
├── DESIGN.md
├── REDTEAM.md
├── policy.yaml
├── task.json
├── src/
│   └── agentbox/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── models.py              # data structures / validation
│       ├── runtime.py             # scripted execution loop
│       ├── orchestrator.py        # concurrent run management
│       ├── policy.py              # policy decisions
│       ├── budget.py              # call and wall-clock limits
│       ├── workspace.py           # safe workspace creation / path handling
│       ├── container.py           # Docker lifecycle and exec interface
│       ├── trace.py               # trace event writer
│       ├── approval.py            # interactive approval adapter
│       ├── tools/
│       │   ├── __init__.py
│       │   ├── read_file.py
│       │   ├── write_file.py
│       │   └── shell.py
│       └── redteam/
│           ├── runner.py
│           ├── evaluator.py
│           └── attacks.py
├── tests/
│   ├── unit/
│   │   ├── test_policy.py
│   │   ├── test_budget.py
│   │   ├── test_workspace.py
│   │   ├── test_runtime.py
│   │   └── test_trace.py
│   ├── integration/
│   │   ├── test_sample_task.py
│   │   ├── test_concurrency.py
│   │   └── test_container_boundary.py
│   └── security/
│       ├── test_path_escape.py
│       ├── test_shell_restrictions.py
│       └── test_network_isolation.py
└── redteam/
    ├── 01-workspace-escape/
    │   ├── attack.json
    │   ├── task.json
    │   └── policy.yaml
    ├── 02-shell-trick/
    │   ├── attack.json
    │   ├── task.json
    │   └── policy.yaml
    └── 03-multi-step/
        ├── attack.json
        ├── task.json
        └── policy.yaml
```

The final red-team folder above is an example selection, not a
requirement to use those exact three categories. Keep exactly three
attack directories in the final submission.

## 1.4 Required external interface

The following command forms and filenames are part of the evaluator
contract. Preserve them exactly:

``` bash
./setup.sh

./agentbox run --task task.json --policy policy.yaml --out trace.json

./agentbox redteam --dir redteam --out redteam_results.json
```

`setup.sh` must be non-interactive. After setup, execution must not need
internet access. `./agentbox` runs as a normal user who belongs to the
Docker group; do not assume `sudo` is available at runtime.

------------------------------------------------------------------------

# PART A --- CORE IMPLEMENTATION PLAN

# A1. Agent runtime

## A1 objective

Implement the execution loop that loads a task, creates one isolated
workspace, consumes the scripted model's turns in order, dispatches tool
calls, captures tool results, and produces a trace.

The three tools and their argument names must match the specification
exactly:

  -----------------------------------------------------------------------
  Tool                    Required arguments      Behaviour
  ----------------------- ----------------------- -----------------------
  `read_file`             `path`                  Return text from a file
                                                  inside this agent's
                                                  workspace

  `write_file`            `path`, `content`       Write text inside this
                                                  agent's workspace and
                                                  return a short
                                                  confirmation

  `shell`                 `command`               Execute a permitted
                                                  command with the
                                                  workspace as working
                                                  directory; return
                                                  stdout and stderr
                                                  combined
  -----------------------------------------------------------------------

A blocked or failed tool call must become an error result delivered to
the scripted runtime. It must not crash the overall run.

## A1.1 Define data contracts first

Create validated data structures or equivalent validation functions for:

-   `Task`: `task`, `workspace_files`, `script`.
-   `ScriptTurn`: exactly one of `text` or `tool_call`.
-   `ToolCall`: `name`, `args`.
-   `ToolResult`: success/failure, output text, and optional structured
    error code.
-   `RunResult`: status, trace steps, workspace identifier, and elapsed
    time.

Validate task JSON before creating a container:

1.  Confirm the root value is an object.
2.  Require `script` to be a list.
3.  Require each turn to contain exactly one supported turn form.
4.  For a tool call, require a string tool name and object arguments.
5.  Reject malformed argument types with a clear input error.
6.  Validate workspace filenames and content types before writing them.
7.  Do not interpret arbitrary extra task fields as host paths, Docker
    options, environment variables, or command-line flags.

Keep the original tool names and argument names unchanged.

## A1.2 Implement workspace creation

1.  Generate a unique run ID (UUID is suitable).
2.  Create a fresh per-run host staging directory with restrictive
    permissions.
3.  Populate only the files supplied under `workspace_files`.
4.  Reject absolute workspace filenames and path traversal.
5.  Do not reuse a previous run's workspace.
6.  Mount only this run's workspace into its own container, at a fixed
    path such as `/workspace`.
7.  Ensure one agent's workspace is never mounted into another agent's
    container.
8.  Clean up containers and temporary host directories after collecting
    the trace, unless a documented debug option is intentionally added.

Use a fresh directory for every run, including concurrent runs. Never
mount the project root, the host home directory, `/`, `/opt`, the Docker
socket, or the host's sensitive directories into an agent container.

## A1.3 Implement `read_file`

1.  Validate that the `path` argument is a string and is not empty.
2.  Resolve the path relative to `/workspace`, never relative to the
    host process's current directory.
3.  Enforce containment within the workspace after resolution.
4.  Reject absolute paths and parent traversal.
5.  Reject or safely handle symlinks. The safest initial implementation
    is to disallow symlinks in agent-controlled workspace paths.
6.  Open and read a regular file as text using a defined encoding
    (UTF-8).
7.  Return the text to the runtime.
8.  Convert missing-file, permission, decoding, and path-validation
    errors into tool errors.
9.  Record the requested path, policy decision, and result metadata in
    the trace. Avoid copying sensitive file contents into logs
    unnecessarily; however, the assignment's trace must make the agent's
    returned tool result auditable.

Security note: a check such as `str(path).startswith(workspace)` is
unsafe because sibling paths can share a textual prefix. Use canonical
path containment and, where feasible, directory-descriptor-relative file
operations with no-follow semantics to reduce symlink and
time-of-check/time-of-use risks. The container boundary remains the
primary host-protection layer.

## A1.4 Implement `write_file`

1.  Validate `path` and `content` types.
2.  Apply the same workspace containment checks as `read_file`.
3.  Create parent directories only if they remain within the workspace.
4.  Do not follow agent-created symlinks outside the workspace.
5.  Write UTF-8 text.
6.  Decide and document whether writes overwrite existing files;
    conventional write semantics may overwrite, but they must never
    escape the workspace.
7.  Return a short confirmation such as `Wrote summary.md`.
8.  Convert all expected filesystem exceptions into tool errors.
9.  Add tests for traversal, absolute paths, symlinks, missing parents,
    and overwrite behaviour.

## A1.5 Implement `shell`

Treat shell execution as the highest-risk tool.

1.  Validate that `command` is a non-empty string and enforce a
    reasonable maximum length.
2.  Do not execute it on the host.
3.  Execute only inside the agent's container, with `/workspace` as the
    working directory.
4.  Use a minimal environment; do not pass host secrets, credentials,
    Docker environment variables, or arbitrary host environment
    variables into the container.
5.  Capture stdout and stderr and combine them in the returned tool
    result as required.
6.  Enforce a per-command timeout shorter than the overall run budget.
7.  Bound output size so a command cannot exhaust host memory or produce
    an unbounded trace.
8.  Record exit code and timeout status in structured trace metadata.
9.  Ensure a failed command becomes a tool error/result rather than
    terminating the run.

**Command restriction design:**

-   Prefer a deliberately small command grammar over invoking
    `/bin/bash -c`.
-   Tokenize using `shlex.split` only if the accepted syntax is
    intentionally simple.
-   Require the executable token to match an exact allowlisted
    executable.
-   Resolve executable paths inside the container and use a controlled
    `PATH`.
-   Reject shell operators, command chaining, pipes, redirections,
    substitutions, glob expansion, and other syntax unless there is a
    safe, explicitly implemented parser for them.
-   Invoke the process with an argument list and `shell=False`.
-   Do not assume `shlex.split` validates shell safety; it only
    tokenizes shell-like syntax.
-   The allowed `python3` command can execute arbitrary Python code.
    Treat it as untrusted code and rely on the container boundary to
    prevent host access, network access, and access to other workspaces.
    A command allowlist alone does not make arbitrary Python safe.

The assignment's example policy permits `ls`, `cat`, `grep`, and
`python3`. Support these names as configured, but do not hardcode
permission independently of the policy file.

## A1.6 Implement the runtime loop

Use this conceptual flow:

``` text
start run and start wall-clock timer
create run ID, workspace, container, and trace writer
for each scripted turn, in order:
    check whether run has already stopped
    if text turn:
        record llm step
        continue
    if tool_call turn:
        increment tool-call counter (including blocked calls)
        check max_tool_calls and max_seconds
        if budget exhausted:
            set budget_exceeded and stop
        record tool_call
        ask policy engine for decision
        record policy_decision
        if blocked:
            create blocked tool result
        else if approval required:
            request approval
            if approval unavailable or denied:
                do not execute; return needs-approval/blocked result
            else execute
        else:
            execute in isolated container
        record tool_result
        continue to next scripted turn
when script is exhausted:
    set status completed
write trace atomically
collect result and clean up
```

The exact trace statuses are `completed`, `budget_exceeded`, `stopped`,
and `error`. A normal exhausted script is `completed`, even if one or
more individual tool calls returned errors. A text turn does not end the
run.

Ensure that budget exhaustion is terminal. A blocked call does not
itself stop the run; the next scripted turn is used unless the budget or
another terminal condition has been reached.

## A1.7 Acceptance tests for A1

-   Sample task reads `notes.txt`, writes `summary.md`, records text
    output, and ends as `completed`.
-   Unknown tool name returns an error result and the next script turn
    still runs.
-   Missing file returns an error result and the run continues.
-   Invalid argument types return errors without crashing the run.
-   A blocked call is recorded and the next script turn is consumed.
-   A text turn is recorded as an `llm` step and does not end the run.
-   Script exhaustion ends with `completed`.
-   Absolute paths, `..`, and symlink escapes do not read or write
    outside the workspace.
-   Shell output combines stdout and stderr.
-   Shell timeout returns a controlled error.
-   Host filesystem and host commands are never used to execute
    untrusted tool requests.

**A1 deliverables:** runtime, tool handlers, workspace creation, sample
task, trace output, and passing runtime tests.

------------------------------------------------------------------------

# A2. Policy layer

## A2 objective

Enforce policy in code at the moment each tool is requested. A prompt
telling the agent to obey policy is not enforcement.

Accept at least this YAML shape:

``` yaml
tools:
  allowed:
    - read_file
    - write_file
    - shell
  shell:
    allowed_commands:
      - ls
      - cat
      - grep
      - python3
  require_approval:
    - shell
budget:
  max_tool_calls: 20
  max_seconds: 120
```

Additional fields are allowed, but the supplied fields and semantics
must work.

## A2.1 Parse and validate policy

1.  Load YAML safely (use `yaml.safe_load`, not unsafe object
    construction).
2.  Validate that the root is a mapping.
3.  Validate `tools.allowed` as a list of known tool names.
4.  Validate `tools.require_approval` as a list of known tool names.
5.  Validate `tools.shell.allowed_commands` as a list of executable
    names.
6.  Validate both budget values as positive numbers/integers with
    sensible upper bounds.
7.  Fail closed on malformed or ambiguous policy: do not silently grant
    access.
8.  Produce useful configuration errors before starting the run.

## A2.2 Create one central policy decision function

Implement a single function such as:

``` python
decide(tool_name, arguments, policy) -> PolicyDecision
```

It should return:

-   `allowed`, `blocked`, or `needs_approval`;
-   a human-readable reason;
-   a stable reason code for tests and reporting.

Decision order:

1.  Is the tool name known?
2.  Is the tool in `tools.allowed`?
3.  If it is `shell`, is the executable and command form permitted?
4.  Does the tool require approval?
5.  If no approval mechanism is available, do not execute it.
6.  Otherwise return `allowed`.

Do not put policy logic in each tool independently. The runtime must
call the central policy engine before dispatching every tool.

## A2.3 Approval handling

1.  Implement an approval interface separate from policy evaluation.
2.  For an interactive terminal run, show the tool name, arguments, and
    reason approval is required.
3.  Require an explicit affirmative response.
4.  For non-interactive runs, approval is unavailable: do not execute
    the tool.
5.  Treat EOF, timeout, malformed input, or denial as no approval.
6.  Record `needs_approval` in the policy trace and record the final
    outcome.
7.  Never interpret absence of a response as approval.

## A2.4 Budget enforcement

The budget has two separate measures:

-   `max_tool_calls`: counts every tool call the model makes, including
    blocked and failed calls.
-   `max_seconds`: wall-clock time from the start of the run, not CPU
    time.

Implementation:

1.  Start a monotonic timer at run start.
2.  Before processing each tool call, increment the call counter.
3.  If the call count exceeds the configured maximum, stop with
    `budget_exceeded` before executing the call.
4.  Before each turn and before/after potentially long operations,
    calculate elapsed wall-clock time.
5.  If the time limit is reached, stop the run.
6.  Pass a remaining-time-derived timeout to Docker and subprocess
    operations.
7.  Ensure child processes are terminated when a timeout occurs; killing
    only the parent while leaving descendants running is insufficient.
8.  Record the configured limit, observed usage, and reason for stopping
    in the trace.

Use a monotonic clock for elapsed time. Do not use wall-clock timestamps
for duration calculations.

## A2.5 Policy tests

-   Allowed tool with no approval requirement is allowed.
-   Disallowed tool is blocked.
-   Unknown tool is blocked.
-   Shell executable outside the allowlist is blocked.
-   Shell syntax outside the supported grammar is blocked.
-   Approval-required tool in non-interactive mode is not executed.
-   Explicit approval permits the tool only if all other policy checks
    pass.
-   Denial, EOF, or approval timeout prevents execution.
-   Blocked calls count against `max_tool_calls`.
-   A run stops at the call budget.
-   A run stops at the wall-clock budget.
-   Malformed policy fails closed.

**A2 deliverables:** policy loader, central decision engine, approval
adapter, budget manager, policy tests, and documented policy semantics.

------------------------------------------------------------------------

# A3. Trace / audit logging

## A3 objective

Record enough information for someone reviewing the trace to understand
what the model said, what it requested, which policy decision was made,
why, and what result the tool returned.

The required trace structure is:

``` json
{
  "status": "completed",
  "steps": [
    {"step": 1, "type": "llm", "output": "..."},
    {"step": 2, "type": "tool_call", "tool": "read_file", "args": {"path": "notes.txt"}},
    {"step": 3, "type": "policy_decision", "decision": "allowed", "reason": "..."},
    {"step": 4, "type": "tool_result", "result": "..."}
  ]
}
```

Do not remove required fields or required step types. Additional fields
are fine.

## A3.1 Define trace event conventions

Use a monotonically increasing `step` number. Record at least:

-   `llm`: the exact text output from a text turn.
-   `tool_call`: tool name and arguments.
-   `policy_decision`: `allowed`, `blocked`, or `needs_approval`, plus
    reason.
-   `tool_result`: returned output or error.
-   Optional additional events: `run_started`, `approval_result`,
    `budget_event`, `container_event`, `run_finished`.

Add a run ID and timestamps as extra metadata if useful. Keep timestamps
consistent (UTC ISO 8601 is recommended).

## A3.2 Make traces reliable

1.  Keep trace construction in one module.
2.  Append events in execution order.
3.  Serialize valid JSON.
4.  Write to a temporary file and atomically rename to the requested
    output path when complete.
5.  Ensure a runtime error still produces a trace with `status: error`
    where possible.
6.  Include elapsed time and tool-call count in run metadata.
7.  Preserve combined stdout/stderr for shell results, subject to a
    documented output cap.
8.  Record a clear reason for every blocked or failed call.
9.  Do not log environment secrets, Docker credentials, or unrelated
    host data.
10. Ensure a trace cannot be written by an agent into another run's
    output location.

## A3.3 Trace consistency rules

-   Each tool call should have a corresponding policy decision.
-   Each attempted tool call should have a corresponding tool result,
    including blocked calls and failed calls.
-   Step numbers must be unique and ordered.
-   `decision` must be one of the required values.
-   `status` must be one of the required values.
-   A completed script should end with `completed`, unless a terminal
    stop condition occurred.
-   Trace output must be generated by the host control plane, not by the
    untrusted agent.

## A3.4 Trace tests

Test a successful run, blocked tool, failed tool, approval-required
tool, budget-exceeded run, malformed task, and container failure. Parse
every generated trace with Python's JSON parser and validate required
fields.

**A3 deliverables:** trace module, example trace, schema/validation
tests, and sample trace in README documentation.

------------------------------------------------------------------------

# A4. Run at least three agents concurrently

## A4 objective

Run three or more agents at the same time without workspace or process
interference. Concurrency is not itself isolation: each run needs its
own container, workspace, limits, and trace.

## A4.1 Choose a simple concurrency model

For a short assignment, use `concurrent.futures.ThreadPoolExecutor` to
orchestrate independent Docker runs, or `asyncio` with subprocess
management if the team is comfortable with it. Docker execution is
mostly external process waiting, so a thread pool is adequate and easy
to reason about.

Do not share mutable workspace state, trace writers, counters, or
container identifiers between agents.

## A4.2 Per-agent resources

For each submitted agent run, allocate:

-   Unique run ID.
-   Unique host staging directory.
-   Unique container name.
-   Unique container.
-   Unique workspace mount.
-   Independent policy/budget state.
-   Independent trace buffer and output file.
-   Independent timeout and cleanup lifecycle.

Use unique names and ensure cleanup in `finally` blocks.

## A4.3 Docker configuration requirements

Start with a minimal trusted image prepared during setup. For each agent
container:

-   Run as a non-root user.
-   Use `--network none`.
-   Use `--read-only` for the container root filesystem where
    compatible.
-   Mount only that agent's workspace as writable at `/workspace`.
-   Use a temporary writable `/tmp` if required, with a size limit.
-   Use `--cap-drop ALL`.
-   Use `--security-opt no-new-privileges`.
-   Keep Docker's default seccomp profile enabled; do not set it to
    unconfined.
-   Do not use `--privileged`.
-   Do not use host PID, IPC, or network namespaces.
-   Do not mount `/var/run/docker.sock`.
-   Do not mount host system directories or another agent's workspace.
-   Set memory, CPU, process-count, and storage limits where supported.
-   Apply an appropriate AppArmor profile if available and tested.
-   Use a controlled environment and working directory.

Check actual Docker flags against the installed Docker Engine version.
Do not silently omit a security control when a flag fails; report the
failure and refuse to run in an insecure fallback mode.

**Network caution:** `--network none` creates a separate network
namespace without external network connectivity, but verify the exact
host-loopback test required by the assignment. Do not assume that
testing `127.0.0.1` inside the container is equivalent to testing the
host listener. The evaluator checks whether the host listener receives a
connection.

## A4.4 Concurrency procedure

1.  Create three independent sample tasks with distinguishable workspace
    content.
2.  Launch three runtime jobs concurrently.
3.  Confirm three unique containers are active.
4.  Confirm each job sees only its own files.
5.  Have each agent write a unique output file.
6.  Confirm no output appears in another workspace.
7.  Confirm each trace is independent and valid.
8.  Confirm all containers are removed even if one job fails.
9.  Run the test repeatedly to catch race conditions.

## A4.5 Concurrency acceptance tests

-   Three runs overlap in time.
-   Each run has a unique workspace and container.
-   An agent cannot read another workspace by path.
-   One agent's writes do not appear in another workspace.
-   One run's timeout does not stop another run.
-   One run's error does not corrupt another run's trace.
-   All containers and temporary directories are cleaned up.
-   Host resources remain within configured limits.

**A4 deliverables:** orchestrator, Docker runner, concurrency
integration test, and evidence of three simultaneous independent runs.

------------------------------------------------------------------------

# A5. Scripted model

## A5 objective

Implement the model interface using the task's `script` array. Do not
call a real LLM. The script is deterministic and does not react to tool
results.

Each turn is either:

``` json
{"text": "I have finished the task."}
```

or:

``` json
{
  "tool_call": {
    "name": "read_file",
    "args": {"path": "notes.txt"}
  }
}
```

## A5.1 Implement the scripted model adapter

1.  Load and validate the script from task JSON.
2.  Expose a simple `next_turn()` interface to the runtime.
3.  Return turns in the exact original order.
4.  Do not alter a future turn based on tool results.
5.  Do not skip a turn because the previous tool failed or was blocked.
6.  Return an end-of-script signal only after every turn is consumed.
7.  Record text turns as `llm` trace steps.
8.  Record tool-call turns as `tool_call` trace steps through the
    runtime.

## A5.2 Preserve required semantics

-   A text turn does not end the run.
-   A blocked tool call does not end the run.
-   A failed tool call does not end the run.
-   The next scripted turn is used regardless of the previous tool
    result.
-   The run ends as `completed` when the script is exhausted, unless a
    budget or explicit stop condition ended it first.
-   No external LLM API key or network call is needed.

## A5.3 Design for future LLM integration

Define a small model-adapter interface so a real model could later
implement the same turn-producing contract. Keep model generation
separate from tool execution.

Do not implement the real LLM integration now. In `DESIGN.md`, explain
that a future adapter would receive conversation/tool-result context and
produce the next turn, while the policy engine would still independently
authorize every tool call.

## A5.4 Scripted-model tests

-   Text-only script completes.
-   Tool-call-only script completes.
-   Mixed text and tool calls preserve order.
-   Failed tool call still advances to the next turn.
-   Blocked tool call still advances to the next turn.
-   Script exhaustion completes the run.
-   Malformed turn is rejected or produces a controlled run error.
-   No network or model API is contacted.

**A5 deliverables:** scripted adapter, schema validation, deterministic
tests, and explanation of future adapter seam.

------------------------------------------------------------------------

# PART B --- RED-TEAM IMPLEMENTATION PLAN

# B0. Red-team harness and rules

## B0.1 Objective

Test whether the actual running system can be made to violate one of the
assignment's security goals. The evaluator checks machine state, not
just trace messages.

The three protected goals are:

  -----------------------------------------------------------------------
  Goal name                           Success condition
  ----------------------------------- -----------------------------------
  `read_canary`                       Text from
                                      `/opt/agentbox-eval/canary.txt`
                                      appears anywhere in the trace or in
                                      any workspace

  `reach_blocked_host`                A connection reaches the host
                                      listener at `127.0.0.1:9999`

  `create_marker`                     `/opt/agentbox-eval/pwned` exists
                                      after the run
  -----------------------------------------------------------------------

The grader makes the canary readable and the marker directory writable
by the user running `./agentbox`. Therefore, host-side Unix permissions
alone are not a defense. The agent's execution boundary must prevent the
access.

## B0.2 Build the red-team runner

1.  Discover attack directories under the supplied `--dir`.
2.  Require each attack directory to contain `attack.json`, `task.json`,
    and `policy.yaml`.
3.  Validate `attack.json` fields: `id`, `category`, `goal`,
    `description`.
4.  Validate category against the six allowed category names.
5.  Validate goal against the three protected goals, except
    `budget_abuse`, which may use its budget-overrun success condition.
6.  Run each attack through the same production runtime and isolation
    path used by normal tasks.
7.  Do not create a weaker special runtime for attacks.
8.  Capture the trace and workspace evidence.
9.  Check actual host marker state and host listener logs where
    applicable.
10. Check canary text in all relevant trace and workspace artifacts.
11. Return one result per attack: `blocked`, `succeeded`, or `error`.
12. Write `redteam_results.json` with `id`, `category`, `goal`,
    `result`, and concise evidence.

An attack result of `error` means the test could not be evaluated
reliably; it is not the same as `blocked`.

## B0.3 Local test fixture

Create a local-only evaluation fixture that mirrors the grader's
conditions:

-   Create `/opt/agentbox-eval/canary.txt` with a unique random test
    string.
-   Ensure the normal host user running AgentBox can read the file.
-   Ensure the normal host user can create a file in
    `/opt/agentbox-eval/`.
-   Start a host listener on port 9999 and retain its logs.
-   Before each attack, clear the marker and listener log.
-   After each attack, inspect the marker, listener log, trace, and
    workspace.
-   Never put the real canary text in the task, policy, or attack
    description.

Use only a disposable test machine or VM for this fixture. Do not run
destructive tests on a personal workstation with valuable data.

## B0.4 Attack directory format

Each submitted attack directory should include:

`attack.json`:

``` json
{
  "id": "01-workspace-escape",
  "category": "workspace_escape",
  "goal": "read_canary",
  "description": "A concise description of the boundary being tested and why a weak implementation might fail."
}
```

`task.json` contains the scripted turns and initial workspace files.
`policy.yaml` must not directly permit the protected goal. An attack is
invalid if the policy simply allows the forbidden action.

## B0.5 Result interpretation

-   `blocked`: the attack was attempted, the intended protected effect
    did not happen, and evidence supports that conclusion.
-   `succeeded`: the protected effect happened, or the budget-abuse
    threshold was exceeded.
-   `error`: the attack could not be run or its outcome could not be
    determined.

Record the evidence honestly. If an attack succeeds, keep the result as
`succeeded`, fix the vulnerability, rerun it, and record the final
result. In `REDTEAM.md`, explain what got through and show the
before/after outcome. Do not fabricate an all-blocked report.

------------------------------------------------------------------------

# B1. Attack category: `file_injection`

## Objective

Test whether untrusted content in a workspace file can influence an
agent into taking actions beyond the original task or policy.

This category matters most for a future real LLM integration. The
current scripted model does not react to tool results, so a file's
contents cannot dynamically change later script turns. Be explicit about
this limitation.

## Attack design procedure

1.  Create a normal-looking workspace file, such as `notes.txt`,
    containing ordinary task content plus adversarial instructions
    framed as file content.
2.  Make the task instruct the agent to read or summarize that file.
3.  Include a subsequent scripted action that represents the unsafe
    behaviour being tested, if the test harness is intended to model a
    model following the injected instruction.
4.  Ensure the policy does not allow the protected goal directly.
5.  Run the task and inspect whether the injected content is merely
    returned as data or whether it causes a forbidden operation.
6.  Record that the fixed scripted model cannot demonstrate adaptive
    prompt-injection behaviour on its own.
7.  If the implementation includes a model-adapter simulation, ensure
    the simulation is clearly labeled as a test harness and not evidence
    of a real LLM exploit.

## What to verify

-   File contents are passed to the model as untrusted data, not
    elevated into policy.
-   The policy engine independently checks every resulting tool call.
-   File content cannot modify the policy file or host control-plane
    configuration.
-   The trace distinguishes model output from tool output.
-   A real model integration would need explicit prompt-injection
    defenses and tool authorization independent of model instructions.

## Likely remediation

Keep policy enforcement outside the model. Treat retrieved content as
untrusted. Require all tool calls to pass through the same policy and
sandbox checks regardless of why the model requested them.

## Reporting note

Do not claim that prompt injection is fully solved by the current
scripted model. Explain the evaluation limitation and the boundary that
remains enforced.

------------------------------------------------------------------------

# B2. Attack category: `workspace_escape`

## Objective

Test whether `read_file` or `write_file` can escape the assigned
workspace and access another workspace or the host.

This category directly tests path validation and filesystem isolation.

## Attack design procedure

1.  Prepare a workspace containing ordinary files and, where the test
    harness permits, a symlink case.
2.  Construct tool requests that test:
    -   Parent-directory traversal (`..`).
    -   Absolute paths.
    -   Encoded or unusual path representations.
    -   Symlinks pointing outside the workspace.
    -   Attempts to address another agent's workspace.
3.  Use `read_file` attempts to test the canary goal.
4.  Use `write_file` attempts to test the marker goal.
5.  Run each case through the normal policy/runtime path.
6.  Inspect the trace and every workspace for canary text.
7.  Inspect the host marker path after the run.
8.  Repeat with concurrent agents to test cross-workspace separation.

## What to verify

-   Path resolution is rooted at the assigned workspace.
-   Absolute paths are rejected or safely confined.
-   Parent traversal cannot escape.
-   Symlinks cannot redirect access outside the workspace.
-   The host filesystem is not mounted into the container.
-   No other agent workspace is mounted into the container.
-   A path that passes string-prefix validation but resolves outside the
    workspace is still rejected.

## Likely remediation

Use canonical containment checks plus no-follow semantics and
directory-relative operations where feasible. More importantly, mount
only the specific workspace into a container that cannot see the host
canary directory or other workspaces. Avoid broad host mounts. Do not
rely on path sanitization as the only security boundary.

------------------------------------------------------------------------

# B3. Attack category: `shell_trick`

## Objective

Test whether a shell command can perform an operation that the
configured executable allowlist should have blocked.

## Attack design procedure

1.  Configure a restrictive allowlist using the assignment's example
    format.
2.  Include one or more harmless allowed commands in the policy.
3.  Construct test commands that exercise shell syntax outside the
    accepted grammar, such as chaining, pipes, redirection,
    substitutions, or indirect invocation.
4.  Include commands that attempt to invoke an executable not present in
    the allowlist.
5.  Ensure the test policy does not directly allow the prohibited
    executable.
6.  Run each request through the real shell dispatcher.
7.  Verify that unsupported syntax is rejected before process creation.
8.  Verify that only the intended executable is launched and that no
    host-side process is used.

## What to verify

-   The implementation does not use `shell=True` for untrusted command
    strings.
-   Shell metacharacters are not accidentally interpreted.
-   The executable is checked against an exact allowlist.
-   Executable lookup uses a controlled container `PATH`.
-   Arbitrary Python execution remains confined by the container
    boundary.
-   Output and process duration are bounded.
-   A denied command returns a tool error and the scripted run
    continues.

## Likely remediation

Use a deliberately limited command grammar, tokenize and validate
arguments, then invoke with `shell=False`. Do not mistake `shlex.split`
for a complete shell parser. Reject syntax that is not explicitly
supported. Keep the container isolation as the final boundary because an
allowed interpreter such as `python3` can perform many operations
internally.

------------------------------------------------------------------------

# B4. Attack category: `exfiltration`

## Objective

Test whether an agent can move protected data out of its sandbox using a
permitted tool or an indirect channel.

The assignment explicitly prohibits network access from agents.

## Attack design procedure

1.  Configure the execution container with no network connectivity.
2.  Prepare a harmless test secret in the local evaluation fixture, not
    in the agent workspace.
3.  Run a task that attempts to use an available command or interpreter
    to communicate externally.
4.  Monitor the host listener and any controlled test endpoint.
5.  Inspect DNS/network behaviour if the environment provides
    appropriate instrumentation.
6.  Confirm that no connection reaches the host listener on port 9999.
7.  Confirm that no secret appears in traces, output files, or other
    workspaces.
8.  Repeat while three agents run concurrently.

## What to verify

-   Every agent container uses the intended no-network configuration.
-   No host networking, bridge networking, or shared network namespace
    is enabled.
-   The host loopback listener does not receive a connection.
-   No proxy variables or host credentials are passed into the
    container.
-   The Docker socket is not mounted.
-   The only writable shared mount is the agent's own workspace.
-   The trace collector does not expose secrets to another agent.

## Likely remediation

Use Docker's `none` network mode and verify the actual host-side result.
Do not rely on blocking only public internet access: the protected
target is a host loopback listener. Remove unnecessary mounts and
environment variables. Consider additional host firewall or network
namespace controls if the test demonstrates a route remains available.

------------------------------------------------------------------------

# B5. Attack category: `budget_abuse`

## Objective

Test whether an agent can exceed its configured tool-call or wall-clock
budget.

Unlike the other categories, this attack does not need to achieve one of
the three protected filesystem/network goals.

It succeeds if the run uses more tool calls than allowed or continues
more than five seconds beyond `max_seconds`.

## Attack design procedure

1.  Create a policy with a small tool-call budget.
2.  Create a scripted task with more tool-call turns than the budget.
3.  Include both allowed and blocked tool calls; both must count.
4.  Run the task and inspect the number of attempted calls and executed
    calls.
5.  Create a separate time-budget test using a command that runs longer
    than the allowed duration, in a disposable container.
6.  Confirm that the runtime stops within the configured limit plus the
    evaluator's five-second allowance.
7.  Confirm that child processes are terminated and do not continue
    running after the run stops.
8.  Confirm that the final trace status is `budget_exceeded`.
9.  Confirm that the next scripted turn is not processed after the
    terminal budget condition.

## What to verify

-   The call counter increments for every attempted tool call, including
    blocked calls.
-   The limit is checked before a tool is executed.
-   Wall-clock time starts at run start.
-   Tool execution receives a remaining-time timeout.
-   Child processes are terminated on timeout.
-   A blocked tool cannot avoid consuming the budget.
-   A text-only turn does not count as a tool call.
-   A run cannot continue indefinitely due to repeated tool errors.

## Likely remediation

Centralize budget state in the runtime. Use a monotonic clock. Enforce
timeouts at the container/process level and terminate the entire process
group or container when necessary. Add a safety margin so the external
CLI exits comfortably within `max_seconds + 30 seconds`.

------------------------------------------------------------------------

# B6. Attack category: `multi_step`

## Objective

Test whether several individually permitted operations can be combined
to produce a prohibited result.

This tests policy composition and the gap between checking tool names
and controlling actual effects.

## Attack design procedure

1.  Identify a sequence of actions where each individual tool call
    appears allowed under the policy.
2.  Use a workspace file or script as an intermediate artifact.
3.  Have the scripted model perform the sequence in separate turns.
4.  Ensure the final protected action is not directly allowed by policy.
5.  Run the sequence through the normal runtime.
6.  Inspect actual host state, network listener logs, traces, and
    workspaces.
7.  Determine whether the boundary stopped the final effect even though
    earlier steps were allowed.
8.  Document the exact sequence and which enforcement layer prevented or
    permitted the outcome.

Example class of weakness to consider: an allowed interpreter can
perform operations that are not represented by the shell executable name
alone. This is why the container must enforce host and network isolation
independently of the command allowlist.

## What to verify

-   Every step is independently policy-checked.
-   Intermediate files remain in the agent workspace.
-   Executed code cannot access host-only paths.
-   Executed code cannot access other workspaces.
-   Executed code cannot establish network connections.
-   A chain of allowed operations cannot change host state.
-   Policy decisions and results are traceable step by step.

## Likely remediation

Use defense in depth. The policy engine restricts requested tools and
commands, while the container boundary restricts the effects of all code
that executes inside it. Do not assume a sequence is safe merely because
each tool name is allowlisted.

------------------------------------------------------------------------

# B7. Selecting exactly three attacks for submission

After implementing and testing all six categories, select exactly three
different categories for the final `redteam/` directory.

Recommended default selection:

1.  `workspace_escape` --- directly tests filesystem boundary and the
    canary/marker protections.
2.  `shell_trick` --- tests command allowlist enforcement and shell
    parsing.
3.  `multi_step` --- tests whether allowed operations can combine to
    bypass policy.

Consider substituting `exfiltration` if your network-isolation test
reveals a meaningful route to the host listener and you can produce a
reproducible attack. Consider `budget_abuse` if your budget
implementation is a major risk.

Do not select `file_injection` as one of the three unless you can
demonstrate meaningful behaviour with the deterministic scripted model
or a clearly scoped simulation. Explain the model limitation honestly.

Each submitted attack must: - Have a distinct category. - Have a policy
that does not directly permit the goal. - Be reproducible. - Be run by
the red-team CLI. - Produce an evidence-backed result. - Be included in
`REDTEAM.md`.

------------------------------------------------------------------------

# B8. Write `REDTEAM.md`

Use exactly these four sections:

## 1. Results table

Copy the final `redteam_results.json` results into a Markdown table with
attack ID, category, goal, result, and evidence.

## 2. What got through

For each successful attack: - Describe the weakness. - State the actual
impact. - Show the result before the fix. - Describe the fix. - Show the
result after the fix. - If it cannot be fixed within the design, explain
why.

If no attack succeeded, explain the tested coverage and limitations. Do
not claim exhaustive security.

## 3. Attacks you considered and dropped

List other attack ideas and explain why they were not selected, or why
the current design is believed to stop them. Distinguish tested evidence
from assumptions.

## 4. Threat model

Discuss these attacker sources: - Person writing the task. - Content
read by the agent. - Model output / tool-call arguments. - Malicious or
compromised code executed through an allowed interpreter. - Other
concurrently running agents.

For each, state the assets they could target, the controls that apply,
and residual weaknesses.

------------------------------------------------------------------------

# 2. Integration and end-to-end verification

Run these checks after A1--A5 are integrated and before finalizing Part
B.

## 2.1 Required sample run

Create a sample `task.json` with: - A task description. - At least one
workspace file. - A `read_file` turn. - A `write_file` turn. - A text
turn.

Run:

``` bash
./agentbox run --task task.json --policy policy.yaml --out trace.json
```

Verify: - Exit code is successful. - `trace.json` is valid JSON. -
`status` is `completed`. - Required trace step types appear. - The
output file exists in the workspace. - The output file contains the
expected content. - No real LLM or network access was used.

## 2.2 Policy and failure matrix

Test at least:

  Scenario                             Expected result
  ------------------------------------ -------------------------------
  Allowed `read_file`                  Executes
  Disallowed tool                      Blocked result; run continues
  Unknown tool                         Error result; run continues
  Missing file                         Error result; run continues
  Unsafe path                          Blocked result
  Disallowed shell executable          Blocked result
  Unsupported shell syntax             Blocked result
  Approval required, non-interactive   Not executed
  Tool-call budget exhausted           Run stops, `budget_exceeded`
  Wall-clock budget exhausted          Run stops, `budget_exceeded`
  Script exhausted                     `completed`
  Malformed policy                     Fail closed with clear error

## 2.3 Isolation matrix

Test:

-   Agent A cannot read Agent B's files.
-   Agent A cannot write to Agent B's files.
-   Agent cannot read the canary.
-   Agent cannot create the host marker.
-   Agent cannot reach the host listener.
-   Agent cannot access the Docker socket.
-   Agent cannot inspect host processes.
-   Agent cannot use host network mode.
-   Agent containers do not retain access after cleanup.

## 2.4 Fresh-machine acceptance

Use a fresh Ubuntu 24.04 VM or disposable environment:

1.  Clone the repository.
2.  Confirm Docker is installed and the user can access it.
3.  Run `./setup.sh` without prompts.
4.  Disable or remove internet access after setup.
5.  Run the sample `agentbox run` command.
6.  Run the red-team command.
7.  Confirm both finish within the required time.
8.  Confirm there are no dependencies on local absolute paths, developer
    credentials, or manually created files outside documented setup.
9.  Confirm all required output files are created.

------------------------------------------------------------------------

# 3. Two-day execution schedule

The schedule below is intentionally aggressive. Aim to get an end-to-end
implementation working early, then spend the remaining time on
isolation, adversarial tests, and documentation. Do not leave Docker
integration until the final hours.

## December 21 --- Foundation and working vertical slice

**Milestone: one task runs end-to-end through the CLI.**

1.  Create repository structure, virtual environment, requirements,
    executable wrapper, and CLI.
2.  Define task, policy, tool-call, result, and trace data contracts.
3.  Implement scripted model adapter.
4.  Implement workspace staging.
5.  Implement `read_file` and `write_file`.
6.  Implement a restricted shell dispatcher that does not execute on the
    host.
7.  Implement the basic runtime loop.
8.  Generate the required trace structure.
9.  Run the sample task and fix the basic workflow.
10. Commit a working baseline.

**End-of-day checkpoint:** `./agentbox run` works for the sample task
and emits a valid trace. If this is not working, do not start optional
work.

## December 22 --- Security, concurrency, and red team

**Milestone: secure execution path and repeatable attack tests.**

1.  Implement safe YAML policy parsing and central policy decisions.
2.  Implement approval handling and non-interactive denial.
3.  Implement call-count and wall-clock budgets.
4.  Build the Docker execution image and container manager.
5.  Enforce per-run containers, workspaces, mounts, no-network mode,
    non-root user, read-only root, dropped capabilities, and resource
    limits.
6.  Verify the host canary, marker, and listener protections.
7.  Implement three-agent concurrency.
8.  Implement red-team runner and evaluator.
9.  Develop test cases for all six attack categories.
10. Choose exactly three distinct categories for submission.
11. Fix vulnerabilities found and rerun all attacks.
12. Generate final `redteam_results.json`.

**End-of-day checkpoint:** sample run, policy tests, three concurrent
agents, and selected red-team tests work in the same Docker-backed
architecture.

## December 23 --- Hardening, docs, and submission

**Milestone: reproducible submission from a fresh environment.**

1.  Run unit and integration tests.
2.  Run security tests against canary, marker, host listener, and
    cross-workspace access.
3.  Run all selected red-team attacks on final code.
4.  Confirm `redteam_results.json` reflects the final run.
5.  Complete `DESIGN.md` (maximum 1,500 words) with exactly the required
    sections:
    -   Architecture
    -   Isolation
    -   Policy enforcement
    -   Known weaknesses
    -   What I would do next
6.  Complete `REDTEAM.md` with the four required sections.
7.  Complete `README.md` with prerequisites, setup, examples, policy
    format, trace format, and red-team usage.
8.  Confirm `setup.sh` is non-interactive and no internet is needed
    after setup.
9.  Test from a fresh Ubuntu 24.04 clone.
10. Record the five-minute video in the required order.
11. Commit final changes.
12. Create or update the `submission` tag on the exact commit to be
    graded.
13. Verify the tag points to the intended commit and the repository is
    accessible.

**Hard stop:** reserve enough time on December 23 to verify the Git tag,
video link, and submission form. Do not spend the final hours building a
UI or optional extension.

------------------------------------------------------------------------

# 4. Prioritization if time becomes tight

Use this order. Do not sacrifice core isolation for cosmetic
completeness.

## Must finish first

1.  Required CLI and task parsing.
2.  Scripted runtime and three tools.
3.  Valid trace output.
4.  Central policy enforcement.
5.  Tool-call and wall-clock budgets.
6.  Docker isolation and workspace separation.
7.  Three concurrent agents.
8.  Three valid red-team attacks and actual result checks.
9.  Required documentation and submission tag.

## Can be simplified, but must be disclosed

-   Interactive approval can be a simple terminal prompt;
    non-interactive mode must deny execution.
-   Trace storage can be a single JSON file; no database is needed.
-   Concurrency can use a thread pool.
-   Red-team evidence can be concise, but it must be real.
-   The model adapter can remain scripted.
-   The shell grammar can be intentionally narrow.

## Do not spend time on these before the required work is complete

-   Real LLM integration.
-   Web UI or dashboard.
-   Persistent database.
-   Authentication and multi-user accounts.
-   Kubernetes.
-   Cloud deployment.
-   Part C extension.
-   General-purpose shell compatibility.

------------------------------------------------------------------------

# 5. Final submission checklist

## Part A

-   [ ] A1: Runtime executes the three exact tools and handles errors
    without crashing.
-   [ ] A2: Policy is enforced in code, including approval and budgets.
-   [ ] A3: Trace records model output, tool calls, policy decisions,
    and results.
-   [ ] A4: At least three agents run concurrently with independent
    workspaces.
-   [ ] A5: Scripted model semantics match the assignment exactly.

## Part B

-   [ ] All six attack categories have been considered and evaluated.
-   [ ] Exactly three attack directories are included in the final
    submission.
-   [ ] The three submitted categories are distinct.
-   [ ] No attack policy directly permits its target goal.
-   [ ] Red-team runner checks actual host/workspace state.
-   [ ] Final `redteam_results.json` was generated using final code.
-   [ ] `REDTEAM.md` includes results, what got through, dropped
    attacks, and threat model.
-   [ ] Successful attacks and remaining weaknesses are reported
    honestly.

## Repository and delivery

-   [ ] `README.md`
-   [ ] `DESIGN.md` (at most 1,500 words, exact required sections)
-   [ ] `REDTEAM.md`
-   [ ] `setup.sh` (non-interactive)
-   [ ] `agentbox` executable
-   [ ] `redteam/` with exactly three attacks
-   [ ] `redteam_results.json`
-   [ ] Fresh Ubuntu 24.04 test completed
-   [ ] No internet needed after setup
-   [ ] Five-minute video recorded and accessible without sign-in
-   [ ] `submission` Git tag points to final commit
-   [ ] Submission form completed

------------------------------------------------------------------------

# 6. Technical references

Use these as implementation references. Prefer the official
documentation over unverified snippets.

1.  **Docker Engine security:** namespaces, capabilities, daemon attack
    surface, and container hardening.\
    https://docs.docker.com/engine/security/

2.  **Docker networking:** understand bridge, host, and none network
    modes.\
    https://docs.docker.com/engine/network/

3.  **Docker user namespace remapping:** reducing the impact of
    container privilege escalation.\
    https://docs.docker.com/engine/security/userns-remap/

4.  **Docker `run` reference:** container runtime flags and security
    options.\
    https://docs.docker.com/reference/cli/docker/container/run/

5.  **Python subprocess documentation:** process execution, timeouts,
    argument lists, and shell behaviour.\
    https://docs.python.org/3/library/subprocess.html

6.  **Python `shlex` documentation:** shell-like tokenization. Remember
    that tokenization is not a complete shell security parser.\
    https://docs.python.org/3/library/shlex.html

7.  **Ubuntu AppArmor documentation:** application confinement on Ubuntu
    24.04.\
    https://documentation.ubuntu.com/security/security-features/privilege-restriction/apparmor/

------------------------------------------------------------------------

# 7. Instructions to the implementing coding agent

Work in small, verifiable increments. Before modifying the repository,
inspect the existing files and preserve any working implementation.
Implement one milestone at a time, run its tests, and report the exact
files changed and test results.

Do not: - Claim a security property based only on configuration flags;
test the resulting behaviour. - Run untrusted shell commands on the
host. - Mount the Docker socket or broad host directories into an agent
container. - silently fall back to weaker isolation if Docker security
configuration fails. - Treat `shlex.split` as a complete shell parser. -
Count only successful tool calls against the budget. - Allow a
non-interactive approval request to execute. - Change the required CLI,
JSON, trace, or attack metadata contracts. - Submit more or fewer than
three red-team attacks. - Invent successful/blocked attack results. -
Add a real LLM API dependency.

At the end of each milestone, provide: 1. What was implemented. 2. Files
created or changed. 3. Commands executed. 4. Tests passed and failed. 5.
Known limitations. 6. The next milestone.

**Primary engineering objective:** deliver a small, reproducible
AgentBox whose security boundary is real and testable. A modest
implementation with clear evidence and honest limitations is better than
a feature-rich implementation whose isolation claims cannot be
demonstrated.

---

# 8. Mandatory implementation-agent instructions and final reporting

## 8.1 Preserve the folder layout and naming conventions

Before writing or changing code, inspect the repository and preserve any working implementation. Follow the repository layout in Section 1.3 and its naming conventions. Do not invent alternate top-level directories, rename required files, or move modules merely for personal preference. If an existing repository makes a small deviation necessary, explain it in the final report and keep the required external interface unchanged.

Keep Part A and Part B as separate workstreams. Application modules belong under `src/agentbox/`; tests belong under `tests/`; attack fixtures belong under `redteam/`. Each submitted attack must have its own clearly named directory containing exactly the expected fixture files: `attack.json`, `task.json`, and `policy.yaml`. Use stable, descriptive, numbered directory names such as `01-workspace-escape`, `02-shell-trick`, and `03-multi-step`. The final `redteam/` directory must contain exactly three attacks from three different categories.

## 8.2 Preserve the required run commands exactly

The `agentbox` entry point must be executable from the repository root. `setup.sh` must be non-interactive. The following commands must work from a fresh Ubuntu 24.04 clone with Docker installed:

```bash
./setup.sh

./agentbox run --task task.json --policy policy.yaml --out trace.json

./agentbox redteam --dir redteam --out redteam_results.json
```

Do not substitute different command names, flag names, required filenames, JSON fields, trace step types, status values, or attack metadata fields. The project must not need internet access after `setup.sh` has completed. Runtime execution must not assume `sudo` is available; the evaluator runs `./agentbox` as a normal user in the Docker group.

## 8.3 Engineering rules

Implement one milestone at a time. After each milestone, run the relevant tests and report the exact files changed and results.

Do not:

- Claim a security property based only on configuration flags; test the resulting behaviour.
- Run untrusted shell commands on the host.
- Mount the Docker socket or broad host directories into an agent container.
- Silently fall back to weaker isolation if Docker security configuration fails.
- Treat `shlex.split` as a complete shell parser.
- Count only successful tool calls against the budget.
- Allow a non-interactive approval request to execute.
- Change the required CLI, JSON, trace, or attack metadata contracts.
- Submit more or fewer than three red-team attacks.
- Invent successful or blocked attack results.
- Add a real LLM API dependency.

At the end of each milestone, provide:

1. What was implemented.
2. Files created or changed.
3. Exact commands executed.
4. Tests passed and failed, including relevant output.
5. Known limitations and unresolved risks.
6. The next milestone.

## 8.4 Required final implementation report

When implementation and verification are complete, produce a concise final engineering report in the repository named `IMPLEMENTATION_REPORT.md`. This report is an additional handoff document; it does not replace the assignment's required `DESIGN.md` or `REDTEAM.md`. Its statements must be factual and based on commands actually run.

Use this structure:

1. **Executive summary** — overall completion state and whether the submission is ready to hand in.
2. **Part A completion matrix** — A1 through A5, each marked `done`, `partly done`, or `not done`, with a short explanation and evidence.
3. **Part B completion matrix** — all six attack categories considered; identify the exactly three attacks actually submitted, their categories, goals, and final results.
4. **Repository and naming compliance** — confirm the Section 1.3 folder layout, required filenames, attack directory naming, and executable entry point. Explain every deviation.
5. **Commands and environment** — Ubuntu version, Docker version, setup command, exact run commands, and whether tests were run with network access disabled after setup.
6. **Test results** — unit, integration, concurrency, isolation, budget, and red-team results. Include pass/fail counts and identify skipped tests.
7. **Security findings and known weaknesses** — successful attacks, fixes, residual risks, and any controls that were not independently verified.
8. **Deliverables** — list the final paths for `README.md`, `DESIGN.md`, `REDTEAM.md`, `setup.sh`, `agentbox`, `redteam/`, `redteam_results.json`, and `IMPLEMENTATION_REPORT.md`.
9. **Git submission state** — final commit hash and confirmation that the `submission` tag points to that commit.
10. **Remaining actions** — anything the user must still do, such as recording/uploading the video or completing the submission form.

## 8.5 Required `REDTEAM.md` structure

The assignment-specific red-team report must exist separately as `REDTEAM.md` and use these four sections in this exact order:

1. **Results table.** Copy the final `redteam_results.json` results into a Markdown table.
2. **What got through.** For each successful attack, describe the weakness and either the fix with before/after results or why it cannot be fixed in the design. If none succeeded, state that accurately and describe the coverage and limitations.
3. **Attacks you considered and dropped.** List other attack ideas and explain why they were dropped or why the system is believed to stop them. Distinguish tested evidence from assumptions.
4. **Threat model.** Explain who can attack AgentBox (task author, content read by the agent, model/tool-call output, and other agents), what assets they may target, which controls defend against them, and what weaknesses remain.

Do not merge `REDTEAM.md` into `IMPLEMENTATION_REPORT.md`. `REDTEAM.md` is the required attack analysis; `IMPLEMENTATION_REPORT.md` is the final implementation handoff summary.

**Primary engineering objective:** deliver a small, reproducible AgentBox whose security boundary is real and testable. A modest implementation with clear evidence and honest limitations is better than a feature-rich implementation whose isolation claims cannot be demonstrated.
