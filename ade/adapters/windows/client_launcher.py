"""The third host's `haides` for the sessions of the packaged app. There a program starts another by its name and finds an
`.exe` alone, never a script, and a script of one shell is not run by another. So the packaged backend is itself called
`haides.exe` (`packaging/systems.py`): it runs the client for the words it is given, as on every host, and its own folder,
which holds no other program, is what the sessions' PATH needs. Nothing is written, so nothing is left behind when the
app is removed or moved, and no old copy can answer for a newer one.
"""
from __future__ import annotations

import ntpath                                                                # that system's paths, on every host
from pathlib import Path                                                     # the folder for the PATH
from typing import Sequence                                                  # the client's command line

from ade.adapters.client_launcher import FAILED, NO_ABSOLUTE_PROGRAM, NONE, OWN, SEPARATOR_IN_FOLDER, Outcome  # its words
from ade.adapters.env import APP_NAME                                        # the name that is typed

PROGRAM = f"{APP_NAME}.exe"                                                  # as the packaging names it
SEPARATOR = ";"                                                              # between a PATH's entries there
OTHER_NAME = "another name"                                                  # packaged so that no `haides` is found


def write(folder: Path, argv: Sequence[str] | None) -> Outcome:
    """Nothing is written: the folder of the packaged program, for the PATH (`folder`, where the first host writes its
    launcher, is not used). `NONE` when `argv` is None (from source); `FAILED` with its kind for a program that names no whole path, one of
    another name, or a folder that the PATH would read as two."""
    if argv is None:                                                         # from source: the `haides` of whoever runs it
        return Outcome(NONE)                                                 # nothing to name
    if not argv or not ntpath.isabs(argv[0]):                                # it cannot say what it is
        return Outcome(FAILED, NO_ABSOLUTE_PROGRAM)                          # never a folder that depends on another
    place, name = ntpath.split(argv[0])                                      # where it is; how it is called
    if name.lower() != PROGRAM:                                              # compared as that system does
        return Outcome(FAILED, OTHER_NAME)                                   # the folder would give no `haides`
    if SEPARATOR in place:                                                   # a name may hold one there
        return Outcome(FAILED, SEPARATOR_IN_FOLDER)                          # it would be two entries
    return Outcome(OWN, folder=Path(place))                                  # `…\resources\backend`
