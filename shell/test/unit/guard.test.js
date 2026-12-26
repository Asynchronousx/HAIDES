'use strict';
// `shell/guard.js`: what the page may do, on faked events. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const guard = require('../../guard');                                        // under test
const { FakeContents, FakeSession, fakeEvent } = require('./electron_fakes');  // Electron's stand-ins

const PORT = 41234;                                                          // the backend's port
const ORIGIN = `http://127.0.0.1:${PORT}`;                                   // the first address's origin
const REFUSED = [`http://127.0.0.1:${PORT + 1}/`, `http://127.0.0.1:${PORT}0/`, `http://127.0.0.1:${PORT}@other.example/`,
  `http://localhost:${PORT}/`, `http://[::1]:${PORT}/`, `https://127.0.0.1:${PORT}/`, 'file:///etc/passwd',
  'https://other.example/', 'javascript:alert(1)', 'not an address'];      // every lookalike of the origin

/** Web contents guarded for ORIGIN, with a recording opener. */
function guarded() {
  const contents = new FakeContents([]);                                     // the page's contents
  const opened = [];                                                         // what went to the desktop's browser
  guard.guardContents(contents, ORIGIN, { openExternal: (url) => { opened.push(url); return Promise.resolve(); } });
  return { contents, opened };                                               // for the check
}

test('sameOrigin compares the whole origin exactly, never a prefix', () => {
  // Catches: a startsWith compare that lets `…:<port>0` or `…:<port>@other.example` pass as the page's own.
  assert.equal(guard.sameOrigin(`${ORIGIN}/any/path?x#y`, ORIGIN), true);   // any path of the origin
  for (const url of REFUSED) assert.equal(guard.sameOrigin(url, ORIGIN), false, url);
});

test('navigation: the origin is kept; every other address is refused, as navigation and as a redirect', () => {
  // Catches: a window that can be navigated away from the backend's page (then the bridge would serve another site).
  const { contents } = guarded();                                            // guarded
  for (const kind of ['will-navigate', 'will-redirect']) {                   // both ways a main frame moves
    const own = fakeEvent({ url: `${ORIGIN}/secret/` });                     // the page's own
    contents.emit(kind, own, own.url);                                       // asked
    assert.equal(own.prevented, false, kind);                                // allowed
    for (const url of REFUSED) {                                             // each other address
      const event = fakeEvent({ url });                                      // asked
      contents.emit(kind, event, url);                                       // the handler runs
      assert.equal(event.prevented, true, `${kind} ${url}`);                 // refused
    }
  }
});

test('window.open: the page\'s own origin is denied and goes nowhere; http(s) goes out; other schemes refused', () => {
  // Catches: the page's secret path put on a command line (xdg-open), a second window, or a file: opened.
  const { contents, opened } = guarded();                                    // guarded
  for (const url of [`${ORIGIN}/secret/x`, 'https://other.example/a', `http://127.0.0.1:${PORT + 1}/`, 'javascript:alert(1)',
    'file:///etc/passwd']) {                                                  // one of each kind
    assert.deepEqual(contents.openHandler({ url }), { action: 'deny' }, url);  // never a window
  }
  assert.deepEqual(opened, ['https://other.example/a', `http://127.0.0.1:${PORT + 1}/`]);  // only the outside ones
});

/**
 * The request handler's answer for one permission asked by `url`.
 * @param {FakeSession} session a guarded session
 * @param {string} permission what is asked
 * @param {string} url who asks
 * @returns {boolean|null} the answer given through the callback
 */
function asked(session, permission, url) {
  let answer = null;                                                         // given through the callback
  session.request({ getURL: () => url }, permission, (yes) => { answer = yes; }, { requestingUrl: url });
  return answer;                                                             // true or false
}

test('permissions: notifications of the origin only, in the request handler and in the check handler', () => {
  // Catches: a permission granted to another origin, or another permission granted at all.
  const session = new FakeSession([]);                                       // the page's session
  guard.guardSession(session, ORIGIN);                                       // guarded
  assert.equal(asked(session, 'notifications', `${ORIGIN}/secret/`), true);  // the page's own
  assert.equal(asked(session, 'notifications', 'https://other.example/'), false);  // another origin
  for (const permission of ['media', 'geolocation', 'clipboard-write', 'openExternal', 'fullscreen']) {
    assert.equal(asked(session, permission, `${ORIGIN}/secret/`), false, permission);  // every other one
  }
  assert.equal(session.check(null, 'notifications', ORIGIN, {}), true);      // webContents null: the origin decides
  assert.equal(session.check(null, 'notifications', 'https://other.example', {}), false);
  assert.equal(session.check(null, 'media', ORIGIN, {}), false);             // another permission
  assert.equal(session.device({ deviceType: 'usb', origin: ORIGIN }), false);  // no device
});

test('permissions: the clipboard\'s read and sanitized write, to the page\'s origin only, in both handlers', () => {
  // Catches: a right press that cannot paste (or a selection that cannot be copied) in the desktop window, or the
  // clipboard granted to any other origin, a lookalike of the page's included.
  const session = new FakeSession([]);                                       // the page's session
  guard.guardSession(session, ORIGIN);                                       // guarded
  for (const permission of ['clipboard-read', 'clipboard-sanitized-write']) {  // the two Electron names
    assert.equal(asked(session, permission, `${ORIGIN}/secret/`), true, permission);  // the page's own: granted
    assert.equal(session.check(null, permission, ORIGIN, {}), true, permission);      // checked: granted
    for (const url of REFUSED) {                                             // every other address
      assert.equal(asked(session, permission, url), false, `${permission} ${url}`);    // asked: refused
      assert.equal(session.check(null, permission, url, {}), false, `${permission} ${url}`);  // checked: refused
    }
  }
});

test('a new session gets no spellchecker language and no spellchecker', () => {
  // Catches: the default session downloading its language's dictionary from Google's CDN (probed: only an empty list
  // of languages, set when the session is made, keeps the download from beginning).
  const session = new FakeSession([]);                                       // as Electron makes it: en-US, on
  guard.quietSession(session);                                               // at `session-created`
  assert.deepEqual([session.languages, session.spell], [[], false]);         // nothing to download, nothing on
});

test('the window\'s web preferences: context isolation, the sandbox, no Node, no spellchecker', () => {
  // Catches: a page with Node's powers, the sandbox off, or the spellchecker downloading dictionaries from Google.
  assert.deepEqual(guard.webPreferences('/x/preload.js'), {
    contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false, focusOnNavigation: false,
    preload: '/x/preload.js',
  });
});

test('with no origin: the request, the check and the device handlers refuse, a window is denied, a navigation prevented', () => {
  // Catches: a first frame (the launch page, before the address) with a weaker guard than the page's.
  const session = new FakeSession([]);                                       // the default session
  guard.guardSession(session, null);                                         // once ready, before the address
  for (const permission of ['notifications', 'clipboard-read', 'clipboard-sanitized-write', 'media']) {
    assert.equal(asked(session, permission, `${ORIGIN}/secret/`), false, permission);  // asked: refused
    assert.equal(asked(session, permission, 'data:text/html,x'), false, permission);  // the launch page's: refused
    assert.equal(session.check(null, permission, ORIGIN, {}), false, permission);       // checked: refused
    assert.equal(session.check(null, permission, 'null', {}), false, permission);       // a data: frame's: refused
  }
  assert.equal(session.device({ deviceType: 'usb', origin: ORIGIN }), false);  // no device
  const contents = new FakeContents([]);                                     // the window's contents
  const opened = [];                                                         // what went outside
  guard.guardContents(contents, () => null, { openExternal: (u) => { opened.push(u); return Promise.resolve(); } });
  assert.deepEqual(contents.openHandler({ url: 'https://other.example/a' }), { action: 'deny' });  // denied
  assert.deepEqual(opened, []);                                              // and opened nowhere
  for (const kind of ['will-navigate', 'will-redirect']) {                   // both ways a main frame moves
    const event = fakeEvent({ url: `${ORIGIN}/secret/` });                   // even the page's own address
    contents.emit(kind, event, event.url);                                   // asked
    assert.equal(event.prevented, true, kind);                               // prevented: no origin yet
  }
});

test('after the address the page\'s own same-origin navigation is not prevented; another still is', () => {
  // Catches: a «prevent all» left behind from before the address, blocking the page's own navigations for good.
  let origin = null;                                                         // before the address
  const contents = new FakeContents([]);                                     // the window's contents, guarded once
  guard.guardContents(contents, () => origin, { openExternal: () => Promise.resolve() });
  const session = new FakeSession([]);                                       // the default session
  guard.guardSession(session, null);                                         // refusing all
  origin = ORIGIN;                                                           // the address came
  guard.guardSession(session, ORIGIN);                                       // set again: the setters replace them
  const own = fakeEvent({ url: `${ORIGIN}/secret/again` });                  // the page's own
  contents.emit('will-navigate', own, own.url);                              // asked
  assert.equal(own.prevented, false);                                        // allowed
  const away = fakeEvent({ url: 'https://other.example/' });                 // another
  contents.emit('will-navigate', away, away.url);                            // asked
  assert.equal(away.prevented, true);                                        // refused
  assert.equal(asked(session, 'notifications', `${ORIGIN}/secret/`), true);  // the page's permission, granted
});
