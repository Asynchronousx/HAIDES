'use strict';
/**
 * The window's frame, ONE value: `own` or `system`. `own` is a window with no system title bar
 * (`titleBarStyle: 'hidden'`) whose controls Electron draws over the page's top bar (`titleBarOverlay`: the kept ground
 * as its colour, the kept `dim` as its symbols' colour, the kept bar's height); on the second host the controls are the
 * system's own three buttons, in its own colours, centred in a bar of that height. `system` is the desktop's own frame
 * and title bar, no overlay. Nothing else of the shell or the page differs between the two, and neither the shell nor
 * the page ever draws a window control.
 *
 * Which one: `system` when Chromium draws to no display (`--ozone-platform=headless`, the checks' and the package
 * smoke's runs: Electron 45.5 ends with a core dump making a window with an overlay there, and there is no title bar
 * to draw); else the environment's word when it is exactly `own` or `system` (`ADE_SHELL_FRAME`, read in a package too:
 * the person's one-word way back), any other value ignored; else `DEFAULT`.
 *
 * A change of the ground while the window lives repaints both: the overlay (`setTitleBarOverlay`, when `own`) and
 * the window's own background (`setBackgroundColor`, always). The second host's buttons have no colour to change, and
 * its window no call for it.
 */
const { MACOS } = require('./host');                                         // the second host's name

const OWN = 'own';                                                           // no system title bar, the overlay
const SYSTEM = 'system';                                                     // the desktop's own frame
const VARIABLE = 'ADE_SHELL_FRAME';                                          // the environment's word for it
const DEFAULT = OWN;                                                         // with no word: the bar of the page (probed)
const PLATFORM = 'ozone-platform';                                           // Chromium's display switch
const HEADLESS = 'headless';                                                 // its value with no display

/**
 * @param {Object<string, string|undefined>} env the environment
 * @param {{getSwitchValue: function(string): string}} [commandLine] the process's, as Chromium parsed it
 * @returns {string} `OWN` or `SYSTEM`
 */
function chosen(env, commandLine) {
  if (commandLine && commandLine.getSwitchValue(PLATFORM) === HEADLESS) return SYSTEM;  // no display: no overlay
  const word = env[VARIABLE];                                                // the person's word, when given
  return word === OWN || word === SYSTEM ? word : DEFAULT;                   // exactly one of the two, else the default
}

/**
 * @param {{ground: string, dim: string, bar: number}} look the kept colours and the bar's height
 * @returns {{color: string, symbolColor: string, height: number}} the overlay's colours and height
 */
function overlay(look) {
  return { color: look.ground, symbolColor: look.dim, height: look.bar };    // the bar's ground, the symbols in `dim`
}

/**
 * The window's options for a frame.
 * @param {string} frame `OWN` or `SYSTEM`
 * @param {{ground: string, dim: string, bar: number}} look the kept colours and the bar's height
 * @param {string} [host] the host (`host.js`); none: the first
 * @returns {object} `titleBarStyle` and `titleBarOverlay` for `own`; nothing for `system`
 */
function options(frame, look, host) {
  if (frame !== OWN) return {};                                              // the system's: nothing
  const drawn = host === MACOS ? { height: look.bar } : overlay(look);       // its own colours there, or the look's
  return { titleBarStyle: 'hidden', titleBarOverlay: drawn };                // no title bar, the controls over the page
}

/**
 * Repaint a living window in the colours given.
 * @param {object} win the window
 * @param {string} frame `OWN` or `SYSTEM`
 * @param {{ground: string, dim: string, bar: number}} look the colours and the bar's height now kept
 * @param {string} [host] the host (`host.js`); none: the first
 */
function repaint(win, frame, look, host) {
  if (!win || win.isDestroyed()) return;                                     // no window any more
  if (frame === OWN && host !== MACOS) win.setTitleBarOverlay(overlay(look));  // the overlay, its symbols and height
  win.setBackgroundColor(look.ground);                                       // the window's own ground, always
}

module.exports = { DEFAULT, OWN, SYSTEM, VARIABLE, chosen, options, repaint };  // read by main.js, the bridge, the checks
