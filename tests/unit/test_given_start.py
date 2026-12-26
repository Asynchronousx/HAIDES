"""A program is started in the way its adapter was given (`adapters.hosted`), never in the first host's by habit."""
import asyncio                                                               # each run is a coroutine

from ade.adapters._process import Ran                                        # what a run answers
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.git_reader import GitReader                                # under test
from ade.adapters.sources import ClaudeAccounts, sources                     # under test: one more account
from ade.adapters.claude.transcript_reader import TranscriptReader           # the default account's history
from ade.model.source_list import AddedSource                                # an account a person added
from tests.fakes.env import FakeEnv                                          # nobody's environment


def test_claude_and_git_are_run_in_the_way_they_were_given(tmp_path):
    # Catches: a host that has its own way to start a program, and an adapter that starts one in another: a window that
    # opens at each reading of the list, a program looked up in the wrong place.
    asked = []                                                               # each program, in order

    async def run(argv, cwd, env, timeout_s, max_bytes):
        """The host's own."""
        asked.append(argv[0])                                                # by its name
        return Ran(0, b"", b"", False)                                       # it ended well

    async def body():
        cli = ClaudeCli(FakeEnv(tmp_path), run, lambda name, environ: f"/made/{name}")  # both ways given
        await cli.stop("0123abcd", str(tmp_path))                            # one line of it
        await GitReader(run).run(str(tmp_path), "status")                    # and one of git's
        return await cli.installed_program()                                 # where it is
    assert asyncio.run(body()) == "/made/claude" and asked == ["claude", "git"]  # each time, the way given


def test_an_added_account_is_run_in_the_way_the_app_was_given(tmp_path):
    # Catches: a second account that starts its programs in the first host's way on a host with one of its own.
    env = FakeEnv(tmp_path)                                                  # nobody's

    async def run(argv, cwd, env, timeout_s, max_bytes):
        """The host's own: never called here."""

    def find(name, environ):
        """The host's own look."""
        return f"/made/{name}"                                               # what it finds
    default = sources(ClaudeCli(env, run, find), env, TranscriptReader(env), None)[""]  # the default account
    more = ClaudeAccounts(env, run=run, installed=find).source(AddedSource("claude@o", "claude", "o", str(tmp_path)), default)
    assert (more._cli._run, more._cli._installed) == (run, find)             # the same two, over its own folder
