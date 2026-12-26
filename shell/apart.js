'use strict';
/**
 * The windows of single sessions: one for each session that its person shows outside the main window. The backend says
 * which there are to be (`APART`, `backend.js`: an id, a title, perhaps a size), at each change, and which one is to
 * come to the front (`RAISE`); here they are opened, named, raised and closed by that word alone. The page never makes
 * one: `window.open` stays refused in each (`guard.js`).
 *
 * Each is made as the main window is (`window.js`): the same guard, sandbox, preload, frame and system controls, F11.
 * Its address is the main window's own page with `?apart=<id>`; its title is the session's name, never the page's; its
 * size is the one asked for, at least `LEAST`, inside the display; where it stands is the system's to say, and
 * nothing of it is kept over a start. What its page tells of its look repaints it alone.
 *
 * It ends in one of four ways. Its person closes it, by its button, the desktop or a key: its page is asked first
 * (`closing.js`, each window's own), since a session at work wants a second press, and once it agrees the backend is told
 * (`hide`), which puts the session in the history. Its page cannot be loaded (`TRIES` more loads of the same address
 * first), or says nothing when it is asked: the backend is told that it is gone (`closed`), which shows the session in
 * the main window again. The backend no longer names it, or the app goes: nothing is said. None of them ends the app.
 */
const guard = require('./guard');                                            // the one origin compare
const closing = require('./closing');                                        // the question before its person's closing
const { createWindow } = require('./window');                                // made as the main one
const { fit } = require('./window_state');                                   // a size inside the kept file's bounds
const { looked } = require('./window_keep');                                 // a look's valid values

const LEAST = { width: 480, height: 320 };                                   // no smaller, whatever is asked
const SIZE = { width: 1000, height: 640 };                                   // when none is asked for
const TRIES = 2;                                                             // more loads of a page that failed
const PAGE = /^\/[^/]+\/$/;                                                  // the page's path, not a one-time code

/**
 * @param {object} o what they need
 * @param {function} o.BrowserWindow Electron's class
 * @param {string} o.preload the bridge's script
 * @param {function(): ?string} o.icon the package's icon, when there is one
 * @param {function(): string} o.frame `frame.OWN` or `frame.SYSTEM`
 * @param {string} [o.host] the host (`host.js`); none: the first
 * @param {function(string): Promise} o.openExternal the desktop's browser
 * @param {function(): ?string} o.origin the page's origin
 * @param {function(): string} o.address the main window's address now, or '' with none
 * @param {function(): object} o.look the look of the main window now (`window_keep.js`'s state)
 * @param {function(): ?{width: number, height: number}} o.area the display's work area, when it can be read
 * @param {function(object): void} o.made a window was made: what hears of its fullscreen is attached
 * @param {function(string): void} o.closed tells the backend that the window of an id is gone
 * @param {function(string): void} o.hide tells it that its person closed it
 * @param {function(object): void} o.ask asks the page of a window whether it may close (`window_bridge.ask`)
 * @param {function(): boolean} o.ending whether the app, or the desktop, is ending: nothing is asked
 * @param {{setTimeout: function, clearTimeout: function}} [o.timers] the clock (a check gives its own)
 * @returns {{tell: function(object[]): void, raise: function(string): boolean, of: function(object): ?object,
 *   closeAll: function(boolean=): void, count: function(): number}} what `main.js` uses
 */
function create(o) {
  const open = new Map();                                                    // id → `{win, state, tries}`
  let page = '';                                                             // the page's address as last seen
  const parts = { ...o, open, page: () => {                                  // the main window may be closed
    const now = o.address();                                                 // a one-time code while it loads
    if (now && o.origin() && guard.sameOrigin(now, o.origin()) && PAGE.test(new URL(now).pathname)) page = now;
    return page;                                                             // it holds for the backend's life
  } };
  return {
    tell: (list) => told(parts, list),                                       // opened, named, closed
    raise: (id) => raise(open.get(id)),                                      // in front
    of: (contents) => [...open.values()].find((one) => one.win.webContents === contents) || null,  // whose page asks
    closeAll: (say) => {                                                     // the main window closed, or the app goes
      for (const [id, one] of [...open]) { drop(parts, id, one); if (say) o.closed(id); }
    },
    count: () => open.size,                                                  // how many there are
  };
}

/** @param {object} o the parts @param {object[]} list every window there is to be: `{id, title, width?, height?}` */
function told(o, list) {
  const wanted = new Map(list.map((one) => [one.id, one]));                  // by id
  for (const [id, one] of [...o.open]) if (!wanted.has(id)) drop(o, id, one);  // its session is back
  for (const [id, asked] of wanted) {                                        // in the order they went out
    const one = o.open.get(id);                                              // there already?
    if (one) one.win.setTitle(asked.title);                                  // as it is called now
    else make(o, asked);                                                     // a new one
  }
}

/** @param {object} o the parts @param {object} asked `{id, title, width?, height?}`: its window, made and loaded */
function make(o, asked) {
  const { id } = asked;                                                      // whose
  const address = o.page();                                                  // the main window's own
  if (!address) return o.closed(id);                                         // no page to show: its session goes back
  const one = { state: { ...o.look(), ...sized(o, asked), maximized: false, fullscreen: false,
    mark: null }, tries: 0 };                                                // its own; no start card in it: no mark
  const url = new URL(address);                                              // the same page
  url.search = `?apart=${encodeURIComponent(id)}`;                           // of one session
  const load = () => { one.win.loadURL(url.href).catch(() => {}); };         // its events tell what happened
  const lost = () => {                                                       // its page failed, or its renderer went
    if (o.open.get(id) !== one) return;                                      // gone already
    if (one.asking.lost()) return;                                           // it was closing: nobody can answer now
    if (one.tries >= TRIES) { drop(o, id, one); return o.closed(id); }       // its session goes back
    one.tries += 1;                                                          // counted until a good load
    load();                                                                  // the same address: it holds
  };
  try {
    one.win = createWindow({ BrowserWindow: o.BrowserWindow, title: asked.title, titled: () => false,
      preload: o.preload, origin: o.origin, openExternal: o.openExternal, isQuitting: () => o.open.get(id) !== one,
      onLost: lost, onLoaded: () => { one.tries = 0; one.asking.loaded(); }, icon: o.icon(), kept: one.state, frame: o.frame(), host: o.host,
      least: LEAST });
  } catch (error) {                                                          // no window can be made
    return o.closed(id);                                                     // its session goes back, the app stays
  }
  o.open.set(id, one);                                                       // there from now on
  one.asking = question(o, one);                                             // before anybody can close it
  one.win.on('close', (event) => {                                           // its person, the desktop
    if (o.open.get(id) === one && !o.ending() && !one.asking.may()) event.preventDefault();  // held, its page asked
  });
  one.win.on('closed', () => {                                               // for good
    if (o.open.get(id) !== one) return;                                      // closed from here: nothing to say
    o.open.delete(id);                                                       // gone
    if (one.asking.agreed() && !o.ending()) o.hide(id); else o.closed(id);   // to the history, or back
  });
  o.made(one.win);                                                           // its fullscreen, told to its page
  load();                                                                    // its page
}

/**
 * The question of one window (`closing.js`): its page is always asked, since it alone knows what its session does; it
 * agrees at once where nothing is under way, else it asks its person, who closes a second time or leaves it.
 * @param {object} o the parts
 * @param {object} one the window's entry
 * @returns {{may: function(): boolean, heard: function(string): void, loaded: function(): void, lost: function(): boolean,
 *   agreed: function(): boolean}} as `closing.js`'s; `agreed()`: its person closed it, not a page that says nothing
 */
function question(o, one) {
  let agreed = false;                                                        // its page answered, or its person was asked
  const held = closing.create({ losing: () => true, timers: o.timers,
    ask: () => { agreed = false; o.ask(one.win); return closing.PAGE_MS; } });  // anew each time
  return {
    may: () => held.may(() => { if (!one.win.isDestroyed()) one.win.close(); }),
    heard: (word) => { agreed = word === 'shown' || word === 'go'; held.heard(word); },  // `shown`, `go`: from here on it is theirs
    loaded: held.loaded,
    lost: () => { agreed = false; return held.lost(); },                     // its page died: not its person's doing
    agreed: () => agreed,
  };
}

/** @param {object} o the parts @param {string} id whose @param {object} one its window: gone, with nothing said */
function drop(o, id, one) {
  o.open.delete(id);                                                         // first: its `closed` says nothing
  if (!one.win.isDestroyed()) one.win.destroy();                             // at once, its page asked nothing
}

/** @param {?object} one a window's entry @returns {boolean} whether there is one, now in front */
function raise(one) {
  if (!one || one.win.isDestroyed()) return false;                           // none
  if (one.win.isMinimized()) one.win.restore();                              // out of the dock
  one.win.show();                                                            // shown
  one.win.focus();                                                           // in front
  return true;
}

/** @param {object} o the parts @param {object} asked its size, perhaps @returns {{width: number, height: number}} it,
 *  at least `LEAST`, at most the display's work area */
function sized(o, asked) {
  const area = o.area() || {};                                               // none read: no limit
  const side = (name) => {                                                   // one of the two
    const want = Number.isInteger(asked[name]) ? asked[name] : SIZE[name];   // asked for, or usual
    return Math.max(LEAST[name], Math.min(fit(want, name), area[name] || Infinity));  // inside both
  };
  return { width: side('width'), height: side('height') };
}

/**
 * What the bridge asks for a page's look (`window_bridge.js`): this window's own state, never written.
 * @param {object} one the entry `of` gives
 * @returns {{look: function(object): boolean, state: function(): object}} as `window_keep.keep`'s
 */
function keeper(one) {
  return { look: (values) => looked(one.state, values, { put: () => {} }), state: () => one.state };  // kept nowhere
}

module.exports = { LEAST, SIZE, TRIES, create, keeper };                     // read by main.js and the checks
