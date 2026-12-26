'use strict';
// `shell/apart.js` in the app's start over fakes (`main_rig.js`): the windows of single sessions, from the backend's
// lines to what is written back. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { LEAST, SIZE, TRIES } = require('../../apart');                       // under test
const { PAGE_MS, READ_MS } = require('../../closing');                       // how long a page has; a double click
const { fakeEvent } = require('./electron_fakes');                           // a listener's event
const { GOOD, KEPT, rig, settle } = require('./main_rig');                   // the start over fakes
const bridge = require('../../window_bridge');                               // the page's calls

const ORIGIN = new URL(GOOD).origin;                                         // the page's
const PAGE = `${ORIGIN}/secret/`;                                            // its address, once the code was spent
const OUT = { id: 'aa/01', title: 'fix the shed' };                          // one session out
const TWO = { id: 'bb/02', title: 'sort the photos' };                       // another

/** The app with its page there. `r.tell(...)`: the backend's list; `r.said()`: what came back; `r.own()`: they. */
async function open(o = {}) {
  const r = rig(o);                                                          // started
  r.app.readyNow(); r.child.out(`ADDRESS ${GOOD}\n`);                        // ready, its address
  await settle();
  const win = r.windows[0];                                                  // the main window
  win.webContents.loaded.push(PAGE);                                         // after the redirect
  win.webContents.emit('did-navigate', {}, PAGE, 200);                       // committed
  return { ...r, win, tell: (...list) => r.child.out(`APART ${JSON.stringify(list)}\n`),
    raise: (id) => r.child.out(`RAISE ${JSON.stringify(id)}\n`),
    said: () => r.child.stdin.writes.filter((line) => /^(closed|hide) /.test(line)),
    own: () => r.windows.slice(1).filter((one) => !one.destroyed) };
}

test('a session\'s window is made as the main one is, over its page alone, with its name for a title', async () => {
  // Catches: a window with weaker preferences, one that shows the whole page, or an address in the switcher.
  const r = await open();
  r.tell(OUT);
  const [one] = r.own();
  assert.deepEqual(one.options.webPreferences.additionalArguments.length, 1);  // its look at the first paint
  const same = ({ additionalArguments, ...rest }) => rest;                   // every other preference
  assert.deepEqual(same(one.options.webPreferences), same(r.win.options.webPreferences));
  assert.deepEqual([one.options.title, one.options.titleBarStyle], ['fix the shed', r.win.options.titleBarStyle]);
  assert.deepEqual(one.webContents.loaded, [`${PAGE}?apart=aa%2F01`]);       // the page, of that session
  assert.deepEqual(one.webContents.openHandler({ url: PAGE }), { action: 'deny' });  // it makes no window
  const renamed = fakeEvent();                                               // the page names itself
  one.emit('page-title-updated', renamed, 'HAIDES');
  assert.equal(renamed.prevented, true);                                     // never the page's
  r.tell({ ...OUT, title: 'fix the roof' }, TWO);                            // renamed, and a second one
  assert.deepEqual([r.own().length, one.title, one.webContents.loaded.length], [2, 'fix the roof', 1]);  // loaded once
});

test('its size is the one asked for, at least the least, inside the display; nothing of it is kept', async () => {
  // Catches: a window larger than the screen, one too small to read, and the main window's kept file written by it.
  const r = await open({ area: { width: 1200, height: 700 }, kept: { width: 900, height: 600, maximized: true } });
  r.tell({ ...OUT, width: 5000, height: 20 }, TWO);
  const [one, two] = r.own();
  assert.deepEqual([one.options.width, one.options.height], [1200, LEAST.height]);
  assert.deepEqual([two.options.width, two.options.height], [SIZE.width, SIZE.height]);  // none asked for
  assert.deepEqual([one.options.minWidth, one.options.minHeight], [LEAST.width, LEAST.height]);  // nor made smaller
  assert.deepEqual(one.asked.filter((word) => word === 'maximize'), []);     // not as the main one was left
  const before = r.files.ops.length;                                         // the kept file's writes so far
  const event = { sender: one.webContents, senderFrame: { url: `${PAGE}?apart=aa%2F01` } };  // its page
  const look = { ground: '#eef4f4', accent: '#0b8a8a', dim: '#5d6a6b', bar: 44 };  // the light theme's
  assert.equal(await r.handlers[bridge.LOOK_CHANNEL](event, look), true);    // taken
  assert.deepEqual([one.backgrounds.at(-1), r.win.backgrounds.length], ['#eef4f4', 0]);  // that window alone
  one.emit('resize'); one.emit('maximize');                                  // and what its person does to it
  assert.equal(r.files.ops.length, before);                                  // nothing written
  assert.equal(JSON.parse(r.files.entries.get(KEPT)).width, 900);            // the main one's stays
});

test('F11 and the state are those of the window whose page asks, and its answer closes nothing', async () => {
  // Catches: fullscreen pressed in one window that changes the other; a closing question answered from the wrong one.
  const r = await open();
  r.tell(OUT);
  const [one] = r.own();
  const event = { sender: one.webContents, senderFrame: { url: `${PAGE}?apart=aa%2F01` } };
  assert.equal(await r.handlers[bridge.TOGGLE_CHANNEL](event), true);
  assert.deepEqual([one.fullscreen, r.win.fullscreen], [true, false]);
  r.child.out('LOSING 1\n'); r.win.close();                                  // the main window asks
  assert.equal(r.win.destroyed, false);                                      // held
  await r.handlers[bridge.ANSWER_CHANNEL](event, 'go');                      // from the wrong page
  assert.equal(r.win.destroyed, false);
});

test('RAISE brings that window to the front, out of the dock; with no id, the main one', async () => {
  // Catches: «Show its window» that does nothing for a window in the dock, or raises the wrong one.
  const r = await open();
  r.tell(OUT, TWO);
  const [one, two] = r.own();
  one.asked.length = two.asked.length = r.win.asked.length = 0;              // from now on
  one.minimized = true;
  r.raise('aa/01');
  assert.deepEqual([one.asked, two.asked, r.win.asked], [['restore', 'show', 'focus'], [], []]);
  r.raise('');
  assert.ok(r.win.asked.includes('focus'));
  r.raise('nobody');                                                         // a window that has gone: nothing
  assert.deepEqual(two.asked, []);
});

/** What the page of a window was asked, and its answer: `asks(win)` how often; `answer(r, id, win, word)`. */
const asks = (win) => (win.webContents.sent || []).filter(([channel]) => channel === bridge.CLOSING_CHANNEL).length;
const answer = (r, id, win, word) => r.handlers[bridge.ANSWER_CHANNEL]({ sender: win.webContents,
  senderFrame: { url: `${PAGE}?apart=${encodeURIComponent(id)}` } }, word);

/** Two out, each page there. */
async function twoOut(o) {
  const r = await open(o);
  r.tell(OUT, TWO);
  const [one, two] = r.own();
  for (const win of [one, two]) win.webContents.emit('did-navigate', {}, win.webContents.loaded[0], 200);
  return { ...r, one, two };
}

test('its person closes it: its page is asked, and once it agrees the session is to be hidden', async () => {
  // Catches: a session at work ended by one press, one given back to the list, and one told twice.
  const r = await twoOut();
  const { one, two } = r;
  one.close();
  assert.deepEqual([one.destroyed, asks(one), asks(two), asks(r.win)], [false, 1, 0, 0]);  // held; its own page alone
  answer(r, 'bb/02', two, 'go');                                             // from another window: nothing
  assert.equal(one.destroyed, false);
  answer(r, 'aa/01', one, 'go');                                             // nothing is under way there
  assert.deepEqual([one.destroyed, two.destroyed, r.said()], [true, false, ['hide "aa/01"\n']]);
  r.tell(TWO);                                                               // as the backend answers
  assert.deepEqual([r.own().length, r.said().length], [1, 1]);
  r.tell();                                                                  // taken back
  assert.deepEqual([two.destroyed, r.said().length], [true, 1]);             // closed, and not told
  r.tell(OUT);                                                               // out again: a new window
  assert.equal(r.own().length, 1);
});

test('at work it is closed by a second press, once the first one could be read, and kept by «stay»', async () => {
  // Catches: a double click that ends a session at work; a window that cannot be closed; an old answer that counts.
  const waits = [];                                                          // the clock, in the check's hand
  const clock = { setTimeout: (fn, ms) => waits.push({ fn, ms }) && waits.at(-1), clearTimeout: (t) => { if (t) t.fn = () => {}; } };
  const r = await twoOut({ clock });
  const { one } = r;
  one.close(); answer(r, 'aa/01', one, 'shown');
  one.close();                                                               // a double click
  assert.equal(one.destroyed, false);
  answer(r, 'aa/01', one, 'stay');                                           // Esc, or five seconds
  one.close(); answer(r, 'aa/01', one, 'shown');                             // asked again
  assert.deepEqual([one.destroyed, asks(one)], [false, 2]);
  waits.filter(({ ms }) => ms === READ_MS).at(-1).fn();                      // half a second later
  one.close();
  assert.deepEqual([one.destroyed, r.said()], [true, ['hide "aa/01"\n']]);
});

test('a page that says nothing, or dies with the question there, gives its session back', async () => {
  // Catches: a session at work ended because its page hung: nobody was asked.
  const waits = [];                                                          // the clock, in the check's hand
  const clock = { setTimeout: (fn, ms) => waits.push({ fn, ms }) && waits.at(-1), clearTimeout: (t) => { if (t) t.fn = () => {}; } };
  const r = await twoOut({ clock });
  r.one.close(); answer(r, 'aa/01', r.one, 'shown'); answer(r, 'aa/01', r.one, 'stay');  // it answered once
  answer(r, 'aa/01', r.one, 'go');                                           // and once with nobody asking
  r.one.close();                                                             // now it hangs
  waits.filter(({ ms }) => ms === PAGE_MS).at(-1).fn();
  assert.deepEqual([r.one.destroyed, r.said()], [true, ['closed "aa/01"\n']]);
  r.two.close(); answer(r, 'bb/02', r.two, 'shown');                         // a person reads it
  r.two.webContents.emit('render-process-gone', {}, { reason: 'crashed' });
  assert.deepEqual([r.two.destroyed, r.said().at(-1)], [true, 'closed "bb/02"\n']);
});

test('as the app ends no own window asks, and none is hidden', async () => {
  // Catches: every session out put in the history by the end of the app or of the desktop.
  const r = await twoOut();
  r.s.quitting = true;                                                       // the app goes
  r.one.close();
  assert.deepEqual([r.one.destroyed, asks(r.one), r.said()], [true, 0, ['closed "aa/01"\n']]);
  const mac = await twoOut({ host: 'macos' });
  mac.two.close(); answer(mac, 'bb/02', mac.two, 'shown');                   // its person was being asked
  mac.d.powerMonitor.emit('shutdown');                                       // the desktop does
  mac.one.close(); mac.two.close();
  assert.deepEqual([mac.one.destroyed, asks(mac.one), mac.said()],
    [true, 0, ['closed "aa/01"\n', 'closed "bb/02"\n']]);
});

test('a page that cannot be loaded is tried again, then its session goes back; the app stays', async () => {
  // Catches: a script that fails in a session's window and ends the app, or leaves its session in a blank one.
  const r = await open();
  const listener = r.win.webContents.session.errors;                         // the one listener, set at its making
  r.tell(OUT);
  const [one] = r.own();
  const commits = () => one.webContents.emit('did-navigate', {}, `${PAGE}?apart=aa%2F01`, 200);
  const fails = () => one.webContents.session.errors.fn({ url: `${ORIGIN}/secret/js/x.js`,
    webContentsId: one.webContents.id, resourceType: 'script', error: 'net::ERR_NETWORK_CHANGED' });
  one.webContents.emit('did-fail-load', fakeEvent(), -102, 'refused', PAGE, true);  // the first load
  assert.equal(one.webContents.loaded.length, 2);                            // again
  commits(); one.webContents.emit('did-finish-load');                        // a good one: the count starts again
  for (let n = 0; n < TRIES; n += 1) { commits(); fails(); }                 // a module that never comes
  assert.deepEqual([one.webContents.loaded.length, one.destroyed], [2 + TRIES, false]);
  commits(); fails();                                                        // once more
  assert.deepEqual([one.destroyed, r.said(), r.win.destroyed], [true, ['closed "aa/01"\n'], false]);
  assert.equal(r.win.webContents.session.errors, listener);                  // still the first
  assert.equal(r.app.exits.length, 0);
});

test('no window can be made: the session goes back', async () => {
  // Catches: an error thrown in the reader of the backend's lines, and a session that waits for no window.
  const r = await open();
  r.d.BrowserWindow.refuse = () => true;
  r.tell(OUT);
  assert.deepEqual([r.own().length, r.said()], [0, ['closed "aa/01"\n']]);
});

test('they close with the main window: the app ends; on the second host it stays, their sessions told', async () => {
  // Catches: an app kept alive by a session's window, and on macOS a session out with no window.
  const r = await open();
  r.tell(OUT, TWO);
  r.child.out('LOSING 2\n'); r.win.close();                                  // asked once, by the main window
  assert.equal(r.own().length, 2);                                           // held: they stay
  const answer = (word) => r.handlers[bridge.ANSWER_CHANNEL]({ senderFrame: { url: PAGE } }, word);  // the main page's
  answer('shown'); answer('go');                                             // yes
  await settle();
  assert.deepEqual([r.windows.filter((one) => !one.destroyed).length, r.said()], [0, []]);  // nothing to say: it ends
  const mac = await open({ host: 'macos' });
  mac.tell(OUT, TWO);
  mac.win.close();
  assert.deepEqual([mac.own().length, mac.said()], [0, ['closed "aa/01"\n', 'closed "bb/02"\n']]);
  assert.equal(mac.child.stdin.ended, false);                                // the app stays
});

test('a line that is not of this contract opens nothing, and none is read before the first address', async () => {
  // Catches: a crash on a misshapen line, and a window over a page that is not there.
  const r = await open();
  for (const line of ['APART {', 'APART {"id":"x"}', 'APART [{"id":""}]', 'APART [null]', 'RAISE 7', 'RAISE']) {
    r.child.out(`${line}\n`);
  }
  assert.equal(r.own().length, 0);
  const early = rig();
  early.app.readyNow(); early.child.out(`APART ${JSON.stringify([OUT])}\n`);
  await settle();
  assert.deepEqual([early.windows.length, early.child.stdin.writes], [1, []]);  // the main one alone
});
