'use strict';
// A person's closing asks before it ends somebody's work: `shell/main.js` over fakes, its backend saying `LOSING <n>`. On
// the first and the third host the window's close asks, on the second «Quit»; what ends the app from outside never does.
// Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { fakeEvent } = require('./electron_fakes');                           // a quit that can be held
const { FakeClock } = require('./fakes');                                    // a clock moved by the check
const { GOOD, pages, rig, settle } = require('./main_rig');                  // the start over fakes
const { ANSWER_CHANNEL, CLOSING_CHANNEL } = require('../../window_bridge');  // the question's two channels

const PAGE = { senderFrame: { url: GOOD } };                                 // a call of the page
const FRESH = 'http://127.0.0.1:41234/another-code';                         // a later address
const asked = (win) => (win.webContents.sent || []).filter(([channel]) => channel === CLOSING_CHANNEL).length;

/** The app with its page there, on `host`; `losing` sessions would lose something. `r.answer(word)`: the page's. */
async function open(host, losing = 1) {
  const clock = new FakeClock();                                             // the question's
  const r = rig({ host, clock });                                            // started
  r.app.readyNow(); r.child.out(`ADDRESS ${GOOD}\n`);                        // ready, its address
  await settle();                                                            // the page is loaded
  good(r.windows[0]);
  r.child.out(`LOSING ${losing}\n`);                                         // as the backend says it
  return { ...r, clock, win: r.windows[0], answer: (word) => r.handlers[ANSWER_CHANNEL](PAGE, word) };
}

/** A window's page has loaded. */
function good(win) {
  win.webContents.emit('did-navigate', {}, GOOD, 200);                       // committed
  win.webContents.emit('did-finish-load');                                   // finished
}

/** The app has ended in order: its backend first, politely, then itself, with no message. */
async function ended(r) {
  await settle();                                                            // the quit goes on
  assert.equal(r.child.stdin.ended, true);                                   // the polite end
  r.child.end(0);
  await settle();
  assert.deepEqual(r.app.exits, [0]);                                        // then the app
}

/** A quit, as Electron says it; whether it was held. */
function quits(r) {
  const event = fakeEvent();
  r.app.emit('before-quit', event);
  return event.prevented;
}

for (const host of [undefined, 'windows']) {                                 // the first host, the third
  test(`${host || 'the first host'}: a close that would end work asks; kept, asked again, closed`, async () => {
    // Catches: a session ended by closing the window without saying so; a window whose state is no longer kept after it stayed.
    const r = await open(host);
    r.win.minimized = true;                                                  // closed from the dock
    r.win.close(); r.answer('shown'); r.clock.advance(3600000);              // an hour
    assert.deepEqual([r.win.isDestroyed(), asked(r.win), r.app.exits.length], [false, 1, 0]);
    assert.ok(r.win.asked.includes('restore'));                              // in front of the person
    r.answer('stay');
    r.win.bounds = { x: 0, y: 0, width: 900, height: 640 }; r.win.emit('resize'); r.clock.advance(1000);
    assert.match(JSON.stringify([...r.files.entries.values()]), /900/);      // its size is still kept
    r.win.close(); r.answer('shown');
    assert.deepEqual([r.win.isDestroyed(), asked(r.win)], [false, 2]);       // asked anew
    r.answer('go');
    assert.equal(r.win.isDestroyed(), true);
    r.app.emit('window-all-closed');                                         // as Electron says it
    await ended(r);
  });

  test(`${host || 'the first host'}: with nothing to lose it closes at once; so do a quit from outside and a page that hangs`, async () => {
    // Catches: a question with Claude Code alone; a shutdown held back by a question; a window that nobody can close.
    const none = await open(host, 0);
    none.win.close();
    assert.deepEqual([none.win.isDestroyed(), asked(none.win)], [true, 0]);
    const killed = await open(host);
    assert.deepEqual([quits(killed), asked(killed.win)], [true, 0]);         // a signal: held for the backend alone
    await ended(killed);
    const hangs = await open(host);
    hangs.win.close(); hangs.clock.advance(1000);                            // no answer in a second
    assert.equal(hangs.win.isDestroyed(), true);
  });
}

test('the third host: the end of the desktop ends the app in order, asking nothing', async () => {
  // Catches: a logout that leaves the backend to be killed in the middle of a write.
  const r = await open('windows');
  r.win.emit('session-end', fakeEvent());                                    // it cannot be held
  assert.equal(asked(r.win), 0);
  await ended(r);
});

test('a page that is lost, or a backend that ends, while the question stands: it closes, with no message', async () => {
  // Catches: a person who closes the app and is told that it has broken; a window loaded again under a question.
  const gone = await open();
  gone.win.close(); gone.answer('shown');
  gone.win.webContents.emit('render-process-gone');                          // its page died
  assert.deepEqual([gone.win.isDestroyed(), gone.child.stdin.writes], [true, []]);  // no other address asked
  const dead = await open();
  dead.win.close(); dead.answer('shown'); dead.child.end(1);                 // its backend died
  await settle();
  assert.equal(dead.win.isDestroyed(), true);
  dead.app.emit('window-all-closed');
  await settle();
  assert.deepEqual([dead.app.exits, dead.windows.length], [[0], 1]);         // no message's window, no error's code
});

test('an answer that is not the page\'s, or that nobody asked for, closes nothing', async () => {
  // Catches: another page that closes the app.
  const r = await open();
  assert.equal(r.answer('go'), true);                                        // heard, and nothing
  r.win.close();
  assert.equal(r.handlers[ANSWER_CHANNEL]({ senderFrame: { url: 'https://other.example/' } }, 'go'), false);
  assert.equal(r.win.isDestroyed(), false);
});

test('the second host: closing the window asks nothing, «Quit» asks, and a second one quits', async () => {
  // Catches: a question for a window whose sessions go on; work ended by «Quit» with nothing said.
  const shut = await open('macos');
  shut.win.close();
  assert.deepEqual([shut.win.isDestroyed(), asked(shut.win), shut.child.stdin.ended], [true, 0, false]);
  const r = await open('macos');
  assert.deepEqual([quits(r), asked(r.win)], [true, 1]);                     // held
  r.answer('shown'); r.answer('stay');
  assert.deepEqual([quits(r), asked(r.win), r.child.stdin.ended], [true, 2, false]);  // and again
  r.answer('shown'); r.clock.advance(500); quits(r);
  await ended(r);
  const beside = await open('macos');
  quits(beside); beside.answer('shown'); beside.win.close();                 // the window closed over the question
  await ended(beside);
});

test('the second host: «Quit» with no window makes one again to ask in', async () => {
  // Catches: work ended with nothing said because the window had been closed before.
  const r = await open('macos');
  r.win.close(); quits(r);
  assert.deepEqual(r.child.stdin.writes, ['address\n']);                     // its next address
  r.child.out(`ADDRESS ${FRESH}\n`);
  await settle();
  const again = r.windows[1];
  assert.deepEqual([pages(again), asked(again)], [[FRESH], 0]);              // not there yet
  r.clock.advance(5000);                                                     // a start takes its time
  good(again);
  assert.deepEqual([asked(again), r.child.stdin.ended], [1, false]);
  r.answer('shown'); r.answer('go');
  await ended(r);
});

test('the second host: a logout and a signal ask nothing and end in order', async () => {
  // Catches: an app that keeps the desktop from ending, or that answers a signal with a question.
  const out = await open('macos');
  out.d.powerMonitor.emit('shutdown');                                       // announced, then the quit
  assert.deepEqual([quits(out), asked(out.win)], [true, 0]);
  await ended(out);
  for (const name of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
    const r = await open('macos');
    r.d.signals.emit(name);
    assert.equal(asked(r.win), 0);
    await ended(r);
  }
});
