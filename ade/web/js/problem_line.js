// The one line over the rows that says what is wrong (`state.rows_problem`), of any CLI: a list that could not be read, a
// CLI that is absent, too old or signed out, each in the backend's own words. Where several accounts are signed out one
// line counts them; it, and the line of one alone, end in `open…`, which opens the list of the accounts as its key does
// (`page:clis`): a press there signs in. The line pushes the rows down, or lets them up: while the pointer is over the
// list, where a person may be aiming at a row, it comes or goes only when the pointer has left, or after three seconds.
import { write } from "./aria.js";                                   // what a reader is told
import { fill } from "./command_line.js";                            // the words, none of them broken
import { sayHeld } from "./keymenu.js";                              // the message line, always in sight
import { run } from "./keys.js";                                     // what a key runs
import { span } from "./look.js";                                    // a word
import { getState } from "./store.js";                               // the accounts, as last pushed

const OPEN = "open…", ACCOUNTS = "page:clis";                        // the word that is pressed; what it runs
const READS = ["list", "shape"], LATE = "late";                      // a list that was not read; a CLI that a start waits for
const WAITS_MS = 3000;                                               // as long as it waits for the pointer, at most
let line = null, words = null, opens = null;                         // the line; its words; what stands after them
let latest = null, waits = 0;                                        // the last problem pushed; the timer, 0 for none
let waited = "";                                                     // the wait that was said last, while it lasts

/**
 * Build the line, hidden until there is a problem.
 * @returns {HTMLElement} the line, placed by the caller
 */
export function build() {
  line = document.createElement("div");                              // yellow, the raw output on hover (style.css)
  line.className = "problem"; line.hidden = true;                    // said, never drawn while empty
  words = span("problem-words"); opens = span("problem-opens");      // what is wrong; the way on
  const word = span("problem-open", OPEN);                           // pressed as a word is
  write(word, { role: "button", "aria-label": "open the list of the accounts" });  // where it leads
  word.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  word.addEventListener("click", () => run(ACCOUNTS));               // the box under the person's icon
  opens.append(" ", word); line.append(words);                       // the way on only where there is one
  document.addEventListener("pointerout", left);                     // the pointer gone from the list, or the window
  return line;                                                       // for the list
}

/**
 * Say the list's problem as written, the raw output on hover; nothing when there is none. A problem of another kind
 * than the list's own two is a CLI's verdict: its line alone, the list may well have been read. One that comes or goes
 * under the pointer waits.
 * @param {object|null} p `model/state.Problem`
 */
export function draw(p) {
  latest = p;                                                        // what `now` draws, whenever it does
  late(p);                                                           // where the line is out of sight
  if (line.hidden === !p || !line.parentElement.matches(":hover")) return now();  // the rows stand, or nobody aims
  waits ||= setTimeout(now, WAITS_MS);                               // from the first push that would move them
}

/**
 * A start that waits for a CLI is said in the message line too when nobody can see the list: it is folded away, or the
 * panel that asked is open over all of it. Once for each wait; it stays until a key or a press.
 * @param {object|null} p as pushed
 */
function late(p) {
  const words = p && p.kind === LATE ? p.message : "";               // no answer for ten seconds
  if (words && words !== waited && !line.parentElement.getClientRects().length) sayHeld(words);  // out of sight
  waited = words;                                                    // the next wait is said again
}

/**
 * The pointer went from one element to another: out of the list, what waited is drawn.
 * @param {PointerEvent} event where from, where to
 */
function left(event) {
  if (waits && !line.parentElement.contains(event.relatedTarget)) now();  // nobody aims any more
}

/**
 * Draw the last problem pushed.
 */
function now() {
  clearTimeout(waits); waits = 0;                                    // nothing waits
  const p = latest;                                                  // as pushed last
  if (line.hidden === Boolean(p)) line.hidden = !p;                  // only when there is one
  const verdict = p && !READS.includes(p.kind);                      // absent, too old, signed out
  fill(words, !p ? "" : verdict ? p.message : `the list could not be read (${p.kind}): ${p.message}`);  // words whole
  const signs = signsIn(p);
  if (signs !== opens.isConnected) signs ? line.append(opens) : opens.remove();  // no control in another line
  const raw = p && p.raw ? p.raw : "";                               // the raw output
  if (line.title !== raw) line.title = raw;                          // on hover
}

/**
 * Whether what is wrong is that nobody is signed in, to one account or to several.
 * @param {object|null} p as pushed
 * @returns {boolean} true: the box of the accounts is where that is mended
 */
function signsIn(p) {
  if (!p) return false;                                              // nothing is wrong
  const all = (getState() || {}).sources || [];                      // the accounts, each with what it lacks
  return p.kind === "accounts" || all.some((one) => one.cli === p.kind && one.lacks === "login");  // its CLI's name
}
