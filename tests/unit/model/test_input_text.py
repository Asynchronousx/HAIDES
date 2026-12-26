"""`model/input_text`: when a text of the person's may be typed into a session's input, and what a line's reference
reads like. Expected words and texts are written out here; the waits are those Claude Code's own page on the agent view
names (`permission prompt`, `input needed`, `sandbox request`, `worker request`, `dialog open`)."""
import shlex                                                                 # a shell's words
from dataclasses import replace                                              # one fact changed at a time

import pytest                                                                # the refusals

from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.input_text import InputFacts, NotTyped, dropped, in_sight_of, input_refusal, reference  # under test
from tests.usecases.rig import interactive                                   # a session open elsewhere
from tests.usecases.tree_rig import make_row                                 # a background row, idle

IDLE = make_row("0000000a")                                                  # nothing asked: `status` idle
GOOD = InputFacts(row=IDLE, selected="0000000a", pty=PtyKind.ATTACH, attached="0000000a", alive=True, covered=False,
                  told=True, readable=True, listed=IDLE)                     # everything right


def waiting(for_: "str | None", status: str = "waiting"):
    """The row as the list shows it while it waits for `for_`."""
    fields = {"waitingFor": for_} if for_ is not None else {}                # left out when nothing is named
    return make_row("0000000a", status=status, state="blocked", **fields)    # parsed as a poll would


@pytest.mark.parametrize("status", ["idle", "busy"])
def test_a_text_goes_in_while_nothing_is_asked(status):
    """Idle or at work, attached here, nothing over the pane. Would catch: a rule that refuses a working session,
    where typing ahead is what a person does."""
    assert input_refusal(replace(GOOD, listed=make_row("0000000a", status=status))) is None


def test_a_question_asked_in_words_at_a_turns_end_is_answered_in_the_same_input():
    """`state` blocked with no wait named and `status` idle: the turn ended on a question in prose, whose answer is
    typed in the normal input. Would catch: every «asks a question» row refused."""
    assert input_refusal(replace(GOOD, listed=waiting(None, status="idle"))) is None


@pytest.mark.parametrize("wait, words", [
    ("permission prompt", "this session needs approval: answer it first"),
    ("input needed", "this session asks a question: answer it first"),
    ("dialog open", "this session shows a menu: close it first"),
    ("sandbox request", "this session waits for an answer: give it first"),
    ("worker request", "this session waits for an answer: give it first"),
    ("a wait of a later release", "this session waits for an answer: give it first"),
    ("", "this session waits for an answer: give it first"),
])
def test_any_wait_refuses_with_its_own_words(wait, words):
    """A typed digit answers an approval: nothing is typed while the list names a wait, one it has no word for
    included. Would catch: a rule that lists the waits it refuses and lets a new one through."""
    refusal = input_refusal(replace(GOOD, listed=waiting(wait)))             # as listed now
    assert refusal is not None and refusal.value == words


def test_a_wait_named_while_the_status_says_busy_still_refuses():
    """The two fields may disagree for a moment. Would catch: `status` read alone."""
    assert input_refusal(replace(GOOD, listed=waiting("permission prompt", status="busy"))) is NotTyped.APPROVAL


@pytest.mark.parametrize("status", ["waiting", "paused", None])
def test_a_status_that_is_neither_at_work_nor_idle_refuses(status):
    """`waiting` with nothing named, a word of a later release, no status at all. Would catch: unknown read as
    «nothing is asked»."""
    row = make_row("0000000a", status=status, state="working")               # nothing named
    assert input_refusal(replace(GOOD, listed=row)) is NotTyped.UNSAID


@pytest.mark.parametrize("status", ["idle", "busy", None])
def test_a_cli_that_does_not_tell_each_of_its_waits_is_given_the_text(status):
    """At rest, at work, or with nothing said of it. The page types one paste, and only where the program takes it as
    one: no character of it can answer a question that nobody was told of. Would catch: a file dropped on Codex or Pi
    refused whatever they do."""
    facts = replace(GOOD, told=False, listed=make_row("0000000a", status=status))  # nothing asked, as far as it says
    assert input_refusal(facts) is None


@pytest.mark.parametrize("wait, reason", [("permission prompt", NotTyped.APPROVAL), ("not said", NotTyped.WAITS)])
def test_a_wait_that_it_does_tell_refuses_all_the_same(wait, reason):
    """Would catch: a CLI that says «approve this» given a text because it does not tell every question."""
    assert input_refusal(replace(GOOD, told=False, listed=waiting(wait))) is reason


@pytest.mark.parametrize("change, reason", [
    ({"selected": "0000000b"}, NotTyped.MOVED),
    ({"selected": None}, NotTyped.MOVED),
    ({"pty": PtyKind.LAUNCH}, NotTyped.STARTING),
    ({"pty": PtyKind.AGENTS}, NotTyped.VIEW),
    ({"pty": PtyKind.LOGIN}, NotTyped.VIEW),
    ({"pty": None}, NotTyped.NOT_ATTACHED),
    ({"attached": "0000000b"}, NotTyped.NOT_ATTACHED),
    ({"attached": None}, NotTyped.NOT_ATTACHED),
    ({"alive": False}, NotTyped.NOT_ATTACHED),
    ({"covered": True}, NotTyped.ATTACHING),
    ({"readable": False}, NotTyped.UNREAD),
    ({"listed": None}, NotTyped.NOT_RUNNING),
])
def test_the_pane_must_show_that_session_and_the_list_must_be_read(change, reason):
    """Each fact alone, everything else right: refused with its own reason. Would catch: a fact the rule forgot, a
    text typed into a start's trust question, into the agent view, or into the session of another row."""
    assert input_refusal(replace(GOOD, **change)) is reason


def test_a_session_open_in_another_terminal_is_refused():
    """An interactive row is read-only here. Would catch: a text for it typed into whatever the pane shows."""
    row = row_from_entry(interactive())                                      # no id, never attached here
    facts = replace(GOOD, row=row, selected=row.key, attached=row.key, listed=row)  # even so
    assert input_refusal(facts) is NotTyped.ELSEWHERE


def test_the_pane_is_judged_before_the_list():
    """A session asleep in the pane that also waits: the pane's reason, which says what to do first. Would catch:
    «answer it first» said of a question nobody can see."""
    facts = replace(GOOD, pty=None, attached=None, alive=False, listed=waiting("permission prompt"))
    assert input_refusal(facts) is NotTyped.NOT_ATTACHED


@pytest.mark.parametrize("path, first, last, text", [
    ("src/app.py", 12, None, "src/app.py:12 "),
    ("src/app.py", 12, 20, "src/app.py:12-20 "),
    ("src/app.py", 20, 12, "src/app.py:12-20 "),                             # marked from below
    ("src/app.py", 12, 12, "src/app.py:12 "),                                # the same line twice
    ("a b/note 1.md", 3, None, "a b/note 1.md:3 "),                          # a space stays a space
    ("../README.md", 1, None, "../README.md:1 "),                            # above the session's folder
    ("/home/user/other/a.py", 1, None, "/home/user/other/a.py:1 "),          # another worktree
    (".github/ci.yml", 1, None, ".github/ci.yml:1 "),
    ("_part.py", 1, None, "_part.py:1 "),
    ("è.md", 1, None, "è.md:1 "),                                            # a letter, not ASCII
    ("!run.sh", 1, None, "./!run.sh:1 "),                                    # `!` starts a shell command
    ("#note.md", 1, None, "./#note.md:1 "),
    ("@team.md", 1, None, "./@team.md:1 "),
    ("&x", 1, None, "./&x:1 "),
    ("-rf", 1, None, "./-rf:1 "),
    ("(app)/page.tsx", 1, None, "./(app)/page.tsx:1 "),
    ("👩‍💻.md", 1, None, "./👩‍💻.md:1 "),                                      # joined by U+200D: a name, not a control
])
def test_the_text_of_a_reference(path, first, last, text):
    """`path:line` or `path:first-last`, one space after it. Would catch: a line's end after it (which sends it), a
    range written backwards, a name read as a command of the session's."""
    assert reference(path, first, last) == text


@pytest.mark.parametrize("name", [
    "a\nrm -rf x", "a\rb", "a\x1b[201~b", "a\tb", "a\x00b", "a\x7fb", "a\x9bb",  # keys, the paste's end, C1
    "a\u2028b", "a\u2029b", "a\u0085b",                                      # ends of a line in other words
    "a\u202egp.py", "a\u2066b", "a\u200eb", "a\u061cb",                      # another name shown than typed
    "a\udcffb",                                                              # a byte that is no text
])
def test_a_name_with_a_control_character_is_never_typed(name):
    """A file's name is another program's word: one with a line's end would send the prompt, one with an escape would
    end the paste. Refused, never cleaned: a cleaned name is another file's. Would catch: a test of `\\n` alone, a drop
    whose first file alone is looked at."""
    with pytest.raises(ValueError, match="^the file's name holds a control character$"):
        reference(name, 1)
    with pytest.raises(ValueError, match="^the file's name holds a control character$"):
        dropped(["/home/user/a.png", f"/home/user/{name}"])                  # the second of two


@pytest.mark.parametrize("first, last, wrong", [(0, None, 0), (-3, None, -3), (5, 0, 0)])
def test_a_line_below_one_is_refused(first, last, wrong):
    """Lines are counted from 1, at both ends of a range."""
    with pytest.raises(ValueError, match=f"^there is no line {wrong}$"):
        reference("a.py", first, last)


@pytest.mark.parametrize("path, base, seen", [
    ("src/app.py", "", "src/app.py"), ("src/app.py", "src", "app.py"), ("README.md", "src/deep", "../../README.md"),
    ("src/app.py", "docs", "../src/app.py"), ("src", "src", "."),
])
def test_a_path_as_the_sessions_folder_sees_it(path, base, seen):
    """From the checkout's top, from the file's own folder, from beside it. Would catch: a path of the checkout given
    to a session that runs below its top, where it names nothing."""
    assert in_sight_of(path, base) == seen


@pytest.mark.parametrize("paths, texts", [
    (["/home/user/a.png"], ["'/home/user/a.png' "]),
    (["/home/user/a plan.pdf", "/tmp/b.txt"], ["'/home/user/a plan.pdf' ", "'/tmp/b.txt' "]),  # in the drop's order
    (["/home/user/it's.md"], ["'/home/user/it'\\''s.md' "]),                # the quote closed, written, opened again
    (["/home/user/$(id) `x` \\ \"!\".md"], ["'/home/user/$(id) `x` \\ \"!\".md' "]),  # nothing is a command
    (["/home/user/folder"], ["'/home/user/folder' "]),
])
def test_the_texts_of_dropped_files(paths, texts):
    """Each path a text of its own, in quotes, one space after it. Would catch: two files in one text; a name with
    a space read as two, a first path read as a
    command of the session's (`/…`), a quote in a name that ends the quotes, a line's end after it."""
    assert dropped(paths) == texts


@pytest.mark.parametrize("path", ["/home/user/it's a 'plan'.md", "/tmp/$(id) `x`.md", "/tmp/a\\b"])
def test_a_shell_reads_each_dropped_path_as_one_word(path):
    """What Python's own reader of a shell's words makes of the text. Would catch: quotes of a form of our own."""
    assert shlex.split("".join(dropped([path, path]))) == [path, path]


def test_a_drop_of_nothing_is_refused():
    """Would catch: an empty paste, and the keys taken for it."""
    with pytest.raises(ValueError, match="^no file was dropped$"):
        dropped([])
