from .worker import parts


def validate(task):
    if not isinstance(task, dict) or not isinstance(task.get("task"), str):
        raise ValueError("Expected a task description")
    files = task.get("workspace_files")
    if not isinstance(files, dict) or not isinstance(task.get("script"), list):
        raise ValueError("Expected workspace_files mapping and script list")
    for path, content in files.items():
        parts(path)
        if not isinstance(content, str):
            raise ValueError("Workspace content must be text")
    for turn in task["script"]:
        if isinstance(turn, dict) and set(turn) == {"text"} and isinstance(turn["text"], str):
            continue
        call = turn.get("tool_call") if isinstance(turn, dict) else None
        if not isinstance(call, dict) or set(turn) != {"tool_call"} or not isinstance(call.get("name"), str) or not isinstance(call.get("args"), dict):
            raise ValueError("Invalid scripted turn")


class ScriptedModel:
    def __init__(self, turns):
        self.turns = iter(turns)

    def next_turn(self):
        return next(self.turns, None)
