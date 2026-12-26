"""`model.login_env`: the block a login shell printed, read; and its merge with the process's own
environment. Every value is made up and written out."""
from ade.model.login_env import BEGIN, END, joined_path, merged, parsed      # under test

B, E = f"{BEGIN}\n".encode(), f"\n{END}\n".encode()                          # the markers, each on its own line


def test_the_block_between_the_markers_is_read_and_the_rest_dropped():
    # Catches: a banner or a greeting printed by the start files read as variables, or the block's last entry lost.
    printed = b"Welcome, made-up banner\nA=1\0" + B + b"HOME=/made-up/home\0PATH=/a:/b\0" + E + b"bye\nZ=9\0"
    assert parsed(printed) == {"HOME": "/made-up/home", "PATH": "/a:/b"}     # only the block


def test_a_value_holding_a_line_break_or_an_equals_sign_is_kept_whole():
    # Catches: a line-based read that cuts a multi-line value (a shell function exported by bash) into names.
    printed = B + b"MULTI=first line\nsecond=line\0EQ=a=b=c\0EMPTY=\0" + E     # odd values
    assert parsed(printed) == {"MULTI": "first line\nsecond=line", "EQ": "a=b=c", "EMPTY": ""}


def test_no_markers_or_an_unended_block_is_nothing_read():
    # Catches: a shell that printed nothing (or was cut) taken for an empty environment, which would drop the PATH.
    assert parsed(b"") is None and parsed(b"A=1\0B=2\0") is None             # no block
    assert parsed(B + b"A=1\0") is None and parsed(b"A=1\0" + E) is None     # one marker only


def test_an_empty_block_is_an_empty_environment():
    # Catches: an empty block read as «no block» or as a variable named after the end marker.
    assert parsed(B + E) == {}                                               # read, and empty


def test_undecodable_bytes_are_kept_as_the_process_keeps_them():
    # Catches: a crash on a value that is not UTF-8 (the system's own environment can hold one).
    assert parsed(B + b"ODD=caf\xe9\0" + E) == {"ODD": "caf\udce9"}          # surrogate-escaped, as `os.environ`


def test_the_path_is_the_login_shells_then_the_processs_own_new_entries_none_twice():
    # Catches: the login shell's `claude` folder put behind the process's (the wrong `claude` found first), an entry
    # twice, or an empty entry (the current folder) let in.
    assert joined_path("/home/u/.local/bin:/usr/bin:/usr/bin", "/usr/bin:/opt/x::/bin") == \
        "/home/u/.local/bin:/usr/bin:/opt/x:/bin"
    # Catches: a PATH of the third host cut at the colon of its drives.
    assert joined_path("D:\\app;C:\\a", "C:\\a;;C:\\b", ";") == "D:\\app;C:\\a;C:\\b"


def test_every_other_name_keeps_the_processs_value_and_takes_the_shells_when_it_has_none():
    # Catches: the process's own config folder or runtime folder replaced by the login shell's, or a name the
    # process lacks (the config folder at a desktop start) left out.
    own = {"PATH": "/usr/bin", "HOME": "/made-up/home", "XDG_RUNTIME_DIR": "/run/made-up"}  # a desktop start's
    login = {"PATH": "/home/u/.local/bin:/usr/bin", "HOME": "/elsewhere", "CLAUDE_CONFIG_DIR": "/made-up/cfg",
             "PWD": "/made-up/home", "OLDPWD": "/", "SHLVL": "1", "_": "/usr/bin/env"}  # the login shell's
    assert merged(own, login) == {"PATH": "/home/u/.local/bin:/usr/bin", "HOME": "/made-up/home",
                                  "XDG_RUNTIME_DIR": "/run/made-up", "CLAUDE_CONFIG_DIR": "/made-up/cfg"}
    assert own == {"PATH": "/usr/bin", "HOME": "/made-up/home", "XDG_RUNTIME_DIR": "/run/made-up"}  # unchanged


def test_a_path_on_one_side_only_and_none_at_all():
    # Catches: a PATH invented when neither side has one, or one side's dropped.
    assert merged({}, {"PATH": "/a"}) == {"PATH": "/a"} and merged({"PATH": "/b"}, {}) == {"PATH": "/b"}
    assert merged({"A": "1"}, {"B": "2"}) == {"A": "1", "B": "2"}            # no PATH on either side: none
