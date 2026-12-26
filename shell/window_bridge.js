'use strict';
/**
 * The window's side of the bridge, as `folder.js` and `update_bridge.js` hold theirs (the page's half is `preload.js`;
 * each channel's name is written in both, and a check reads both):
 * - `adeHost.windowState()` answers `{frame, fullscreen}`;
 * - `adeHost.toggleFullscreen()` asks the window for the other state and answers the state ASKED for (what the window
 *   then did is told by its two events);
 * - `adeHost.look({ground, accent, dim, bar, style?, mark?})` keeps what is valid (`window_keep.js`: each colour
 *   `#rrggbb`, the bar 24 to 96, the style one of two words, the mark inside its own viewport `w` x `h`, or inside the
 *   window when it has none; a mark left out or refused leaves the kept one), repaints the window's overlay and ground
 *   (`frame.js`), and answers whether everything given was kept;
 * - the window's `enter-full-screen` and `leave-full-screen` are sent to the page as `{frame, fullscreen}`;
 * - a window about to close asks the page (`ask`), which hears it by `adeHost.onClosing` and answers by
 *   `adeHost.closing(word)`: the word goes to `closing.js` (`heard`), which knows three and ignores the rest;
 * - an entry of the application's menu, on the host that has one (`menu.js`), is told to the page as one word
 *   (`press`), which hears it by `adeHost.onMenu`.
 * The four handlers are installed ONCE, at the first address, and read the sender's frame at once (it may be null
 * later): only the page's origin is answered (`guard.sameOrigin`; a `data:` frame's origin is `"null"`, so the launch
 * page is refused too). The events are sent only to contents of the page's origin.
 */
const frame = require('./frame');                                            // the repaint
const fullscreen = require('./fullscreen');                                  // the toggle
const { sameOrigin } = require('./guard');                                   // the one origin compare

const STATE_CHANNEL = 'ade-host:window-state';                               // the same in preload.js
const TOGGLE_CHANNEL = 'ade-host:toggle-fullscreen';                         // the same in preload.js
const LOOK_CHANNEL = 'ade-host:look';                                        // the same in preload.js
const WINDOW_CHANNEL = 'ade-host:window-event';                              // the same in preload.js
const CLOSING_CHANNEL = 'ade-host:closing';                                  // the same in preload.js
const ANSWER_CHANNEL = 'ade-host:closing-answer';                            // the same in preload.js
const MENU_CHANNEL = 'ade-host:menu';                                        // the same in preload.js

/**
 * Install the four handlers.
 * @param {object} o what they need
 * @param {{handle: function}} o.ipcMain Electron's `ipcMain` (a check gives its own)
 * @param {string} o.origin the page's origin
 * @param {function(object): ?object} o.window the window of the page that asks, by its contents: a session's own, else
 *   the main one now (a closed one is made again on the second host)
 * @param {function(object): ?object} o.keeper that window's keeper (`window_keep.keep`'s, or `apart.keeper`'s)
 * @param {string} o.frame `frame.OWN` or `frame.SYSTEM`
 * @param {string} [o.host] the host (`host.js`); none: the first
 * @param {function(string, object): void} o.heard hears the page's answer to a window that asks before it closes, and
 *   whose it is
 */
function install(o) {
  o.ipcMain.handle(STATE_CHANNEL, (event) => {                               // `windowState()`
    const win = asking(event, o);                                            // the page's window, or none
    return win ? { frame: o.frame, fullscreen: win.isFullScreen() } : null;  // refused: nothing said
  });
  o.ipcMain.handle(TOGGLE_CHANNEL, (event) => {                              // `toggleFullscreen()`; arguments ignored
    const win = asking(event, o);                                            // the page's window, or none
    return win ? fullscreen.toggle(win) : false;                             // the state asked for
  });
  o.ipcMain.handle(LOOK_CHANNEL, (event, values) => {                        // `look(values)`
    const win = asking(event, o);                                            // the page's window, or none
    const keeper = win ? o.keeper(event.sender) : null;                                  // what it keeps
    if (!keeper) return false;                                               // refused: nothing kept
    const kept = keeper.look(values);                                        // each valid value kept
    frame.repaint(win, o.frame, keeper.state(), o.host);                     // the overlay and the ground, now
    return kept;                                                             // everything given was kept, or not
  });
  o.ipcMain.handle(ANSWER_CHANNEL, (event, word) => {                        // `closing(word)`
    if (!asking(event, o)) return false;                                     // refused: no other page closes a window
    o.heard(word, event.sender);                                             // nothing, if nobody has asked
    return true;
  });
}

/**
 * @param {object} event the call's event
 * @param {object} o `install`'s
 * @returns {?object} the page's window when the sender's frame, read at once, is of the page's origin
 */
function asking(event, o) {
  const sender = event.senderFrame;                                          // read at once: null later
  if (!sender || !sameOrigin(sender.url, o.origin)) return null;             // not the page
  const win = o.window(event.sender);                                                    // the window now
  return win && !win.isDestroyed() ? win : null;                             // one that lives
}

/**
 * Tell the page of a window each change of its fullscreen, attached once at the window's making.
 * @param {object} win the window
 * @param {{frame: string, origin: function(): ?string}} o its frame, and a way to read the page's origin
 */
function tell(win, o) {
  const send = (state) => post(win, o.origin(), WINDOW_CHANNEL, { frame: o.frame, fullscreen: state });  // one change
  win.on('enter-full-screen', () => send(true));                             // in
  win.on('leave-full-screen', () => send(false));                            // out
}

/**
 * Ask the page of a window whether it may close.
 * @param {object} win the window
 * @param {?string} origin the page's origin; none before the address
 */
function ask(win, origin) {
  post(win, origin, CLOSING_CHANNEL);                                        // nothing with it: the page knows the rest
}

/**
 * Tell the page of a window which of the app's own entries was chosen in the application's menu.
 * @param {object} win the window
 * @param {?string} origin the page's origin; none before the address
 * @param {string} word `new`, `settings` or `help` (`menu.js`)
 */
function press(win, origin, word) {
  post(win, origin, MENU_CHANNEL, word);                                     // the page does what its own key does
}

/**
 * Send something to a window's page, when it shows it (not the launch page, nor another one).
 * @param {object} win the window
 * @param {?string} origin the page's origin; none before the address
 * @param {string} channel which kind
 * @param {...(object|string)} said a plain object or a word, never an event of Electron's
 */
function post(win, origin, channel, ...said) {
  try {
    const contents = win.webContents;                                        // the page, or the launch page
    if (origin && !contents.isDestroyed() && sameOrigin(contents.getURL(), origin)) contents.send(channel, ...said);
  } catch (error) { /* the window went between the two calls */ }
}

module.exports = { ANSWER_CHANNEL, CLOSING_CHANNEL, LOOK_CHANNEL, MENU_CHANNEL, STATE_CHANNEL, TOGGLE_CHANNEL,
  WINDOW_CHANNEL, ask, install, press, tell };                               // read by main.js and the checks
