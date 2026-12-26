"""`--scene tests.fakes.clis.described_diff`, after `diff` (or a scene over it) and `tests.fakes.clis.described`: the folder
where the session of the made-up CLI works is a checkout too, with the guide's changes, so that its Diff tab has lines."""
from __future__ import annotations

from dataclasses import replace                                              # an answer under another name
from pathlib import Path                                                     # the app's folder

from ade.adapters.git_reader import GitResult                                # git's answer
from tests.fakes.scenes.diff import FILES, GUIDE                             # the guide's changes, its folder


def prepare(adapters, root: Path) -> None:
    """Git answers in that folder as it does in the guide's, with that folder's own name."""
    here, before = str(root / "described" / "photos"), adapters.git.run      # as the scene before names the folder
    for path in FILES:                                                       # each changed file
        adapters.fs.add_file(f"{here}/{path}", "made-up\n")                  # on the fake disk

    async def run(cwd: str, subcommand: str, *args: str) -> GitResult:
        """The guide's answer in this folder; anywhere else as before."""
        if cwd != here and not cwd.startswith(here + "/"):                   # another folder
            return await before(cwd, subcommand, *args)                      # as the scene has it
        said = await before(GUIDE + cwd[len(here):], subcommand, *args)      # the same changes
        return replace(said, stdout=said.stdout.replace(GUIDE.encode(), here.encode()))  # under its own name
    adapters.git.run = run                                                   # the use case calls it by attribute
