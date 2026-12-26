'use strict';
/**
 * The bridge's main-process half of `adeHost.showItem(place)`: a file selected in its folder by the file manager of the
 * third host. There only the program in front may bring another one forward, and the backend has no window: it chooses and
 * checks the path (`ade/usecases/links.show_in_folder`), and this process, whose window is in front, has it shown.
 *
 * Nothing is opened or run: Electron's `shell.showItemInFolder` selects the file, whatever kind it is. The sender's
 * frame is read at once (it may be null later) and must be of the page's origin (`guard.sameOrigin`). Only a path that
 * begins with a drive is taken: `\\server\share` would sign the person in there, and no other host asks for this.
 */
const { sameOrigin } = require('./guard');                                   // the one origin compare

const CHANNEL = 'ade-host:show-item';                                        // the same in preload.js
const ON_A_DRIVE = /^[A-Za-z]:[\\/]/;                                        // `C:\…`, as that system writes it

/**
 * Install the handler.
 * @param {object} o what it needs
 * @param {{handle: function}} o.ipcMain Electron's `ipcMain` (a check gives its own)
 * @param {{showItemInFolder: function(string): void}} o.shell Electron's `shell` (a check gives its own)
 * @param {string} o.origin the page's origin
 */
function install(o) {
  o.ipcMain.handle(CHANNEL, (event, place) => {                              // one call of the page
    const frame = event.senderFrame;                                         // read at once: null later
    if (!frame || !sameOrigin(frame.url, o.origin)) return false;            // not the page
    if (typeof place !== 'string' || !ON_A_DRIVE.test(place)) return false;  // not a path of this computer
    try {
      o.shell.showItemInFolder(place);                                       // selected in its folder, in front
      return true;                                                           // asked for: it has no answer
    } catch (error) {
      return false;                                                          // the backend shows it, then
    }
  });
}

module.exports = { CHANNEL, install };                                       // read by main.js and the checks
