"""The environment of an account that a person added (`Env.for_account`), on the three systems: one variable set, what
says who is signed in or which service is asked taken out, and nothing else moved; the environment of the default
account untouched, byte for byte.

Would catch: a default account that begins to get `CLAUDE_CONFIG_DIR` (that moves its `.claude.json`), an added one that
runs on a credential or a provider of the environment (every account would be one), or whose login is sent to the
address of another one's service, a value said, or an account whose folders of the app are not the app's own.
"""
from pathlib import Path                                                     # folders

import pytest                                                                # one case a system

from ade.adapters.env import SESSION_NAMES, Env                              # under test; the first system's
from ade.adapters.macos.env import MacEnv                                    # the second's
from ade.adapters.windows.env import WinEnv                                  # the third's
from tests.fakes.env import FakeEnv                                          # the fake, the same promise

FOLDER = "CLAUDE_CONFIG_DIR"                                                 # the variable of an account's folder
SERVICE = (                                                                  # in the alphabet's order, as they are told
    "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS",  # a gateway's, whole
    "ANTHROPIC_FEDERATION_RULE_ID", "ANTHROPIC_FOUNDRY_API_KEY", "ANTHROPIC_MODEL", "ANTHROPIC_ORGANIZATION_ID",
    "ANTHROPIC_PROFILE", "CLAUDE_CODE_OAUTH_REFRESH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
    "CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST", "CLAUDE_CODE_USE_ANTHROPIC_AWS", "CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD",
    "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_USE_GATEWAY", "CLAUDE_CODE_USE_MANTLE",
    "CLAUDE_CODE_USE_VERTEX")                                                # every switch of a provider
SECRETS = {name: f"made-up-{n}" for n, name in enumerate(SERVICE)}           # no real value
KEPT = {"CLAUDE_CODE_USE_POWERSHELL_TOOL": "1", "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "9", "MY_ANTHROPIC_API_KEY": "x",
        "AWS_PROFILE": "p", "HTTPS_PROXY": "http://p.example"}               # these choose no login
POSIX = {"HOME": "/h", "PATH": "/h/bin:/usr/bin", "LANG": "C.UTF-8", "XDG_DATA_HOME": "/h/data", **KEPT}  # a person's
WIN = {"USERPROFILE": "C:\\Users\\u", "Path": "C:\\bin", "SystemRoot": "C:\\Windows", **KEPT}
HOSTS = [(Env, POSIX, "/h/.claude-work"), (MacEnv, POSIX, "/h/.claude-work"),
         (WinEnv, WIN, "C:\\Users\\u\\.claude-work")]                        # a reader, what it reads, a folder


@pytest.mark.parametrize("reader, given, folder", HOSTS, ids=["linux", "macos", "windows"])
def test_an_added_account_differs_by_its_folder_and_by_nothing_of_a_service(reader, given, folder):
    """Every other variable is the default account's, and so are the app's own folders."""
    own = reader({**given, **SECRETS, FOLDER: "/made-up/current", "CLAUDECODE": "1"})  # one of each kind
    before, account = own.pty_environment(), own.for_account(folder)         # the default's; one more
    assert type(account) is reader                                           # this system's own reader
    after = account.pty_environment()                                        # what its programs get
    assert {n: v for n, v in before.items() if n not in {FOLDER, *SERVICE}} == \
        {n: v for n, v in after.items() if n != FOLDER}                      # nothing else is gone, or new
    assert after[FOLDER] == folder and str(account.config_dir()) == folder   # its own
    assert not set(SERVICE) & set(account.environment()) and not SESSION_NAMES & set(after)  # none is left
    assert KEPT.items() <= after.items()                                     # nor one too many gone
    assert account.app_dirs() == own.app_dirs() and account.home() == own.home()  # the app is one


@pytest.mark.parametrize("reader, given, folder", HOSTS, ids=["linux", "macos", "windows"])
def test_the_default_account_keeps_its_environment_byte_for_byte(reader, given, folder):
    """The same mapping before and after, with a service's names and the folder as they were launched: set, or not."""
    for launched in (given, {**given, **SECRETS}, {**given, FOLDER: "/made-up/current"}):  # three starts
        source, own = dict(launched), reader(launched)                       # as the process gives it
        before = (list(own.pty_environment().items()), own.environment())    # in its order too
        own.for_account(folder), own.credentials()                           # an account is added
        assert (list(own.pty_environment().items()), own.environment()) == before and launched == source
        assert (FOLDER in own.pty_environment()) == (FOLDER in launched)     # never set for it


def test_what_is_taken_out_is_told_by_name_and_only_when_it_holds_something():
    """Each by its name, in one order; an empty one signs nobody in; the fake says what a test gave it."""
    assert Env({**POSIX, **SECRETS}).credentials() == SERVICE                # names, never a value
    one = Env({**POSIX, "ANTHROPIC_AUTH_TOKEN": "x", "ANTHROPIC_API_KEY": ""})  # one set, one empty
    assert one.credentials() == ("ANTHROPIC_AUTH_TOKEN",)                    # the one that signs in
    assert Env(POSIX).credentials() == () == Env({**POSIX, **SECRETS}).for_account("/a").credentials()  # none is set
    assert WinEnv({**WIN, "anthropic_api_key": "x"}).credentials() == ("ANTHROPIC_API_KEY",)  # read without case there
    fake = FakeEnv(Path("/t"))                                               # the fake
    fake.signed = ("ANTHROPIC_API_KEY",)                                     # as a test sets it
    assert fake.credentials() == ("ANTHROPIC_API_KEY",) and fake.for_account("/a").credentials() == ()  # none is left
    assert fake.for_account("/a").pty_environment() == {**fake.pty_environment(), FOLDER: "/a"}  # one variable apart
    assert fake.for_account("/a").config_dir() == Path("/a") and fake.config_dir() == Path("/t/claude-config")
