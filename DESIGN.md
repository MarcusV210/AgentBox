# AgentBox design

## Architecture

The CLI loads JSON and safe YAML. A host runtime consumes one scripted turn at a time. It owns the budget, policy decisions, approval prompt and atomic trace publication. The thread-pool orchestrator allocates independent runtimes.

## Isolation

Each run creates a 32 MiB tmpfs-backed Docker volume. A lightweight container keeps the volume mounted throughout the script. Each tool runs in a disposable container sharing only this workspace. This removes background processes between calls and preserves files across turns. The host never opens workspace paths. The image worker walks directory descriptors with no-follow flags, checks for regular files and overwrites on write.

Tool containers run as UID 65534 with a read-only image, private network namespace in none mode, dropped capabilities and no-new-privileges. Each gets half a CPU, 128 MiB RAM and 32 PIDs. Shell output combines stderr and stdout with a 64 KiB capture limit. The host forcibly removes the container after execution or timeout.

## Policy enforcement

The engine checks tool membership, arguments, workspace path syntax and executable allowlisting before approval. Failed calls yield results and the next turn still runs. Wall-clock accounting starts before workspace creation. Cleanup has independent bounded timeouts to allow resource removal after budget expiration.

## Known weaknesses

Docker shares the Linux kernel and requires a trusted daemon. An allowed interpreter can modify any workspace data. Trace files contain tool arguments and returned text. Tool container creation contributes latency per call. Abrupt host termination can leave Docker resources requiring administrator cleanup.

## What I would do next

Add crash recovery for abandoned resources. A future model adapter could consume conversation and tool-result context while the host continues to authorize each request independently.
