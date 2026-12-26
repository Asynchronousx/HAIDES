'use strict';
// `shell/window.js`: the page's window, a page that is lost, and the tries to load it again. Each test's first comment
// line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const { createWindow, keptArgument, reloader, titled, ABORTED, KEPT_SWITCH } = require('../../window');  // under test
const guard = require('../../guard');                                        // its preferences, unchanged
const { fakeEvent, fakeWindowClass } = require('./electron_fakes');          // Electron's stand-ins

const ORIGIN = 'http://127.0.0.1:41234';                                     // the page's origin
const settle = () => new Promise((done) => setImmediate(done));             // promises run

/** A window over fakes, recording what is lost and loaded. */
function rig(quitting = false) {
  const BrowserWindow = fakeWindowClass([]);                                 // recorded
  const heard = { lost: [], loaded: 0 };                                     // what the window said
  const win = createWindow({ BrowserWindow, title: 'Made', preload: '/x/preload.js', origin: () => ORIGIN,
    openExternal: () => Promise.resolve(), isQuitting: () => quitting,
    onLost: (why) => heard.lost.push(why), onLoaded: () => { heard.loaded += 1; } });
  return { win, heard, contents: win.webContents };                          // for the check
}

/** A main-frame commit: 2xx by default, else the status given (a code refused answers 404). */
const commit = (contents, status = 200) => contents.emit('did-navigate', fakeEvent(), `${ORIGIN}/secret/`, status, '');
/** A main frame refused (-102): Electron 45.5.0 then shows its error page and fires `did-finish-load`. */
const refused = (contents) => contents.emit('did-fail-load', fakeEvent(), -102, 'refused', `${ORIGIN}/code`, true);

/**
 * A request that failed, as the session's ONE `onErrorOccurred` gives it: a module of this window's own page that a
 * network change made fail, unless `fields` says otherwise.
 */
function failed(contents, fields = {}) {
  contents.session.errors.fn({ url: `${ORIGIN}/secret/js/x.js`, webContentsId: contents.id, resourceType: 'script',
    error: 'net::ERR_NETWORK_CHANGED', ...fields });                         // the listener the window set
}

test('a page that loads has the keys only in the window that has them', () => {
  // Catches: a page loaded again behind another window taking the keyboard: what is typed there reaches its session.
  const { win } = rig();
  win.webContents.focus = () => win.asked.push('keys');                      // recorded
  commit(win.webContents);                                                   // another window has the keyboard
  assert.ok(!win.asked.includes('keys'));
  win.focused = true; commit(win.webContents);                               // loaded in front
  assert.equal(win.asked.at(-1), 'keys');
});

test('a renderer that died gives the keyboard back to the window in use, once, as its page loads again', () => {
  // Catches: Chromium's own focus of a page after a crash: what is typed for one session goes into another.
  const { win } = rig(), other = new win.constructor({});             // a second window of the app
  const dies = () => win.webContents.emit('render-process-gone', fakeEvent(), { reason: 'crashed' });
  const taken = () => { other.asked = []; win.emit('focus'); return other.asked.includes('focus'); };  // given back?
  assert.equal(taken(), false);                                              // its person came to it
  other.focused = true; dies();
  assert.deepEqual([taken(), taken()], [true, false]);                       // by the load, then by its person
  dies(); win.webContents.emit('did-finish-load');
  assert.equal(taken(), false);                                              // loaded: whoever comes stays
  other.focused = false; win.focused = true; dies();
  assert.equal(taken(), false);                                              // it was the one in use
});

test('the window: the product\'s title, kept; the guard\'s preferences; shown at once, in the same turn', () => {
  // Catches: the page's own <title> replacing the product's name, or nothing on screen until the page has painted.
  const { win } = rig();                                                     // made
  assert.equal(win.options.title, 'Made');                                   // the product's name
  assert.equal(win.options.show, false);                                     // made hidden, then shown below
  assert.deepEqual(win.options.webPreferences, { contextIsolation: true, sandbox: true, nodeIntegration: false,
    spellcheck: false, focusOnNavigation: false, preload: '/x/preload.js' });  // the guard's
  const title = fakeEvent();                                                 // the page's <title>
  win.emit('page-title-updated', title, 'ade');                              // asked
  assert.equal(title.prevented, true);                                       // refused
  assert.deepEqual(win.asked, ['show']);                                     // shown at its making
  win.emit('ready-to-show');                                                 // painted
  assert.deepEqual(win.asked, ['show']);                                     // nothing more
  const away = fakeEvent({ url: 'https://other.example/' });                 // the guard is on
  win.webContents.emit('will-navigate', away, away.url);                     // asked
  assert.equal(away.prevented, true);                                        // refused
});

test('the window takes the icon it is given, and has no icon key when given none', () => {
  // Catches: a packaged window with Electron's default icon, or an `icon: undefined` key handed to Electron.
  const BrowserWindow = fakeWindowClass([]);                                 // recorded
  const base = { BrowserWindow, title: 'Made', preload: '/x/preload.js', origin: () => ORIGIN, openExternal: () => Promise.resolve(),
    isQuitting: () => false, onLost: () => {}, onLoaded: () => {} };         // what every window needs
  assert.equal(createWindow({ ...base, icon: '/x/icon.png' }).options.icon, '/x/icon.png');  // given: passed
  assert.equal('icon' in createWindow(base).options, false);                 // none: no key at all
});

test('lost: a main frame that failed, a status that is not 2xx after the redirect, a renderer gone', () => {
  // Catches: a page left on «not found» (a code used once or older than 10 s answers 404 with a body).
  const { contents, heard } = rig();                                         // made
  contents.emit('did-fail-load', fakeEvent(), -102, 'refused', `${ORIGIN}/x`, true);  // the main frame failed
  contents.emit('did-fail-load', fakeEvent(), -102, 'refused', `${ORIGIN}/x`, false);  // a subframe: not lost
  contents.emit('did-fail-load', fakeEvent(), ABORTED, 'aborted', `${ORIGIN}/x`, true);  // superseded: not lost
  contents.emit('did-navigate', fakeEvent(), `${ORIGIN}/code`, 404, 'Not Found');  // the code refused
  contents.emit('did-navigate', fakeEvent(), `${ORIGIN}/secret/`, 200, 'OK');  // a 2xx commit
  contents.emit('render-process-gone', fakeEvent(), { reason: 'crashed' });   // the renderer died
  assert.deepEqual(heard.lost, ['failed', 'status', 'gone']);                // three losses, in order
  assert.equal(heard.loaded, 0);                                             // a 2xx commit alone starts nothing
});

test('a renderer gone during the quit is not a lost page', () => {
  // Catches: a quit that asks the ending backend for a fresh address.
  const { contents, heard } = rig(true);                                     // quitting
  contents.emit('render-process-gone', fakeEvent(), { reason: 'killed' });   // at the quit
  assert.deepEqual(heard.lost, []);                                          // nothing asked
});

test('a lost page asks `address` and loads the answer; a good load starts the count again', async () => {
  // Catches: a 404 first load (a cold start past the code's 10 s) that nobody asks again for.
  const loads = [];                                                          // what was loaded
  let asks = 0;                                                              // how often asked
  const r = reloader({ ask: async () => { asks += 1; return `${ORIGIN}/fresh${asks}`; }, load: (u) => loads.push(u),
    giveUp: () => assert.fail('gave up') });                                 // never here
  await r.lost();                                                            // the 404
  assert.deepEqual(loads, [`${ORIGIN}/fresh1`]);                             // the answer loaded
  r.loaded();                                                                // it loaded well
  await r.lost(); await r.lost(); await r.lost();                            // three more losses, each one try
  assert.equal(asks, 4);                                                     // never given up
});

test('no answer within the bound counts as a try; three tries give the message', async () => {
  // Catches: an app that retries forever, or gives up at the first silence.
  let asks = 0;                                                              // how often asked
  const given = [];                                                          // the message's count
  const r = reloader({ ask: async () => { asks += 1; return null; }, load: () => assert.fail('loaded'),
    giveUp: (tries) => given.push(tries) });                                 // the message
  await r.lost();                                                            // lost once
  assert.deepEqual([asks, given], [3, [3]]);                                 // three tries, then the message
  await r.lost();                                                            // lost again after giving up
  assert.deepEqual([asks, given], [3, [3]]);                                 // nothing more
});

test('a loss while a question is asked is the same loss', async () => {
  // Catches: two questions at once, each loading its own answer.
  let release = null;                                                        // the answer, later
  const loads = [];                                                          // what was loaded
  const r = reloader({ ask: () => new Promise((done) => { release = done; }), load: (u) => loads.push(u), giveUp() {} });
  const one = r.lost();                                                      // asked
  const two = r.lost();                                                      // lost again meanwhile
  release(`${ORIGIN}/fresh`);                                                // answered
  await Promise.all([one, two]);                                             // both over
  await settle();                                                            // nothing more
  assert.deepEqual(loads, [`${ORIGIN}/fresh`]);                              // one load
});

test('files: a script or a style sheet of the window that failed after a 2xx commit is a loss, `files`', () => {
  // Catches: a page whose modules failed during its load (a network change) left blank, as on BASE.
  const one = rig();                                                         // a module
  commit(one.contents);                                                      // committed 2xx
  failed(one.contents);                                                      // a module failed
  assert.deepEqual(one.heard.lost, ['files']);                               // lost: loaded again
  const two = rig();                                                         // a style sheet
  commit(two.contents);                                                      // committed 2xx
  failed(two.contents, { resourceType: 'stylesheet', url: `${ORIGIN}/secret/style.css` });  // a sheet failed
  assert.deepEqual(two.heard.lost, ['files']);                               // lost too
});

test('files: twelve failures of one load are one loss; one more after the next 2xx commit is a second', () => {
  // Catches: the ten to fourteen modules that fail together asking ten to fourteen fresh addresses.
  const { contents, heard } = rig();                                         // made
  commit(contents);                                                          // the first load
  for (let i = 1; i <= 12; i += 1) failed(contents, { url: `${ORIGIN}/secret/js/m${i}.js` });  // twelve failed
  assert.deepEqual(heard.lost, ['files']);                                   // one loss
  commit(contents);                                                          // the fresh address, committed 2xx
  failed(contents);                                                          // a thirteenth
  assert.deepEqual(heard.lost, ['files', 'files']);                          // a second loss
});

test('files: no loss for a superseded request, another window\'s, one with no window, or any other kind', () => {
  // Catches: a reload made by a newer load or the quit, by another window, by a command or a socket of the page.
  const { contents, heard } = rig();                                         // made
  const other = rig();                                                       // another window
  commit(contents);                                                          // committed 2xx
  failed(contents, { error: 'net::ERR_ABORTED' });                           // superseded
  failed(contents, { webContentsId: other.contents.id });                    // another contents'
  failed(contents, { webContentsId: undefined });                            // a window closed with it in flight
  for (const resourceType of ['xhr', 'webSocket', 'mainFrame', 'image', 'font']) failed(contents, { resourceType });
  assert.deepEqual(heard.lost, []);                                          // none of them a loss
});

test('files: no loss for a failure before any 2xx commit, after a 404 commit, or after the renderer died', () => {
  // Catches: a failure of a load already lost asking a second fresh address while the first is on its way.
  const { contents, heard } = rig();                                         // made
  failed(contents);                                                          // before any commit
  commit(contents, 404);                                                     // the code refused: lost
  failed(contents);                                                          // its late failure
  commit(contents);                                                          // a 2xx commit
  contents.emit('render-process-gone', fakeEvent(), { reason: 'crashed' });   // lost
  failed(contents);                                                          // a failure after it
  assert.deepEqual(heard.lost, ['status', 'gone']);                          // the two losses only
});

test('files: the session\'s ONE listener, set at the making; only the page\'s origin counts, read at each request', () => {
  // Catches: a request of another origin (another port of the loopback, the updater's) counted as the page's, or a
  // listener that needs the origin before the window has one.
  const { contents, heard } = rig();                                         // made
  assert.deepEqual(contents.session.errors.filter, { urls: ['<all_urls>'] });  // set once, the origin read inside
  commit(contents);                                                          // committed 2xx
  for (const url of ['http://127.0.0.1:41235/secret/js/x.js', 'https://other.example/x.js', 'data:text/css,x']) {
    failed(contents, { url });                                               // a file of another origin
  }
  assert.deepEqual(heard.lost, []);                                          // none of them the page's
  failed(contents);                                                          // the page's own
  assert.deepEqual(heard.lost, ['files']);                                   // the one loss
});

test('loaded: only a 2xx commit that then finished its load with no file failed', () => {
  // Catches: a 404 or a refused page called a good load (Electron 45.5.0 fires did-finish-load after both).
  const finish = (contents) => contents.emit('did-finish-load');             // the load finished
  const plays = [
    (c) => { commit(c); finish(c); },                                        // good: once
    (c) => { commit(c); },                                                   // committed, not finished
    (c) => { commit(c); failed(c); finish(c); },                             // a file failed
    (c) => { commit(c, 404); finish(c); },                                   // a 404 page
    (c) => { refused(c); finish(c); },                                       // a refusal's error page
  ];
  const counts = plays.map((play) => { const { contents, heard } = rig(); play(contents); return heard.loaded; });
  assert.deepEqual(counts, [1, 0, 0, 0, 0]);                                 // the first alone
});

/**
 * The window wired to `reloader` as `main.js` wires it, each load (the first, then each fresh address) played by `play`
 * once the reloader's question is over; then one loss more after the message.
 * @returns {Promise<Array>} [asks, the message's counts] after the tries, then after the loss more
 */
async function wired(play) {
  let asks = 0;                                                              // fresh addresses asked
  const given = [];                                                          // the message's counts
  let contents = null;                                                       // the page, below
  const r = reloader({ ask: async () => { asks += 1; return `${ORIGIN}/fresh${asks}`; },
    load: () => { if (asks <= 8) setImmediate(() => play(contents)); },     // 8 at most: an endless build ends too
    giveUp: (tries) => given.push(tries) });                                 // as main.js
  const win = createWindow({ BrowserWindow: fakeWindowClass([]), title: 'Made', preload: '/x/preload.js', origin: () => ORIGIN,
    openExternal: () => Promise.resolve(), isQuitting: () => false, onLost: () => r.lost(), onLoaded: () => r.loaded() });
  contents = win.webContents;                                                // the page
  play(contents);                                                            // the first load
  for (let i = 0; i < 40; i += 1) await settle();                            // every try, bounded
  const tried = [asks, [...given]];                                          // after the tries
  play(contents);                                                            // lost once more
  for (let i = 0; i < 10; i += 1) await settle();                            // anything that would follow
  return [tried, [asks, given]];                                             // for the check
}

test('wired to reloader: files, a 404 or a refusal at every load: three tries, the message, then nothing', async () => {
  // Catches: a count of tries started again by did-finish-load: a page that fails every time loaded without end.
  const finish = (contents) => contents.emit('did-finish-load');             // the load finished
  const plays = {
    files: (c) => { commit(c); failed(c); finish(c); },                      // a module fails at every load
    status: (c) => { commit(c, 404); finish(c); },                           // a 404 at every load
    refusal: (c) => { refused(c); finish(c); },                              // a refusal at every load
  };
  for (const [name, play] of Object.entries(plays)) {                        // each kind
    assert.deepEqual(await wired(play), [[3, [3]], [3, [3]]], name);         // three tries, then nothing more
  }
});

test('a window the person closed is never lost, whatever its renderer does after', () => {
  // Catches: a closed window asking the backend for a fresh address (on the second host the app is not quitting then).
  const { win, contents, heard } = rig();                                    // made, not quitting
  win.close();                                                               // the person closes it
  contents.emit('render-process-gone', fakeEvent(), { reason: 'killed' });   // its renderer goes after
  contents.emit('did-fail-load', fakeEvent(), -102, 'refused', `${ORIGIN}/x`, true);  // or a load fails
  assert.deepEqual(heard.lost, []);                                          // nothing lost
});

test('the exact options: the kept size and ground, the frame\'s own, fullscreen when kept so; maximised before shown', () => {
  // Catches: a first frame at the default size or white, a system title bar under the page's own bar, or a frame of
  // the wrong size shown before the window is maximised.
  const BrowserWindow = fakeWindowClass([]);                                 // recorded
  const base = { BrowserWindow, title: 'Made', preload: '/x/preload.js', origin: () => null, openExternal: () => Promise.resolve(),
    isQuitting: () => false, onLost: () => {}, onLoaded: () => {} };         // what every window needs
  const kept = { width: 1000, height: 700, ground: '#112233', accent: '#445566', dim: '#778899', text: '#99aabb',
    style: 'minimal', bar: 36, maximized: false, fullscreen: false };        // a kept state
  const look = encodeURIComponent(JSON.stringify({ ground: '#112233', accent: '#445566', dim: '#778899',
    text: '#99aabb', bar: 36, style: 'minimal' }));                          // the name's colour, the signs' style
  const prefs = { contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false,
    focusOnNavigation: false, preload: '/x/preload.js',
    additionalArguments: [`--ade-kept=${look}`] };                           // the guard's, and the kept look
  assert.deepEqual(createWindow({ ...base, kept, frame: 'own' }).options, { width: 1000, height: 700, title: 'Made',
    show: false, backgroundColor: '#112233', titleBarStyle: 'hidden',
    titleBarOverlay: { color: '#112233', symbolColor: '#778899', height: 36 }, webPreferences: prefs });  // own
  assert.deepEqual(createWindow({ ...base, kept, frame: 'system' }).options, { width: 1000, height: 700, title: 'Made',
    show: false, backgroundColor: '#112233', webPreferences: prefs });       // the system's: today's, sized
  const full = createWindow({ ...base, kept: { ...kept, fullscreen: true, maximized: true }, frame: 'own' });
  assert.deepEqual([full.options.fullscreen, full.asked], [true, ['show']]); // made fullscreen, never maximised
  const max = createWindow({ ...base, kept: { ...kept, maximized: true }, frame: 'own' });
  assert.deepEqual(max.asked, ['maximize', 'show']);                         // maximised, then shown
});

test('the kept look, the launch page\'s fields, is the renderers\' one added argument; none with no kept ground', () => {
  // Catches: the page's first paint drawn from another look than the launch page's (a field lost, the mark left out),
  // an argument the command line could split, or the argument put in the guard's preferences (shared with the message).
  const BrowserWindow = fakeWindowClass([]);                                 // recorded
  const base = { BrowserWindow, title: 'Made', preload: '/x/preload.js', origin: () => null, openExternal: () => Promise.resolve(),
    isQuitting: () => false, onLost: () => {}, onLoaded: () => {} };         // what every window needs
  const mark = { x: 608, y: 255, size: 64, w: 1280, h: 800 };                // a kept rectangle and its viewport
  const kept = { width: 1280, height: 800, ground: '#20282a', accent: '#10b8b8', dim: '#97a2a2', bar: 40, mark,
    maximized: true, fullscreen: false };                                    // a kept state
  const [arg] = createWindow({ ...base, kept }).options.webPreferences.additionalArguments;  // the one argument
  assert.ok(/^--ade-kept=[A-Za-z0-9%._~!*'()-]+$/.test(arg), arg);          // one word: escaped, no space, no quote
  assert.equal(arg, keptArgument(kept));                                     // written by its one function
  assert.deepEqual(JSON.parse(decodeURIComponent(arg.slice(KEPT_SWITCH.length))), { ground: '#20282a',
    accent: '#10b8b8', dim: '#97a2a2', bar: 40, mark });                     // the launch page's fields, no size
  const [with_] = createWindow({ ...base, kept: { ...kept, scene: { began: 5 } } }).options.webPreferences.additionalArguments;
  assert.deepEqual(JSON.parse(decodeURIComponent(with_.slice(KEPT_SWITCH.length))).scene, { began: 5 });  // the picture's moment
  assert.equal('additionalArguments' in createWindow(base).options.webPreferences, false);  // no kept look: none
  assert.equal('additionalArguments' in guard.webPreferences('/x/preload.js'), false);  // the guard's stay as they are
});

test('with no origin yet: a navigation prevented, nothing opened, no loss and no load counted', () => {
  // Catches: the launch page's own load reaching the reloader, or a window that can be navigated before its guard.
  let origin = null;                                                         // the first age
  const heard = { lost: [], loaded: 0 };                                     // what the window said
  const opened = [];                                                         // what went outside
  const win = createWindow({ BrowserWindow: fakeWindowClass([]), title: 'Made', preload: '/x/preload.js',
    origin: () => origin, openExternal: (u) => { opened.push(u); return Promise.resolve(); }, isQuitting: () => false,
    onLost: (why) => heard.lost.push(why), onLoaded: () => { heard.loaded += 1; } });
  const contents = win.webContents;                                          // the launch page
  const away = fakeEvent({ url: `${ORIGIN}/secret/` });                      // even the page's future origin
  contents.emit('will-navigate', away, away.url);                            // asked
  assert.equal(away.prevented, true);                                        // refused: no origin yet
  assert.deepEqual(contents.openHandler({ url: 'https://other.example/' }), { action: 'deny' });  // no window
  assert.deepEqual(opened, []);                                              // and nothing opened outside
  contents.emit('did-navigate', fakeEvent(), 'data:text/html,x', 200, 'OK'); // the launch page committed
  contents.emit('did-finish-load');                                          // and finished
  contents.emit('did-fail-load', fakeEvent(), -102, 'refused', 'data:text/html,x', true);  // or failed
  contents.emit('render-process-gone', fakeEvent(), { reason: 'crashed' });   // or its renderer went
  failed(contents);                                                          // or a file failed
  assert.deepEqual([heard.lost, heard.loaded], [[], 0]);                     // nothing heard
  origin = ORIGIN;                                                           // the address came
  const own = fakeEvent({ url: `${ORIGIN}/secret/` });                       // the page's own navigation
  contents.emit('will-navigate', own, own.url);                              // asked
  assert.equal(own.prevented, false);                                        // allowed now
  contents.emit('did-navigate', fakeEvent(), 'data:text/html,x', 200, 'OK'); // a data: commit: not the page's
  contents.emit('did-finish-load');                                          // finished
  assert.equal(heard.loaded, 0);                                             // not a good load of the page
  commit(contents);                                                          // the page committed 2xx
  contents.emit('did-finish-load');                                          // and finished
  assert.equal(heard.loaded, 1);                                             // the good load
});

test('the title: exactly the name, «1 needs you», or «<n> need you» for 2 to 999 pass; every other is cancelled', () => {
  // Catches: an address or the page's words in the desktop's switcher, or the count of what waits never shown there.
  const win = createWindow({ BrowserWindow: fakeWindowClass([]), title: 'Made', preload: '/x/preload.js',
    origin: () => ORIGIN, openExternal: () => Promise.resolve(), isQuitting: () => false, onLost: () => {} });
  const passes = (title) => { const e = fakeEvent(); win.emit('page-title-updated', e, title); return !e.prevented; };
  for (const good of ['Made', 'Made, 1 needs you', 'Made, 2 need you', 'Made, 47 need you',
    'Made, 999 need you']) assert.equal(passes(good), true, good);   // the three forms
  for (const bad of ['ade', `${ORIGIN}/secret/`, '', 'Made ', 'made', 'Made, 1 need you', 'Made, 0 need you',
    'Made, 2 needs you', 'Made, 1000 need you', 'Made, 02 need you', 'Made, -2 need you',
    'Made, 2.5 need you', 'Made, 2 need you ', 'Made - 2 need you', 'Made, two need you',
    'Made, 2 need you · Made', 'Made · · 2 need you']) assert.equal(passes(bad), false, bad);  // cancelled
  assert.equal(titled('Made', undefined), false);                            // no title at all
});

test('F11 through the window: in and out of fullscreen, never the page\'s; not taken on the second host', () => {
  // Catches: a window made without the key watched (F11 would reach the terminal), or the key taken on the second host.
  const make = (host) => createWindow({ BrowserWindow: fakeWindowClass([]), title: 'Made', preload: '/x/preload.js',
    origin: () => ORIGIN, openExternal: () => Promise.resolve(), isQuitting: () => false, onLost: () => {}, host });
  const F11 = { type: 'keyDown', key: 'F11', control: false, shift: false, alt: false, meta: false, isAutoRepeat: false };
  const first = make('linux');                                               // the first host
  const key = fakeEvent();                                                   // pressed
  first.webContents.emit('before-input-event', key, F11);                    // before the page
  assert.deepEqual([key.prevented, first.asked], [true, ['show', 'fullscreen:true']]);  // the shell's, in
  const second = make('macos');                                              // the second host
  const there = fakeEvent();                                                 // pressed
  second.webContents.emit('before-input-event', there, F11);                 // before the page
  assert.deepEqual([there.prevented, second.asked], [false, ['show']]);      // the page's
});
