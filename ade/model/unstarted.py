"""Why a program could not be started, and what to do about it: never the system's error number. Pure."""
from __future__ import annotations


def unstarted(program: str, cwd: str, error: Exception) -> str:
    """`program` was to start in `cwd` and the system answered `error`, whose `filename` says which of the two it
    means."""
    folder = str(getattr(error, "filename", None)) == cwd
    if isinstance(error, (FileNotFoundError, NotADirectoryError)):
        why = "that folder is gone. Put it back, or start in another one" if folder else \
            "it was not found. Install it, or add its folder to your PATH"
    elif isinstance(error, PermissionError):
        why = "that folder is closed to you. Change who may open it, or start in another one" if folder else \
            "the system does not let you run it. Change who may run it, or install it again"
    else:                                                                    # too many open files, a bad argument
        why = getattr(error, "strerror", None) or str(error)
    return f"{program} could not start in {cwd}: {why}"
