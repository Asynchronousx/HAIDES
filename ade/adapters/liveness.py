"""Whether the backend a control file names still runs, asked by its process's number alone: signal 0, which the system
checks and never delivers. `cli.ade.find_backend` asks it before it follows the file."""
from __future__ import annotations

import os                                                                    # the question


def alive(pid: int) -> bool:
    """True while a process of this account has the number `pid`."""
    try:
        os.kill(pid, 0)                                                      # signal 0: asks, sends nothing
    except ProcessLookupError:                                               # no such process
        return False                                                         # the backend is gone
    except PermissionError:                                                  # another account's process has it now
        return False                                                         # not this account's backend
    return True                                                              # it runs
