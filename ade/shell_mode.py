"""`ade --shell`: the backend as the child of a shell (the desktop application's window), which
starts it, reads its `ADDRESS` lines and ends it by closing its standard input. The assembly of that mode, apart
from `__main__` (which only dispatches here) and from the composition root (which only carries the parent link).

The contract, as built here:
- standard input must be a pipe, a socket or a terminal (`parent_link.readable`); anything else is refused before
  anything is bound or run: one plain line on standard error, exit code `NOT_READABLE` (2);
- the person's own environment (`adapters/login_env`): their login shell run once, inside the same event loop as the
  backend, and merged with the process's own; the real adapters over it (`launcher.adapters_over`), so that every
  `claude` and pty gets the login shell's PATH;
- packaged, after that read, the client's launcher `<data>/haides/bin/haides` written (`adapters/client_launcher`),
  said in one log event, and its folder put first on that PATH when it was written (on the third host nothing is: the
  folder of the packaged program, which has that name there);
- `ShellWindow` in place of the browser and a `ParentLink` on standard input and output;
- served by `launcher.serve`, in the foreground: the runtime folder claimed as `ade` claims it (held by another
  backend: the launcher's «another runs» line, exit code `launcher.ANOTHER_RUNS`, no `ADDRESS` line, and no window
  asked of the other backend); the first `ADDRESS` line is the window's load; `address` on standard input asks for
  another; the end of standard input, SIGTERM, SIGINT and SIGHUP end it with the clean stop (exit code 0);
- standard input's descriptor is given back blocking at the end (`ParentLink.close`).
"""
from __future__ import annotations

import asyncio                                                               # one event loop for the whole mode
import os                                                                    # what stands between a PATH's entries
import sys                                                                   # the refusal's line

from ade import launcher                                                     # the composition root
from ade.adapters import client_launcher, self_exec                          # the client's launcher, packaged
from ade.adapters import hosted                                              # the host's halves, chosen in one place
from ade.adapters.log import Log                                             # what the login shell gave, said
from ade.adapters.hosted import login_environment                            # the person's own environment
from ade.adapters.parent_link import readable                                # whether the parent's lines can be read
from ade.adapters.shell_window import ShellWindow                            # the window, through the parent
from ade.model.login_env import joined_path                                  # the launcher's folder first

NOT_READABLE = 2                                                             # standard input the loop cannot read
REFUSED = ("haides: --shell reads its parent's lines on standard input, which must be a pipe, a socket or a terminal: "
           "nothing was started")                                            # the one line on standard error


def run() -> int:
    """Serve the backend as a shell's child until its input ends or a signal comes; its exit code."""
    if not readable():                                                       # the null device, a file, nothing
        print(REFUSED, file=sys.stderr)                                      # said, before anything is bound
        return NOT_READABLE                                                  # nothing started
    return asyncio.run(_served())                                            # one loop: the read, the backend


async def _served() -> int:
    """Read the person's environment, build the backend over the real adapters on it with the parent link and the
    shell's window, then serve it; the descriptor is given back blocking however it ends."""
    own = hosted.env()                                                       # the process's own environment
    merged = await login_environment(own.shell_program(), own.environment(), Log(own))  # the login shell's, merged
    folder = hosted.env(merged).app_dirs().data / "bin"                      # the client's launcher's folder
    done = hosted.client_launcher(folder, self_exec.client_argv())           # written, none (from source) or failed
    Log(hosted.env(merged)).event("start.client_launcher", **done.fields())  # once per start, never a path
    named = folder if done.state == client_launcher.WRITTEN else done.folder  # only where a `haides` can run
    if named is not None:                                                    # its folder
        merged["PATH"] = joined_path(str(named), merged.get("PATH", ""), os.pathsep)  # first for every claude and pty
    adapters = launcher.adapters_over(hosted.env(merged))                    # the real ones, over it
    backend: launcher.Backend | None = None                                  # built below
    parent = adapters.parent = hosted.parent(adapters.log)                   # standard input and output
    adapters.browser = ShellWindow(parent, lambda: backend.access.port, hosted.address_opener())  # the port: after the bind
    backend = launcher.build(adapters)                                       # every use case
    try:
        return await launcher.serve(backend)                                 # claimed, served, stopped
    finally:
        parent.close()                                                       # fd 0 blocking again
