#!/usr/bin/env python3
"""A made-up program that paints its ground once and is busy: for the tests of a page that has to show a whole screen.

It works in steps of `GROUND_STEP_S` seconds (0.3) and looks at its terminal only between two of them, as a program does
whose loop is full. Two sizes told within one step are one to it, and where that is the one it has it draws nothing. It
writes every cell of its screen on a ground of its own, wipes nothing, and turns a small sign after each step.
"""
import os                                                                    # its terminal, its pace
import time                                                                  # what keeps it busy

STEP_S = float(os.environ.get("GROUND_STEP_S", "0.3"))                       # so long it hears nothing
GROUND = "\x1b[48;2;8;8;8m"                                                  # its own, not the terminal's


def paint(cols: int, rows: int) -> str:
    """Every cell of the screen, its size in the first line."""
    lines = [f"ground {cols}x{rows}".ljust(cols)[:cols]] + [" " * cols] * (rows - 1)
    return GROUND + "".join(f"\x1b[{row};1H{line}" for row, line in enumerate(lines, 1)) + "\x1b[0m"


def main() -> None:
    """Paint, work, look, and paint again only at another size; until the terminal goes."""
    drawn, turn = None, 0
    os.write(1, b"\x1b[?1049h\x1b[?25l")                                     # a screen of its own
    while True:
        size = tuple(os.get_terminal_size(1))                                # what the terminal has now
        if size != drawn:                                                    # for it, nothing else is news
            os.write(1, paint(*size).encode())
            drawn = size
        turn += 1
        os.write(1, f"\x1b[2;3H{GROUND}{'|/-'[turn % 3]}\x1b[0m".encode())   # it works: no whole screen
        time.sleep(STEP_S)                                                   # and hears nothing meanwhile


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyboardInterrupt):                                     # its window was closed
        pass
