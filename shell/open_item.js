'use strict';
/**
 * The bridge's main-process half of `adeHost.openItem(place)`: a file opened by the program that shows its kind, on the
 * third host. There only the program in front may bring another one forward, and the backend has no window: it chooses and
 * checks the file (`ade/usecases/outside`: its place, its name, its first bytes), and this process, whose window is in
 * front, has it opened.
 *
 * Electron's `shell.openPath` would start a program as readily as it shows a film, so the ending is looked at here once
 * more, by a list of its own that a check compares with the backend's (`ade/model/outside.py`): films, sounds, documents,
 * fonts, archives, pictures and a few texts, nothing else, whatever the page asks for. The sender's frame is read at once
 * (it may be null later) and must be of the page's origin (`guard.sameOrigin`). Only a path that begins with a drive is
 * taken, whose names end in neither a dot nor a space (that system drops both, and the ending would be another one) and
 * hold no `:` (a second stream of a file).
 */
const { sameOrigin } = require('./guard');                                   // the one origin compare

const CHANNEL = 'ade-host:open-item';                                        // the same in preload.js
const PLACE = /^[A-Za-z]:[\\/](?:[^\\/:*?"<>|\x00-\x1f]*[^\\/:*?"<>|\x00-\x1f. ][\\/])*[^\\/:*?"<>|\x00-\x1f]+\.([A-Za-z0-9]+)$/;
const ENDINGS = new Set(('mp4 m4v mov 3gp mkv webm avi ogv wmv flv mpg mpeg '  // films
  + 'mp3 aac m4a wav flac ogg oga opus wma aif aiff '                        // sounds
  + 'docx xlsx pptx odt ods odp pages numbers key epub rtf pdf '             // documents that hold no program
  + 'ttf otf ttc woff woff2 zip tar gz tgz bz2 xz zst 7z rar '               // fonts, archives
  + 'tif tiff bmp ico heic heif avif psd '                                   // pictures the pane does not draw
  + 'html htm txt text log md markdown rst csv tsv json jsonl yaml yml toml svg').split(' '));  // texts, a page

/**
 * Install the handler.
 * @param {object} o what it needs
 * @param {{handle: function}} o.ipcMain Electron's `ipcMain` (a check gives its own)
 * @param {{openPath: function(string): Promise<string>}} o.shell Electron's `shell` (a check gives its own)
 * @param {string} o.origin the page's origin
 */
function install(o) {
  o.ipcMain.handle(CHANNEL, async (event, place) => {                        // one call of the page
    const frame = event.senderFrame;                                         // read at once: null later
    if (!frame || !sameOrigin(frame.url, o.origin)) return false;            // not the page
    const last = typeof place === 'string' ? PLACE.exec(place) : null;       // a file of this computer, its ending
    if (!last || !ENDINGS.has(last[1].toLowerCase())) return false;          // not of the list: never handed on
    try {
      return (await o.shell.openPath(place)) === '';                         // words are the system's refusal
    } catch (error) {
      return false;                                                          // the backend opens it, then
    }
  });
}

module.exports = { CHANNEL, ENDINGS, install };                              // read by main.js and the checks
