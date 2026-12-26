"""`usecases/hands`: when the person last pressed a key, and in which session."""
import asyncio                                                               # time passes

from ade.model.source import full_key                                        # a session of another source
from ade.usecases.hands import Hands                                         # under test
from tests.fakes.clock import FakeClock                                      # the instants


def test_a_key_counts_and_the_mouse_does_not():
    # Catches: an order typed under the person's fingers; one that waits for ever while a mouse moves.
    clock = FakeClock()
    hands = Hands(clock, lambda _key: None)
    assert hands.last("a") is None
    hands.typed("a", b"x")
    at = clock.monotonic()
    asyncio.run(clock.advance(3))
    hands.typed("a", b"\x1b[<35;10;10M")
    assert hands.last("a") == at and hands.last("b") is None and hands.last("b", True) == at
    assert hands.last(full_key("second", "b"), True) is None                 # another account's


def test_a_letter_that_answers_a_question_is_no_word_that_waits():
    # Catches: «words that were not sent» said of a session whose person allowed a command with `y`, at every stop and
    # hide from then on; a half-written answer that goes unsaid; words of before the question forgotten with it.
    asking = set()
    hands = Hands(FakeClock(), lambda _key: None, asking.__contains__)
    asking.add("a"), hands.typed("a", b"y")
    during = hands.waiting("a")                                              # it may be the first letter of a sentence
    asking.clear()
    after = hands.waiting("a")
    hands.typed("a", b"dear "), asking.add("a"), hands.typed("a", b"y"), asking.clear()
    kept = hands.waiting("a")
    hands.sent("a")
    assert (during, after, kept, hands.waiting("a")) == (True, False, True, False)


def test_only_a_persons_enter_goes_on_in_a_session():
    # Catches: a stopped session that is woken for orders by a mouse, a letter, or the lines of a pasted text.
    entered = []
    hands = Hands(FakeClock(), entered.append)
    for data in (b"x", b"\x1b[<35;10;10M", b"\x1b[200~a\rb\x1b[201~", b"\x1b[A"):
        hands.typed("a", data)
    assert entered == []
    hands.typed("a", b"go on\r"), hands.typed("b", b"\x1b[200~a\rb\x1b[201~\r")
    assert entered == ["a", "b"]


def test_letters_alone_stand_for_certain():
    # Catches: words that were taken away with a key whose effect only the program knows, told as standing there, so that
    # an order waits for nothing; and a draft that is not known, so that its pane is thrown out for a look.
    hands, said = Hands(FakeClock(), lambda _key: None), []
    for data in (b"", b"dear ", b"\x7f", b"\x1b[<35;10;10M", b"\r", b"dear", b"\x15", b"x", b"\r", b"ab", b"\x7f\x7f"):
        hands.typed("a", data)
        said.append(hands.stands("a"))
    assert said == [False, True, True, True, False, True, False, False, False, True, False]
