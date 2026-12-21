import json
import os
import subprocess
import time
from uuid import uuid4

import pytest

from agentbox.container import Sandbox


@pytest.mark.skipif(os.getenv("AGENTBOX_INTEGRATION") != "1", reason="requires built Docker image")
def test_workspace_mount_and_process_boundary():
    box = Sandbox(uuid4().hex, time.monotonic() + 60)
    with box.workspace({}):
        state = json.loads(subprocess.check_output(["docker", "inspect", box.volume + "-workspace"]))[0]
        assert state["HostConfig"]["NetworkMode"] == "none"
        assert state["HostConfig"]["ReadonlyRootfs"]
        assert [(m["Name"], m["Destination"]) for m in state["Mounts"]] == [(box.volume, "/workspace")]
        probe = """import os, socket
assert os.getuid() == 65534
assert not os.path.exists('/var/run/docker.sock')
assert not os.path.exists('/opt/agentbox-eval')
assert {name for _, name in socket.if_nameindex()} == {'lo'}
os.symlink('/tmp', 'link')
"""
        assert box.execute("shell", {}, ["python3", "-c", probe])["ok"]
        result = box.execute("write_file", dict(path="link/file", content="x"), None)
        assert not result["ok"]
    assert not subprocess.check_output(["docker", "volume", "ls", "-q", "--filter", "name=" + box.volume]).strip()
    assert not subprocess.check_output(["docker", "ps", "-aq", "--filter", "name=" + box.volume]).strip()
