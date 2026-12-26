'use strict';
// `shell/backend.js` on a REAL child: the fake app in the shell's mode (`--scene whole --scene parent`), started
// through the module over the check's own folders and an emptied environment, its whole tree recorded while it runs. The
// fake app is the first system's (its terminals are); on another one the child is a server of Node's that speaks the
// same lines (`../child_app.js`), and the whole app there is `tests/windows/lab_shell.py`'s and `tests/native`'s to start.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const childProcess = require('node:child_process');                          // the real spawn
const fs = require('node:fs');                                               // the check's folders
const http = require('node:http');                                           // the address, asked once
const os = require('node:os');                                               // a temporary folder
const path = require('node:path');                                           // joined
const { Backend } = require('../../backend');                                // under test
const { LISTED, alive, recorder } = require('../proc');                      // the process tree; whether this system is the first

const REPO = path.resolve(__dirname, '..', '..', '..');                      // the repository's root
const PY = path.join(REPO, '.venv', 'bin', 'python');                        // this tree's own interpreter
const FAKE_APP = [PY, '-m', 'tests.fakes.app', '--scene', 'whole', '--scene', 'parent'];  // on the first system
const NODES_OWN = [process.execPath, path.join(__dirname, '..', 'child_app.js')];  // on the others
const NO_CLAUDE = '#!/bin/sh\necho \'a test tried to start claude: refused by the shell checks\' >&2\nexit 97\n';

/**
 * The check's own folders and an emptied environment: a failing `claude` first on a PATH of /usr/bin, HOME, the four
 * XDG folders and TMPDIR under one temporary folder.
 * @returns {{root: string, env: Object<string, string>}} the folder and the environment
 */
function ownEnv() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'shell-child-'));      // the check's own
  const env = {};                                                            // nothing inherited
  for (const [name, folder] of [['HOME', 'home'], ['XDG_RUNTIME_DIR', 'run'], ['XDG_CONFIG_HOME', 'config'],
    ['XDG_DATA_HOME', 'data'], ['XDG_CACHE_HOME', 'cache'], ['TMPDIR', 'tmp'], ['NO_CLAUDE', 'no-claude']]) {
    env[name] = path.join(root, folder);                                     // under the root
    fs.mkdirSync(env[name], { mode: 0o700 });                                // made, the owner's
  }
  fs.writeFileSync(path.join(env.NO_CLAUDE, 'claude'), NO_CLAUDE, { mode: 0o755 });  // a claude that only fails
  env.PATH = `${env.NO_CLAUDE}:/usr/bin`;                                    // it first
  delete env.NO_CLAUDE;                                                      // not a variable of the child's
  return { root, env };                                                      // for the check
}

/** @returns {Promise<number>} the status of one GET of `url` (the one-time code: a redirect to the page) */
function status(url) {
  return new Promise((done, failed) => http.get(url, (res) => { res.resume(); done(res.statusCode); }).on('error', failed));
}

test('a real fake app: a first address that answers; `address` gives another; the input closed ends it, code 0', async (t) => {
  // Catches: a module that works only on its fakes (pipes, lines and the polite end against the real backend's side).
  assert.ok(!LISTED || fs.existsSync(PY), `this tree's interpreter: ${PY}`);  // the check needs it
  const { root, env } = ownEnv();                                            // the check's own
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));          // removed after
  const firsts = [];                                                         // the window's load
  const ends = [];                                                           // ends not asked for
  let shown = 0;                                                             // later addresses
  const backend = new Backend({
    argv: LISTED ? FAKE_APP : NODES_OWN, env,
    spawn: (file, args, options) => childProcess.spawn(file, args, { ...options, cwd: REPO }),  // the root's modules
    onFirst: (url) => firsts.push(url), onShow: () => { shown += 1; }, onEnd: (end) => ends.push(end),
  });
  backend.start();                                                           // spawned
  const tree = recorder(backend.child.pid);                                  // recorded while it runs
  for (let i = 0; i < 300 && firsts.length === 0 && ends.length === 0; i += 1) await new Promise((d) => setTimeout(d, 100));
  assert.deepEqual(ends, []);                                                // it started
  assert.equal(firsts.length, 1);                                            // one load
  assert.equal(await status(firsts[0]), 302);                                // the code, traded for the page
  const again = await backend.ask();                                         // the page lost: another
  assert.ok(again && again !== firsts[0], 'a fresh address');               // a new code
  assert.equal(new URL(again).origin, new URL(firsts[0]).origin);            // the same backend
  assert.equal(await status(again), 302);                                    // it answers too
  await backend.stop();                                                      // the window closed
  tree.stop();                                                               // the record is complete
  assert.equal(backend.child.exitCode, 0);                                   // the clean stop
  assert.equal(shown, 0);                                                    // nothing shown meanwhile
  assert.deepEqual(ends, []);                                                // an asked end is not an early end
  await new Promise((d) => setTimeout(d, 300));                              // reaped
  assert.deepEqual(alive(tree.pids), [], `left running: ${[...tree.pids.keys()]}`);  // no process left
});
