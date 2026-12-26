'use strict';
/**
 * What a window's events keep of it (`window_state.js` holds the file's rules), and the limiter of its writes.
 *
 * - The normal size at a `resize` while the window is neither maximised nor fullscreen (`getNormalBounds()`), brought
 *   inside the file's bounds; `maximized` at `maximize` and `unmaximize` (an `unmaximize` while in fullscreen is
 *   ignored: entering fullscreen from a maximised window may send one); `fullscreen` at `enter-full-screen` and
 *   `leave-full-screen`; the colours, how the signs are drawn, the bar's height and the mark (a valid one only) at the
 *   bridge's `look`. Each change is written through the limiter: at most one write in 500 ms, of the LAST state
 *   (trailing).
 * - The going (`going`): ONE synchronous write that reads the window itself at that moment (`isFullScreen()`,
 *   `isMaximized()`, `getNormalBounds()`), called at the window's `close`, unless that was held back (`closing.js`: the
 *   window stays), and by `main.js` before a quit or a failure
 *   destroys the window or ends the app (an exit skips `close`). From then on nothing else is kept; a second call
 *   writes the same file again.
 */
const state = require('./window_state');                                     // the fields' rules, the read, the write

const EVERY_MS = 500;                                                        // one write in this time, at most

/**
 * At most one call of `write` in `every` ms: the first change starts the wait, the write at its end takes the latest.
 * @param {{timers: {setTimeout: function, clearTimeout: function}, every?: number, write: function(): void}} o the
 *   clock (a check gives its own), the wait, and the write (it reads the latest state itself)
 * @returns {{put: function(): void, cancel: function(): void}} a change; the wait dropped (the going writes itself)
 */
function limiter(o) {
  let timer = null;                                                          // a wait under way
  return {
    put: () => {                                                             // a change
      if (timer !== null) return;                                            // the wait under way takes it
      timer = o.timers.setTimeout(() => { timer = null; o.write(); }, o.every || EVERY_MS);  // then the latest
    },
    cancel: () => {                                                          // no write left to come
      if (timer !== null) o.timers.clearTimeout(timer);                      // dropped
      timer = null;                                                          // none under way
    },
  };
}

/**
 * Keep a window's state from its events on.
 * @param {object} o what it needs
 * @param {object} o.win the window
 * @param {string} o.folder the shell's folder, where the file is
 * @param {object} o.kept the state it was made from (`window_state.read`'s form)
 * @param {{setTimeout: function, clearTimeout: function}} [o.timers] the clock (a check gives its own)
 * @param {object} [o.files] the file system (a check gives its own)
 * @returns {{state: function(): object, look: function(object): boolean, going: function(): void}} the keeper
 */
function keep(o) {
  const kept = { ...o.kept };                                                // this window's, from now on
  const win = o.win;                                                         // read at each event
  let gone = false;                                                          // the going's write was made
  const save = () => { if (!gone) state.write(o.folder, kept, o.files); };   // the limiter's write: the latest
  const later = limiter({ timers: o.timers || { setTimeout, clearTimeout }, write: save });  // one in 500 ms
  const change = (fn) => () => { if (!gone) { fn(); later.put(); } };        // a change kept, then written later
  win.on('resize', change(() => normalSize(win, kept)));                     // the normal size, while normal
  win.on('maximize', change(() => { kept.maximized = true; }));              // maximised
  win.on('unmaximize', change(() => { if (!win.isFullScreen()) kept.maximized = false; }));  // not in fullscreen
  win.on('enter-full-screen', change(() => { kept.fullscreen = true; }));    // fullscreen
  win.on('leave-full-screen', change(() => { kept.fullscreen = false; }));   // not any more
  const going = () => {                                                      // the window goes, or the app
    if (!gone && !win.isDestroyed()) read(win, kept);                        // the window itself, at that moment
    gone = true;                                                             // nothing else is kept
    later.cancel();                                                          // no later write
    state.write(o.folder, kept, o.files);                                    // at once, synchronous
  };
  win.on('close', (event) => { if (!event || !event.defaultPrevented) going(); });  // the person closes it, for good
  return { state: () => ({ ...kept }), look: (values) => (gone ? false : looked(kept, values, later)), going };
}

/** @param {object} win the window @param {object} kept the state: its normal size, when neither maximised nor fullscreen */
function normalSize(win, kept) {
  if (win.isMaximized() || win.isFullScreen()) return;                       // the earlier normal size stays
  const bounds = win.getNormalBounds();                                      // the size the person left
  kept.width = state.fit(bounds.width, 'width');                             // inside the file's bounds
  kept.height = state.fit(bounds.height, 'height');                          // the same
}

/** @param {object} win the window @param {object} kept the state: what the window is at the going */
function read(win, kept) {
  kept.fullscreen = win.isFullScreen();                                      // fullscreen or not
  if (!kept.fullscreen) kept.maximized = win.isMaximized();                  // in fullscreen: as kept before it
  const bounds = win.getNormalBounds();                                      // the normal size, whatever the state
  kept.width = state.fit(bounds.width, 'width');                             // inside the file's bounds
  kept.height = state.fit(bounds.height, 'height');                          // the same
}

/**
 * The bridge's `look`: each value kept only when valid. The kept mark changes only when a valid one comes: a look
 * without a mark (a session or a panel in the pane: the page draws none) or with a refused one leaves it, so that the
 * next launch draws the mark where the page last drew it. No rule removes it (the launch page draws it only in a
 * window of its viewport's size).
 * @param {object} kept the state, changed in place
 * @param {*} values `{ground, accent, dim, bar, text?, style?, mark?}` as the page sent them
 * @param {{put: function(): void}} later the limiter
 * @returns {boolean} whether everything given was kept
 */
function looked(kept, values, later) {
  const given = values && typeof values === 'object' ? values : {};          // an object, or nothing
  let all = true;                                                            // until a value is refused
  for (const key of ['ground', 'accent', 'dim', 'text']) {                   // the four colours
    if (key === 'text' && given.text === undefined) continue;                // the name's: none given, as it was
    const colour = state.colour(given[key]);                                 // `#rrggbb`, or null
    if (colour) kept[key] = colour; else all = false;                        // kept, or refused
  }
  if (state.inRange(given.bar, 'bar')) kept.bar = given.bar; else all = false;  // the bar's height, whole, in range
  if (state.STYLES.includes(given.style)) kept.style = given.style;          // how the signs are drawn
  else if (given.style !== undefined) all = false;                           // given and refused; none given: as it was
  const mark = given.mark == null ? null : state.markIn(given.mark, kept.width, kept.height);  // inside its viewport
  if (given.mark != null && !mark) all = false;                              // given and refused
  if (mark) kept.mark = mark;                                                // a valid one replaces it; else it stays
  later.put();                                                               // written within 500 ms
  return all;                                                                // the answer
}

module.exports = { EVERY_MS, keep, limiter, looked };                        // read by main.js, apart.js, the checks
