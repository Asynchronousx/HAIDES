'use strict';
/**
 * How many sessions need the person, on the app's own icon, so that it is still there when a notice is gone. The number
 * is the backend's (`backend.js`, its line `NEED_YOU <n>`), so it is right with the window closed or hidden as well.
 *
 * The first and the second host take the number itself (`app.setBadgeCount`; 0 takes it away). Electron's documentation
 * says where it is seen: on the Dock, given the permission for notifications (nothing is asked for it here: what the
 * notices ask is enough), and on the docks that know the LauncherEntry API, which find the app by its desktop entry's
 * file name (`desktopName`, written by the packaging). The third host has no number: a sign of ours stands over the
 * taskbar's button (`win.setOverlayIcon`, drawn by `badge_sign.js`), and goes with its window.
 *
 * What a system does not do, or refuses, is silent: no message, and no second try before the number is another one.
 */
const { WINDOWS } = require('./host');                                       // the third host's name
const sign = require('./badge_sign');                                        // the sign, as a picture
const words = require('./words');                                            // what a screen reader says of it

/**
 * @param {object} o what it needs
 * @param {{setBadgeCount: function(number): *}} o.app Electron's `app` (a check gives its own)
 * @param {string} [o.host] the system's name (`host.js`; none: the first)
 * @param {{createFromBuffer: function(Buffer): object}} [o.nativeImage] Electron's pictures, on the third host
 * @param {function(): ?object} o.window the window there is now, or none
 * @returns {{tell: function(number): void, made: function(object): void}} `tell(n)`: the number now. `made(win)`: a new
 *   window, whose button has no sign yet
 */
function create(o) {
  let now = 0;                                                               // what the icon says: nothing at the start

  /** Put `now` on the icon; a system that has no place for it does nothing. */
  function put() {
    try {
      if (o.host !== WINDOWS) return void o.app.setBadgeCount(now);          // the number itself
      const win = o.window();                                                // whose button carries the sign
      if (!win || win.isDestroyed()) return;                                 // none: `made` puts it on the next one
      const picture = now > 0 ? o.nativeImage.createFromBuffer(sign.png(now)) : null;  // none takes it away
      win.setOverlayIcon(picture, now > 0 ? words.needYou(now) : '');        // the sign, and what it says
    } catch (error) { /* not done on this system: silent */ }
  }

  return {
    tell(n) {
      if (n === now) return;                                                 // the same number: nothing to do
      now = n;                                                               // from now on
      put();                                                                 // seen
    },
    made(win) {
      if (o.host !== WINDOWS) return;                                        // the number is the app's, not a window's
      if (now > 0) put();                                                    // somebody waited before it was there
      win.on('show', () => { if (now > 0) put(); });                         // its button may be made only now
    },
  };
}

module.exports = { create };                                                 // for main.js and the checks
