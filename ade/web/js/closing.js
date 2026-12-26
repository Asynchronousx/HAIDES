// The question of a closing window: a small box over the page (`#app > .closing`, closing.css) that asks it, and says how
// many sessions stop when the window closes and lose something by it, as pushed (`state.closing`, `model/held/closing`): each
// by its name with the one word that says what (orange when it needs you), at most five, then `and n more`; under a rule
// «keep it open» and «close». Only the app's window asks for it, before it closes (`js/shell_bridge`): with nothing to
// lose it is told «go» at once and nothing is drawn; a page that has no state yet answers with its first.
// While the box stands it holds the focus and every key, before the page's other listeners (it is mounted before them):
// Tab and the arrows move between the two buttons, the one that has the focus drawn filled, ↵ and the space bar press
// it, Esc keeps the window open, as a press anywhere else does, which is swallowed whole; no other key does anything
// here. A chord with Ctrl, Alt or Meta keeps what the window or the system does with it: its close asked a second time
// closes. The box is drawn again at every push, and goes, the window kept open, when nothing would be lost any more.
import * as account from "./account_box.js";                         // the boxes that would lie under it, closed first
import { idOf, write } from "./aria.js";                             // what a reader is told
import { span } from "./look.js";                                    // the small builders
import { comes, goes } from "./message_moves.js";                    // how a message comes and goes
import * as popup from "./popup_menu.js";                            // the rows' menus
import { answerClosing, onClosing } from "./shell_bridge.js";        // the window that asks
import { getState } from "./store.js";                               // the last push
import * as stripMore from "./strip_more.js";                        // the strip's list
import * as switcher from "./switcher.js";                           // the box that chooses a session
import { NAME } from "./title.js";                                   // the app's own name
import * as worktrees from "./worktrees.js";                         // the list of worktrees

const NAMED = 5;                                                     // sessions said by their name, at most
const BUTTONS = [["stay", "keep it open"], ["go", "close"]];         // what each answers, its word; the first is focused
const STEPS = { ArrowLeft: 0, ArrowUp: 0, ArrowRight: 1, ArrowDown: 1 };  // a key → the button it goes to
const PRESSES = ["Enter", " "];                                      // what presses the one that has the focus
const parts = { box: null, title: null, rows: null, buttons: [] };   // built once
const s = { asked: false, open: false, at: 0, back: null, drawn: "", swallow: false };  // the question now

/**
 * Build the box once, hidden, in `#app`, listen to the window, and hold the keys and the presses while it is open.
 * Called before every module that listens to the page's keys.
 * @param {HTMLElement} app `#app`, whose child it is
 */
export function mount(app) {
  parts.box = document.createElement("div");                         // the box
  parts.box.className = "closing";                                   // closing.css
  parts.box.hidden = true;                                           // until the window asks
  parts.title = document.createElement("div");                       // what happens, and to how many
  parts.title.className = "closing-title";                           // the question strong
  parts.rows = document.createElement("div");                        // which ones
  parts.rows.className = "closing-rows";                             // a line each
  const acts = document.createElement("div");                        // the two answers
  acts.className = "closing-acts";                                   // under a rule
  parts.buttons = BUTTONS.map(([word, text], at) => button(word, text, at));  // side by side
  acts.append(...parts.buttons);                                     // in order
  parts.box.append(parts.title, parts.rows, acts);                   // top to bottom
  write(parts.rows, { role: "list" });                               // read as one
  write(parts.box, { role: "alertdialog", "aria-modal": true, "aria-labelledby": idOf(parts.title),
    "aria-describedby": idOf(parts.rows) });                         // said as it opens: the title, then who
  app.append(parts.box);                                             // over the page
  window.addEventListener("keydown", onKey, true);                   // first of all: nothing else hears one meanwhile
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup", "click"]) {
    window.addEventListener(kind, onPointer, true);                  // a press elsewhere, consumed whole
  }
  onClosing(ask);                                                    // nothing, in a plain browser
}

/**
 * Whether the question stands: it is answered before anything else is asked of the page.
 * @returns {boolean} true: the box is open
 */
export function asks() {
  return s.open;                                                     // drawn, waiting for an answer
}

/**
 * One of the two answers: a press on it gives it.
 * @param {string} word what the window is told
 * @param {string} text its word
 * @param {number} at its place
 * @returns {HTMLElement} the button
 */
function button(word, text, at) {
  const el = span("act", text);                                      // a panel's button (panel.css)
  el.tabIndex = 0;                                                   // it takes the focus
  write(el, { role: "button" });                                     // read as one
  el.addEventListener("focus", () => light(at));                     // by a press held on it as well
  el.addEventListener("click", () => finish(word));                  // as its key does
  return el;                                                         // placed by the caller
}

/**
 * The window wants to close: answered from the last push, or from the first one when the page has none yet.
 */
function ask() {
  s.asked = true;                                                    // until it is answered
  const state = getState();                                          // the last push, or none
  if (state) answer(state);                                          // now
}

/**
 * Nothing to lose: the window goes on. Else the question is drawn, and the window told that a person reads it.
 * @param {object} state `model/state.State`
 */
function answer(state) {
  s.asked = false;                                                   // once
  const lost = state.closing || [];                                  // absent with sessions that all go on
  if (!lost.length) return void answerClosing("go");                 // nothing drawn
  open();                                                            // over whatever is there
  draw(lost);                                                        // in words
  answerClosing("shown");                                            // it waits for a person now
}

/**
 * A push: the answer a window waits for, or the box drawn again; with nothing left to lose the box goes.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (s.asked) return answer(state);                                 // the page's first state
  if (!s.open) return;                                               // nobody asks
  const lost = state.closing || [];                                  // as pushed now
  if (lost.length) draw(lost); else finish("stay");                  // the window stays: closing asks nothing now
}

/**
 * Show the box with the focus on the first button. The page's other boxes are closed first, the focus given back by
 * each, so that it returns where it was before all of them.
 */
function open() {
  if (s.open) return;                                                // it stands already
  popup.close(true); account.close(true); stripMore.close(); worktrees.close(); switcher.close(true);  // one box
  Object.assign(s, { open: true, back: document.activeElement });    // where the keys were
  parts.box.hidden = false;                                          // shown, so that it can take them
  comes(parts.box, "place");
  parts.buttons[0].focus({ preventScroll: true });                   // «keep it open»
  light(0);                                                          // filled also in a window behind another
}

/**
 * The box goes and the window is told; the focus returns where it was.
 * @param {string} word `stay` or `go`
 */
function finish(word) {
  if (!s.open) return;                                               // answered already
  const was = s.back;                                                // the focus before
  Object.assign(s, { open: false, back: null });                     // from now on
  document.activeElement.blur();                                     // out of the box, at once
  goes(parts.box, "place");
  parts.box.hidden = true;                                           // gone
  if (was && was.isConnected && typeof was.focus === "function") was.focus({ preventScroll: true });  // given back
  answerClosing(word);                                               // the window stays, or closes
}

/**
 * Draw the button that has the focus filled, the other one dim.
 * @param {number} at its place
 */
function light(at) {
  s.at = at;                                                         // what ↵ presses
  parts.buttons.forEach((el, i) => el.classList.toggle("on", i === at));  // closing.css
}

/**
 * The words of the box, written only when they changed: what is written again is read aloud again.
 * @param {{name: string, words: string, orange: boolean}[]} lost at least one, in the order they are named
 */
function draw(lost) {
  const now = JSON.stringify(lost);                                  // all that is drawn
  if (now === s.drawn) return;                                       // the same
  s.drawn = now;                                                     // drawn from now on
  const more = lost.length - NAMED;                                  // those with no line
  parts.title.replaceChildren(`Close ${NAME}? `, span("closing-costs", costs(lost)));  // the question first
  const lines = lost.slice(0, NAMED).map((it) => line(span("closing-name", it.name), " ",  // read with a space between
    span(it.orange ? "closing-words orange" : "closing-words", it.words)));
  if (more > 0) lines.push(line(span("closing-words", `and ${more} more`)));  // dim
  parts.rows.replaceChildren(...lines);                              // whole
}

/**
 * What closing costs, and how many: the session that leads the others is not counted among those that stop.
 * @param {{leads: ?boolean}[]} lost at least one
 * @returns {string} «2 sessions stop and 1 stops leading», one half alone where the other has nobody
 */
function costs(lost) {
  const stop = lost.filter((it) => !it.leads).length;                // they end with the app
  const ends = `${stop} ${stop === 1 ? "session stops" : "sessions stop"}`;
  if (stop === lost.length) return ends;                             // nobody leads
  return stop ? `${ends} and 1 stops leading` : "1 session stops leading";  // one leads at a time
}

/**
 * One line of the box.
 * @param {...(HTMLElement|string)} cells left to right
 * @returns {HTMLElement} the line
 */
function line(...cells) {
  const el = document.createElement("div");                          // one row of text
  el.className = "closing-row";                                      // closing.css
  write(el, { role: "listitem" });                                   // one of the list
  el.append(...cells);                                               // in order
  return el;                                                         // placed by the caller
}

/**
 * A key: while the box stands nothing else in the page hears one.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!s.open) return;                                               // the page's keys as always
  event.stopImmediatePropagation();                                  // no session, no panel, no key map
  if (event.ctrlKey || event.altKey || event.metaKey) return;        // the window's own chords, and the system's
  event.preventDefault();                                            // nothing typed, nothing scrolled
  if (event.key === "Escape") return finish("stay");                 // as the first button
  if (PRESSES.includes(event.key)) return finish(BUTTONS[s.at][0]);  // the one that has the focus
  const to = event.key === "Tab" ? 1 - s.at : STEPS[event.key];      // Tab goes round
  if (to !== undefined) parts.buttons[to].focus({ preventScroll: true });  // `light` follows the focus
}

/**
 * Every press: while the box stands one in it is its own; one anywhere else is consumed whole and keeps the window open.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") s.swallow = s.open && !parts.box.contains(event.target);  // a new press
  if (!s.swallow) return;                                            // the box's own, or nobody asks
  event.preventDefault();                                            // no focus moved, no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
  finish("stay");                                                    // once
}
