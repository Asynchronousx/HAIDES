"""`--scene tests.fakes.clis.six_signs`: every sign the row can hold today: the five CLIs that have a drawing, Claude Code
with two accounts, and two CLIs without one, that share the last sign (`js/cli_units`)."""
from tests.fakes.clis.five_accounts import AGY, CLIS, CODEX, MINE, OPENCODE, PI, USUAL, WORK, YOURS, having  # its parts

prepare = having((USUAL, WORK, CODEX, OPENCODE, AGY, PI, YOURS, MINE), clis=(*CLIS, PI, MINE))  # all of them
