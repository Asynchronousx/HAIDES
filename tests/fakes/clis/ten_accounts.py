"""`--scene tests.fakes.clis.ten_accounts`: ten accounts of five CLIs, added in a mixed order: three of Claude Code's, three of
Codex's, two of Pi's, OpenCode and Antigravity on one each (`drawn_accounts`)."""
from ade.model.source_list import AddedSource                                # as `sources.json` keeps one
from tests.fakes.clis.drawn_accounts import FIRST, claude, scene             # how the drawn ones are made
from tests.fakes.clis.five_accounts import HOME                              # the fake home


def one(cli: str, name: str) -> AddedSource:
    """One more account of the CLI `cli`."""
    return AddedSource(f"{cli}@{name}", cli, name, f"{HOME}/.{cli}-{name}")


CODEX, *OTHERS = FIRST
ADDED = (CODEX, claude("mine"), one("pi", "lab"), *OTHERS, one("codex", "client"), claude("client"),
         AddedSource("pi", "pi", "Pi", None), one("codex", "books"))         # nowhere two of one CLI beside each other
prepare = scene(ADDED, ("codex", "opencode", "agy", "pi"), ("", "codex", "opencode", "agy"))
