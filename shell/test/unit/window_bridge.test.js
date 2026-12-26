'use strict';
// `shell/window_bridge.js`: the window's four handlers and what is sent to its page, over a faked `ipcMain`, a faked window and the
// real keeper (`window_keep.js`) on a file system in memory. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const bridge = require('../../window_bridge');                               // under test
const { keep } = require('../../window_keep');                               // the keeper
const ws = require('../../window_state');                                    // the defaults
const { FakeFiles, fakeWindowClass } = require('./electron_fakes');          // Electron's stand-ins
const { FakeClock } = require('./fakes');                                    // a clock moved by the check

const ORIGIN = 'http://127.0.0.1:41234';                                     // the page's origin
const PAGE = { senderFrame: { url: `${ORIGIN}/secret/` } };                  // a call of the page
const OTHERS = [{ senderFrame: null }, { senderFrame: { url: 'http://127.0.0.1:41235/' } },
  { senderFrame: { url: 'https://other.example/' } }, { senderFrame: { url: 'data:text/html,the launch page' } }];
const GOOD = { ground: '#eef4f4', accent: '#0b8a8a', dim: '#5d6a6b', bar: 44, mark: { x: 10, y: 20, size: 64 } };

/** The handlers installed over fakes for a window of `frame`. */
function rig(frame = 'own') {
  const handlers = {}, words = [];                                           // `ipcMain.handle`'s; the page's answers
  const win = new (fakeWindowClass([]))({ width: 1280, height: 800 });       // the page's window
  win.webContents.loaded.push(`${ORIGIN}/secret/`);                          // on the page
  const files = new FakeFiles();                                             // in memory
  const clock = new FakeClock();                                             // still
  const keeper = keep({ win, folder: '/shell', kept: ws.defaults(), timers: clock, files });  // keeping
  bridge.install({ ipcMain: { handle: (c, fn) => { handlers[c] = fn; } }, origin: ORIGIN, window: () => win,
    keeper: () => keeper, frame, heard: (word) => words.push(word) });       // installed
  bridge.tell(win, { frame, origin: () => ORIGIN });                         // the events
  return { handlers, win, files, clock, keeper, words };                     // for the check
}

test('the four handlers, by name; each refuses a frame of another origin, a frame gone, and the launch page', async () => {
  // Catches: a page of another origin (or the data: launch page) reading or changing the window.
  const { handlers, win, keeper, words } = rig();                            // installed
  assert.deepEqual(Object.keys(handlers).sort(), [bridge.LOOK_CHANNEL, bridge.TOGGLE_CHANNEL, bridge.STATE_CHANNEL,
    bridge.ANSWER_CHANNEL].sort());
  for (const event of OTHERS) {                                              // each sender that is not the page
    assert.equal(await handlers[bridge.STATE_CHANNEL](event), null);         // nothing said
    assert.equal(await handlers[bridge.TOGGLE_CHANNEL](event), false);       // nothing asked
    assert.equal(await handlers[bridge.LOOK_CHANNEL](event, GOOD), false);   // nothing kept
    assert.equal(await handlers[bridge.ANSWER_CHANNEL](event, 'go'), false);  // no window closed
  }
  assert.deepEqual([win.asked, win.overlays, win.backgrounds], [[], [], []]);  // the window untouched
  assert.equal(keeper.state().ground, ws.DEFAULTS.ground);                   // nothing kept
});

test('the state: the frame and whether the window is fullscreen', async () => {
  // Catches: a page that draws its bar for the wrong frame, or keeps its fullscreen control wrong after F11.
  const { handlers, win } = rig('system');                                   // the system's frame
  assert.deepEqual(await handlers[bridge.STATE_CHANNEL](PAGE), { frame: 'system', fullscreen: false });
  win.fullscreen = true;                                                     // F11 pressed meanwhile
  assert.deepEqual(await handlers[bridge.STATE_CHANNEL](PAGE), { frame: 'system', fullscreen: true });
});

test('the toggle calls setFullScreen with the opposite of isFullScreen() and answers the state asked for', async () => {
  // Catches: a toggle that reads the state back too early, or asks the same state twice.
  const { handlers, win } = rig();                                           // installed
  assert.equal(await handlers[bridge.TOGGLE_CHANNEL](PAGE, 'ignored'), true); // in
  assert.equal(await handlers[bridge.TOGGLE_CHANNEL](PAGE), false);          // out
  assert.deepEqual(win.asked, ['fullscreen:true', 'fullscreen:false']);      // each the opposite
});

test('look with good values: kept, written within 500 ms, the overlay and the ground repainted with the bar\'s height', async () => {
  // Catches: a palette change the next start does not see, a bar whose overlay keeps the old ground or height.
  const { handlers, win, clock, files } = rig();                             // own
  assert.equal(await handlers[bridge.LOOK_CHANNEL](PAGE, GOOD), true);       // all kept
  assert.deepEqual(win.overlays, [{ color: '#eef4f4', symbolColor: '#5d6a6b', height: 44 }]);  // at once
  assert.deepEqual(win.backgrounds, ['#eef4f4']);                            // and the window's ground
  clock.advance(500);                                                        // the wait
  const kept = JSON.parse(files.entries.get('/shell/window.json'));          // written
  assert.deepEqual([kept.ground, kept.accent, kept.dim, kept.bar, kept.mark], ['#eef4f4', '#0b8a8a', '#5d6a6b', 44,
    { x: 10, y: 20, size: 64 }]);                                            // each kept
  const system = rig('system');                                              // the system's frame
  await system.handlers[bridge.LOOK_CHANNEL](PAGE, GOOD);                    // the same call
  assert.deepEqual([system.win.overlays, system.win.backgrounds], [[], ['#eef4f4']]);  // no overlay to paint
});

test('look with one bad colour, a bar out of range, or a mark outside: false, the rest kept', async () => {
  // Catches: a value of the page reaching the frame unchecked, or a call refused whole for one bad value.
  const { handlers, keeper, win } = rig();                                   // installed
  assert.equal(await handlers[bridge.LOOK_CHANNEL](PAGE, { ...GOOD, ground: 'red; background: url(x)' }), false);
  assert.deepEqual([keeper.state().ground, keeper.state().accent], [ws.DEFAULTS.ground, '#0b8a8a']);  // the rest kept
  assert.equal(win.overlays[0].color, ws.DEFAULTS.ground);                   // repainted with what is kept
  assert.equal(await handlers[bridge.LOOK_CHANNEL](PAGE, { ...GOOD, bar: 200 }), false);  // a bar out of range
  assert.equal(keeper.state().bar, 44);                                      // the bar kept before stays
  assert.equal(await handlers[bridge.LOOK_CHANNEL](PAGE, { ...GOOD, mark: { x: 1250, y: 10, size: 64 } }), false);
  assert.deepEqual(keeper.state().mark, { x: 10, y: 20, size: 64 });         // outside the window: the kept one stays
  const wide = { x: 1250, y: 10, size: 64, w: 1440, h: 868 };                // outside the kept size, inside its own
  assert.equal(await handlers[bridge.LOOK_CHANNEL](PAGE, { ...GOOD, mark: wide }), true);  // kept
  assert.deepEqual(keeper.state().mark, wide);                               // with its viewport
});

test('a window that is about to close asks its page, with nothing in it; the page\'s word goes to who asked', async () => {
  // Catches: the launch page, or a page of another origin, asked whether the window may close.
  const { handlers, win, words } = rig();                                    // on the page
  bridge.ask(win, null);                                                     // before the backend's first address
  win.webContents.loaded.push('data:text/html,the launch page'); bridge.ask(win, ORIGIN);
  assert.equal(win.webContents.sent, undefined);                             // nobody asked
  win.webContents.loaded.push(`${ORIGIN}/secret/`); bridge.ask(win, ORIGIN);
  assert.deepEqual(win.webContents.sent, [[bridge.CLOSING_CHANNEL, undefined]]);
  assert.equal(await handlers[bridge.ANSWER_CHANNEL](PAGE, 'stay'), true);
  assert.deepEqual(words, ['stay']);
});

test('an entry of the application\'s menu is told to the window\'s page as one word; never to another page', () => {
  // Catches: «Settings…» of the menu told to the launch page, or to a page of another origin that is being shown.
  const { win } = rig();                                                     // on the page
  bridge.press(win, null, 'settings');                                       // before the backend's first address
  win.webContents.loaded.push('data:text/html,the launch page'); bridge.press(win, ORIGIN, 'settings');
  assert.equal(win.webContents.sent, undefined);                             // nobody told
  win.webContents.loaded.push(`${ORIGIN}/secret/`); bridge.press(win, ORIGIN, 'settings');
  assert.deepEqual(win.webContents.sent, [[bridge.MENU_CHANNEL, 'settings']]);  // the word alone
});

test('the window\'s two events are sent to the page as a plain {frame, fullscreen}; never to another page', () => {
  // Catches: a page left with its fullscreen control wrong after F11, or the change told to the launch page.
  const { win } = rig();                                                     // installed
  win.emit('enter-full-screen');                                             // in
  win.emit('leave-full-screen');                                             // out
  assert.deepEqual(win.webContents.sent, [[bridge.WINDOW_CHANNEL, { frame: 'own', fullscreen: true }],
    [bridge.WINDOW_CHANNEL, { frame: 'own', fullscreen: false }]]);          // each, in order
  win.webContents.loaded.push('data:text/html,the launch page');             // the launch page again
  win.emit('enter-full-screen');                                             // in
  assert.equal(win.webContents.sent.length, 2);                              // not told
});
