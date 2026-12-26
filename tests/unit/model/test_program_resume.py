"""How a program says it can be brought back (`model/terminal/program_resume`): OSC 7577, revision 0.6. Each test names
the section of the specification it holds. Would catch: a command run at the next start because a file that holds it was
shown, or an old recording was; an old command kept after the program said another; arguments glued into a shell line.
"""
import base64                                                                # the arguments, as they are sent
import random                                                                # noise, from fixed seeds
from hashlib import sha256                                                   # a program's side of the checksum

import pytest                                                                # the tables

from ade.model.terminal.program_resume import Resume, Resumes, apply, gone, is_token  # under test
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences
from tests.unit.model.test_terminal_cuts import CUTS, TOKEN as RE_SIGNED     # what a real program sent

TOKEN, NOW = "dummy-token-replace-me", 1795543200                            # those of «Examples»
NVIM = Resume(74877, ("nvim",))                                              # a program that says no more than its name
HELD = Resumes((NVIM,), ((74877, NOW - 5),))                                 # as said five seconds before


def words(*texts: str) -> str:
    """Arguments as a report holds them."""
    return ",".join(base64.b64encode(one.encode()).decode() for one in texts)


def signed(body: str, token: str = TOKEN) -> str:
    """A report, signed as a program does it."""
    return f"\x1b]7577;{body}:mac={sha256(f'{body}:{token}'.encode()).hexdigest()}\x1b\\"


def nvim(rest: str = "argv=bnZpbQ==", pid: "int | str" = 74877, time: "int | str" = NOW) -> str:
    """A signed report of one process, `rest` its own part."""
    return signed(f"pid={pid}:time={time}:{rest}")


def told(text: str, held: Resumes = Resumes(), now: float = NOW, token: str = TOKEN, windows: bool = False) -> Resumes:
    """The records after a program wrote `text`."""
    return apply(held, read(b"", text.encode())[0], token, now, windows)


@pytest.mark.parametrize("report, kept", [
    ("pid=74877:time=1795543200:argv=bnZpbQ==,LVM=,L2hvbWUvdXNlci8ubG9jYWwvc3RhdGUvbnZpbS9zZXNzaW9ucy84ZjJjMWQudmlt"
     ":mac=9dbb99bfb856749a87563839d7ce9062818d78cf25909db93f309e0cd3b1909b",
     (Resume(74877, ("nvim", "-S", "/home/user/.local/state/nvim/sessions/8f2c1d.vim")),)),
    ("pid=74877:time=1795543200:clear=1:mac=c30603369f98fef581a4098be889175b0c74f0641e49f8b25f4326cb38f97c93", ()),
    ("pid=74877:time=1795543200:argv=bGF6eWdpdA==:cwd=L2hvbWUvdXNlci9zcmMvcHJvamVjdA=="
     ":mac=35cb909805c380336efd3689a125acc774a9dec8422a1d21492ebec06ca758e1",
     (Resume(74877, ("lazygit",), "/home/user/src/project"),)),
    ("pid=90412:time=1795543200:argv=cmVzdW1lLXdyYXA=,c3No,ZGV2Ym94"
     ":mac=e76149d0ba54a83570ffab0583867dacdfa23928ba9d18604f0badea88b62b65",
     (NVIM, Resume(90412, ("resume-wrap", "ssh", "devbox")))),
])
def test_the_valid_examples(report, kept):
    # Catches: a checksum computed in another way than every program does, «Examples», «mac».
    for end in ("\x1b\\", "\x07"):                                           # «Conventions»: both end a sequence
        assert told(f"\x1b]7577;{report}{end}", HELD).kept == kept           # over a record of the first process


@pytest.mark.parametrize("report, effect", [
    (f"\x1b]7577;pid=74877:time={NOW}:argv=bnZpbQ==:mac={'0' * 64}\x1b\\", "ignored"),  # the checksum does not match
    (f"\x1b]7577;pid=74877:time={NOW}:argv=bnZpbQ==\x1b\\", "ignored"),      # there is none
    (f"\x1b]7577;mac={'0' * 64}:pid=74877:time={NOW}:argv=bnZpbQ==\x1b\\", "ignored"),  # it is not the last
    (nvim(time=1000000000), "ignored"),                                      # too far from the terminal's clock
    (signed("pid=74877:argv=bnZpbQ=="), "ignored"),                          # no time to check
    (nvim("argv=Li9ydW4uc2g="), "rejected"),                                 # `./run.sh`: a relative path
    (nvim("argv=bnZpbQ==:clear=1"), "rejected"),                             # both of the two
    (nvim("argv=bnZpbQ==:cwd=cHJvamVjdA=="), "rejected"),                    # `project`: a relative folder
    (nvim("argv=bnZpbQ==:need=later"), "rejected"),                          # something not known here
    ("\x1b]7577;?\x1b\\", "ignored"),                                        # «Syntax»: kept for later
])
def test_the_invalid_examples(report, effect):
    # Catches: a report nobody signed that removes a record, a rejected one that leaves the old command in place.
    after = told(report, HELD)                                               # over a record of the same process
    assert after == HELD if effect == "ignored" else after.kept == ()        # «Records»
    assert told(report).kept == ()                                           # and it makes none of its own


def test_a_report_with_one_byte_changed_is_ignored():
    # Hostile: a recorded report with another command put in. What must hold: whatever byte is changed, no effect.
    report = nvim(f"argv={words('nvim', '-S', '/tmp/x.vim')}").encode()      # a good one
    assert told(report.decode()).kept                                        # it is
    for at in range(len(report)):                                            # each byte in turn, the frame's too
        changed = report[:at] + bytes([report[at] ^ 1]) + report[at + 1:]    # into its neighbour
        assert apply(HELD, read(b"", changed)[0], TOKEN, NOW) == HELD        # «mac»: not even a removal


@pytest.mark.parametrize("token", ["", "a" * 21, "a" * 65, "dummy token replace me", "dummy-token-replace-mé"])
def test_no_token_no_records(token):
    # Hostile: a terminal without a token, or with a poor one. What must hold: nothing is accepted, since anyone who
    # knows that it is empty could sign, «Token environment variable».
    assert not is_token(token)                                               # not one
    assert told(signed(f"pid=1:time={NOW}:argv=bnZpbQ==", token), HELD, token=token) == HELD  # though it matches


def test_what_a_token_is():
    # Catches: a token refused at its shortest or its longest, and another terminal's accepted.
    assert is_token("a" * 22) and is_token("Z9_-" * 16) and is_token(TOKEN)  # 22 to 64 characters
    assert told(nvim(), token="another-token-of-another").kept == ()         # each terminal has its own


@pytest.mark.parametrize("spoilt", [str.upper, lambda mac: mac[:-1], lambda mac: mac + "0", lambda mac: ""])
def test_a_checksum_in_another_form_is_none(spoilt):
    # Catches: a comparison looser than the text: capitals, a character too few or too many, nothing.
    body, _, mac = nvim()[7:-2].rpartition("=")                              # a good one, taken apart
    assert told(f"\x1b]7577;{body}={spoilt(mac)}\x1b\\", HELD) == HELD       # ignored


@pytest.mark.parametrize("time, now, taken", [
    (NOW, NOW, True), (NOW, NOW + 60, True), (NOW, NOW - 60, True), (NOW, NOW + 59.9, True),  # «time»: 60 seconds
    (NOW, NOW + 60.5, False), (NOW, NOW + 61, False), (NOW, NOW - 61, False),  # and no more
    (0, 30, False), ("x", 30, False),                                        # also on a PC that lost its clock
    (f"0{NOW}", NOW, False), (f"+{NOW}", NOW, False), (f"{NOW}.0", NOW, False), ("", NOW, False), ("now", NOW, False),
    ("9" * 16, NOW, False), ("9" * 5000, NOW, False),                        # too large for anything to hold
])
def test_only_a_report_of_this_minute_counts(time, now, taken):
    # Hostile: `cat` of a recording made in this very terminal: signed, and old. What must hold: it is ignored.
    assert bool(told(nvim(time=time), now=now).kept) == taken


def test_two_times_that_hold_reject_and_one_that_does_not_ignores():
    # Catches: a record removed by a report whose time was never checked, «Records».
    assert told(nvim(time=f"{NOW}:time={NOW}"), HELD).kept == ()             # a key twice, and both are now
    assert told(nvim(time=f"{NOW}:time=1"), HELD) == HELD                    # one is not
    assert told(nvim(time=f"1:time={NOW}"), HELD) == HELD                    # nor the first


def test_an_earlier_report_never_replaces_a_later_one():
    # Hostile: the report before the last, shown again within the minute. What must hold: ignored, «time», also when the
    # later one cleared or was rejected. The same second is not earlier.
    earlier = nvim(f"argv={words('old')}", time=NOW - 1)                     # signed and fresh
    for later in (nvim(), nvim("clear=1"), nvim("argv=!")):                  # accepted, cleared, rejected
        after = told(later)                                                  # what stands
        assert told(earlier, after) == after                                 # goes on standing
    assert told(nvim(f"argv={words('new')}"), told(nvim())).kept == (Resume(74877, ("new",)),)  # the same second
    other = told(nvim(pid=5, time=NOW - 1), told(nvim()))                    # each process has its own order
    assert [one.pid for one in other.kept] == [74877, 5]


@pytest.mark.parametrize("rest", [
    "", "x=1", "argv", "argv=bnZpbQ==:x", "argv=bnZpbQ==:", ":argv=bnZpbQ==", "argv=bnZpbQ==::x=1",  # neither of the
    #                                                                          two, no `=`, an empty pair
    " argv=bnZpbQ==", "argv =bnZpbQ==", "argv= bnZpbQ==", "argv=bnZpbQ== ",  # blanks: this protocol allows none
    "ARGV=bnZpbQ==", "argv=bnZpbQ==:x1=1", "argv=bnZpbQ==:x=a b", "argv=bnZpbQ==:x=é", "argv=bnZpbQ==:=1",
    "argv=bnZpbQ==:argv=bnZpbQ==", "argv=bnZpbQ==:x=1:x=1",                  # a key twice, also one nobody knows
    f"mac={'0' * 64}:argv=bnZpbQ==",                                         # the checksum's too
    "clear=0", "clear=", "clear=11", "clear=yes", "argv=bnZpbQ==:clear=0",   # `clear` has one value
    "argv=", "argv=,bnZpbQ==", "argv=bnZpbQ==,=", "argv=bnZpbQ=", "argv=bnZpbQ==,L", "argv=bnZpb-Q_",  # no base64
    "argv=//8=", "argv=bnZpbQ==,gICA", "argv=bnZpbQ==,7aCA",                 # bytes that are no text; half a pair
    "argv=bnZpbQ==:cwd=", "argv=bnZpbQ==:cwd=cHJvamVjdA==", "argv=bnZpbQ==:cwd=!", "argv=bnZpbQ==:cwd=Lw=",
    "argv=bnZpbQ==:need=", "argv=bnZpbQ==:need=,", "argv=bnZpbQ==:need=cwd,", "argv=bnZpbQ==:need=Cwd",
    "argv=bnZpbQ==:need=cwd,later", "argv=bnZpbQ==:later=1:need=later",      # also when it is there: it is not known
])
def test_a_report_that_is_not_fit_removes_what_its_process_said(rest):
    # Catches: a parser that takes what it can: the program's command has changed, and the old one would be run,
    # «Syntax», «Keys», «Records».
    other = Resume(5, ("other",))                                            # somebody else's
    after = told(nvim(rest), Resumes((NVIM, other), HELD.times))             # signed, and of this minute
    assert after.kept == (other,)                                            # only its own is gone


@pytest.mark.parametrize("control", ["\n", "\r", "\t", "\0", "\x1b", "\x7f", "\x85", "\x9b"])
def test_no_control_character_comes_through(control):
    # Hostile: a line break that would end a command and begin another in a shell. What must hold: rejected, «Keys».
    assert told(nvim(f"argv={words('nvim', f'a{control}b')}"), HELD).kept == ()  # in an argument
    assert told(nvim(f"argv={words(f'n{control}')}"), HELD).kept == ()       # in the program's name
    assert told(nvim(f"argv=bnZpbQ==:cwd={words(f'/a{control}')}"), HELD).kept == ()  # in the folder


@pytest.mark.parametrize("argv", [
    ("nvim",), ("/usr/bin/nvim", "-S", "x"), ("my tool", ""), ("a", "", "", "b"),  # empty, except the first
    ("env", "A=1", "$(reboot)", "a; b", "`id`", "'\"\\", "*", "-", "~", "&& rm -rf /"),  # text, and it stays text
    ("a", "è ✓ 字", "\u202egnp.exe", "\u200b"),                               # also what `safe_text` must write out
    (".tool",), ("...",), ("+x",), ("a-b",), ("@x",), ("7z",),               # names, though odd ones
])
def test_each_argument_arrives_as_it_was(argv):
    # Hostile: arguments that mean something to a shell. What must hold: a list, element by element, never a line.
    for text in (words(*argv), words(*argv).replace("=", "")):               # the padding is optional, «Keys»
        assert told(nvim(f"argv={text}")).kept == (Resume(74877, argv),)


@pytest.mark.parametrize("program", ["", "-c", "--version", "./run.sh", "../x", "bin/x", "~/x", ".", "..", "x/",
                                     "C:x", "C:\\x", "C:/x", "a\\b", "\\x", "\\\\server\\share\\x"])
def test_a_program_that_depends_on_where_it_is_started_is_refused(program):
    # Catches: a command that is another one in another folder, or an option taken for a program, «Keys».
    assert told(nvim(f"argv={words(program, 'x')}"), HELD).kept == ()


@pytest.mark.parametrize("path, whole", [
    ("C:\\Users\\me\\code", True), ("C:/Users/me/code", True), ("z:\\", True), ("\\\\server\\share\\code", True),
    ("\\\\server\\share", True),                                             # «Conventions»: a drive, or a share
    ("\\code", False), ("/code", False), ("C:code", False), ("/C:/Users/me", False), ("\\\\server", False),
    ("\\\\server\\", False), ("\\\\?\\C:\\x", False), ("\\\\.\\pipe\\x", False), ("//server/share/x", False),
])
def test_what_a_whole_path_is_on_windows(path, whole):
    # Catches: a path read from the root of whatever drive is the current one, or a device taken for a folder.
    folder = told(nvim(f"argv=bnZpbQ==:cwd={words(path)}"), windows=True).kept
    assert folder == ((Resume(74877, ("nvim",), path),) if whole else ())    # as a folder
    assert bool(told(nvim(f"argv={words(path)}"), windows=True).kept) == whole  # and as a program
    assert told(nvim(f"argv={words('code')}"), windows=True).kept            # a name is one there too


@pytest.mark.parametrize("rest", ["argv=bnZpbQ==:need=cwd", "need=pid,time,mac,argv,cwd,clear,need:argv=bnZpbQ==",
                                  "later=1:argv=bnZpbQ==", "argv=bnZpbQ==:x=", "argv=bnZpbQ==:x=="])
def test_what_is_not_known_is_passed_over_unless_it_is_needed(rest):
    # Catches: a report of a later revision refused, «Syntax»: that is how the protocol grows.
    assert told(nvim(rest)).kept == (NVIM,)
    assert told(signed(f"{rest}:time={NOW}:pid=74877")).kept == (NVIM,)      # in any order


@pytest.mark.parametrize("pid", ["0", "074877", "-1", "", "x", "2147483648", "9" * 16, "9" * 5000])
def test_a_report_of_no_process_changes_nothing(pid):
    # Catches: a record nobody owns, that no end of a process would ever remove; a number that raises, «Records».
    assert told(nvim(pid=pid), HELD) == HELD                                 # rejected, and there is no owner
    assert told(signed(f"time={NOW}:argv=bnZpbQ=="), HELD) == HELD           # the same with no pid at all
    assert told(nvim(pid=2147483647)).kept                                   # the largest there is


def test_two_processes_named_lose_both():
    # Catches: a guess at which of the two was meant.
    both = told(nvim(pid=5), HELD)                                           # a record each
    assert told(nvim(pid="5:pid=74877"), both).kept == ()                    # a key twice, and both are named


def test_each_process_has_one_record_and_the_latest_is_last():
    # Catches: two commands for one process; an order from which nobody can tell who spoke last, «Records».
    held = told(nvim(pid=1) + nvim(pid=2) + nvim(pid=3) + nvim(f"argv={words('b')}", pid=1))  # the first one again
    assert [(one.pid, one.argv[0]) for one in held.kept] == [(2, "nvim"), (3, "nvim"), (1, "b")]
    assert [one.pid for one in told(nvim("clear=1", pid=3), held).kept] == [2, 1]  # cleared: that one
    assert [one.pid for one in gone(held, 2).kept] == [3, 1]                 # ended by itself, «pid»
    assert gone(held, 99) == held                                            # not one of them


def test_no_other_sequence_changes_a_record():
    # Hostile: a file with resets and prompts in it. What must hold: nothing, «Records»: none of them is signed.
    for other in ("\x1bc", "\x1b[!p", "\x1b[?1049h", "\x1b[?1049l", "\x1b[2J", "\x1b[3J", "\x1b]133;A\x07",
                  "\x1b]133;D;0\x07", "\x1b]7501;state=clear\x07", "\x1b]7577\x07", "\x1b]7577;\x07", "\x1b]7\x07",
                  nvim("clear=1").replace("]", "P")):                        # the last is signed, in another kind
        assert told(other, HELD) is HELD                                     # the very same


def test_the_sizes_that_must_be_accepted():
    # Catches: a report within «Limits» refused; one longer than the reader holds that removes a record.
    many = tuple(["nvim"] + ["x"] * 63)                                      # 64 elements
    assert told(nvim(f"argv={words(*many)}")).kept == (Resume(74877, many),)
    long = nvim(f"argv={words('nvim', 'x' * 1446)}")                         # and 2048 bytes in all
    assert 2045 <= len(long) <= 2048 and told(long).kept                     # the smallest limit a terminal may have
    assert told(nvim(f"argv={words('nvim', 'x' * 5900)}")).kept              # more is welcome
    assert told(nvim(f"argv={words('nvim', 'x' * 6200)}"), HELD) == HELD     # past the reader's: never seen whole


def test_records_and_times_have_a_bound():
    # Hostile: a program that has the token and reports for ever, as a new process each time. What must hold: the memory
    # does not grow, the latest stay; a time is forgotten once nothing earlier could still be accepted.
    held = told("".join(nvim(pid=pid) for pid in range(1, 3001)))            # three thousand in a second
    assert [one.pid for one in held.kept] == list(range(2937, 3001))         # the last sixty-four
    assert len(held.times) == 1024 and held.times[-1] == (3000, NOW)         # and more of the times
    later = told(nvim(pid=1, time=NOW + 100), held, now=NOW + 100)           # the next minute
    assert len(later.times) == 64 and later.times[-1] == (1, NOW + 100)      # only of those with a record


def test_what_codex_sends():
    # Catches: a report of a real program that is not taken. It names its own program by the full path.
    session = "00000000-0000-4000-8000-000000000001"                         # made up
    held = told(CUTS["codex-resume"], now=1797891356.2, token=RE_SIGNED)     # the end of its first turn
    assert held.kept == (Resume(31640, ("/root/codexpkg/bin/codex", "resume", session), "/root/w3"),)
    assert told(CUTS["codex-leaves"], held, 1797891358.9, RE_SIGNED).kept == ()  # the person quits
    own = told(CUTS["codex-resume-own-server"], now=1797891431, token=RE_SIGNED)  # an option it was started with
    assert own.kept[0].argv[1:] == ("resume", session, "--no-daemon")        # comes along
    assert told(CUTS["codex-resume"], token=RE_SIGNED).kept == ()            # and seen another day: nothing


def test_no_argument_and_no_folder_is_in_a_repr():
    # Catches: an argument with a secret in it, «Restoring», that reaches a log or an error text.
    held = told(nvim(f"argv={words('nvim', 'a-secret')}:cwd={words('/a-folder')}"))
    assert held.kept[0].argv[1] == "a-secret" and "a-" not in repr(held)     # there, and not shown


@pytest.mark.parametrize("seed", range(40))
def test_signed_noise_never_raises_and_never_makes_an_unfit_record(seed):
    # Hostile: a program that has the token and writes nonsense. What must hold: no error, and whatever is kept has a
    # process, a program, texts without controls and a folder that says where it is.
    chance = random.Random(seed)                                             # the same at every run
    parts = ["pid=7", "pid=8", f"time={NOW}", "argv=", "bnZpbQ==", ",", "=", ":", "clear=1", "cwd=", words("/x"),
             "need=", "cwd", "x=1", words("a\nb"), words("-x"), "9", "é", " "]  # what matters, whole or not
    held, seen = Resumes(), 0                                                # nothing yet
    for _ in range(400):                                                     # one after the other
        body = f"pid=7:time={NOW}:argv=bnZpbQ==" * (chance.random() < 0.8)   # most begin well
        held = told(signed(body + "".join(chance.choice(parts) for _ in range(chance.randrange(5)))), held)
        for one in held.kept:                                                # whatever came of it
            assert one.pid > 0 and one.argv[0] == "nvim" and (one.cwd or "/x").startswith("/x")
            assert not any(ord(letter) < 32 for text in one.argv for letter in text)
        seen += bool(held.kept)                                              # and something did
    assert seen > 20
