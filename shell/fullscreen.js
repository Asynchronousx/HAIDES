'use strict';
/**
 * Fullscreen, the shell's half: the key and the toggle. F11 pressed alone (a key down, no modifier, not a key held
 * down repeating) is the shell's and never reaches the page, nor a program in its terminal: the window goes in or out
 * of fullscreen. Not on the second host, whose menu holds the full screen and its key (`menu.js`). No other key is
 * taken, Esc least of all. The page's own fullscreen (the HTML one) stays refused by `guard.js`; the page asks through
 * the bridge (`window_bridge.js`), and both hear what the window did from its `enter-full-screen` and
 * `leave-full-screen` events.
 */
const { MACOS } = require('./host');                                         // the second host's name

const KEY = 'F11';                                                           // the one key taken

/**
 * @param {{type: string, key: string, control: boolean, shift: boolean, alt: boolean, meta: boolean,
 *   isAutoRepeat: boolean}} input Electron's `before-input-event` input
 * @returns {boolean} F11 pressed alone, once
 */
function isKey(input) {
  if (!input || input.type !== 'keyDown' || input.key !== KEY) return false; // another key, or its release
  return !input.control && !input.shift && !input.alt && !input.meta && !input.isAutoRepeat;  // alone, not held
}

/**
 * Ask the window for the other state.
 * @param {object} win the window
 * @returns {boolean} the state asked for (the window's events tell what it then did)
 */
function toggle(win) {
  const wanted = !win.isFullScreen();                                        // the other state
  win.setFullScreen(wanted);                                                 // asked
  return wanted;                                                             // as asked, never read back at once
}

/**
 * Take F11 from the window's page, but on the second host.
 * @param {object} win the window
 * @param {string} [host] the host (`host.js`); none: the first
 */
function watchKey(win, host) {
  if (host === MACOS) return;                                                // the menu's entry has a key of its own
  win.webContents.on('before-input-event', (event, input) => {               // before the page sees it
    if (!isKey(input)) return;                                               // not ours: the page's
    event.preventDefault();                                                  // never the page's, nor the terminal's
    toggle(win);                                                             // in or out
  });
}

module.exports = { KEY, isKey, toggle, watchKey };                           // read by window.js, the bridge, the checks
