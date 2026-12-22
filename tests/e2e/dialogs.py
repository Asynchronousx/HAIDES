"""The dialog rules a to e, as pure functions.

An end-to-end check answers a dialog of Claude Code only by these rules, in a session of its own:
  a. the trust dialog of the folder the run created: accepted only when the screen shows a trust dialog naming it;
  b. the script's own harmless calls are pre-authorised elsewhere (settings), so they should not prompt;
  c. a permission prompt whose text holds the exact file or command of the script's own request: Yes, once;
  d. every other permission prompt: No (Esc), after a dump; a push or commit prompt is recorded as such first;
  e. anything else (a picker, a question): nothing is answered; dumped; queued as «needs a person».
The app itself never answers a dialog: these rules belong to the tests' automatic person alone.
"""
import re                                                                    # screen text
from pathlib import Path                                                     # the run's folder

from tests.e2e.private_words import private_words                            # how a layer's guard is named

OPTION = re.compile(r"❯\s*(\d+)\.\s*(.+)")                                   # a highlighted numbered option
BARE_OPTION = re.compile(r"^\s*❯\s+(\S.*)$")                                  # a highlighted option with no number
FOOTERS = ("esc to cancel", "enter to confirm")                              # the footer of Claude Code's dialogs, in
                                                                             # small letters: since 2.1.353 one is
ROWS_ABOVE_FOOTER = 8                                                        # where an unnumbered option is looked for


def highlighted(screen: str) -> "str | None":
    """The text of the highlighted option on the screen: a numbered one (`❯ 1. Yes`) anywhere, or, when a dialog
    footer is shown, an unnumbered one in the rows just above it (`❯ No, exit` in the trust dialog of 2.1.322).
    The echoed prompt line `❯ <text>` higher up is never taken for an option (run F)."""
    lines = screen.splitlines()                                              # rows
    for line in lines:                                                       # a numbered option wins anywhere
        match = OPTION.search(line)                                          # `❯ 1. Yes`
        if match:                                                            # found
            return match.group(2).strip()                                    # its text
    footer = next((i for i, line in enumerate(lines) if any(f in line.lower() for f in FOOTERS)), None)  # its last row
    if footer is None:                                                       # no dialog drawn
        return None                                                          # nothing
    for line in reversed(lines[max(0, footer - ROWS_ABOVE_FOOTER):footer]):  # only the rows just above the footer
        bare = BARE_OPTION.match(line)                                       # `❯ No, exit`
        if bare:                                                             # found
            return bare.group(1).strip()                                     # its text
    return None                                                              # no option found


def dialog_open(screen: str) -> bool:
    """A dialog is on the screen: a highlighted numbered option, or a footer that says Esc cancels. A numbered
    list in Claude's own answer has no `❯` on it, so it is not taken for a dialog."""
    return OPTION.search(screen) is not None or any(f in screen.lower() for f in FOOTERS)  # the marks of a dialog


def folder_forms(folder: Path, home: Path) -> "list[str]":
    """How a screen may name a folder: absolute, or with `~` for the home."""
    forms = [str(folder)]                                                    # absolute
    try:
        forms.append("~/" + str(folder.relative_to(home)))                   # ~/…
    except ValueError:                                                       # not under the home
        pass                                                                 # the absolute form alone
    return forms                                                             # one or two forms


def is_trust_dialog(screen: str, folder: Path, home: Path) -> bool:
    """Rule a: a trust dialog that names the run's own folder (a path cut by wrapping counts if its start shows)."""
    if "trust" not in screen.lower():                                        # not a trust dialog
        return False                                                         # no
    flat = re.sub(r"\s+", "", screen)                                        # a long path may wrap
    return any(re.sub(r"\s+", "", form) in flat for form in folder_forms(folder, home))  # the folder is named


def is_permission_prompt(screen: str, waiting_for: "str | None") -> bool:
    """The list says a permission prompt and the screen shows a dialog."""
    return bool(waiting_for) and "permission" in waiting_for.lower() and dialog_open(screen)  # both


def prompt_kinds(screen: str) -> dict:
    """Rule d: what kind of prompt it is, as yes/no fields (the screen itself stays raw); a guard's prompt by its
    word, or by a private word (`private_words`: an optional layer's own)."""
    low = screen.lower()                                                     # case-free
    guard = "guard" in low or any(word.lower() in low for word in private_words())  # a guard's prompt
    return {"push": "git push" in low or " push" in low and "git" in low,    # a push
            "commit": "git commit" in low, "guard": guard}                   # a commit; a guard's


def decide(screen: str, waiting_for: "str | None", expect: "str | None", own: bool) -> "tuple[str, str | None]":
    """The rule and the answer for what a session waits for: ('c', 'yes'), ('d', 'no') or ('e', None)."""
    if not own:                                                              # never a session of someone else
        return "e", None                                                     # left alone
    if not is_permission_prompt(screen, waiting_for):                        # a question, a picker, unknown
        return "e", None                                                     # left open
    kinds = prompt_kinds(screen)                                             # push or commit?
    if expect and expect in screen and not kinds["push"] and not kinds["commit"]:  # the script's own request
        option = highlighted(screen) or ""                                   # what Enter would choose
        return ("c", "yes") if option.lower().startswith("yes") else ("e", None)  # Yes only if Yes is selected
    return "d", "no"                                                         # everything else: No
