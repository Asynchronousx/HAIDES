"""The pane's cards of a bring: the card `elsewhere` of a row that can be resumed by its id
carries the control `bring it here` and what it says once armed; a row keyed by its pid has none; `bringing` and the
four ends of `not_brought`, each with its words exact and what still works (the control again, or a click that tries
again). The words are the backend's: the page draws them and decides nothing."""
from ade.model import pane                                                   # under test
from ade.model.source import BACKGROUND, LINE, Capabilities, Source          # whose session it is

ELSEWHERE_1 = ("This session was started with claude in a terminal, and Claude Code lets another window attach "
               "only to background sessions.")                               # the card's first sentence, unchanged
ELSEWHERE_2 = "Type /bg in that terminal and it moves here. Until then its files, diff and artifacts are shown here."
BRING = {"words": "bring it here",                                           # the control, and once armed:
         "armed": "again to end it there and continue it here: an answer it is still writing is lost · esc cancel"}
SID = "00000000-0000-4000-8000-0000000000b1"                                 # a made-up conversation
CLAUDE = Source("", "claude", "Claude Code", None, Capabilities(open=LINE, bring=True, resume=(BACKGROUND,)))
OTHER = Source("other", "made-up", "Made-up CLI", None, Capabilities(open=LINE))  # it brings and resumes nothing


def card(kind, title, lines, opens, control):
    """A card as pushed, written out."""
    return {"kind": kind, "title": title, "lines": lines, "opens": opens, "control": control}


def test_the_card_of_a_row_with_a_session_id_carries_the_control():
    # Catches: a control missing where a bring can work, its words or its armed words drifting from the decision
    # (the armed line says an answer being written is lost, whatever the session is doing: it was measured), or the
    # two sentences about `/bg` dropped (they stay true).
    assert pane.elsewhere(SID, CLAUDE) == card("elsewhere", "Open in another terminal", [ELSEWHERE_1, ELSEWHERE_2],
                                               False, BRING)


def test_the_card_of_a_row_keyed_by_its_pid_has_no_control():
    # Catches: a control drawn on a row that cannot be resumed by id (no sessionId: `claude --resume` has nothing
    # to take); a press on it could only fail.
    assert pane.elsewhere(None, CLAUDE) == card("elsewhere", "Open in another terminal", [ELSEWHERE_1, ELSEWHERE_2],
                                                False, None)
    assert pane.elsewhere("", CLAUDE) == pane.elsewhere(None, CLAUDE)        # an empty id is none


def test_a_cli_that_lets_nothing_be_brought_says_only_that_it_is_open_there():
    # Catches: Claude Code's own way out (`/bg`), its name or its control on the card of a CLI that has none of them.
    said = card("elsewhere", "Open in another terminal", ["Its files and diff are shown here."], False, None)
    assert pane.elsewhere(SID, OTHER) == said == pane.elsewhere(None, OTHER)   # with a conversation or without


def test_a_conversation_nothing_takes_up_again_opens_nothing():
    # Catches: «a click wakes it» said where a click can only fail; the way to be rid of it left out.
    assert pane.asleep(CLAUDE) == pane.card("asleep")                        # as a session that does not run
    assert pane.asleep(OTHER) == card("asleep", "Asleep", [
        "It can be forgotten from the list: hide it, then forget it in the history."], False, None)


def test_the_words_that_name_the_cli_name_the_one_the_session_runs_on():
    # Catches: another CLI's failure told as Claude Code's.
    assert pane.card("failed", source=OTHER)["lines"] == ["The session's folder is gone, or made-up cannot run there."]
    assert pane.copied("Made-up CLI")["lines"] == [
        "Made-up CLI started a copy: the session is still open in the other terminal."]
    assert pane.wake_copied("Made-up CLI")["lines"] == [
        "Made-up CLI started a copy: another conversation in this folder; this one was not woken."]


def test_bringing_has_no_line_no_control_and_does_not_open():
    # Catches: a click on the card while it brings (an open of a row that is going away), or words under the title.
    assert pane.card(pane.BRINGING) == card("bringing", "Bringing it here…", [], False, None)


def test_it_did_not_end_there():
    # Catches: a failure that hides what still works (the control again), or «nothing was changed» said after a
    # hang-up was sent.
    title = "Not brought here"                                               # every end of a bring that failed
    assert pane.not_ended() == card("not_brought", title, ["It did not end there."], False, BRING)
    assert pane.not_ended("Operation not permitted", nothing_sent=True) == card(
        "not_brought", title, ["It did not end there.", "Operation not permitted", "Nothing was changed."], False, BRING)


def test_it_ended_there_and_could_not_be_continued_here():
    # Catches: Claude Code's own words lost or rephrased, or a card that does not open (↵ or a click tries again).
    title = "Not brought here"
    assert pane.not_continued("made-up: no such conversation") == card("not_brought", title, [
        "It ended there and could not be continued here.", "made-up: no such conversation",
        "↵ or a click tries again."], True, None)
    assert pane.not_continued(None)["lines"] == ["It ended there and could not be continued here.",
                                                 "↵ or a click tries again."]  # it printed nothing


def test_a_copy_and_the_reads_that_prove_nothing():
    # Catches: a copy told as «brought» (the session is still open there), or a list that could not be read told as
    # «it ended» or «it did not continue».
    title = "Not brought here"
    assert pane.copied("Claude Code") == card("not_brought", title, [
        "Claude Code started a copy: the session is still open in the other terminal."], False, None)
    assert pane.unknown_ended("made-up failure") == card("not_brought", title, [
        "Not known whether it ended there: the list could not be read.", "made-up failure",
        "↵ or a click tries again."], True, None)
    assert pane.unknown_continued("made-up failure") == card("not_brought", title, [
        "It ended there; not known whether it continues here: the list could not be read.", "made-up failure",
        "↵ or a click tries again."], True, None)
    assert pane.still_there() == card("not_brought", title, [
        "It is listed in the other terminal: nothing was run."], False, BRING)
