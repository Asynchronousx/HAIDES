'use strict';
/**
 * What the page may do. ONE function compares origins (`sameOrigin`: `new URL(u).origin` equal to the first address's
 * origin, never a prefix compare), and navigation, the permissions and the bridge's sender check all use it.
 *
 * - Nothing but that origin navigates the window, as a navigation or as a redirect. Before the origin is known (the
 *   window's first age, on the launch page) nothing navigates it, no window opens and every permission is refused:
 *   the window's guard reads the origin at each event, so it is attached ONCE, at the window's making.
 * - An address the page opens: the page's own origin is denied and goes nowhere (its path holds the page's secret,
 *   which is never put on a command line); another `http` or `https` address goes to the desktop's browser; any other
 *   scheme is refused. No page makes a window: the main process alone does (`apart.js`).
 * - Only three permissions are granted, and only to that origin, in the request handler and in the check handler
 *   (whose web contents may be null: the requesting origin decides): the notifications, and the clipboard's read and
 *   sanitized write (a selection is copied at its release, a right press pastes); every device is refused.
 * - The window runs with context isolation, the sandbox, no Node integration and no spellchecker (Electron's is on by
 *   default and downloads its dictionaries from a Google server: the shell makes no request of its own); every
 *   session Electron makes gets no spellchecker language (`quietSession`), which alone stops that download.
 */

const GRANTED = new Set(['notifications', 'clipboard-read', 'clipboard-sanitized-write']);  // all the page gets
const OUTSIDE = new Set(['http:', 'https:']);                                // what the desktop's browser may open

/**
 * @param {string} url any address
 * @param {string} origin the page's origin (the first address's)
 * @returns {boolean} whether `url` is of exactly that origin
 */
function sameOrigin(url, origin) {
  try {
    return new URL(url).origin === origin;                                   // scheme, host and port, whole
  } catch (error) {
    return false;                                                            // not an address: not the page's
  }
}

/**
 * The page window's web preferences.
 * @param {string} preload the bridge's script
 * @returns {object} context isolation, the sandbox, no Node, no spellchecker; a page that loads never takes the
 *   keyboard from the window that has it (`focusOnNavigation`, Electron's own default, does)
 */
function webPreferences(preload) {
  return { contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false, focusOnNavigation: false,
    preload };
}

/**
 * Keep the page's contents on its origin and send what it opens where it belongs.
 * @param {object} contents the window's web contents
 * @param {string|function(): ?string} origin the page's origin, or a way to read it at each event (none yet: nothing
 *   navigates, nothing opens)
 * @param {{openExternal: function(string): Promise}} desktop the desktop's browser (`shell.openExternal`)
 */
function guardContents(contents, origin, desktop) {
  const current = typeof origin === 'function' ? origin : () => origin;      // read at each event
  const stay = (event, url) => {                                             // a main frame about to move
    const page = current();                                                  // the origin, or none yet
    if (!page || !sameOrigin((event && event.url) || url, page)) event.preventDefault();  // anywhere else: refused
  };
  contents.on('will-navigate', stay);                                        // a link, a form, an assignment
  contents.on('will-redirect', stay);                                        // a server's redirect
  contents.setWindowOpenHandler(({ url }) => {                               // `window.open`, a target link
    const page = current();                                                  // the origin, or none yet
    if (page && !sameOrigin(url, page) && OUTSIDE.has(protocolOf(url))) {   // an outside page
      desktop.openExternal(url).catch(() => {});                             // the desktop's browser; a failure: nothing
    }
    return { action: 'deny' };                                               // never a window of the app
  });
}

/**
 * @param {string} url any address
 * @returns {string} its scheme with its colon, or '' when it is not an address
 */
function protocolOf(url) {
  try {
    return new URL(url).protocol;                                            // `http:`, `file:`, `javascript:`
  } catch (error) {
    return '';                                                               // not an address
  }
}

/**
 * @param {string} permission what is asked
 * @param {string} url who asks (an address or an origin)
 * @param {?string} origin the page's origin (none: nothing is granted)
 * @returns {boolean} granted: the notifications and the clipboard of the page's origin, nothing else
 */
function allowed(permission, url, origin) {
  return Boolean(origin) && GRANTED.has(permission) && sameOrigin(url || '', origin);  // the three, the one origin
}

/**
 * The page's session: its permissions. Set once Electron is ready with no origin (every request, check and device
 * refused), then again with the page's origin at its address (the three are setters: the later call replaces them).
 * @param {object} session the window's session
 * @param {?string} origin the page's origin, or none yet
 */
function guardSession(session, origin) {
  session.setPermissionRequestHandler((contents, permission, answer, details) => {  // a request
    const asking = (details && details.requestingUrl) || (contents ? contents.getURL() : '');  // the frame's address
    answer(allowed(permission, asking, origin));                             // yes for the one, no for the rest
  });
  session.setPermissionCheckHandler((contents, permission, requestingOrigin) => allowed(permission, requestingOrigin, origin));
  session.setDevicePermissionHandler(() => false);                           // no device of any kind
}

/**
 * A session as Electron makes it (`app`'s `session-created`, before the page's first address): no spellchecker
 * language, so no dictionary is ever downloaded. `spellcheck: false` on the window and `setSpellCheckerEnabled(false)`
 * do not stop it: the default session starts the download of its language's dictionary when it is made (probed on
 * Electron 45.5.0; only an empty list of languages, set at `session-created`, keeps the download from beginning).
 * @param {object} session a new session
 */
function quietSession(session) {
  session.setSpellCheckerLanguages([]);                                      // no language: no dictionary fetched
  session.setSpellCheckerEnabled(false);                                     // and no spellchecking at all
}

module.exports = { guardContents, guardSession, quietSession, sameOrigin, webPreferences };  // read by main.js, folder.js and the checks
