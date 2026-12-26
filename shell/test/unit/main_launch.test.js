'use strict';
// `shell/main.js`'s start with its window first: the window made once Electron is ready, before the backend's address,
// shown at once on the launch page in the kept size and colour; the address then loaded in the same window; a failure
// before it said on that window. Over the faked Electron of `main_rig.js`. Each test's first comment line says what it
// would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const { fakeEvent } = require('./electron_fakes');                           // an event
const { GOOD, KEPT, launched, pages, rig, settle, text } = require('./main_rig');  // the start over fakes

const FRESH = 'http://127.0.0.1:41234/fresh-code';                           // the backend's answer to `address`
const LOOK = { width: 1000, height: 700, ground: '#112233', accent: '#445566', dim: '#778899' };  // a kept file
const last = (win) => win.webContents.loaded[win.webContents.loaded.length - 1];  // its latest load

test('once ready and before any address: one window, shown at once on the launch page, in the kept size and ground', async () => {
  // Catches: nothing on screen until the backend answers, a white first frame, or a window at the default size.
  const { app, windows, child } = rig({ kept: LOOK });                       // a kept file
  await settle();                                                            // not ready yet
  assert.equal(windows.length, 0);                                           // nothing before ready
  app.readyNow();                                                            // ready
  await settle();                                                            // made
  assert.equal(windows.length, 1);                                           // one window
  const { options } = windows[0];                                            // as made
  assert.deepEqual([options.width, options.height, options.backgroundColor, options.show], [1000, 700, '#112233', false]);
  assert.deepEqual(windows[0].asked, ['show']);                              // shown at once, in the same turn
  assert.equal(windows[0].webContents.loaded.length, 1);                     // one load: the launch page
  assert.ok(launched(windows[0].webContents.loaded[0]));                     // the mark's page
  assert.ok(text(windows[0].webContents.loaded[0]).includes('#112233'));     // on the kept ground
  assert.deepEqual(child.stdin.writes, []);                                  // nothing asked of the backend
});

test('the picture plays round the mark and the name; who chose the minimal signs has those two alone', async () => {
  // Catches: pixels on the first frame of a person who chose thin lines, or a start that lost its picture for others.
  for (const [style, plays] of [[undefined, true], ['retro', true], ['minimal', false]]) {
    const { app, windows } = rig({ kept: { ...LOOK, style } });              // a kept file, an older one first
    app.readyNow(); await settle();                                          // ready, and made
    const page = text(windows[0].webContents.loaded[0]);                     // the launch page
    assert.equal(page.includes('startScene.begin('), plays, String(style));  // the picture, or none
    assert.ok(page.includes('<svg class="mark"') && page.includes('<svg class="name"'), String(style)); // both, always
  }
});

test('kept maximised: maximize() then show(), in the same turn; kept fullscreen: made so, never maximised', async () => {
  // Catches: a frame at the wrong size before the window is maximised, or a fullscreen window maximised under it.
  const one = rig({ kept: { ...LOOK, maximized: true } });                   // left maximised
  one.app.readyNow();                                                        // ready
  await settle();                                                            // made
  assert.deepEqual(one.windows[0].asked, ['maximize', 'show']);              // maximised first
  const two = rig({ kept: { ...LOOK, maximized: true, fullscreen: true } });  // left in fullscreen
  two.app.readyNow();                                                        // ready
  await settle();                                                            // made
  assert.deepEqual([two.windows[0].options.fullscreen, two.windows[0].asked], [true, ['show']]);
});

test('a kept size larger than the display\'s work area opens at the work area', async () => {
  // Catches: a window kept on a larger screen opening past this one's edges, its controls out of reach.
  const { app, windows } = rig({ kept: { ...LOOK, width: 3000, height: 2000 }, area: { width: 1366, height: 740 } });
  app.readyNow();                                                            // ready
  await settle();                                                            // made
  assert.deepEqual([windows[0].options.width, windows[0].options.height], [1366, 740]);  // limited
});

test('before the address every permission is refused; at the address the session is guarded for it, then loaded', async () => {
  // Catches: a window whose first frame has a weaker guard than today's, or the page loaded before its guard.
  const { app, child, windows, calls, d } = rig();                           // started
  app.readyNow();                                                            // ready
  await settle();                                                            // the launch window
  const session = d.session.defaultSession;                                  // its handlers
  let answer = null;                                                         // the request's
  session.request(null, 'notifications', (yes) => { answer = yes; }, { requestingUrl: `${GOOD}/` });
  assert.deepEqual([answer, session.check(null, 'notifications', 'http://127.0.0.1:41234', {}), session.device({})],
    [false, false, false]);                                                  // refused, all three
  const from = calls.length;                                                 // what follows
  child.out(`ADDRESS ${GOOD}\n`);                                            // the first address
  await settle();                                                            // loaded
  const order = calls.slice(from).map(([name]) => name).filter((n) => n === 'guardSession' || n === 'loadURL');
  assert.deepEqual(order, ['guardSession', 'loadURL']);                      // guarded, then loaded
  assert.equal(windows.length, 1);                                           // the same window
  assert.deepEqual(pages(windows[0]), [GOOD]);                               // on the address
  session.request(null, 'notifications', (yes) => { answer = yes; }, { requestingUrl: `${GOOD}/` });
  assert.equal(answer, true);                                                // the page's own: granted
});

test('the launch page\'s own load reaches no reloader and throws nothing', async () => {
  // Catches: the launch page's good load counted as the page's (an error in the main process, or a reloader reset).
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  await settle();                                                            // the launch window
  const contents = windows[0].webContents;                                   // its page
  contents.emit('did-navigate', fakeEvent(), contents.getURL(), 200, 'OK');  // the data: page committed
  contents.emit('did-finish-load');                                          // and finished
  contents.emit('render-process-gone', fakeEvent(), { reason: 'crashed' });  // even its renderer gone
  assert.deepEqual(child.stdin.writes, []);                                  // no fresh address asked
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address
  await settle();                                                            // loaded
  contents.emit('did-navigate', fakeEvent(), GOOD, 404, 'Not Found');        // the code too old
  assert.deepEqual(child.stdin.writes, ['address\n']);                       // the page's loss: asked once
});

test('an address before ready: the window is made at ready, then the address loaded in it', async () => {
  // Catches: an address lost because it came before the window, or a second window made for it.
  const { app, child, windows } = rig();                                     // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // the backend is faster
  await settle();                                                            // waiting for ready
  assert.equal(windows.length, 0);                                           // nothing yet
  app.readyNow();                                                            // ready
  await settle();                                                            // made, then loaded
  assert.equal(windows.length, 1);                                           // one window
  assert.ok(launched(windows[0].webContents.loaded[0]));                     // the launch page first
  assert.deepEqual(pages(windows[0]), [GOOD]);                               // then the address
});

test('a window that cannot be made: the message, the backend ended, a non-zero exit', async () => {
  // Catches: an app left with a backend and no window (an unhandled rejection) when the early making throws.
  const { app, child, windows, d } = rig();                                  // started
  d.BrowserWindow.refuse = (options) => Boolean(options.webPreferences && options.webPreferences.preload);  // the page's
  app.readyNow();                                                            // ready: the making throws
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address too
  await settle();                                                            // tried
  assert.equal(child.stdin.ended, true);                                     // the backend is being ended
  child.end(0);                                                              // it ends
  await settle();                                                            // the message
  assert.equal(windows.length, 1);                                           // the message's window alone
  assert.match(text(windows[0].webContents.loaded[0]), /window could not be made/);
  windows[0].close();                                                        // read and closed
  await settle();                                                            // the end
  assert.deepEqual(app.exits, [1]);                                          // non-zero
});

test('no early window with the sandbox off, with no command, or in a second launch', async () => {
  // Catches: a renderer with the bridge started unsandboxed, or a launch window beside the message (two windows).
  for (const o of [{ switches: ['no-sandbox'] }, { env: {} }]) {             // the refusal; no command
    const { app, windows } = rig(o);                                         // started
    app.readyNow();                                                          // ready
    await settle();                                                          // the message
    assert.equal(windows.length, 1, JSON.stringify(o));                      // one window
    assert.equal(launched(windows[0].webContents.loaded[0]), false);         // the message's, not the launch page
  }
  const second = rig({ lock: false });                                       // another launch holds the lock
  second.app.readyNow();                                                     // ready
  await settle();                                                            // anything that would come
  assert.equal(second.windows.length, 0);                                    // nothing
});

test('a failure before the address: its words on the launch window, still; no second window; exit(1) once at its close', async () => {
  // Catches: a launch window left beside a message window, a failed start that never ends (the quit returns early while
  // failing), or an exit called twice.
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  await settle();                                                            // the launch window
  child.err('Traceback: <script>alert(1)</script>\n');                       // its last words
  child.end(1);                                                              // it ended before any address
  await settle();                                                            // said
  assert.equal(windows.length, 1);                                           // the launch window alone
  assert.equal(windows[0].destroyed, false);                                 // kept
  const said = text(last(windows[0]));                                       // its latest page
  assert.ok(launched(last(windows[0])));                                     // the launch page again
  assert.match(said, /backend ended with code 1 before its window opened/);   // the words for that end
  assert.ok(said.includes('&lt;script&gt;') && !said.includes('<script'));   // escaped
  assert.ok(!said.includes('animation:'));                                   // the square still
  windows[0].close();                                                        // the person closes it
  app.emit('window-all-closed');                                             // as Electron says it
  await settle();                                                            // the end
  windows[0].emit('closed');                                                 // a second `closed`, should one come
  await settle();                                                            // anything that would follow
  assert.deepEqual(app.exits, [1]);                                          // once, non-zero
});

test('the launch window closed before any address: the backend stopped, then code 0', async () => {
  // Catches: a backend left running, or a non-zero code, when the person closes the window during the start.
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  await settle();                                                            // the launch window
  windows[0].close();                                                        // closed by the person
  app.emit('window-all-closed');                                             // as Electron says it
  assert.equal(child.stdin.ended, true);                                     // the polite end
  child.end(0);                                                              // the clean stop
  await settle();                                                            // the quit goes on
  assert.deepEqual(app.exits, [0]);                                          // code 0
});

test('the backend ends after a good load: «while its window was open», the window goes, the message', async () => {
  // Catches: the launch window counted as an open window, or the page's window left on a dead backend.
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address
  await settle();                                                            // loaded
  windows[0].webContents.emit('did-navigate', fakeEvent(), GOOD, 200, 'OK');  // committed
  windows[0].webContents.emit('did-finish-load');                            // a good load
  child.end(1);                                                              // then it ended
  await settle();                                                            // said
  assert.equal(windows[0].destroyed, true);                                  // the page's window gone
  assert.match(text(windows[1].webContents.loaded[0]), /ended with code 1 while its window was open/);
});

test('the window\'s state is written when the app quits, the window read at that moment', async () => {
  // Catches: a size lost because the app ended before the window's close event wrote it.
  const { app, child, windows, files } = rig();                              // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address
  await settle();                                                            // loaded
  windows[0].bounds = { x: 0, y: 0, width: 900, height: 640 };               // its normal size, changed with no event
  windows[0].maximized = true;                                               // then maximised
  app.emit('before-quit', fakeEvent());                                      // a quit asked
  const kept = JSON.parse(files.entries.get(KEPT));                          // written at once
  assert.deepEqual([kept.maximized, kept.width, kept.height], [true, 900, 640]);  // maximised; its normal size
});

test('the second host: a closed window comes back through the same making, on the launch page, then the fresh address', async () => {
  // Catches: a second way to make a window (one without the launch page, the kept size or the guard).
  const { app, child, windows } = rig({ host: 'macos' });                    // the second host
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address
  await settle();                                                            // loaded
  windows[0].close();                                                        // closed by the person
  app.emit('window-all-closed');                                             // nothing ends there
  app.emit('activate');                                                      // the dock's icon
  assert.equal(windows.length, 2);                                           // made at once
  assert.ok(launched(windows[1].webContents.loaded[0]));                     // on the launch page
  assert.deepEqual(child.stdin.writes, ['address\n']);                       // a fresh address asked
  child.out(`ADDRESS ${FRESH}\n`);                                           // the answer
  await settle();                                                            // loaded
  assert.deepEqual(pages(windows[1]), [FRESH]);                              // on it
});

test('the window\'s three handlers come with the address, once; a window made again on the second host tells its fullscreen', async () => {
  // Catches: the page reaching the window before its origin is known, a handler installed twice (Electron throws), or a
  // window made again whose fullscreen the page never hears of.
  const { app, child, windows, handlers } = rig({ host: 'macos' });          // the second host: a window made again
  app.readyNow();                                                            // ready
  await settle();                                                            // made
  const channels = ['ade-host:window-state', 'ade-host:toggle-fullscreen', 'ade-host:look'];  // the window's three
  assert.deepEqual(channels.filter((c) => handlers[c]), []);                 // none before the address
  child.out(`ADDRESS ${GOOD}\n`);                                            // the address
  await settle();                                                            // loaded
  assert.deepEqual(channels.filter((c) => handlers[c]), channels);           // all three
  const page = { senderFrame: { url: `${GOOD}` } };                          // a call of the page
  assert.deepEqual(await handlers['ade-host:window-state'](page), { frame: 'own', fullscreen: false });  // as on the first
  await handlers['ade-host:look'](page, { ground: '#eef4f4' });              // the page's colours, told
  assert.deepEqual([windows[0].overlays, windows[0].backgrounds], [[], ['#eef4f4']]);  // the ground alone: no such call there
  windows[0].close();                                                        // closed by the person
  app.emit('activate');                                                      // the dock's icon: made again, no throw
  child.out(`ADDRESS ${FRESH}\n`);                                           // the fresh address
  await settle();                                                            // loaded
  windows[1].webContents.loaded.push(`${GOOD.replace(/\/[^/]*$/, '')}/fresh-code`);  // on the page's origin
  windows[1].setFullScreen(true);                                            // F11 or the page's control
  windows[1].emit('enter-full-screen');                                      // in
  assert.deepEqual(windows[1].webContents.sent, [['ade-host:window-event', { frame: 'own', fullscreen: true }]]);
  assert.deepEqual(await handlers['ade-host:window-state'](page), { frame: 'own', fullscreen: true });  // the new one
});

test('the start screen\'s picture: the launch page and the page are given one moment; without its files neither has it', async () => {
  // Catches: a picture that starts again, or jumps, when the page takes the launch page's place.
  const { app, windows } = rig({ kept: LOOK });                              // from the tree: the scripts are there
  app.readyNow();                                                            // ready
  await settle();                                                            // made
  const [, began] = /startScene\.begin\(\{"began":(\d+),/.exec(text(windows[0].webContents.loaded[0]));  // the launch page's
  const [arg] = windows[0].options.webPreferences.additionalArguments;       // the page's
  assert.deepEqual(JSON.parse(decodeURIComponent(arg.split('=')[1])).scene, { began: Number(began) });
  const first = rig({ kept: LOOK, packaged: true });                         // a package whose resources hold no scripts
  first.app.readyNow();                                                      // ready
  await settle();                                                            // made
  assert.ok(!text(first.windows[0].webContents.loaded[0]).includes('startScene.begin('));  // the mark alone
  const [plain] = first.windows[0].options.webPreferences.additionalArguments;  // the look alone
  assert.equal('scene' in JSON.parse(decodeURIComponent(plain.split('=')[1])), false);  // and nothing handed on
});
