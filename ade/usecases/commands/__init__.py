"""The command table and its eight families. `FAMILIES` is the table's registration list; a command's name, once
entered in a family's `SPECS`, is never changed.
"""
from __future__ import annotations

from ade.usecases.commands import (account, arrange, filepane, lead, new_session, person,  # the eight
                                   run, see)                                 # families
from ade.usecases.commands.table import Deps, Table                          # the table and its collaborators

FAMILIES = (see, arrange, run, new_session, person, account, lead, filepane)  # reads first; the file pane's own last


def register_all(table: Table, deps: Deps) -> None:
    """Enter every family's commands into the table."""
    for family in FAMILIES:                                                  # each of the eight
        family.register(table, deps)                                         # its `register(table, deps)`
