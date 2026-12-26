// The box that a rest of the pointer on a row brings, in the session list and in the switcher: that session's facts
// (`js/row_facts`) beside the list. It comes after 450 ms without a move on one row; while it stands, the next row under
// the pointer changes it at once. It goes when the pointer leaves the rows, and at a press, a key or a turn of the
// wheel, so with every menu, panel and drag these begin; on the row where it went like that it does not come again
// before the pointer has been elsewhere. None comes while a menu or the question of a closing window is open, over a
// control of a row (that one's own hint says what it does), or for a finger, which rests on nothing.
// It stands at the list's right edge, its top at the row's, moved up where the window ends, and takes the room there is
// beside the list; where that is next to nothing (the switcher in a narrow window) it stands under the row, or over it.
// It takes no press from what is under it (menu.css), and a screen reader is not told of it: the row says the same in
// its own words (`js/row_said`).
import { mute } from "./aria.js";                                    // seen, never read
import { signEl } from "./cli_sign.js";                              // the sign beside its CLI's name
import { leadSign } from "./lead_sign.js";                           // the sign of the one that leads
import { told as leadTold } from "./lead.js";                        // a leading that the app's end stopped
import { span } from "./look.js";                                    // the look's small builders
import { facts, viewFacts } from "./row_facts.js";                   // what it says
import { getState } from "./store.js";                               // the last push
import * as viewRow from "./view_row.js";                            // the agent view's row, no session

const REST_MS = 450;                                                 // without a move, before the box comes
const ROWS = "#sessions .row, .switcher .switch-entry";              // a row of the list, an entry of the switcher
const OWN = "[title], input";                                        // in a row: a control with its hint, a name's field
const OVER = '[role="menu"]:not([hidden]), [role="alertdialog"]:not([hidden])';  // what no box stands beside
const ENDS = ["pointerdown", "wheel", "keydown"];                    // the person does something
const s = { box: null, row: null, over: null, spent: false, timer: null };  // the box; the row it tells of; the row
                                                                     // under the pointer, and whether it went there;
                                                                     // the wait

/**
 * Build the box once, hidden; listen to the pointer, and to what makes it go.
 */
export function mount() {
  s.box = mute(document.createElement("div"));                       // the row's words are the ones read
  s.box.className = "row-facts";                                     // menu.css
  s.box.hidden = true;                                               // until a rest
  document.body.append(s.box);                                       // fixed over the page
  document.addEventListener("pointermove", moved, { passive: true });  // wherever it is: a rest begins, or ends
  document.documentElement.addEventListener("pointerleave", leave);  // out of the window
  for (const kind of ENDS) window.addEventListener(kind, ended, { capture: true, passive: true });  // whoever takes it
  for (const kind of ["blur", "resize"]) window.addEventListener(kind, leave);  // the window left, or another place
}

/**
 * Every push, after the lists have drawn it: the facts as they are now, beside their row where it stands now; the box
 * goes with its row.
 */
export function render() {
  if (!s.row) return;                                                // none stands
  if (s.row.isConnected && !s.row.closest("[hidden]")) show(s.row); else go();  // the row left, or its list
}

/**
 * The pointer moved: a new rest on the row under it, the standing box changed to it, or nothing under it.
 * @param {PointerEvent} event the move
 */
function moved({ target, buttons, pointerType }) {
  const held = buttons || pointerType === "touch";                   // a row dragged, or a finger
  const row = held || !(target instanceof Element) ? null : rowAt(target);  // the row it is on
  if (row !== s.over) { s.over = row; s.spent = false; }             // another one, or none: as if it never went
  clearTimeout(s.timer);                                             // no rest any more
  if (!row || s.spent) return go();                                  // off the rows, or it went here
  if (!s.row) s.timer = setTimeout(() => show(row), REST_MS);        // a rest from now
  else if (s.row !== row) show(row);                                 // it stands: this one's, at once
}

/**
 * The row an element of the page belongs to.
 * @param {Element} target what is under the pointer
 * @returns {?Element} the row; null: none, or a control in it that says something of its own
 */
function rowAt(target) {
  const row = target.closest(ROWS), own = target.closest(OWN);       // both from the inside out
  return row && own && own !== row && row.contains(own) ? null : row;  // the control's hint comes there
}

/**
 * The person does something else than rest: the box goes, and the row under the pointer had its own.
 */
function ended() {
  s.spent = true;                                                    // until the pointer has been elsewhere
  go();                                                              // with the wait
}

/**
 * The pointer is on no row any more.
 */
function leave() {
  s.over = null;                                                     // the next row is a new one
  go();                                                              // with the wait
}

/**
 * The box gone, at once, and no wait left.
 */
function go() {
  clearTimeout(s.timer);                                             // a rest that did not last
  if (s.row && !s.box.hidden) leadTold(s.row.dataset.key);           // what is said once was read
  s.row = null;                                                      // none stands
  if (s.box.hidden) return;                                          // gone already
  s.box.hidden = true;                                               // no fade: it is out of the way
  s.box.classList.remove("in");                                      // the next one comes from nothing again
}

/**
 * The box beside a row, with what is so now.
 * @param {Element} row the row, or the entry
 */
function show(row) {
  const said = document.querySelector(OVER) ? null : factsAt(getState(), row.dataset.key);  // a menu is open: none
  if (!said) return go();                                            // or the row left since
  s.row = row;                                                       // from now on
  s.box.replaceChildren(span("fact-name", said.name), ...said.lines.flatMap(line));  // drawn whole
  s.box.hidden = false;                                              // shown, so that it can be measured
  place(row);                                                        // where it belongs
  s.box.classList.add("in");                                         // and seen, in 120 ms from nothing
}

/**
 * What there is to say of a row.
 * @param {object} state `model/state.State`
 * @param {string} key the row's
 * @returns {?object} as `js/row_facts` has it; null: no such row
 */
function factsAt(state, key) {
  if (key === viewRow.KEY) return state.view.agents ? viewFacts(state, viewRow.NAME) : null;  // no session
  const row = state.rows.find((one) => one.key === key);             // as pushed
  return row ? facts(state, row) : null;                             // its facts
}

/**
 * One fact: its word, then its value, the sign before a CLI's name or before what the one that leads has.
 * @param {{word: string, value: string, cli?: object, leads?: boolean}} fact as `js/row_facts` has it
 * @returns {HTMLElement[]} its two cells
 */
function line({ word, value, cli, leads }) {
  const cell = span("fact-value", value);                            // text, never HTML
  if (cli) cell.prepend(signEl(cli));                                // the same drawing as in the rows
  if (leads) cell.prepend(leadSign());                               // as over its session: lit
  return [span("fact-word", word), cell];                            // side by side (menu.css)
}

/**
 * Put the box beside its list at the row's height, whole inside the window; or under the row, or over it, where there is
 * no room beside.
 * @param {Element} row the row it tells of
 */
function place(row) {
  const list = row.closest("#sessions, .switcher").getBoundingClientRect(), at = row.getBoundingClientRect();
  const { clientWidth: right, clientHeight: bottom } = document.documentElement;  // where the window ends
  const gap = measure("--s6"), room = right - list.right - 2 * gap;  // beside the list, a gap on each side
  const beside = room >= 4 * measure("--s40");                       // under 160 px a value has no room
  s.box.style.setProperty("--room", `${beside ? room : right - 2 * gap}px`);  // the widest it may be (menu.css)
  const own = s.box.getBoundingClientRect(), w = Math.ceil(own.width), h = Math.ceil(own.height);  // whole pixels, up
  const under = at.bottom + 2 * gap + h <= bottom ? at.bottom + gap : at.top - gap - h;  // under the row, or over it
  const x = beside ? list.right + gap : list.right - w, y = beside ? at.top : under;  // the corner wanted
  s.box.style.left = `${Math.max(gap, Math.min(x, right - gap - w))}px`;  // never outside the window
  s.box.style.top = `${Math.max(gap, Math.min(y, bottom - gap - h))}px`;  // pushed up where it ends
}

/**
 * A measure of the page's scale, at the zoom.
 * @param {string} name its variable
 * @returns {number} pixels
 */
function measure(name) {
  return parseFloat(getComputedStyle(document.documentElement).getPropertyValue(name)) || 0;  // as style.css has it
}
