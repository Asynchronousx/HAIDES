// What a screen reader is told with no key moved: one line for the whole page, never seen (index.html's `#told`, a
// status: read at the next pause, style.css), written here alone. One message at a time: what comes while another is on
// its way, or was written only now, is written after it, so that each is heard and none is lost; the same words told by
// two at that moment are one message. The line is empty for a moment before each, so that the same words told later are
// heard again, and is emptied after a while, so that a reader that walks the page finds no old message.
// Who tells what: a row's new place (`js/row_move`), a session that needs you or is ready (`js/notice`), the message
// line (`js/keymenu`), a press that waits for its second, what a panel answers under a press, the page's link
// (`js/main`); and `js/told_pushes`, what a push changes by itself. What a key press shows anyway is not told: the row
// an arrow reaches is named by its list (`js/aria`).
import { aloud } from "./aloud.js";                                  // the drawn signs, in words

const GAP_MS = 50;                                                   // the line stands empty this long before a message
const ALONE_MS = 150;                                                // and a message this long before the next one
const STAYS_MS = 10_000;                                             // how long a message can be found on the page
const waiting = [];                                                  // the messages not written yet, in order
let timer = null;                                                    // the line's next step, or null: it is free
let end = null;                                                      // when the last message goes

/**
 * Tell a screen reader something, at its next pause; nothing for an empty text.
 * @param {string} text the words, as drawn or as said
 */
export function tell(text) {
  const words = aloud(text).trim(), now = timer !== null && line().textContent;  // heard; what was written only now
  if (!words || words === now || waiting.includes(words)) return;    // nothing to say, or said already
  waiting.push(words);                                               // in the order they came
  if (timer === null) next();                                        // else after the one on its way
}

/**
 * Begin the next message, if one waits: the line empty, which is a change even for the same words again.
 */
function next() {
  timer = waiting.length ? setTimeout(write, GAP_MS) : null;         // free when nothing waits
  if (waiting.length) line().textContent = "";                       // then written
}

/**
 * Write the message that waits longest; it stands alone for a moment.
 */
function write() {
  line().textContent = waiting.shift();                              // one
  timer = setTimeout(next, ALONE_MS);                                // and only then another
  clearTimeout(end);                                                 // the last one's end
  end = setTimeout(() => { line().textContent = ""; }, STAYS_MS);    // nothing old to find
}

/**
 * The page's one line for it.
 * @returns {HTMLElement} index.html's `#told`
 */
function line() {
  return document.getElementById("told");                            // there before any module
}
