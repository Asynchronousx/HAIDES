"""`--scene tests.fakes.clis.two_unsigned`: the accounts of `five_accounts` and one CLI more that nobody drew a sign for,
so that two of them share a sign in the row (`js/cli_units`); one of its two sessions waits for the person."""
from tests.fakes.clis.five_accounts import AGY, CLIS, CODEX, MINE, OPENCODE, USUAL, WORK, YOURS, having  # its parts

prepare = having((USUAL, WORK, CODEX, OPENCODE, AGY, YOURS, MINE), clis=(*CLIS, MINE))  # all of them
