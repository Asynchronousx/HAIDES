"""OSC 7501 «Program Status» (`model/terminal/program_status`, and the grammar in `report`), read from the bytes a
terminal gets. Each test names the section of the specification it holds (revision 0.4 of 10 Oct 2026). Would catch: a
state shown that no program said, a report applied in part, a child's report written on the root, records without end.
"""
import base64                                                                # the free texts
import random                                                                # hostile reports, from fixed seeds

import pytest                                                                # the tables

from ade.model.terminal import program_status                                # under test
from ade.model.terminal.program_status import KINDS, RECORDS_MAX, STATES, Record, Records, app_of, apply, ended, \
    most_urgent
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences

ST = "\x1b\\"                                                                # the usual end of a report
BEL = "\x07"                                                                 # and the other one


def b64(words: "str | bytes") -> str:
    """A free text as a report carries it."""
    raw = words if isinstance(words, bytes) else words.encode()              # bytes, for what is no text
    return base64.b64encode(raw).decode()                                    # the standard alphabet, padded


def sent(data: str, after: Records = Records()) -> Records:
    """The records of a terminal that is sent `data`."""
    return apply(after, read(b"", data.encode("latin-1"))[0])                # one character, one byte


def report(*bodies: str, after: Records = Records(), end: str = ST) -> Records:
    """The records after these reports, each a sequence of its own."""
    return sent("".join(f"\x1b]7501;{body}{end}" for body in bodies), after)


def states(records: Records) -> "dict[str, str]":
    """What each record says, by its id."""
    return {one.id: one.state for one in records.kept}


BEFORE = Record("", "blocked", kind="question", app="before")                # what an ignored report must not touch
HELD = Records((BEFORE,), True)                                              # a terminal that holds it


# «Syntax»

@pytest.mark.parametrize("body, expected", [
    ("state=idle", Record("", "idle")),                                      # the shortest one
    ("app=brew:state=working", Record("", "working", app="brew")),           # the keys in any order
    (" state = working :\tapp\t=\tbrew ", Record("", "working", app="brew")),  # blanks around keys and values
    ("state=working:app=brew\n:kind=\xa0", Record("", "working")),           # a space or a tab, and nothing else
    ("state=working:new=x:zzz=1.2", Record("", "working")),                  # MUST: unknown keys are ignored
    ("state=idle:state=working", Record("", "working")),                     # a repeated key: the last one wins
    ("state=working:garbage:app=brew", Record("", "working", app="brew")),   # no `=`: that pair alone is skipped
    ("state=working:msg:title", Record("", "working")),                      # also when what is left is a known key
    ("state=working:msg=QU D", Record("", "working")),                       # and a byte that no value may hold
    ("state=working:=x:app=brew", Record("", "working", app="brew")),        # an empty key: the same
    ("state=working:State=idle:x1=2", Record("", "working")),                # a key outside its letters: the same
    ("state=working:app=a b:kind=;", Record("", "working")),                 # a byte outside a value's: the same
    ("state=working::", Record("", "working")),                              # nothing between two colons: the same
    ("state=working:msg=", Record("", "working", msg="")),                   # an empty value is a value
])
def test_the_pairs_of_a_report(body, expected):
    """A pair that cannot be read costs that pair, never the rest of the report."""
    for end in (ST, BEL):                                                    # either end is one
        assert report(body, end=end, after=HELD).kept == (expected,)


@pytest.mark.parametrize("words", ["Installing updates", "Ab", "Abc", "è fatto ✓ 完了", "\u202ea text turned round",
                                   "<b>&amp;</b>"])
def test_a_free_text_is_base64_of_utf8_padded_or_not(words):
    """What comes out is the text as it was written: making it safe to show is `safe_text`'s work."""
    for value in (b64(words), b64(words).rstrip("=")):                       # the padding is optional
        (one,) = report(f"state=working:msg={value}:title={value}").kept     # as either text
        assert (one.msg, one.title) == (words, words)


UNFIT = {"not base64": "....", "the other alphabet": "_-_-", "one letter over": "QUJDR", "padding in part": "QQ=",
         "padding inside": "QQ==QUJD", "not UTF-8": b64(b"\xff\xfe"), "half a letter": b64("è".encode()[:1]),
         "an overlong form": b64(b"\xc0\xaf"), "a surrogate": b64(b"\xed\xa0\x80"), "a line break": b64("one\ntwo"),
         "a return": b64("one\rtwo"), "a tab": b64("one\ttwo"), "a zero": b64("\0"), "an escape": b64("\x1b[2J"),
         "a delete": b64("one\x7f"), "the first of C1": b64("\x80"), "the last of C1": b64("\x9f")}


@pytest.mark.parametrize("value", UNFIT.values(), ids=UNFIT)
@pytest.mark.parametrize("key", ["msg", "title"])
def test_a_report_with_an_unfit_text_is_discarded_whole(key, value):
    """«Nothing from a discarded report is applied», and «Security» (MUST): not its state either, wherever the text
    stands, and also when a later pair of the same key is good."""
    for body in (f"state=done:{key}={value}", f"{key}={value}:state=done", f"state=done:{key}={value}:{key}=QUJD"):
        assert report(body, after=HELD) == HELD                              # as if it had not come


# «Records and ids»

def test_a_report_replaces_its_record_whole():
    """A key missing from the report is missing from the record."""
    first = report(f"state=blocked:kind=auth:progress=4:app=brew:title={b64('A')}:msg={b64('B')}")
    assert first.kept == (Record("", "blocked", "auth", 4, "brew", "A", "B"),)  # all seven
    assert report("state=working", after=first).kept == (Record("", "working"),)  # none left over


@pytest.mark.parametrize("path", ["a", "build/test", "a.b+c_d-1", "A" * 32, "/".join("abcdefgh"), "..", "0"])
def test_an_id_names_its_own_record_beside_the_root(path):
    """Root and children stand at the same time."""
    assert states(report("state=idle", f"state=blocked:id={path}")) == {"": "idle", path: "blocked"}


@pytest.mark.parametrize("pair", ["id=", "id", "id = ", "id=/", "id=a/", "id=/a", "id=a//b", "id=a b", "id=a,b",
                                  "id=a=", "id=a\xe8", "id=" + "A" * 33, "id=" + "/".join("abcdefghi"), "id=a:id=b/"])
def test_a_malformed_id_never_falls_back_to_the_root(pair):
    """The report is ignored, though a pair written as badly under another key would only be skipped."""
    for body in (f"state=done:{pair}", f"{pair}:state=clear"):               # nor does it clear anything
        assert report(body, after=HELD) == HELD


@pytest.mark.parametrize("sequence, left", [
    ("\x1bc", {}),                                                           # RIS: every record goes
    ("\x1b[!p", {"": "working", "a": "done"}),                               # DECSTR: none
    ("\x1b[?1049h", {"": "working", "a": "done"}),                           # the alternate screen: none
    ("\x1b[?1049l", {"": "working", "a": "done"}),                           # and back
])
def test_records_belong_to_the_terminal_not_to_a_screen(sequence, left):
    """Only the full reset removes them."""
    assert states(sent(sequence, report("state=working", "state=done:id=a"))) == left


# «States»

ALL = Records(tuple(Record(one, one) for one in STATES), True)               # one record in each state


@pytest.mark.parametrize("body", ["app=brew", "state=", "state=paused", "state=Idle", "state=wor king", "", "state",
                                  "status=idle"])
def test_a_report_with_no_known_state_is_ignored(body):
    """MUST: «so a state added later never turns into idle»."""
    assert report(body, after=HELD) == HELD


def test_clear_is_no_end():
    """What Claude Code sends when a session of its own background is joined: `clear`, then what it is doing."""
    joined = report("state=clear", "state=done:app=claude-code")             # as seen on Windows
    assert states(joined) == {"": "done"} and joined.reported                # it speaks, and is listened to
    assert states(report("state=working", after=report("state=clear", after=joined))) == {"": "working"}  # and again


def test_the_words_of_a_program_are_in_no_repr():
    """Hostile to the person, not to us: a command with a password in it, waiting for a yes. What must hold: it is there
    for the row to show, and in nothing that a log or an error text could take over by its `repr`."""
    said = f"\x1b]7501;state=blocked:kind=permission:title={b64('a-topic')}:msg={b64('login --with a-secret')}\x07"
    found = read(b"", said.encode())[0]                                      # still in base64
    (one,) = apply(Records(), found).kept                                    # and as text
    assert (one.title, one.msg) == ("a-topic", "login --with a-secret")      # whole
    for shown in (repr(found), repr(one), repr(Records((one,))), f"{one}"):  # what a careless line would write
        assert not any(word in shown for word in ("topic", "secret", b64("a-topic"), b64("login --with a-secret")))


def test_clear_removes_the_record_and_all_beneath_it():
    """`clear` is no state: no record ever holds it."""
    paths = ["a", "a/b", "a/b/c", "ab", "a-b", "b"]                          # `ab` only starts with the same letter
    held = report("state=idle", *(f"state=working:id={path}" for path in paths))  # and the root
    assert [*states(report("state=clear:id=a", after=held))] == ["", "ab", "a-b", "b"]
    assert [*states(report("state=clear:id=a/b", after=held))] == ["", "a", "ab", "a-b", "b"]
    assert report("state=clear:id=none", after=held) == held                 # nothing there: nothing done
    assert report("state=clear:app=x", after=held).kept == ()                # with no id: all of them


@pytest.mark.parametrize("after", [ended(ALL), sent("\x1b]133;A\x07", ALL), sent("\x1b]133;A;cl=m;aid=1\x1b\\", ALL)],
                         ids=["the process ended", "a new prompt", "a new prompt with its keys"])
def test_what_ran_is_dropped_with_its_process_and_at_a_new_prompt(after):
    """MUST for `working` and `blocked`; `idle` MAY go, and does; `done` and `error` survive both."""
    assert states(after) == {"done": "done", "error": "error"} and after.reported  # and OSC 9;4 stays over


@pytest.mark.parametrize("mark", ["133;B", "133;C", "133;D;0", "133;Ab", "133", "1330;A", "633;A"])
def test_no_other_mark_of_a_shell_drops_anything(mark):
    """Only the start of a prompt says that what ran is over."""
    assert sent(f"\x1b]{mark}\x07", ALL) == ALL


# «Keys»

@pytest.mark.parametrize("state", STATES)
def test_kind_and_progress_only_where_they_mean_something(state):
    """`kind` with `blocked` only, `progress` with `working` or `blocked` only: ignored otherwise."""
    (one,) = report(f"state={state}:kind=auth:progress=40").kept             # both given
    assert (one.state, one.kind) == (state, "auth" if state == "blocked" else None)
    assert one.progress == (40 if state in ("working", "blocked") else None)


@pytest.mark.parametrize("kind", [*KINDS, "review", "", "Auth"])
def test_an_unknown_kind_is_as_if_absent(kind):
    """The record stands: it is `blocked`, and nothing is made up about why."""
    assert report(f"state=blocked:kind={kind}").kept == (Record("", "blocked", kind if kind in KINDS else None),)


@pytest.mark.parametrize("written, percent", [("0", 0), ("7", 7), ("100", 100), ("101", None), ("-1", None), ("", None),
                                              ("4.5", None), ("007", None), ("40%", None), ("999999999", None)])
def test_progress_is_an_integer_from_0_to_100(written, percent):
    """«Anything else is treated as absent»: the program is busy, how far is not known."""
    assert report(f"state=working:progress={written}").kept == (Record("", "working", progress=percent),)


@pytest.mark.parametrize("written, app", [("cargo", "cargo"), ("a.b+c_d-1", "a.b+c_d-1"), ("a" * 32, "a" * 32),
                                          ("a/b", None), ("a,b", None), ("", None)])
def test_an_app_outside_its_characters_is_as_if_absent(written, app):
    """A name to group by, never a label."""
    assert report(f"state=idle:app={written}").kept == (Record("", "idle", app=app),)


def test_a_record_takes_its_app_from_its_nearest_ancestor():
    """MUST, «Records and ids»: the nearest one that has it, over parents that do not exist; the root last."""
    held = report("state=idle:app=root", "state=idle:id=a:app=mine", "state=idle:id=a/b", "state=idle:id=a/x/y/z",
                  "state=idle:id=b/c", "state=idle:id=a/b/c:app=own")
    assert {one.id: app_of(held, one) for one in held.kept} == {
        "": "root", "a": "mine", "a/b": "mine", "a/x/y/z": "mine", "b/c": "root", "a/b/c": "own"}
    orphan = report("state=idle:id=a/b")                                     # nobody above it said
    assert app_of(orphan, orphan.kept[0]) is None                            # and nothing is made up


# «Feature detection»

@pytest.mark.parametrize("body", ["?", "?:states=idle,working,done,blocked,error:kinds=permission,question,auth",
                                  "?:state=done"])
def test_neither_a_question_nor_our_answer_echoed_is_a_report(body):
    """Hostile: what looks like ours, and one with a state in it. What must hold: no record is made or changed, and
    OSC 9;4 still stands in. (What a question gets is held by `test_terminal_answers`.)"""
    assert report(body, after=HELD) == HELD                                  # nothing is touched
    assert report(body) == Records()                                         # as if nothing had come
    assert states(sent("\x1b]9;4;3\x07", report(body))) == {"": "working"}   # the stand-in is not over


# «Limits»

FULL = "state=done:pad="                                                     # an unknown key fills a report up
WHOLE = 4096 - len("\x1b]7501;" + FULL + ST)                                 # what is left of the whole sequence


@pytest.mark.parametrize("fits, breaks", [
    (FULL + "a" * WHOLE, FULL + "a" * (WHOLE + 1)),                          # the whole sequence, its ends counted
    ("state=done:" + "k" * 16 + "=1", "state=done:" + "k" * 17 + "=1"),      # a key, known or not
    ("state=done:msg=" + b64("m" * 2048), "state=done:msg=" + b64("m" * 2049)),  # a message, decoded
    ("state=done:msg=" + b64("m" * 2047), "state=done:msg=" + b64("m" * 2049).rstrip("=")),  # 2732 as written
    ("state=done:msg=" + b64("m" * 2048), "state=done:msg=" + "A" * 2736),   # and one longer as written
    ("state=done:title=" + b64("t" * 192), "state=done:title=" + b64("t" * 193)),  # a title: both limits at once
    ("state=done:app=" + "a" * 32, "state=done:app=" + "a" * 33),            # an app
    ("state=done:id=" + f"{'a' * 32}/" * 3 + "b" * 29, "state=done:id=" + f"{'a' * 32}/" * 3 + "b" * 30),  # 128 in all
    ("state=done:id=" + "a" * 32, "state=done:id=" + "a" * 33),              # a segment
    ("state=done:id=" + "/".join("abcdefgh"), "state=done:id=" + "/".join("abcdefghi")),  # eight levels
])
def test_a_report_that_breaks_a_limit_is_discarded_whole(fits, breaks):
    """The largest that fits is read; one more is not, and touches no record."""
    kept = report(fits, after=HELD).kept                                     # just within
    assert [one.state for one in kept if one != BEFORE] == ["done"]          # read
    assert report(breaks, after=HELD) == HELD                                # discarded


def test_a_limit_broken_by_a_pair_that_a_later_one_replaces_still_counts():
    """«Check every pair before touching any stored record»."""
    for pair in ("app=" + "a" * 33, "msg=" + "A" * 2736, "app=" + "a b" * 20):  # the last one is also malformed
        key = pair.partition("=")[0]                                         # a good value of the same key follows
        assert report(f"{pair}:state=done:{key}=QUJD", after=HELD) == HELD


def test_past_256_records_the_least_recently_updated_makes_room():
    """MUST support 64; the cap is 256. An update of one that is there removes nothing."""
    held = report("state=idle", *(f"state=working:id=n{n}" for n in range(RECORDS_MAX - 1)))  # full, with the root
    assert len(held.kept) == RECORDS_MAX == 256                              # all there
    again = report("state=done", after=held)                                 # the oldest says something again
    assert len(again.kept) == RECORDS_MAX and again.kept[-1] == Record("", "done")  # and is the latest now
    more = report("state=working:id=new", "state=working:id=other", after=again)  # two more
    assert len(more.kept) == RECORDS_MAX and not {"n0", "n1"} & states(more).keys()  # the two oldest are gone
    assert {"", "n2", "new", "other"} <= states(more).keys()                 # and nothing else


# «Relationship to other sequences»

@pytest.mark.parametrize("bar, expected", [
    ("4;1;40", Record("", "working", progress=40)), ("4;1", Record("", "working")),  # busy, how far or not
    ("4;1;400", Record("", "working")), ("4;1;", Record("", "working")),     # a percentage that is none
    ("4;3", Record("", "working")), ("4;3;70", Record("", "working")),       # busy: 3 has no percentage
    ("4;2", None), ("4;2;70", None),                                         # a red bar: not «failed and stopped»
    ("4;0", None), ("4;0;0", None),                                          # removed: nothing is known, not `idle`
    ("4;4", None), ("4;4;70", None),                                         # paused: no state says it
])
def test_a_progress_bar_stands_in_for_the_root(bar, expected):
    """MAY: OSC 9;4 is the root record while no report has come. It says busy and how far, and no other state."""
    before = sent("\x1b]9;4;1;10\x07")                                       # busy already
    assert before.kept == (Record("", "working", progress=10),)              # by the bar alone
    after = sent(f"\x1b]9;{bar}\x07", before)                                # then this
    assert after == Records((expected,) if expected else (), False)          # replaced, or gone


@pytest.mark.parametrize("notice", ["9;4 new messages", "9;4;5", "9;4;1;x", "9;4;", "9;4", "9;1;500", "9;4;1;2;3"])
def test_the_other_uses_of_osc_9_say_nothing(notice):
    """The number is shared with desktop notices."""
    assert sent(f"\x1b]{notice}\x07") == Records()


@pytest.mark.parametrize("first", ["state=blocked:app=x", "state=idle:id=child", "state=later", "state=clear", ""])
def test_the_first_report_ends_the_stand_in(first):
    """SHOULD: from then on OSC 9;4 is not read, and what it had set goes: its own end would no longer be seen. Also
    when that report is ignored, or is about a child."""
    before = sent("\x1b]9;4;3\x07")                                          # busy, by the bar
    after = report(first, after=before)                                      # a program that speaks 7501
    assert Record("", "working") not in after.kept and after.reported        # the bar's word is gone
    assert sent("\x1b]9;4;1;50\x07", after) == after                         # and the bar no longer read
    assert states(sent("\x1bc\x1b]9;4;3\x07", after)) == {"": "working"}     # «until the next full reset»


# «Examples»

def test_the_examples_of_the_specification():
    """Both, byte for byte as printed there."""
    brew = report("state=working:app=brew:msg=SW5zdGFsbGluZyB1cGRhdGVz",
                  "state=blocked:kind=auth:app=brew:msg=UGFzc3dvcmQgcmVxdWlyZWQgdG8gaW5zdGFsbCB1cGRhdGVz")
    assert brew.kept == (Record("", "blocked", "auth", None, "brew", None, "Password required to install updates"),)
    brew = report("state=working:app=brew:msg=SW5zdGFsbGluZyB1cGRhdGVz",
                  "state=done:app=brew:msg=VXBncmFkZWQgMTIgcGFja2FnZXM=", after=brew)
    assert sent("\x1b]133;A\x07", brew).kept == (Record("", "done", app="brew", msg="Upgraded 12 packages"),)
    deploy = report("state=working:app=deploy:msg=RGVwbG95aW5nIHYyLjQuMQ==",
                    "state=working:id=us-east:title=VVMgRWFzdA==:progress=40:msg=UHVzaGluZyBpbWFnZQ==",
                    "state=blocked:kind=permission:id=eu-west:title=RVUgV2VzdA==:"
                    "msg=QXBwcm92ZSBkZXBsb3kgdG8gZXUtd2VzdCAocHJvZHVjdGlvbik/",
                    "state=done:id=us-east:title=VVMgRWFzdA==:msg=SGVhbHRoeQ==")
    assert deploy.kept == (Record("", "working", app="deploy", msg="Deploying v2.4.1"),
                           Record("eu-west", "blocked", "permission", None, None, "EU West",
                                  "Approve deploy to eu-west (production)?"),
                           Record("us-east", "done", title="US East", msg="Healthy"))  # the latest update last
    assert {app_of(deploy, one) for one in deploy.kept} == {"deploy"}        # «when displayed»
    assert most_urgent(deploy).id == "eu-west"                               # what a row shows meanwhile
    over = report("state=clear:id=us-east", "state=clear:id=eu-west",
                  "state=done:app=deploy:msg=RGVwbG95ZWQgdG8gMyByZWdpb25z", after=deploy)
    assert over.kept == (Record("", "done", app="deploy", msg="Deployed to 3 regions"),)


# The one state a row shows

# Who speaks for the row, for each state of the root: the children's states that are shown in its place.
CHILD_SPEAKS = {"blocked": set(), "working": {"blocked"}, "error": {"blocked", "working"}, "done": {"blocked", "working"},
                "idle": {"blocked", "working", "error", "done"}}


@pytest.mark.parametrize("root", CHILD_SPEAKS)
@pytest.mark.parametrize("child", ["idle", "working", "done", "blocked", "error"])
def test_which_of_the_root_and_a_child_a_row_shows(root, child):
    """What waits for a person, then what runs; once nothing runs, the program's own last word, unless it rests."""
    for said in ([f"state={root}", f"state={child}:id=a"], [f"state={child}:id=a", f"state={root}"]):  # in any order
        shown = most_urgent(report(*said))                                   # one of the two
        assert (shown.id, shown.state) == (("a", child) if child in CHILD_SPEAKS[root] else ("", root))


def test_a_part_that_failed_is_not_a_program_that_stopped():
    """Wrong before: the row said «failed» while the program was still at work, and after it had ended well."""
    held = report("state=working", "state=error:id=tests")                   # one of its parts gave up
    assert most_urgent(held).state == "working"                              # and it goes on
    assert most_urgent(report("state=done", after=held)).id == ""            # and ends well: its own word
    assert most_urgent(report("state=idle", after=held)).id == "tests"       # at rest: what nobody has seen


def test_without_a_root_the_children_speak_by_the_same_order():
    """A program may report only its parts."""
    states = ["blocked", "working", "error", "done", "idle"]                 # the first one there is shown
    for first in range(len(states)):                                         # with fewer and fewer of them
        held = report(*(f"state={one}:id={one}" for one in reversed(states[first:])))
        assert most_urgent(held).state == states[first]


def test_of_equals_the_root_then_the_one_that_spoke_last():
    """The root speaks for the whole program; among children the newest words are shown."""
    held = report("state=blocked:id=a", "state=blocked", *(f"state={one}" for one in ("blocked:id=b", "blocked:id=a")),
                  "state=done:id=c")                                         # `a` spoke after `b`; `c` last, calmer
    assert most_urgent(held).id == ""                                        # the root, though not the latest
    children = Records(tuple(one for one in held.kept if one.id), True)      # without it
    assert most_urgent(children).id == "a"                                   # the one updated last
    assert most_urgent(Records()) is None                                    # nothing said: nothing shown


# Hostile input

PAIRS = ["id=a", "id=a/b", "id=b", "kind=auth", "progress=55", "app=brew", "msg=QUJD", "title=QQ", "new=1",  # good ones
         "id=a//b", "id=" + "A" * 33, "kind=x", "progress=555", "app=a b", "msg=Cg==", "title=_-",  # unfit ones
         "msg=" + "A" * 2736, "k" * 17 + "=1", "", "=", "garbage"]           # too long, and hardly pairs at all


def noise(chance: random.Random) -> str:
    """A report of a state and some pairs in any order; every third one with a byte of it changed."""
    pairs = [f"state={chance.choice([*STATES, 'clear', 'later'])}", *chance.choices(PAIRS, k=chance.randrange(5))]
    chance.shuffle(pairs)                                                    # in any order
    body, at = ":".join(pairs), chance.randrange(3)                          # as a program would write it
    at = chance.randrange(len(body)) if at == 0 else len(body)               # where it is damaged, if it is
    return body[:at] + (chr(chance.randrange(256)) + body[at + 1:] if at < len(body) else "")  # any byte at all


@pytest.mark.parametrize("seed", range(25))
def test_random_reports_never_leave_a_record_that_breaks_a_rule(seed):
    """Hostile: reports put together at random, some of them damaged. What must hold after each: no error, no more
    than 256 records, each with one of the five states and with fields that the specification allows."""
    chance, held, looked_at = random.Random(seed), Records(), 0              # the same at every run
    for _ in range(400):                                                     # one after the other
        held = report(noise(chance), after=held)                             # on what the others left
        assert len({one.id for one in held.kept}) == len(held.kept) <= RECORDS_MAX  # one record for an id
        for one in held.kept:                                                # each of them
            looked_at += 1                                                   # something was there to look at
            assert one.state in STATES and (one.kind is None or one.state == "blocked" and one.kind in KINDS)
            assert one.progress is None or one.state in ("working", "blocked") and 0 <= one.progress <= 100
            assert all(words is None or words.isprintable() for words in (one.msg, one.title, one.app))
            assert one.id == "" or all(0 < len(part) <= 32 for part in one.id.split("/"))
        assert (most_urgent(held) is None) == (not held.kept)                # a row never shows something for nothing
    assert looked_at > 400                                                   # the noise did leave records


def test_a_flood_of_children_stays_within_the_cap():
    """Hostile: ten thousand children in one piece. What must hold: 256 records, the latest ones."""
    held = report(*(f"state=blocked:id=n{n}" for n in range(10_000)))        # a program gone wrong
    assert [one.id for one in held.kept] == [f"n{n}" for n in range(10_000 - RECORDS_MAX, 10_000)]


def test_the_words_of_a_report_cannot_carry_another():
    """Hostile: a message that holds a report of its own, in every form its text could take. What must hold: it is
    words or the report is discarded; no second record appears."""
    inner = "\x1b]7501;state=done:id=forged\x1b\\"                           # what it would like read
    assert report(f"state=working:msg={b64(inner)}", after=HELD) == HELD     # its ESC is a control character
    shown = report(f"state=working:msg={b64('7501;state=done:id=forged')}")  # without the ESC it is only words
    assert shown.kept == (Record("", "working", msg="7501;state=done:id=forged"),)
    assert program_status.apply(HELD, read(b"", b"]7501;state=done\x07")[0]) == HELD  # so is a file shown on screen
