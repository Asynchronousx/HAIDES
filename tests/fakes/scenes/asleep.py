"""The scene `asleep` (`--scene asleep`, after another one): four more sessions of Claude Code that do not run. `LISTED`
are in its list with no process; `RECORDED` in the app's record alone, as after a restart of the computer, and a resume
of one lists it again, running, under the same short id. Every name, id and path is made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliResult, CommandLine                    # a resume, answered
from ade.model.record import Record                                          # what the last run wrote
from tests.fakes.scenes.folders_offer import HOME, background, entry, sid    # made-up entries

LISTED, RECORDED = ("000000e1", "000000e2"), ("000000e3", "000000e4")        # two of each
WHERE = f"{HOME}/asleep"                                                     # their folder


def prepare(adapters, root: Path) -> None:
    """The four rows, their folder, and a `claude` that takes the recorded ones up again."""
    cli, kept, real = adapters.cli, adapters.record.record, adapters.cli.run_resume
    adapters.fs.add_dir(WHERE)                                               # their folder exists
    if (root / "described" / "photos").is_dir():                             # after a scene of the described CLIs
        adapters.fs.add_dir(str(root / "described" / "photos"))              # theirs is real: there for the app too
    for key in RECORDED:                                                     # a conversation with no file is forgotten
        adapters.transcripts.write(sid(key), b'{"type": "user", "message": {"role": "user", "content": "made up"}}\n',
                                   project="-home-user-asleep")
    cli.entries = [*cli.entries, *(background(key, WHERE) for key in LISTED)]  # listed, no process
    lost = {sid(key): entry(key, WHERE) for key in RECORDED}                 # open when the last run ended
    adapters.record.record = Record(kept.folder, {**kept.entries, **lost})
    back = {sid(key): {**background(key, WHERE), "pid": 7600 + n} for n, key in enumerate(RECORDED)}  # as listed then

    async def resume(line: CommandLine) -> CliResult:
        """Recorded as the fake records it; one of the two listed from the next read on."""
        one = back.get(line.argv[line.argv.index("--resume") + 1])           # whose conversation
        if one:
            cli.outcomes["resume"] = (0, f"backgrounded · {one['id']}\n", "", one)
        return await real(line)
    cli.run_resume = resume
    adapters.store.settings = {**adapters.store.settings, "poll_visible_s": 1.0}  # the list read every second
