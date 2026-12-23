"""Controller-owned native results, with no caller-selected output name."""

from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
import stat
import sys

from .settings import digest, directory, require


@contextmanager
def protected_root(coord):
    """Keep the checked Windows ancestry in place until SQLite and output handles close."""
    root = Path(directory(coord))
    with ExitStack() as stack:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            open_dir = kernel.CreateFileW
            open_dir.argtypes = (
                wintypes.LPCWSTR,
                wintypes.DWORD,
                wintypes.DWORD,
                wintypes.LPVOID,
                wintypes.DWORD,
                wintypes.DWORD,
                wintypes.HANDLE,
            )
            open_dir.restype = wintypes.HANDLE
            kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
            for path in (*reversed(root.parents), root):
                # FILE_LIST_DIRECTORY makes Windows enforce the deny-delete share mode.
                # A FILE_READ_ATTRIBUTES-only handle still permits a rename.
                handle = open_dir(str(path), 0x01, 3, None, 3, 0x02200000, None)
                if handle == wintypes.HANDLE(-1).value:
                    raise ctypes.WinError(ctypes.get_last_error())
                stack.callback(kernel.CloseHandle, handle)
                directory(str(path))
        yield root


def artifact(task, attempt, candidate):
    owner = digest(task.encode())[:32]
    return f"result-{owner}-{attempt}-{candidate}.txt"


@contextmanager
def result_file(root, filename, *, create):
    mode = os.O_WRONLY | os.O_CREAT | os.O_EXCL if create else os.O_RDONLY
    mode |= getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with ExitStack() as stack:
        if sys.platform == "win32":
            fd = os.open(root / filename, mode)
        else:
            parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, parent)
            fd = os.open(filename, mode, 0o600, dir_fd=parent)
        stack.callback(os.close, fd)
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "result must be a private regular file")
        require(os.path.samestat(info, (root / filename).lstat()), "redirected result")
        with os.fdopen(fd, "wb" if create else "rb", closefd=False) as stream:
            yield stream


def read_result(root, task, attempt, candidate):
    with result_file(root, artifact(task, attempt, candidate), create=False) as stream:
        data = stream.read(1_048_577)
        require(len(data) <= 1_048_576 and digest(data) == candidate, "result bytes changed")
        return data.decode("utf-8")


def retain(root, task, attempt, candidate, payload):
    require(isinstance(payload, str) and payload, "native result required")
    data = payload.encode("utf-8")
    require(digest(data) == candidate, "result digest mismatch")
    filename = artifact(task, attempt, candidate)
    try:
        with result_file(root, filename, create=True) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        # A crash after publishing the bytes but before committing SQLite can leave this file.
        read_result(root, task, attempt, candidate)
    return filename
