// Whose the session in front is, said once, dim, in the line over the session and right before the marks of who is
// acting (`#marks`): its CLI's sign and `work`, or `Codex` for a CLI with one account (the one rule, `js/sources`
// `shortName`). The sign stands beside the word with one CLI as with five, and whatever the list has before its rows: the
// word is an account of that CLI. The hint and a reader have it whole, `Claude Code · work`. No element is there with
// one account, with no session in front or with a view in the pane (`js/pane_views`), and a panel's title stands
// without it (clis.css). Where the session can go on with another account of its CLI it is the control that offers them
// (`js/change_account`); elsewhere plain words.
// It takes the room that the line leaves. In a window under 1000 px, and wherever the session's name would keep fewer
// than 12 letters or a mark would be cut, the word is cut after 12 letters. Where the session's name would keep fewer
// even so, all of it goes, but the sign of a control, which is then the control, as long as that leaves the 12; its
// words stay in the row's hint.
// The pages' word in the same line (`js/artifacts`) is measured here with it, so that the two never answer each other:
// in a window under 1000 px it is an icon and its number, and elsewhere where the short form here still leaves the
// session's name fewer than its 12 letters.
import { aloud } from "./aloud.js";                                  // the words, heard
import { write } from "./aria.js";                                   // what a reader is told of the short form
import * as account from "./change_account.js";                      // the words as a control
import { signEl } from "./cli_sign.js";                              // the CLI's sign
import { span } from "./look.js";                                    // the look's small builders
import { viewOf } from "./pane_views.js";                            // a view in the pane is nobody's session
import { changed } from "./same.js";                                 // what was drawn last
import { cliOf, properName, shortName, whose } from "./sources.js";  // the accounts, their names

const NARROW = 1000;                                                 // a window under it, px: the short form
const LETTERS = 12;                                                  // left to the session's name in every form

let line = null;                                                     // `#tabs`
let marks = null;                                                    // `#marks`, right after it
let pages = null;                                                    // the word of the session's pages, after its tabs
let el = null;                                                       // the element, while there is something to say

/**
 * Start watching the line's room; nothing is drawn yet.
 * @param {HTMLElement} tabs `#tabs`, its parts in place
 */
export function mount(tabs) {
  line = tabs; marks = document.getElementById("marks");             // where it stands, and what it gives way to
  pages = tabs.querySelector(".tab-pages");                          // built before this
  const room = new ResizeObserver(() => fit());                      // before the frame is drawn: nothing flashes
  for (const part of [line, document.getElementById("tab-row"), marks, pages]) room.observe(part);  // the window, the
                                                                     // bar, the zoom; the words; a mark that came
}

/**
 * Draw the pushed state; called at every push, after the tabs.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const row = viewOf(state) ? null : state.rows.find((one) => one.key === state.view.selected);  // the one in front
  const there = row ? whose(state, row.source) !== "" : false;       // with one account alone nothing is said
  const cli = there ? cliOf(state, row.source) : null;               // which CLI: its sign
  const said = there && properName(state, row.source);              // the whole of it, on hover and heard
  const word = there && shortName(state, row.source);               // whose
  const opens = there && account.choices(state, row).length > 0;     // another account may go on with it
  if (changed("whose", [said, word, opens, cli && [cli.sign, cli.letter]])) {  // else as drawn
    if (el) el.remove();                                             // the words before
    el = there ? built(said, word, cli) : null;                      // these, or none
    if (opens) { account.dress(el); account.name(el, state, row.source); }  // pressed, by its name
    if (el) { place().before(el); fit(); }                           // in its place, in the room there is
  }
  account.follow(opens ? el : null, state);                          // a menu of another session, or of one that moves
}

/**
 * What stands right after it in the line, also while the session is alone: the marks are in the top bar then
 * (`js/topbar`), and come back between it and the line's controls.
 * @returns {HTMLElement} a part of the line
 */
function place() {
  return line.contains(marks) ? marks : document.getElementById("controls");
}

/**
 * The element: the sign, and the word beside it.
 * @param {string} said the whole, for its hint
 * @param {string} word the account's, or its CLI's name
 * @param {object} cli whose sign it is
 * @returns {HTMLElement} the element, placed by `render`
 */
function built(said, word, cli) {
  const made = span("");                                             // one line of dim words
  made.id = "whose"; made.title = said;                              // clis.css; the whole of it, on hover
  made.append(signEl(cli), span("whose-word", word));                // which CLI, and whose
  return made;
}

/**
 * The forms that the line has room for: these words' first, then the pages' word, then the sign alone; the name last.
 */
function fit() {
  if (!line.querySelector(".tab-session")) return;                   // no session: nothing to fit
  pages.classList.toggle("short", window.innerWidth < NARROW);       // a small window has its icon
  fitOwn();                                                          // in the room that leaves
  const gone = Boolean(el) && el.hidden;                             // not even its sign beside the pages' word
  if (pages.hidden || pages.classList.contains("short") || (!gone && roomy(LETTERS))) return;  // all have their room
  pages.classList.add("short");                                      // its word gives way
  fitOwn();                                                          // there may be room for these again
}

/**
 * The form of whose the session is, as the line stands: the whole, the short one, none.
 */
function fitOwn() {
  if (!el) return;                                                   // nothing to say
  el.hidden = false; el.classList.remove("bare");                    // measured with its word, whatever it was before
  const short = window.innerWidth < NARROW;                          // a small window has the short one
  el.classList.toggle("short", short);
  if (!short && !roomy(LETTERS)) el.classList.add("short");            // so has a line that is full
  const control = el.classList.contains("opens");                    // it has a name of its own
  if (el.classList.contains("short") && !roomy(LETTERS)) {             // the name and the marks come first
    if (control) el.classList.add("bare");                             // the sign alone is pressed
    el.hidden = !roomy(LETTERS);                                       // not even that
  }
  if (control) return;                                               // `js/change_account` names it
  write(el, { role: "img", "aria-label": aloud(el.title) });         // a sign and a word: read whole
}

/**
 * Whether the session's name keeps enough of its letters and no mark is cut, with the element as it is now.
 * @param {number} letters how many of them; a shorter name is kept whole
 * @returns {boolean} true: it may stand so
 */
function roomy(letters) {
  const name = line.querySelector(".tab-session .tab-text");         // cut with `…` when the line is full
  const least = name.scrollWidth * Math.min(1, letters / name.textContent.length);  // px of its first letters
  const cut = (part) => part.scrollWidth > part.clientWidth + 1      // its words end in `…`; half a pixel is no cut
    || part.scrollHeight > part.clientHeight + 4;                    // or a word of the notice is out of sight
  return name.clientWidth + 1 >= least && ![marks, ...marks.querySelectorAll(".mark, .mark-part, .mark-caller")].some(cut);  // a mark shortens by itself too
}
