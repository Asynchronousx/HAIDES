"""The account this process runs as, read from the password database: its home folder and its shell, asked by
`adapters/env` only when the environment does not say. The module `pwd` is not on every host: this one is imported
inside the calls that need it, so that `env` imports everywhere."""
from __future__ import annotations

import os                                                                    # the account's number
import pwd                                                                   # the password database


def home() -> str:
    """The account's home folder, as the database has it."""
    return pwd.getpwuid(os.getuid()).pw_dir                                  # read at each call


def shell() -> str:
    """The account's shell, as the database has it ("" when it names none)."""
    return pwd.getpwuid(os.getuid()).pw_shell                                # read at each call
