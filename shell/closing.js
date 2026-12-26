'use strict';
/**
 * A window that its person closes asks first when that would end somebody's work, and only then. Nothing of Electron
 * here: `main.js` hands in what is asked and what closes.
 *
 * Whether anything would be lost is known before anybody closes (`losing`: the backend's own line, `backend.js`), so with
 * nothing to lose nothing is asked and nothing waits. Else the closing is held back and put to the page (`ask`), which
 * draws the question (`ade/web/js/closing.js`) and answers by a word: `shown` (a person reads it: from here on it takes
 * as long as they like), `stay` (the window is kept) or `go`. Three things close with no such answer: a person who closes
 * a second time, half a second after it was shown or later (a double click is one press); a page that has not said
 * `shown` in its time (it hangs, or knows no such question); and a page, a window or a backend that goes meanwhile.
 */
const PAGE_MS = 1000;                                                        // for a page that is there
const MADE_MS = 10000;                                                       // for a window that is only being made
const READ_MS = 500;                                                         // before it a second press is the first one's

/**
 * @param {object} o what it needs
 * @param {function(): boolean} o.losing whether closing now would end somebody's work
 * @param {function(): number} o.ask put the question to the page, now or once it is there (`loaded` asks again); how
 *   many milliseconds it has to say `shown`
 * @param {{setTimeout: function, clearTimeout: function}} [o.timers] the clock (a check gives its own)
 * @returns {{may: function(function(): void): boolean, heard: function(string): void, loaded: function(): void,
 *   lost: function(): boolean}} `may(then)`: whether to go on closing now; else `then` closes, once that is the answer.
 *   `heard(word)`: the page's. `loaded()`: a page is there. `lost()`: nobody can answer any more; whether it closes now
 */
function create(o) {
  const timers = o.timers || { setTimeout, clearTimeout };                   // Node's own
  let then = null;                                                           // what closes, while the question stands
  let read = false;                                                          // it stood long enough to be read
  let agreed = false;                                                        // it closes: nothing is asked again
  let timer = null;                                                          // the page's time to show it, then the person's
  const wait = (ms, fn) => { timers.clearTimeout(timer); timer = ms ? timers.setTimeout(fn, ms) : null; };  // one of them
  const settle = () => {                                                     // the question is over
    const next = then;                                                       // what would close
    wait(0);                                                                 // no bound left
    then = null;                                                             // answered once
    return next;                                                             // null: none stood
  };
  const go = () => {                                                         // the answer, or none that will come
    const next = settle();                                                   // what closes
    if (!next) return false;                                                 // nobody had asked
    agreed = true;                                                           // before it closes: that asks here again
    next();                                                                  // the window, or the app
    return true;
  };
  return {
    may(next) {
      if (agreed || (!then && !o.losing())) return true;                     // answered already; or nothing to ask about
      if (then && !read) return false;                                       // a double click: nobody has read it yet
      if (then) { settle(); return (agreed = true); }                        // a second time, with the question there
      then = next;                                                           // held back
      read = false;                                                          // a new question
      wait(o.ask(), go);                                                     // nobody waits for a page that hangs
      return false;
    },
    heard(word) {
      if (then && word === 'shown') wait(READ_MS, () => { read = true; });   // a person decides now
      else if (word === 'stay') settle();                                    // the window is kept; asked anew next time
      else if (word === 'go') go();                                          // it closes
    },
    loaded() { if (then) o.ask(); },                                         // the page that was waited for
    lost: go,                                                                // as if it had said so
  };
}

module.exports = { MADE_MS, PAGE_MS, READ_MS, create };                      // read by main.js and the checks
