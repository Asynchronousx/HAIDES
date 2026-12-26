'use strict';
// `shell/backend.js` on a faked spawn and a faked clock: which command, the lines, the first address, the ends and
// the quit. Each test's first comment line says what wrong behaviour it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const path = require('node:path');                                           // the packaged command
const { Backend, command, ownAddress, STDERR_KEPT } = require('../../backend');  // under test
const words = require('../../words');                                        // the messages
const { FakeChild, FakeClock, fakeSpawn } = require('./fakes');              // the stand-ins

const GOOD = 'http://127.0.0.1:41234/one-time-code';                         // a first address of the backend's own
const AGAIN = 'http://127.0.0.1:41234/another-code';                         // a fresh one, the same origin

/** A backend over a fake child and a fake clock, recording what it hears. */
function rig(childOptions) {
  const child = new FakeChild(childOptions);                                 // what the spawn hands out
  const clock = new FakeClock();                                             // time moves when told
  const heard = { first: [], show: 0, ends: [], said: [], waits: [] };       // what the module did
  const backend = new Backend({
    argv: ['/made/up/backend', '--scene', 'parent'], env: { PATH: '/usr/bin' }, spawn: fakeSpawn(child), timers: clock,
    say: (kind) => heard.said.push(kind), onFirst: (url, origin) => heard.first.push([url, origin]),
    onShow: () => { heard.show += 1; }, onEnd: (end) => heard.ends.push(end),
    onNeedYou: (n) => heard.waits.push(n),
  });
  backend.start();                                                           // spawned at once
  return { backend, child, clock, heard };                                   // for the test
}

const settle = () => new Promise((done) => setImmediate(done));              // promises run

test('packaged: the variable is ignored and the command is <resources>/backend/ade --shell', () => {
  // Catches: a packaged app that obeys the variable, or derives the path from the slug.
  const got = command({ packaged: true, resourcesPath: '/opt/x/resources', env: { ADE_SHELL_BACKEND: '["/bin/false"]' } });
  assert.deepEqual(got.argv, [path.join('/opt/x/resources', 'backend', 'ade'), '--shell']);
});

test('packaged on the third host the program is the product\'s slug, as the packaging names it; nowhere else', () => {
  // Catches: a package of that host whose window looks for a program that is not in it, or the first's name moved.
  const at = (host) => command({ packaged: true, resourcesPath: '/r', env: {}, host, slug: 'made' }).argv[0];  // there
  assert.equal(at('windows'), path.join('/r', 'backend', 'made.exe'));       // the command a person types there
  assert.equal(at('macos'), path.join('/r', 'backend', 'ade'));              // the first host's
  assert.equal(at(undefined), path.join('/r', 'backend', 'ade'));            // no host named: the first
});

test('from source: the variable is a JSON array used exactly as given, nothing appended', () => {
  // Catches: a shell that splits a string, appends --shell, or runs it through a shell.
  const env = { ADE_SHELL_BACKEND: JSON.stringify(['/py', '-m', 'tests.fakes.app', '--scene', 'parent']) };
  assert.deepEqual(command({ packaged: false, env }).argv, ['/py', '-m', 'tests.fakes.app', '--scene', 'parent']);
});

test('from source with the variable unset, not JSON, not an array, empty or with a non-text word: no command', () => {
  // Catches: a guess (the real backend, which runs the login shell and then claude) when the variable is unusable.
  for (const value of [undefined, '', 'python -m ade --shell', '{"a":1}', '[]', '[""]', '["/py", 3]']) {
    assert.equal(command({ packaged: false, env: { ADE_SHELL_BACKEND: value } }).argv, null, String(value));
  }
  assert.match(words.noCommand('Made'), /set ADE_SHELL_BACKEND to the backend's command/);  // the message's words
});

test('the backend is spawned with its words as given, its environment, and three pipes', () => {
  // Catches: a shell: true spawn, a lost environment, a standard input the backend refuses (not a pipe), or a console
  // window of its own beside the app's on the third host.
  const child = new FakeChild();                                             // handed out
  const spawn = fakeSpawn(child);                                            // recorded
  new Backend({ argv: ['/b', '--x'], env: { A: '1' }, spawn, timers: new FakeClock(), onFirst() {}, onShow() {}, onEnd() {} }).start();
  assert.deepEqual(spawn.calls, [{ file: '/b', args: ['--x'],
    options: { env: { A: '1' }, stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true } }]);  // the shell's own folder
});

test('the backend stands in the folder it is given', () => {
  // Catches: the folder dropped on the way, so that the child stands where the window was started from.
  const spawn = fakeSpawn(new FakeChild());                                  // recorded
  new Backend({ argv: ['/b'], env: {}, cwd: '/the/apps/own', spawn, timers: new FakeClock(), onFirst() {}, onShow() {}, onEnd() {} }).start();
  assert.equal(spawn.calls[0].options.cwd, '/the/apps/own');                 // as given
});

test('a collaborator given as undefined takes its default (the real spawn, the real clock)', () => {
  // Catches: a caller that passes `spawn: undefined` (Electron's main process) and gets a TypeError at the start.
  const backend = new Backend({ argv: ['/b'], env: {}, spawn: undefined, timers: undefined, onFirst() {}, onShow() {}, onEnd() {} });
  assert.equal(backend.o.spawn, require('node:child_process').spawn);        // the real one
  assert.equal(backend.o.timers.setTimeout, setTimeout);                     // the real clock
});

test('a line split across two chunks is one line', () => {
  // Catches: a reader that takes each chunk as a line.
  const { child, heard } = rig();                                            // started
  child.out('ADDRESS http://127.0.0.1:41');                                  // half
  assert.deepEqual(heard.first, []);                                         // not yet a line
  child.out('234/one-time-code\n');                                          // the rest
  assert.deepEqual(heard.first, [[GOOD, 'http://127.0.0.1:41234']]);         // one load
});

test('two lines in one chunk are two lines', () => {
  // Catches: a reader that takes only the first line of a chunk.
  const { child, heard } = rig();                                            // started
  child.out(`the launcher's own words\nADDRESS ${GOOD}\n`);                  // two at once
  assert.equal(heard.first.length, 1);                                       // the address read
});

test('a last piece with no line end is never a line', () => {
  // Catches: a reader that reads the unfinished end of the output as an address.
  const { child, heard, clock } = rig();                                     // started
  child.out(`ADDRESS ${GOOD}`);                                              // no line end
  clock.advance(1000);                                                       // time passes
  assert.deepEqual(heard.first, []);                                         // nothing loaded
});

test('a first line that is not ADDRESS is passed over; the first ADDRESS loads', () => {
  // Catches: a shell that takes the launcher's line for a person as the address, or ends on it.
  const { child, heard } = rig();                                            // started
  child.out('ade: serving on its own port\n');                               // a line for a person
  assert.deepEqual([heard.first, heard.ends], [[], []]);                     // nothing done
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address
  assert.equal(heard.first[0][0], GOOD);                                     // loaded
});

test('NEED_YOU <n>: how many wait, as said; none once it has ended, however it ended', () => {
  // Catches: another line taken for the number; the number of a backend that is gone left on the icon.
  const { child, heard } = rig();                                            // started
  child.out('NEED_YOU 2\nNEED_YOU\nNEED_YOU x\nNEED_YOU -1\n NEED_YOU 4\nLOSING 3\nNEED_YOU 1\n');
  assert.deepEqual([heard.waits, heard.show], [[2, 1], 0]);
  child.end(null, 'SIGKILL');                                                // it said no 0
  assert.deepEqual(heard.waits, [2, 1, 0]);
});

test('LOSING <n>: whether its end would cost a session something: the last line counts, and nothing once it has ended', () => {
  // Catches: a question for sessions that have come to rest; one about a backend that is gone; a word taken for a number.
  const { backend, child, heard } = rig();                                   // started
  assert.equal(backend.losing(), false);                                     // nothing said yet
  child.out('LOSING 2\n'); assert.equal(backend.losing(), true);
  child.out('LOSING\nLOSING none\nLOSING -1\nLOSING 0 \n'); assert.equal(backend.losing(), true);  // none of its own lines
  child.out('LOSING 0\n'); assert.equal(backend.losing(), false);
  child.out('LOSING 1\n'); child.end(0);
  assert.deepEqual([backend.losing(), heard.show], [false, 0]);              // no line of these shows the window
});

for (const bad of ['https://example.org/', 'file:///x', 'http://127.0.0.1:1/a/b']) {
  test(`a first address ${bad} is an early end: nothing loaded, the child ended`, async () => {
    // Catches: an origin taken from whatever the child printed (the page's trust rules all rest on it).
    const { child, heard } = rig();                                          // started
    child.out(`ADDRESS ${bad}\n`);                                           // not the backend's own page
    assert.deepEqual(heard.first, []);                                       // never loaded
    assert.equal(child.stdin.ended, true);                                   // the child is being ended
    child.end(0);                                                            // it ends
    await settle();                                                          // the end is said
    assert.equal(heard.ends.length, 1);                                      // once
    assert.equal(heard.ends[0].kind, 'bad-address');                         // as an early end
  });
}

test('ownAddress refuses a user part, a query, a fragment, another host and no port', () => {
  // Catches: a check that compares a prefix and lets a lookalike address decide the origin.
  for (const bad of ['http://u@127.0.0.1:5/a', 'http://127.0.0.1:5/a?b', 'http://127.0.0.1:5/a#b', 'http://localhost:5/a',
    'http://[::1]:5/a', 'http://127.0.0.1/a', 'http://127.0.0.1:5/', 'not an address']) {
    assert.equal(ownAddress(bad), null, bad);                                // refused
  }
  assert.equal(ownAddress(GOOD).origin, 'http://127.0.0.1:41234');           // the good one
});

test('a later ADDRESS only shows the window and loads nothing', () => {
  // Catches: a shell that loads a stale address (a link clicked in a terminal) and shows «not found».
  const { child, heard } = rig();                                            // started
  child.out(`ADDRESS ${GOOD}\nADDRESS ${AGAIN}\n`);                          // the load, then another
  assert.equal(heard.first.length, 1);                                       // loaded once
  assert.equal(heard.show, 1);                                               // then shown
});

test('ask() writes `address` and gives the next own ADDRESS of the same origin', async () => {
  // Catches: a lost page that never asks, or that loads an address of another origin.
  const { backend, child, heard } = rig();                                   // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // loaded
  const answer = backend.ask();                                              // the page was lost
  assert.deepEqual(child.stdin.writes, ['address\n']);                       // the one request
  child.out('ADDRESS http://127.0.0.1:9/other-port\n');                      // another origin: only shown
  child.out(`ADDRESS ${AGAIN}\n`);                                           // the answer
  assert.equal(await answer, AGAIN);                                         // loaded by the window
  assert.equal(heard.show, 1);                                               // the other one only shown
});

test('ask() with no answer within 5 s gives null (a try)', async () => {
  // Catches: a window that waits forever for an answer that never comes.
  const { backend, child, clock } = rig();                                   // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // loaded
  const answer = backend.ask();                                              // asked
  clock.advance(4999);                                                       // not yet
  clock.advance(1);                                                          // the bound
  assert.equal(await answer, null);                                          // no answer
});

test('`address` written to an ended child is a no-op', async () => {
  // Catches: an EPIPE that becomes an unhandled error in the main process.
  const { backend, child } = rig();                                          // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // loaded
  child.end(1);                                                              // it ended
  assert.equal(await backend.ask(), null);                                   // nothing written, no answer
  assert.deepEqual(child.stdin.writes, []);                                  // nothing
  child.stdin.broken = true;                                                 // and if a write did happen
  assert.doesNotThrow(() => child.stdin.write('address\n'));                 // its error has a listener
});

test('nothing for 60 s: the child is ended, then the message with the kept standard error', async () => {
  // Catches: an app with no window and no message when the backend hangs at its start.
  const { child, heard, clock } = rig();                                     // started
  child.err('reading the login shell\n');                                    // what it said
  clock.advance(59999);                                                      // not yet
  assert.equal(child.stdin.ended, false);                                    // still waiting
  clock.advance(1);                                                          // the bound
  assert.equal(child.stdin.ended, true);                                     // ended politely first
  child.end(0);                                                              // it ends
  await settle();                                                            // said
  assert.equal(heard.ends[0].kind, 'no-address');                            // the kind
  assert.match(words.noAddress('Made', 60, heard.ends[0].stderr), /no address within 60 s[\s\S]*reading the login shell/);
});

test('code 3 before an address: «another runs», nothing loaded', () => {
  // Catches: an app that attaches to, or opens a window on, a backend it did not start.
  const { child, heard } = rig();                                            // started
  child.out('ade: another ade backend already runs\n');                      // the launcher's line
  child.end(3);                                                              // ANOTHER_RUNS
  assert.deepEqual(heard.first, []);                                         // no window
  assert.equal(heard.ends[0].kind, 'another');                               // said so
  assert.match(words.anotherRuns('Made'), /Another Made backend already runs[\s\S]*python -m ade --stop/);
});

test('code 2: the plain message with the kept standard error', () => {
  // Catches: an end said without the backend's own reason.
  const { child, heard } = rig();                                            // started
  child.err('ade: --shell reads its parent\'s lines on standard input\n');   // its refusal
  child.end(2);                                                              // and its code
  const end = heard.ends[0];                                                 // said once
  assert.deepEqual([end.kind, end.code], ['ended', 2]);                      // how
  assert.match(words.ended('Made', { ...end, windowShown: false }), /ended with code 2 before its window opened[\s\S]*standard input/);
});

test('a missing executable (error, no exit): the plain message, at once', () => {
  // Catches: an app that waits forever for an exit that a child that never started does not send.
  const { child, heard } = rig({ pid: undefined });                          // never started
  child.emit('error', Object.assign(new Error('spawn /made/up/backend ENOENT'), { code: 'ENOENT' }));
  assert.equal(heard.ends.length, 1);                                        // said
  assert.equal(heard.ends[0].error, 'ENOENT');                               // why
  assert.match(words.ended('Made', { ...heard.ends[0], windowShown: false }), /could not be started \(ENOENT\)/);
  child.emit('close', -2, null);                                             // a close after it
  assert.equal(heard.ends.length, 1);                                        // said once
});

test('standard error past its bound keeps only its end', () => {
  // Catches: a shell that stops draining (the backend would block) or keeps everything.
  const { backend, child } = rig();                                          // started
  child.err('a'.repeat(STDERR_KEPT));                                        // the bound, full
  child.err('the end\n');                                                    // past it
  const kept = backend.stderr();                                             // what a message would show
  assert.equal(kept.length, STDERR_KEPT);                                    // bounded
  assert.ok(kept.endsWith('the end\n'));                                     // its end
});

test('at quit: input closed first, terminate after 5 s, kill 2 s later', async () => {
  // Catches: a quit that kills at once (the backend's clean stop lost) or never kills (a child left).
  const { backend, child, clock } = rig();                                   // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // loaded
  const done = backend.stop();                                               // the window closed
  assert.deepEqual([child.stdin.ended, child.signals], [true, []]);          // the polite end only
  clock.advance(4999);                                                       // not yet
  assert.deepEqual(child.signals, []);                                       // still polite
  clock.advance(1);                                                          // 5 s
  assert.deepEqual(child.signals, ['SIGTERM']);                              // the terminate
  clock.advance(1999);                                                       // not yet
  assert.deepEqual(child.signals, ['SIGTERM']);                              // waiting
  clock.advance(1);                                                          // 2 s more
  assert.deepEqual(child.signals, ['SIGTERM', 'SIGKILL']);                   // the kill
  child.end(null, 'SIGKILL');                                                // it ends
  await done;                                                                // the quit goes on
});

test('at quit: no signal goes to a child that has ended', async () => {
  // Catches: a terminate sent to a pid that may by now be another process's.
  const { backend, child, clock, heard } = rig();                            // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // loaded
  const done = backend.stop();                                               // the window closed
  child.end(0);                                                              // the clean stop
  await done;                                                                // resolved by the end
  clock.advance(10000);                                                      // long after
  assert.deepEqual(child.signals, []);                                       // nothing sent
  assert.deepEqual(heard.ends, []);                                          // an asked end is not an early end
});

test('no address appears in anything the module says, nor in the kept standard error', async () => {
  // Catches: a log or message that writes the page's secret (a later address may hold it in its path).
  const { backend, child, heard } = rig();                                   // started
  child.out(`ADDRESS ${GOOD}\nADDRESS ${AGAIN}\n`);                          // two addresses
  child.err(`traceback near ADDRESS ${AGAIN} and ${GOOD}\n`);                // and one on standard error
  backend.ask();                                                             // a question
  child.end(1);                                                              // an end
  const all = JSON.stringify([heard.said, heard.ends, backend.stderr()]);    // everything it said
  assert.ok(!all.includes('one-time-code') && !all.includes('another-code'), all);  // no code, no path
  assert.match(backend.stderr(), /<an address>/);                            // replaced, said as a kind
});

test('at quit: a child whose exit code is set but not yet heard gets no signal', () => {
  // Catches: a signal decided on the shell's own flags alone, sent to a pid that ended a moment ago.
  const { backend, child, clock } = rig();                                   // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // loaded
  backend.stop();                                                            // the window closed
  child.exitCode = 0;                                                        // ended, its events not yet run
  clock.advance(7000);                                                       // past both bounds
  assert.deepEqual(child.signals, []);                                       // nothing sent
});

test('a line longer than the bound is dropped whole; the next line is read', () => {
  // Catches: an endless line that grows without bound, or whose tail is read as a line of its own.
  const { child, heard } = rig();                                            // started
  child.out('x'.repeat(70000));                                              // too long, no end yet
  child.out(`ADDRESS ${GOOD}\n`);                                            // its end: never an address
  assert.deepEqual(heard.first, []);                                         // nothing loaded
  child.out(`ADDRESS ${GOOD}\n`);                                            // a whole line
  assert.equal(heard.first.length, 1);                                       // read
});
