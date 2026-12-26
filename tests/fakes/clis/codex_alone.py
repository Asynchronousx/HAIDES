"""`--scene tests.fakes.clis.codex_alone`: `nothing_yet` with Codex as the only coding CLI on the computer."""
from tests.fakes.clis.nothing_yet import with_clis                           # the same first start

prepare = with_clis(("codex",))                                              # one to add
