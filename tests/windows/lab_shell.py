"""The window's own starter (`shell/backend.js`, run by Node alone) over the whole app on the real system: the first
address, a fresh one when the page is lost, and the end the window asks for. On a machine that is thrown away
afterwards; the window itself is not here."""
import json                                                                  # the backend's line, as one word
import re                                                                    # how the backend ended
import shutil                                                                # where Node is
import subprocess                                                            # Node

import pytest                                                                # the two ways of starting it

from tests.windows.lab_app import APP, ROOT, logged, world                   # noqa: F401 the app; a person's folders

STARTER = """
const { spawn } = require('node:child_process');                             // what the window starts a child with
const { Backend } = require(process.argv[1]);                                // the window's own module
const begun = Date.now();                                                    // from here
const say = (...what) => console.log(((Date.now() - begun) / 1000).toFixed(2), ...what);  // read by the check
const hidden = (file, args, how) => spawn(file, args, { ...how, windowsHide: true });  // no console window of its own
const backend = new Backend({
  argv: JSON.parse(process.argv[2]), env: process.env, spawn: process.argv[3] === 'hidden' ? hidden : undefined,
  say: (kind) => say('kind', kind), onShow: () => say('shown'),              // never an address
  onEnd: (end) => { say('ended by itself', JSON.stringify(end)); process.exitCode = 1; },  // not asked for
  onFirst: async (url) => {                                                  // served
    say('first');
    const again = await backend.ask();                                       // the page was lost
    say('again', again !== null && again !== url);                           // a fresh code
    await backend.stop();                                                    // the person quits
    say('stopped', backend.child.exitCode, backend.child.signalCode);        // how it left
  },
});
backend.start();
"""


@pytest.mark.parametrize("how", ["as it is today", "hidden"])
def test_the_windows_own_starter_is_answered_and_ends_the_backend_cleanly(world, how):  # noqa: F811 the fixture
    # Catches: a pipe as Node makes it that the backend cannot read there: no answer when the page is lost, and a
    # backend that is ended by force at every quit, its control file left behind.
    line = [shutil.which("node"), "-e", STARTER, str(ROOT / "shell" / "backend.js"), json.dumps([*APP, "--shell"]), how]
    ran = subprocess.run(line, cwd=ROOT, env=world["env"], capture_output=True, text=True, timeout=55)  # to its end
    print(f"{how}:", ran.stdout, ran.stderr[-2000:])                         # part of the answer
    assert ran.returncode == 0 and " again true" in ran.stdout, logged(world)  # asked for once more
    assert re.search(r"stopped 0 null$", ran.stdout, re.M) and " kind SIG" not in ran.stdout, logged(world)  # by itself
    assert not world["control"].exists()                                     # nothing is left behind
