"""`--scene tests.fakes.clis.second_empty`: the accounts of `five_accounts` and a second one of Codex, just added: nothing
was ever started with it."""
from tests.fakes.clis.five_accounts import AGY, CODEX, OPENCODE, USUAL, WORK, YOURS, having  # its parts

SECOND = "codex@second"                                                      # the account without a session

prepare = having((USUAL, WORK, CODEX, SECOND, OPENCODE, AGY, YOURS))         # all of them
