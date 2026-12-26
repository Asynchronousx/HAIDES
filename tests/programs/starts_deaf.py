#!/usr/bin/env python3
"""A made-up program that is slow to start and deaf for a part of it, as Codex 0.180.0 is: for the tests of a page that
shows it from its first moments on.

It loads, then reads its size and wipes a screen of its own, and hears of another size only once it has loaded the rest.
It draws at the size that it read; from then on it draws anew at each signal that brings another one. Both parts of its
start take `START_STEP_S` seconds (0.25).
"""
import os                                                                    # its terminal, its pace
import signal                                                                # another size
import time                                                                  # its start

STEP_S = float(os.environ.get("START_STEP_S", "0.25"))                       # each of the two parts


def draw(cols: int, rows: int) -> None:
    """The whole screen, wiped first: its size in the first line, and a text in every other row."""
    lines = [f"\x1b[{row};1H" + ("a text" if row > 1 else f"ground {cols}x{rows}") for row in range(1, rows + 1)]
    os.write(1, ("\x1b[H\x1b[J" + "".join(lines)).encode())


def main() -> None:
    """Load, read the size, wipe, load on, draw; then listen, until the terminal goes."""
    time.sleep(STEP_S)
    drawn = tuple(os.get_terminal_size(1))                                   # the one that it keeps
    os.write(1, b"\x1b[?1049h\x1b[?25l\x1b[H\x1b[J")                         # a screen of its own, with nothing on it
    time.sleep(STEP_S)                                                       # a size told now is lost
    signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGWINCH])              # from here on one is kept until it looks
    draw(*drawn)
    while True:
        signal.sigwait([signal.SIGWINCH])
        size = tuple(os.get_terminal_size(1))
        if size != drawn:                                                    # nothing else is news
            draw(*size)
            drawn = size


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyboardInterrupt):                                     # its window was closed
        pass
