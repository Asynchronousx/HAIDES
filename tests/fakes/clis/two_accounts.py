"""`--scene tests.fakes.clis.two_accounts`: `five_accounts` with Claude Code alone, on its two accounts."""
from tests.fakes.clis.five_accounts import USUAL, WORK, having               # the rows, the accounts

prepare = having((USUAL, WORK))                                              # «personal» and «work»
