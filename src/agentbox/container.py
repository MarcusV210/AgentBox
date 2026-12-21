import json
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from uuid import uuid4

from .worker import CAP


def docker(*args, timeout):
    return subprocess.run(["docker", *args], capture_output=True, timeout=timeout, check=True)


class Sandbox:
    def __init__(self, run_id, deadline):
        self.volume = "agentbox-" + run_id
        self.deadline = deadline

    def remaining(self):
        seconds = self.deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("Wall-clock budget exhausted")
        return seconds

    @contextmanager
    def workspace(self, files):
        keeper = self.volume + "-workspace"
        try:
            docker("volume", "create", "--driver", "local", "--opt", "type=tmpfs",
                   "--opt", "device=tmpfs", "--opt", "o=size=32m,uid=65534,gid=65534,mode=0700",
                   self.volume, timeout=self.remaining())
            docker("run", "-d", "--pull=never", "--name", keeper, "--network=none",
                   "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                   "--memory=32m", "--cpus=0.1", "--pids-limit=8", "--log-driver=none",
                   "--mount", f"type=volume,source={self.volume},target=/workspace,volume-nocopy",
                   "agentbox-core:local", timeout=self.remaining())
            for path, content in files.items():
                result = self.execute("write_file", dict(path=path, content=content), None)
                if not result["ok"]:
                    raise RuntimeError("Workspace initialization failed: " + result["result"])
            yield self
        finally:
            try:
                docker("rm", "-f", keeper, timeout=4)
            finally:
                docker("volume", "rm", self.volume, timeout=4)

    def execute(self, name, args, argv):
        container = self.volume + "-" + uuid4().hex
        command = ["docker", "run", "--pull=never", "--name", container, "-i",
                   "--network=none", "--read-only", "--cap-drop=ALL",
                   "--security-opt=no-new-privileges", "--user=65534:65534",
                   "--memory=128m", "--memory-swap=128m", "--cpus=0.5", "--pids-limit=32",
                   "--log-driver=none", "--ipc=private",
                   "--mount", f"type=volume,source={self.volume},target=/workspace,volume-nocopy",
                   "agentbox-core:local", "/usr/bin/env", "-i",
                   "PATH=/usr/local/bin:/usr/bin:/bin", "HOME=/workspace"]
        command.extend(argv if argv is not None else ["/usr/local/bin/python3", "-I", "/opt/worker.py"])
        output = bytearray()
        truncated = False
        timed_out = False
        with tempfile.TemporaryFile() as payload:
            if argv is None:
                payload.write(json.dumps([name, args]).encode())
                payload.seek(0)
            timeout = min(10, self.remaining())
            proc = subprocess.Popen(command, stdin=payload, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

            def drain():
                nonlocal truncated
                while chunk := proc.stdout.read(16384):
                    room = CAP - len(output)
                    output.extend(chunk[:room])
                    truncated |= len(chunk) > room

            reader = threading.Thread(target=drain)
            reader.start()
            try:
                proc.wait(timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                proc.kill()
            finally:
                proc.wait()
                reader.join()
                proc.stdout.close()
                docker("rm", "-f", container, timeout=4)
        return dict(ok=proc.returncode == 0 and not timed_out, exit_code=proc.returncode,
                    timed_out=timed_out, truncated=truncated,
                    result="Tool timed out" if timed_out else output.decode(errors="replace"))
