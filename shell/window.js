'use strict';
/**
 * The page's window, in two ages; a session's own window (`apart.js`) is made here too, and has the
 * second alone. FIRST: made once Electron is ready, before the backend's address, on the launch
 * page (`launch.js`), with no origin; SECOND: from the first address on, the page's origin (`main.js` sets it) and
 * today's behaviour. It is made at the kept size (`window_state.js`), in the kept ground (`backgroundColor`: the first
 * frame is already the right colour), in its frame (`frame.js`), fullscreen when it was left so, maximised then, and
 * shown at once in the same turn: never a frame at the wrong size. Guarded by `guard.js`; F11 is the shell's
 * (`fullscreen.js`, but on the second host). The kept look the launch page is drawn from (its three colours, the bar, the
 * mark when one is kept) is handed to the page's preload as ONE added argument of its renderers
 * (`webPreferences.additionalArguments`, `--ade-kept=` and the look as JSON, `%`-escaped: `preload.js` reads it from
 * `process.argv` and gives it to the page as `adeHost.kept`; with the moment the start screen's picture began, when one
 * did: `scene`), so that the page's first paint draws the launch page's
 * picture; it is fixed at the window's making (a reload paints the look of that making).
 *
 * Its title is the product's name, then the page's own when it is exactly one of three forms: the name; the name,
 * «, 1 needs you»; the name, a comma, a number from 2 to 999, « need you». Every other title is cancelled (Chromium
 * would set an address as the title of a page with none). The window's title is what the desktop's switcher shows.
 *
 * Every listener of the window and of its contents is attached ONCE, here, and reads the origin at each event. With
 * none (the first age) a navigation is prevented, a new window refused, and no loss is watched: the launch page's own
 * load never reaches the reloader. A main-frame commit of another origin (the launch page again, on the second host)
 * is not the page's either.
 *
 * A page that is LOST is one of: the main frame's load failed (`did-fail-load`, an aborted load aside: a newer one
 * took its place); a main-frame navigation whose HTTP status, after the redirect, is not 2xx (a one-time code used
 * twice or older than 10 s answers 404 with a body, which Chromium shows as a page); the renderer gone outside the
 * quit; a FILE of the page that failed (a script or a style sheet of this window, `net::ERR_ABORTED`
 * aside, seen by the session's ONE `onErrorOccurred`; a network change fails the requests still waiting for a
 * connection, and a module that failed never loads, so the page never starts). Then `reloader` asks the backend for a
 * fresh address (5 s each) and loads it; three tries, then the message.
 *
 * A GOOD load, the one that starts the count of tries again, is a main-frame navigation that committed with 2xx and
 * then finished (`did-finish-load`) with no loss in between. One bit says whether the current load is good: set by the
 * 2xx commit, cleared by every loss; a file failure counts only while it is set, so the files of one load that fail
 * together are one loss. Electron 45.5.0 fires `did-finish-load` after a 404 page and after a refused main frame's
 * error page too (probed), which is why `did-finish-load` alone is never a good load.
 */
const frame = require('./frame');                                            // the frame's options
const fullscreen = require('./fullscreen');                                  // F11
const guard = require('./guard');                                            // what the page may do

const ABORTED = -3;                                                          // Chromium's ERR_ABORTED: superseded
const SIZE = { width: 1280, height: 800 };                                   // the look's smaller size, the default
const EVERY = '<all_urls>';                                                  // the files' watch: the origin read in it
const COMMA = ', ';                                                          // between the name and the count
const ONE = '1 needs you';                                                   // the count of one
const MANY = / need you$/;                                                   // the count of more
const COUNT = /^[1-9][0-9]{0,2}$/;                                           // a whole number, 1 to 999, no leading 0
const TRIES = 3;                                                             // fresh addresses asked, at most
const FILES = new Set(['script', 'stylesheet']);                             // the page's files: the backend serves
                                                                             // only `.js`, `.mjs` and `.css` beside it
const SUPERSEDED = 'net::ERR_ABORTED';                                       // a newer load, or the window closed
const KEPT_SWITCH = '--ade-kept=';                                           // the same in preload.js
const watchers = new WeakMap();                                              // session → its windows, by contents' id

/**
 * Make the page's window, shown at once (nothing loaded yet: the caller loads the launch page).
 * @param {object} o what it needs
 * @param {function} o.BrowserWindow Electron's class (a check gives its own)
 * @param {string} o.title the product's name
 * @param {string} o.preload the bridge's script
 * @param {function(): ?string} o.origin reads the page's origin (none before the first address)
 * @param {function(string): Promise} o.openExternal the desktop's browser
 * @param {function(): boolean} o.isQuitting whether the app is ending
 * @param {function(string): void} o.onLost the page was lost: `failed`, `status`, `gone` or `files` (never once closed)
 * @param {function(): void} o.onLoaded a good load: committed 2xx, then finished with no loss
 * @param {string} [o.icon] the window's icon, a PNG (a package's; none from source)
 * @param {object} [o.kept] the kept state, its size already limited to the display (`window_state.js`; the defaults)
 * @param {string} [o.frame] `frame.OWN` or `frame.SYSTEM` (the system's when left out)
 * @param {string} [o.host] the host (`host.js`; none: the first): F11 is not taken on the second
 * @param {function(string): boolean} [o.titled] whether the page's title is taken; the three forms when left out
 * @param {{width: number, height: number}} [o.least] the smallest it can be made; the system's when left out
 * @returns {object} the window
 */
function createWindow(o) {
  const kept = o.kept || { ...SIZE, ground: undefined, maximized: false, fullscreen: false };  // a window of today's
  const win = new o.BrowserWindow(windowOptions(o, kept));                   // shown below, in the same turn
  const own = o.titled || ((title) => titled(o.title, title));               // which of the page's titles are taken
  win.on('page-title-updated', (event, title) => { if (!own(title)) event.preventDefault(); });  // the three forms
  if (kept.maximized && !kept.fullscreen) win.maximize();                    // maximised before its first frame
  win.show();                                                                // at once: the launch page, the ground
  const contents = win.webContents;                                          // the page
  guard.guardContents(contents, o.origin, { openExternal: o.openExternal }); // the origin read at each event
  fullscreen.watchKey(win, o.host);                                          // F11, before the page
  let good = false;                                                          // the current load is good so far
  let closed = false;                                                        // closed by the person: never lost after
  win.on('closed', () => { closed = true; });                                // whatever its page does then
  const watched = () => Boolean(o.origin()) && !closed;                      // the second age, the window open
  const lost = (why) => { if (watched()) { good = false; o.onLost(why); } };  // every loss clears it
  contents.on('did-fail-load', (event, code, description, url, isMainFrame) => {  // a load that failed
    if (isMainFrame && code !== ABORTED) lost('failed');                     // the page itself
  });
  contents.on('did-navigate', (event, url, status) => {                      // a main-frame navigation, committed
    if (!watched() || !guard.sameOrigin(url, o.origin())) return;            // the launch page: not the page's
    if (status >= 200 && status < 300) good = true;                          // the page: good until a loss
    else lost('status');                                                     // «not found» and the like
  });
  contents.on('did-finish-load', () => { if (good && watched()) o.onLoaded(); });  // a good load, finished
  contents.on('render-process-gone', () => {                                 // the renderer died
    if (!o.isQuitting()) lost('gone');                                       // not at the quit
  });
  keepKeys(win, o.BrowserWindow);                                            // none taken by a page that comes back
  watchFiles(win, o.origin, () => { if (good) lost('files'); });        // one loss for the files of one load
  return win;                                                                // loaded by the caller
}

/**
 * A page that loads has the keys only in the window that has them. Chromium gives the keyboard to the window whose
 * renderer died, as its page loads again: what is typed for the session of one window would reach that of another. It
 * goes back to the window that had it, before that page has a terminal.
 * @param {object} win the window
 * @param {function} BrowserWindow Electron's class, which knows the window in front
 */
function keepKeys(win, BrowserWindow) {
  const contents = win.webContents;                                          // its page
  let had = null;                                                            // who had them as this renderer died
  contents.on('render-process-gone', () => { had = BrowserWindow.getFocusedWindow(); });  // perhaps this one, or none
  win.on('focus', () => {                                                    // in front: by its person, or by that load
    const other = had;                                                       // whose turn it was
    had = null;                                                              // once: its person stays in it
    if (other && !other.isDestroyed()) other.focus();       // given back
  });
  contents.on('did-navigate', () => { if (!win.isDestroyed() && win.isFocused()) contents.focus(); });  // its page's
  contents.on('did-finish-load', () => { had = null; });                     // as any other window
}

/**
 * @param {string} name the product's name
 * @param {*} title the page's title
 * @returns {boolean} one of the three forms: the name; the name and «1 needs you»; the name and «<n> need you», 2 to 999
 */
function titled(name, title) {
  if (typeof title !== 'string') return false;                               // nothing to show
  if (title === name || title === `${name}${COMMA}${ONE}`) return true;        // the name, or one needs you
  if (!title.startsWith(`${name}${COMMA}`) || !MANY.test(title)) return false; // another title
  const count = title.slice(name.length + COMMA.length, -' need you'.length);  // between the two
  return COUNT.test(count) && Number(count) >= 2;                            // 2 to 999
}

/**
 * @param {object} o `createWindow`'s
 * @param {object} kept the kept state
 * @returns {object} the window's options: the kept size and ground, fullscreen when kept so, the frame's, hidden until
 *   `createWindow` shows it; the guard's preferences, and the kept look as the renderers' one added argument
 */
function windowOptions(o, kept) {
  const look = keptArgument(kept);                                           // for the page's first paint, or none
  return { width: kept.width, height: kept.height, title: o.title, show: false,  // shown in the same turn
    ...(o.least ? { minWidth: o.least.width, minHeight: o.least.height } : {}),  // no smaller
    ...(kept.ground ? { backgroundColor: kept.ground } : {}),                // the first frame's colour
    ...(kept.fullscreen ? { fullscreen: true } : {}),                        // left in fullscreen
    ...frame.options(o.frame || frame.SYSTEM, kept, o.host),                 // no title bar, or the system's
    webPreferences: { ...guard.webPreferences(o.preload), ...(look ? { additionalArguments: [look] } : {}) },
    ...(o.icon ? { icon: o.icon } : {}) };                                   // the key only when given
}

/**
 * @param {object} kept the kept state (`window_state.js`: its colours already `#rrggbb`, its mark whole)
 * @returns {?string} the kept look as the preload reads it: `--ade-kept=` and `{ground, accent, dim, text, bar, style,
 *   mark?, scene?}` as JSON, `%`-escaped (letters, digits and `%` on the command line); none with no kept ground (a
 *   window of today's)
 */
function keptArgument(kept) {
  if (!kept.ground) return null;                                             // nothing kept to hand over
  const { ground, accent, dim, text, bar, style } = kept;                    // the picture's colours and measures
  const look = { ground, accent, dim, text, bar, style,
    ...(kept.mark ? { mark: kept.mark } : {}), ...(kept.scene ? { scene: kept.scene } : {}) };  // the launch page's own
  return `${KEPT_SWITCH}${encodeURIComponent(JSON.stringify(look))}`;       // one argument
}

/**
 * The page's files that failed, from the window's session (the default one): its ONE `onErrorOccurred` listener (a
 * second would replace it: probed on Electron 45.5.0), set at the first window's making and shared by all of them, each
 * told of its own by its contents' id. The origin is not known then, so its filter is every address and the origin is
 * read at each request: only the page's origin counts. A request counts when it is that window's (a window closed
 * with a request in flight gives none), of the page's origin, a script or a
 * style sheet (a command answers `{ok: false}` and a socket that closes is said by the page: neither is a file), and
 * not superseded.
 * @param {object} win the window
 * @param {function(): ?string} origin reads the page's origin (none yet: nothing counts)
 * @param {function(): void} onFailed a file of the page failed
 */
function watchFiles(win, origin, onFailed) {
  const { id, session } = win.webContents;                                   // this window's, read once
  const first = !watchers.has(session);                                      // no window of that session yet
  if (first) watchers.set(session, new Map());                               // contents' id → who is told
  const told = watchers.get(session);                                        // shared with the others
  told.set(id, { origin, onFailed });                                        // this one
  win.on('closed', () => told.delete(id));                                   // nothing of a window that is gone
  if (!first) return;                                                        // the one listener is there
  session.webRequest.onErrorOccurred({ urls: [EVERY] }, (details) => {       // a request that failed
    const whose = told.get(details.webContentsId);                           // the window it was of
    if (!whose || !FILES.has(details.resourceType)) return;                  // not a file of a page of ours
    const page = whose.origin();                                             // the origin, or none yet
    if (!page || !guard.sameOrigin(details.url, page)) return;               // not the page's own
    if (details.error !== SUPERSEDED) whose.onFailed();                            // a file the page will not get
  });
}

/**
 * The tries to load a lost page again: each asks the backend for a fresh address and loads it; an answer that does
 * not come counts as a try; after three, `giveUp`. A good load starts the count again.
 * @param {{ask: function(): Promise<?string>, load: function(string): void, giveUp: function(number): void}} o
 * @returns {{lost: function(): Promise<void>, loaded: function(): void}} told by the window
 */
function reloader(o) {
  let tries = 0;                                                             // asked since the last good load
  let busy = null;                                                           // a question under way
  let over = false;                                                          // given up
  const lost = async () => {                                                 // one loss, or one under way
    while (tries < TRIES) {                                                  // a try left
      tries += 1;                                                            // counted
      const url = await o.ask();                                             // a fresh address, or none in 5 s
      if (url) return o.load(url);                                           // loaded: its own events tell the rest
    }
    over = true;                                                             // no try left
    o.giveUp(tries);                                                         // the message
  };
  return {
    lost: () => {                                                            // the window lost its page
      if (over) return Promise.resolve();                                    // the message is up
      if (!busy) busy = lost().finally(() => { busy = null; });              // one question at a time
      return busy;                                                           // for the check
    },
    loaded: () => { tries = 0; },                                            // a good load
  };
}

module.exports = { ABORTED, KEPT_SWITCH, SIZE, TRIES, createWindow, keptArgument, reloader, titled };  // read by
                                                                             // main.js and the checks
