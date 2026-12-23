"""Exceptions of the mechanical guard: one reason per entry.

An entry holds a use the rule cannot tell apart from a wrong one, with its reason; it never quiets a rule.
`ALLOWED[rule]` maps a path to its reason; a key ending in `/` covers a folder, `path#detail` one detail of a file.
`PENDING_SITES` lists the pinned call sites that are not built yet, each with the stage that builds it; an entry is
removed in the change that writes the call, and the guard fails while a built site is still listed.
"""

ALLOWED: "dict[str, dict[str, str]]" = {
    "literal:claude": {
        "tools/": "tools/ names `claude` to record fixtures again on a new version; it starts no session (plan §3)",
    },
    "literal:git": {
        "tools/rewrite.py": "reads `git config user.name` once, to keep the person's name out of the fixtures it "
                            "rewrites; it is not part of the app, which runs git in adapters/git_reader only",
        "tools/export_public.py": "reads one commit's tree and blobs (`ls-tree`, `cat-file --batch`, more than the "
                                  "reader's bound) to export the public tree; private, never exported, not the app",
    },
    "network-import": {
        "ade/cli/ade.py#urllib.request": "the client posts one command to the backend's control endpoint on the "
                                         "loopback; aiohttp stays under api/ and in the launcher (plan §3, D§5.11)",
        "ade/cli/ade.py#urllib.error": "the error type of the same single request",
    },
    "file-write": {
        "ade/adapters/default_app.py#_program:os.open": "a read-only open (`O_RDONLY | O_NONBLOCK`) of a file with an "
            "execute bit, to read its first bytes once and tell a script from a program; the matcher reads every "
            "`os.open` as a write",
        "ade/adapters/macos/default_app.py#_head:os.open": "the first host's read-only open (`O_RDONLY | "
            "O_NONBLOCK`), for the first bytes of a file that is opened or refused by what it is; the matcher reads "
            "every `os.open` as a write",
        "ade/adapters/fs_reader.py#_read:os.open": "a read-only open (`O_RDONLY | O_NONBLOCK`) of a file to show, so "
            "that a pipe swapped in after a look never blocks the worker; the open file is looked at, then read; the "
            "matcher reads every `os.open` as a write",
        "ade/usecases/terminal.py#Terminal.report:self._hub.touch": "the press of D§5.11 (`ViewHub.touch`), the "
            "contract's call (docs/contracts.md §5, gate 13); the matcher reads any `x.touch(…)` as `Path.touch`",
        "ade/usecases/terminal.py#Terminal._open:pty.open": "`Pty.open(argv, cwd, env, cols, rows)` starts the pty's "
            "child (gate 6); the matcher reads `x.open(<non-literal>)` as a file opened with an unknown mode",
        "ade/usecases/shell.py#Shells._start:pty.open": "`Pty.open(argv, cwd, env, cols, rows)` starts the shell's "
            "child (task 22d425, as the terminal's); the matcher reads `x.open(<non-literal>)` as a file opened",
        "ade/usecases/shell_tab.py#TabShells._start:pty.open": "`Pty.open(argv, cwd, env, cols, rows)` starts the "
            "Shell tab's child (as the drawer's and the terminal's); the matcher reads `x.open(<non-literal>)` as a file opened",
        "ade/cli/ade.py#_open:_OPENER.open": "`OpenerDirector.open(request, timeout=…)` is the client's one HTTP "
            "request to the loopback, through its own opener (no proxy, no redirect) kept local to that call "
            "(stage 4's integration, item A); the matcher reads `timeout=` as a keyword `Path.open` does not take",
    },
    "page": {
        "ade/web/vendor/": "xterm.js and its fit addon as their tarballs ship them, pinned by checksum in VENDOR.md; "
                           "outside the guard's rules (plan §2)",
    },
    "build-tag": {
        "docs/diary/": "the build's diary, kept as it was written at the time; it is not part of the exported tree",
        "ade/web/vendor/": "third-party files as their tarballs ship them, pinned by checksum in VENDOR.md",
        "README.md": "its prose is rewritten whole for the public tree, in a change of its own",
    },
}

PENDING_SITES: "dict[str, str]" = {
}


def excepted(rule: str, rel: str, detail: str = "") -> bool:
    """True when `rel` (with an optional detail) is listed for `rule`, by itself or through a folder entry."""
    entries = ALLOWED.get(rule, {})                                          # this rule's entries
    if detail and f"{rel}#{detail}" in entries:                              # one detail of one file
        return True                                                          # listed
    return any(rel == key or (key.endswith("/") and rel.startswith(key)) for key in entries)  # a file or its folder
