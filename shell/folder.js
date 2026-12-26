'use strict';
/**
 * The bridge's main-process half: `adeHost.chooseFolder(start)` opens Electron's own folder dialog, a child of the
 * page's window, at `start` (an absolute path; anything else opens it at the home, as the backend's dialog does: the
 * page sends the field's text made absolute by the backend's `folders` answer, since the dialog does not read `~`).
 *
 * It answers `{path}` (the folder chosen; null for a cancel and for a quit while it is open) or `{error}` in the
 * backend's own words: one dialog at a time («already open»), a dialog that cannot open («could not open»). The
 * sender's frame is read at once (it may be null later) and must be of the page's origin (`guard.sameOrigin`).
 */
const path = require('node:path');                                           // an absolute start
const { sameOrigin } = require('./guard');                                   // the one origin compare
const words = require('./words');                                            // the dialog's words

const CHANNEL = 'ade-host:choose-folder';                                    // the same in preload.js
/** A folder, and a new one may be made in the dialog: the second host's has that button only when it is asked for; the
 * dialogs of the others have their own, and Electron passes the word on to the second host alone. */
const ASKED = ['openDirectory', 'createDirectory'];                          // Electron's own names

/**
 * Install the handler.
 * @param {object} o what it needs
 * @param {{handle: function}} o.ipcMain Electron's `ipcMain` (a check gives its own)
 * @param {{showOpenDialog: function}} o.dialog Electron's `dialog` (a check gives its own)
 * @param {function(): object} o.window the page's window, the dialog's parent
 * @param {string} o.origin the page's origin
 * @param {string} o.home the person's home: where the dialog opens without an absolute start
 * @returns {{cancel: function(): void}} `cancel`, at the quit: an open dialog answers null
 */
function install(o) {
  let open = null;                                                           // the dialog's answer, while it is open
  let quit = null;                                                           // resolves an open dialog at the quit
  o.ipcMain.handle(CHANNEL, async (event, start) => {                        // one call of the page
    const frame = event.senderFrame;                                         // read at once: null later
    if (!frame || !sameOrigin(frame.url, o.origin)) return { error: words.FOLDER_REFUSED };  // not the page
    if (open) return { error: words.FOLDER_OPEN };                           // one at a time
    const at = typeof start === 'string' && path.isAbsolute(start) ? start : o.home;  // where it opens
    open = Promise.race([                                                    // the dialog, or the quit
      Promise.resolve().then(() => o.dialog.showOpenDialog(o.window(), { defaultPath: at, properties: ASKED })),
      new Promise((done) => { quit = () => done({ canceled: true, filePaths: [] }); }),  // a quit cancels it
    ]);
    try {
      const answer = await open;                                             // the person's choice
      return { path: answer.canceled || !answer.filePaths.length ? null : answer.filePaths[0] };  // a folder, or none
    } catch (error) {
      return { error: words.FOLDER_FAILED };                                 // it could not open
    } finally {
      open = quit = null;                                                    // the next call may open one
    }
  });
  return { cancel: () => { if (quit) quit(); } };                            // for the quit
}

module.exports = { CHANNEL, install };                                       // read by main.js and the checks
