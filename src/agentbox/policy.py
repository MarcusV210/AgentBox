import re
import shlex

import yaml

from .worker import parts

FIELDS = {"read_file": {"path"}, "write_file": {"path", "content"}, "shell": {"command"}}


class PolicyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("Duplicate policy key")
        return result


def load(stream):
    p = yaml.load(stream, Loader=PolicyLoader)
    try:
        t = p["tools"]
        commands = t["shell"]["allowed_commands"]
        for values in (t["allowed"], t["require_approval"], commands):
            if not isinstance(values, list) or not all(isinstance(x, str) for x in values):
                raise ValueError("Expected list of names")
        if (set(t["allowed"]) | set(t["require_approval"])) - FIELDS.keys():
            raise ValueError("Unknown tool in policy")
        if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", x) for x in commands):
            raise ValueError("Invalid executable name")
        calls, seconds = (p["budget"][k] for k in ("max_tool_calls", "max_seconds"))
        if type(calls) is not int or not 0 < calls <= 10000 or type(seconds) not in (float, int) or not 0 < seconds <= 3600:
            raise ValueError("Invalid budget")
    except (TypeError, KeyError) as exc:
        raise ValueError("Missing or malformed policy field") from exc
    return p


def decide(name, args, tools):
    argv = None
    if name not in tools["allowed"]:
        return "blocked", "tool_not_allowed", argv
    try:
        if set(args) != FIELDS[name] or not all(isinstance(x, str) for x in args.values()):
            raise ValueError("invalid_arguments")
        if name == "shell":
            command = args["command"]
            if len(command) > 4096 or any(c in command for c in "|&;<>`$*?[]{}\n\r\x00"):
                raise ValueError("unsupported_syntax")
            argv = shlex.split(command)
            if not argv or argv[0] not in tools["shell"]["allowed_commands"]:
                raise ValueError("command_not_allowed")
        else:
            parts(args["path"])
    except ValueError as exc:
        return "blocked", str(exc), None
    if name in tools["require_approval"]:
        return "needs_approval", "approval_required", argv
    return "allowed", "policy_allows_tool", argv
