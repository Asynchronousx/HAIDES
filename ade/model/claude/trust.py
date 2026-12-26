"""A folder Claude Code does not trust yet. A resume run with no pty in such a folder ends with exit code 1 and the
words «Workspace not trusted. Run `claude` in <folder> once and accept the trust prompt, then retry.»; the same line
in a pty shows Claude Code's own trust dialog instead (Claude Code 2.1.322). The refusal is told here, once
(`untrusted`); what is offered then is any CLI's (`model/trust`). Pure: no I/O.
"""
from __future__ import annotations

REFUSAL = "Workspace not trusted"                                            # Claude Code's words, as it writes them


def untrusted(code: int | None, text: str | None) -> bool:
    """True when a command ended with exit code 1 and Claude Code's trust refusal among its words."""
    return code == 1 and REFUSAL in (text or "")                             # both, never one alone
