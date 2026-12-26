"""The second host's desktop: a path shown in its folder, asked of the system's own `open` (`man open`), by its whole
path, its words one by one, never a shell line; an address (`browser`) and a file opened with its program (`default_app`)
are asked of the same one, beside this module. A path is absolute, so it can never read as an option or as an address. A
folder is shown, never opened: a folder named `x.app` is a program there, and opening it starts it.
"""
from __future__ import annotations

from pathlib import Path                                                     # what is shown

from ade.adapters.file_manager import FileManager, FileManagerError          # the contract, its bounded call

OPEN = "/usr/bin/open"                                                       # the system's, never one of the PATH's


class MacFileManager(FileManager):
    """Shows paths in the person's file manager; never opens a file or a folder itself."""

    def reveal(self, path: Path) -> str:
        """Show the absolute `path` selected in its folder (`"item"`), else its folder selected in its own
        (`"folder"`). Raises `ValueError` for a relative path and `FileManagerError` when nothing could be shown."""
        if not path.is_absolute():                                           # nobody knows from where
            raise ValueError(f"not an absolute path: {path}")                # as on the first host
        for one, shown in ((path, "item"), (path.parent, "folder")):         # the item; gone meanwhile, its folder
            if self._asked([OPEN, "-R", str(one)]):                          # «reveals instead of opening», bounded
                return shown                                                 # what the person sees
        raise FileManagerError("no file manager showed it or its folder")    # neither is there, or no answer
