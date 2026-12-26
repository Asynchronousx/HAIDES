'use strict';
/**
 * The bridge between the page and the shell: a self-contained classic script, run by Electron in the page's sandbox
 * before the page (a sandboxed preload loads `electron` and nothing else, so each channel's name is written here AND
 * in the main process's module, `folder.js` or `update_bridge.js`; a check reads both). It exposes ONE object to the
 * page, `adeHost` (not `shell`: the page's `shell` is its drawer), with exactly thirteen calls and one value:
 * - `chooseFolder(start)`, the desktop's folder dialog, answered `{path}` (null: cancelled) or `{error}`;
 * - `checkForUpdates(onEvent)`, answered `{state}` (`off`, `none`, `available` with `version`, and `page: true` where the
 *   install only opens the release's page, `error` with `error`, `installed` with `version`); `onEvent` is the ONE
 *   listener kept (a new check replaces it) for the install's `{percent}`;
 * - `installUpdate()`, answered `{state}` (`error`, `page` with `url`, `installed` with `version`);
 * - `windowState()`, answered `{frame, fullscreen}` (`window_bridge.js`, as the four below);
 * - `toggleFullscreen()`, answered the state asked for (true: fullscreen);
 * - `look({ground, accent, dim, bar, text?, style?, mark?})`, answered whether everything given was kept: only those
 *   fields, as plain values, are sent; the mark as `{x, y, size}` and its viewport's `w` and `h` when the page gave
 *   them;
 * - `onWindow(callback)`: the ONE listener kept (a later call replaces it) of the window's changes, called with a plain
 *   `{frame, fullscreen}`, never the event;
 * - `filePath(file)`, answered at once: where a file dropped on the page lies, which the browser never tells a page
 *   (Electron's `webUtils.getPathForFile`); "" for anything that is not a file of the disk. The person let it go
 *   there: a page cannot make such a file for a place it names;
 * - `onClosing(callback)`: the ONE listener kept of a window that asks before it closes, called with nothing; a wish that
 *   came before the page listened is told at once;
 * - `closing(word)`: the page's answer to it, one word (`closing.js` in the main process), answered whether it was heard;
 * - `onMenu(callback)`: the ONE listener kept of the application's own menu, on the host that has one (`menu.js`),
 *   called with one word, `new`, `settings` or `help`;
 * - `showItem(place)`, answered whether the file manager was asked to show that file in its folder (`show_item.js`, on
 *   the third host alone: elsewhere the backend shows it, and the answer is false);
 * - `openItem(place)`, answered whether that file was opened by the program that shows its kind (`open_item.js`, there
 *   alone too, and only for the endings of its list: nothing that runs).
 * - `kept`: the look the window was made with, the one its launch page was drawn from (`window.js` hands it as the
 *   renderers' one added argument, `--ade-kept=`, read here from the sandbox's `process.argv`), passed through the same
 *   `plain` as `look` and frozen: `{ground, accent, dim, bar, text?, style?, mark?}`; absent with no argument or an
 *   unreadable one.
 *   The page's first paint draws the launch page's picture from it (`ade/web/js/first_paint.js`).
 * The update calls and the toggle send no argument of the page's (the feed and the file are not the page's to name).
 * Nothing of Electron or Node reaches the page.
 */
const { contextBridge, ipcRenderer, webUtils } = require('electron');        // the only module a sandboxed preload has

const CHANNEL = 'ade-host:choose-folder';                                    // the same in folder.js
const CHECK_CHANNEL = 'ade-host:check-for-updates';                          // the same in update_bridge.js
const INSTALL_CHANNEL = 'ade-host:install-update';                           // the same in update_bridge.js
const EVENT_CHANNEL = 'ade-host:update-event';                               // the same in update_bridge.js
const STATE_CHANNEL = 'ade-host:window-state';                               // the same in window_bridge.js
const TOGGLE_CHANNEL = 'ade-host:toggle-fullscreen';                         // the same in window_bridge.js
const LOOK_CHANNEL = 'ade-host:look';                                        // the same in window_bridge.js
const WINDOW_CHANNEL = 'ade-host:window-event';                              // the same in window_bridge.js
const SHOW_CHANNEL = 'ade-host:show-item';                                   // the same in show_item.js
const OPEN_CHANNEL = 'ade-host:open-item';                                   // the same in open_item.js
const CLOSING_CHANNEL = 'ade-host:closing';                                  // the same in window_bridge.js
const ANSWER_CHANNEL = 'ade-host:closing-answer';                            // the same in window_bridge.js
const MENU_CHANNEL = 'ade-host:menu';                                        // the same in window_bridge.js
const KEPT_SWITCH = '--ade-kept=';                                           // the same in window.js

let listener = null;                                                         // the latest check's, alone
let hearing = false;                                                         // the event channel heard once
let watcher = null;                                                          // the page's window listener, alone
let watching = false;                                                        // the window's channel heard once
let closer = null;                                                           // the page's listener of a closing window
let wished = false;                                                          // it wants to close, and nobody heard yet
let chooser = null;                                                          // the page's listener of the menu, alone
let choosing = false;                                                        // the menu's channel heard once

/** Hear the install's progress once, handing the percent alone to the latest check's listener. */
function hear() {
  if (hearing) return;                                                       // once for the page's life
  hearing = true;                                                            // from now on
  ipcRenderer.on(EVENT_CHANNEL, (event, data) => {                           // the main process's progress
    if (!listener) return;                                                   // no check asked for it
    try { listener({ percent: Number(data && data.percent) || 0 }); } catch (error) { /* the page's own fault */ }
  });
}

/** Hear the window's changes once, handing a plain `{frame, fullscreen}` to the page's one listener. */
function watch() {
  if (watching) return;                                                      // once for the page's life
  watching = true;                                                           // from now on
  ipcRenderer.on(WINDOW_CHANNEL, (event, data) => {                          // the main process's change
    if (!watcher) return;                                                    // nobody asked
    const told = { frame: String(data && data.frame), fullscreen: Boolean(data && data.fullscreen) };  // plain
    try { watcher(told); } catch (error) { /* the page's own fault */ }
  });
}

/** The window's wish to close, handed to the page's listener as soon as there is one. */
function wish() {
  if (!wished || !closer) return;                                            // no wish, or no page that listens yet
  wished = false;                                                            // told once
  try { closer(); } catch (error) { /* the page's own fault: the window's time ends it */ }
}

/** Hear the application's menu once, handing the entry's word alone to the page's one listener. */
function choose() {
  if (choosing) return;                                                      // once for the page's life
  choosing = true;                                                           // from now on
  ipcRenderer.on(MENU_CHANNEL, (event, word) => {                            // an entry chosen
    if (!chooser) return;                                                    // nobody asked
    try { chooser(String(word)); } catch (error) { /* the page's own fault */ }
  });
}

/** @param {*} v what the page gave `look`, or the window's kept look @returns {object} only the seven fields, as plain
 *  values */
function plain(v) {
  const o = v && typeof v === 'object' ? v : {};                             // an object, or nothing
  const m = o.mark && typeof o.mark === 'object' ? { x: o.mark.x, y: o.mark.y, size: o.mark.size } : undefined;
  if (m) for (const key of ['w', 'h']) if (o.mark[key] !== undefined) m[key] = o.mark[key];  // its viewport, if given
  const s = {};                                                              // the name's colour, the signs' style
  for (const key of ['text', 'style']) if (o[key] !== undefined) s[key] = o[key];  // each if given
  return { ground: o.ground, accent: o.accent, dim: o.dim, bar: o.bar, ...s, ...(m ? { mark: m } : {}) };  // checked there
}

/**
 * @returns {?object} the window's kept look from its added argument, through `plain`, frozen; null with no argument, an
 *   unreadable one, or no `process` (a check's context)
 */
function keptLook() {
  const argv = typeof process === 'object' && process && Array.isArray(process.argv) ? process.argv : [];  // the sandbox's
  const arg = argv.find((a) => typeof a === 'string' && a.startsWith(KEPT_SWITCH));  // the window's one
  if (!arg) return null;                                                     // a window made without it
  try {
    const given = JSON.parse(decodeURIComponent(arg.slice(KEPT_SWITCH.length)));  // as the window was made
    const look = plain(given);                                               // only the seven fields
    if (look.mark) Object.freeze(look.mark);                                 // the rectangle, as given
    const began = Number((given.scene || {}).began);                         // when the launch page began its picture
    if (began > 0) look.scene = Object.freeze({ began });                    // one number, or none
    return Object.freeze(look);                                              // a value, never changed
  } catch (error) {
    return null;                                                             // unreadable: none
  }
}

/** @param {*} file what the page took from a drop @returns {string} its absolute path, or "" */
function placeOf(file) {
  try {
    return String(webUtils.getPathForFile(file) || '');                      // "" for one made by the page
  } catch (error) {                                                          // not a file at all
    return '';                                                               // nowhere
  }
}

const kept = keptLook();                                                     // read once, before the page
ipcRenderer.on(CLOSING_CHANNEL, () => { wished = true; wish(); });           // heard from the page's very start

contextBridge.exposeInMainWorld('adeHost', {                                 // the page's one way to the shell
  chooseFolder: (start) => ipcRenderer.invoke(CHANNEL, typeof start === 'string' ? start : ''),  // text only
  checkForUpdates: (onEvent) => {                                            // the feed, asked once
    listener = typeof onEvent === 'function' ? onEvent : null;               // the one listener
    hear();                                                                  // the progress channel
    return ipcRenderer.invoke(CHECK_CHANNEL);                                // no argument of the page's
  },
  installUpdate: () => ipcRenderer.invoke(INSTALL_CHANNEL),                  // no argument of the page's
  windowState: () => ipcRenderer.invoke(STATE_CHANNEL),                      // `{frame, fullscreen}`
  toggleFullscreen: () => ipcRenderer.invoke(TOGGLE_CHANNEL),                // no argument of the page's
  look: (values) => ipcRenderer.invoke(LOOK_CHANNEL, plain(values)),         // the seven fields alone
  onWindow: (callback) => {                                                  // the window's changes
    watcher = typeof callback === 'function' ? callback : null;              // the one listener
    watch();                                                                 // the window's channel
  },
  filePath: placeOf,                                                         // a dropped file's place
  onClosing: (callback) => {                                                 // a window that asks before it closes
    closer = typeof callback === 'function' ? callback : null;               // the one listener
    wish();                                                                  // it may have asked already
  },
  closing: (word) => ipcRenderer.invoke(ANSWER_CHANNEL, String(word)),       // the page's answer
  onMenu: (callback) => {                                                    // the application's menu
    chooser = typeof callback === 'function' ? callback : null;              // the one listener
    choose();                                                                // the menu's channel
  },
  showItem: (place) => ipcRenderer.invoke(SHOW_CHANNEL, typeof place === 'string' ? place : ''),  // text only
  openItem: (place) => ipcRenderer.invoke(OPEN_CHANNEL, typeof place === 'string' ? place : ''),  // likewise
  ...(kept ? { kept } : {}),                                                 // the launch page's look, when handed
});
