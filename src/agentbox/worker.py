"""Run with isolated Python inside the image only."""
import json
import os
import stat
import sys
from contextlib import ExitStack

CAP = 65536


def parts(path):
    names = path.split("/")
    if any(n in ("", ".", "..") for n in names) or any(c in path for c in "\\\x00:"):
        raise ValueError("Expected a relative workspace path")
    return names


def file_tool(name, args):
    names = parts(args["path"])
    writing = name == "write_file"
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        parent = os.open("/workspace", directory_flags)
        stack.callback(os.close, parent)
        for component in names[:-1]:
            if writing:
                try:
                    os.mkdir(component, 0o700, dir_fd=parent)
                except FileExistsError:
                    pass
            parent = os.open(component, directory_flags, dir_fd=parent)
            stack.callback(os.close, parent)
        flags = os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= os.O_WRONLY | os.O_CREAT if writing else os.O_RDONLY
        fd = os.open(names[-1], flags, 0o600, dir_fd=parent)
        with os.fdopen(fd, "wb" if writing else "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("Expected a regular file")
            if writing:
                data = args["content"].encode()
                stream.truncate(0)
                stream.write(data)
                return "Wrote " + args["path"]
            data = stream.read(CAP + 1)
            if len(data) > CAP:
                raise ValueError("File exceeds 64 KiB")
            return data.decode()


if __name__ == "__main__":
    try:
        request = json.load(sys.stdin)
        print(file_tool(*request), end="")
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
