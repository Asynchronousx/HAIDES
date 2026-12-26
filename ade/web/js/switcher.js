// The session switcher: a small box in the middle of the area where the session is drawn, to choose a session while
// the list is not shown (↑ ↓ there, `js/keys`), from anywhere by `page:switch`'s chord, and from the start card's
// «Choose a session» (`js/card_empty`). No title, no field, no hint: the sessions of `state.rows` in the list's order
// with the list's signs, each drawn as a list row's two lines by the list's own rule (`js/row_words`), with no counts
// and no edit control; the agent view's place, when there is one, first, as its row (`js/view_row`'s `entry`: its fixed
// second line). A rest of the pointer brings an entry's facts, as a row's (`js/row_box`). At most eight entries high,
// then `js/scroll`'s list and its `… n more`. The mark's look is the sheet's and `js/switch_look`'s.
// The mark is the entry the keys choose; it starts after the entry where the person is (↓, the chord, the card's
// line) or before it (↑), on the first or the last with none, and goes round: the step after the last entry is the
// first, the one before the first is the last. Moving it sends nothing. The entry where the person is (the selected
// session, or the agent view's while it runs) keeps a selected row's strong name, so that the two are told apart.
// While the box is open it holds the focus (no line of the page is lit then, `js/keys_here`) and every key, before
// the page's other listeners: ↑ ↓ move the mark, the switch's chord moves it down and with Shift up, ↵ chooses, Esc
// closes with nothing sent and gives the focus back; another chord of `state.window_keys` closes the box (the focus
// back) and goes on as anywhere; every other key does nothing. A press on an entry chooses it; a press anywhere else
// closes the box and is swallowed whole. Choosing is a press on that row, the owner's (`pick`, handed at the mount:
// `js/keys`' `openRow`; the agent view's `press`): the box closes without giving the focus back, the keys going to
// the terminal once it is live. A push while open redraws the entries, the mark kept on its entry by key or on the
// nearest place; with no entry left the box closes. The box does not open with no entry, nor in the edit mode (the
// mode keeps its keys). Opening closes the strip's list and the account's menu.
// A screen reader hears the marked entry, in the list's own words, with its place among all of them (`js/aria`).
import * as account from "./account_box.js";                        // the account's menu, closed first
import { listed, mute, point, write } from "./aria.js";              // what a reader is told
import * as edit from "./edit.js";                                   // the edit mode keeps its keys
import { backTo } from "./keys_here.js";                            // the focus given back
import { span } from "./look.js";                                    // the look's small builders
import { viewOf } from "./pane_views.js";                            // a view in the pane: the agent view's lit
import { raised } from "./row_apart.js";                             // a session in a window of its own
import { beforeDot, put } from "./row_marks.js";                     // the marks before its dot; the sign of its CLI
import * as rowLine from "./row_line.js";                            // its second line, the state under its dot
import { drawn } from "./row_words.js";                              // a row's words and marks, the list's rule
import { makeList } from "./scroll.js";                              // no native scroll bar, `… n more`
import * as stripMore from "./strip_more.js";                        // the strip's list, closed first
import { getState } from "./store.js";                               // the last push
import * as look from "./switch_look.js";                            // the loose end of the marked entry's ground
import * as viewRow from "./view_row.js";                            // the agent view's entry and its press

const SWITCH = "page:switch";                                        // the switch's value in the key map
const parts = { box: null, list: null, pick: null, chordOf: null };  // built once; handed at the mount
const els = new Map();                                               // an entry's key → its element, while listed
const s = { open: false, keys: [], mark: -1, back: null, down: null, swallow: false, pressed: null };  // the box now

/**
 * Build the box once, hidden, in `#app`; hold the keys and the presses while it is open.
 * @param {HTMLElement} app `#app`, whose child it is (`js/keys_here` finds it there)
 * @param {function(string): void} pick a session row's press (`js/keys`' `openRow`)
 * @param {function(KeyboardEvent): (string|null)} chordOf the key map's name for a key (`js/keys`' `chordOf`)
 */
export function mount(app, pick, chordOf) {
  Object.assign(parts, { pick, chordOf });                           // the owners' own
  parts.box = document.createElement("div");                         // the box
  parts.box.className = "switcher";                                  // switcher.css
  parts.box.tabIndex = -1;                                           // takes the focus while open
  parts.box.hidden = true;                                           // until opened
  parts.box.setAttribute("role", "listbox");                         // read as a list to choose from
  parts.box.setAttribute("aria-label", "Choose a session");          // its accessible name
  const body = document.createElement("div");                        // the entries and their `… n more`
  body.className = "switcher-rows";                                  // at most eight entries high
  parts.box.append(body);                                            // in the box
  app.append(parts.box);                                             // over the page
  parts.list = makeList(body);                                       // scrolls by the wheel
  parts.box.addEventListener("pointerdown", (ev) => { s.pressed = ev.button === 0 ? keyAt(ev) : null; });
  parts.box.addEventListener("pointerup", (ev) => {                  // the same entry under it: a press
    const key = ev.button === 0 ? keyAt(ev) : null;                  // by key, whatever was redrawn
    if (key !== null && key === s.pressed) choose(key);              // chosen, wherever the mark is
    s.pressed = null;                                                // used
  });
  window.addEventListener("keydown", onKey, true);                   // before the page's own listeners
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup", "click"]) {
    window.addEventListener(kind, onPointer, true);                  // a press elsewhere, consumed whole
  }
}

/**
 * Open the box with the mark one step from the entry where the person is (`delta` 1 after, -1 before; with none, the
 * first or the last); open already, the mark moves. Refused with no entry and in the edit mode.
 * @param {number} delta 1 or -1
 * @returns {boolean} open now
 */
export function open(delta) {
  const state = getState();                                          // the last push
  if (!state || edit.isOn()) return false;                           // nothing drawn yet; the mode keeps its keys
  if (s.open) return (moveMark(delta), true);                        // open already: the mark moves
  const entries = entriesOf(state);                                  // what it would list
  if (!entries.length) return false;                                 // nothing to choose
  stripMore.close(); account.close(true);                            // the other boxes closed, their focus back
  s.back = s.down || document.activeElement;                         // where the focus was before
  const at = entries.findIndex((e) => e.key === hereOf(state));      // where the person is, or -1
  s.mark = at < 0 ? (delta > 0 ? 0 : entries.length - 1) : round(at + delta, entries.length);  // one step from it
  s.open = true;                                                     // from now on
  parts.box.hidden = false;                                          // shown before its list is laid out
  draw(state, entries);                                              // the entries, the mark in view
  parts.box.focus({ preventScroll: true });                          // the keys here: no other line is lit
  return true;                                                       // opened
}

/**
 * A push while open: the entries redrawn, the mark on its entry by key, or on the nearest place when it went; with no
 * entry left the box closes and gives the focus back.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!s.open) return;                                               // nothing drawn while closed
  const entries = entriesOf(state);                                  // as pushed now
  if (!entries.length) return close(true);                           // nothing left to choose
  const at = entries.findIndex((e) => e.key === s.keys[s.mark]);     // the marked entry, still listed?
  s.mark = at >= 0 ? at : clamp(s.mark, entries.length);             // kept, or the nearest place
  draw(state, entries);                                              // patched in place
}

/**
 * The entries the box lists: the agent view's place first when there is one, then every pushed row in the list's
 * order (the filter's line does not narrow them).
 * @param {object} state `model/state.State`
 * @returns {{key: string, agents?: object, row?: object}[]} in order
 */
function entriesOf(state) {
  const rows = state.rows.map((row) => ({ key: row.key, row }));     // every session, as listed
  return state.view.agents ? [{ key: viewRow.KEY, agents: state.view.agents }, ...rows] : rows;  // the view first
}

/**
 * The entry where the person is: the agent view's while the pane runs it, none while another view does, else the
 * selected session when it is listed (a selection that names no row counts as none, as the arrows count it).
 * @param {object} state `model/state.State`
 * @returns {string|null} its key
 */
function hereOf(state) {
  const view = viewOf(state);                                        // a view in the pane, or null
  if (view) return view === "agents" && state.view.agents ? viewRow.KEY : null;  // the view's own entry, or none
  const key = state.view.selected;                                   // the selected session
  return state.rows.some((r) => r.key === key) ? key : null;         // listed, or none
}

/**
 * A place within `n` entries.
 * @param {number} i the wanted place
 * @param {number} n how many entries
 * @returns {number} between 0 and n - 1
 */
function clamp(i, n) {
  return Math.max(0, Math.min(n - 1, i));                            // the nearest one
}

/**
 * A place a step may lead to, the list taken as a ring.
 * @param {number} i the wanted place, one step past an end at most
 * @param {number} n how many entries (one at least)
 * @returns {number} between 0 and n - 1: the first after the last, the last before the first
 */
function round(i, n) {
  return (i + n) % n;                                                // past an end: the other one
}

/**
 * The entries drawn, each kept by its key and patched, the mark's and the person's classes set, the mark in view.
 * @param {object} state `model/state.State`
 * @param {object[]} entries `entriesOf(state)`
 */
function draw(state, entries) {
  const here = hereOf(state);                                        // where the person is
  s.keys = entries.map((e) => e.key);                                // by place
  const shown = entries.map((e, i) => {                              // each as the list draws it
    const v = e.row ? drawn(e.row, false, "") : null;             // a session's plain values, never selected
    return classed(v ? sessionEl(v) : agentsEl(e.agents), v ? v.cls : "row", i === s.mark, e.key === here);
  });
  for (const key of [...els.keys()]) if (!s.keys.includes(key)) els.delete(key);  // entries gone
  listed(shown, "marked");                                           // the marked one is the one ↵ chooses
  point(parts.box, shown[s.mark]);                                   // and the one the keys are on
  parts.list.setRows(shown);                                         // placed without taking a kept one out
  look.mark(shown[s.mark]);                                          // its ground, in the same frame
  parts.list.reveal(s.mark);                                         // the mark wholly in view
}

/**
 * An entry's classes: the row's own (never `selected`), the mark's, and the one where the person is.
 * @param {HTMLElement} el the entry
 * @param {string} cls the row's classes (`row`, `still`)
 * @param {boolean} marked the mark stands on it
 * @param {boolean} here the person is there
 * @returns {HTMLElement} the same element
 */
function classed(el, cls, marked, here) {
  const want = `${cls} switch-entry${marked ? " marked" : ""}${here ? " here" : ""}`;  // switcher.css
  if (el.className !== want) el.className = want;                    // only when it changed
  return el;                                                         // placed by the list
}

/**
 * A session's entry, kept by its key and patched where it changed: line 1 the name, the sign of one in its
 * own window, the dot; line 2 the
 * folder, the words and how long it has waited.
 * @param {object} v the row's plain values (`row_words.drawn`)
 * @returns {HTMLElement} the entry
 */
function sessionEl(v) {
  let el = els.get(v.key);                                           // kept since the last draw
  if (!el) {                                                         // a new entry
    el = document.createElement("div");                              // two lines
    el.dataset.key = v.key;                                          // read by the listener and the checks
    el.append(line(span("name"), ...beforeDot(false), mute(span("dot"))), line(rowLine.made()));  // no counts, no edit
                                                                     // control
    els.set(v.key, el);                                              // kept
  }
  const name = el.firstChild.firstElementChild, dot = el.firstChild.querySelector(":scope > .dot");  // line 1
  put(el, v.cli);                                                    // its CLI's sign, before both lines
  set(name, "textContent", v.name);                                  // as the list
  write(el, { "aria-label": v.said, "aria-description": v.more });   // heard as the list's row
  set(dot, "className", v.dotCls); set(dot, "textContent", v.dot);   // its tone, its glyph
  rowLine.write(el.lastChild.firstChild, v);                         // line 2, as the list's
  return el;                                                         // classed by the caller
}

/**
 * The agent view's entry, built by `js/view_row` and built again only when its folder (its name's end) changed.
 * @param {{where: string}} agents `state.view.agents`
 * @returns {HTMLElement} the entry
 */
function agentsEl(agents) {
  const kept = els.get(viewRow.KEY);                                 // since the last draw
  if (kept && kept.dataset.where === agents.where) return kept;      // the same folder
  const el = viewRow.entry(agents);                                  // as its row draws it
  el.dataset.where = agents.where;                                   // what it was built with
  els.set(viewRow.KEY, el);                                          // kept
  return el;                                                         // classed by the caller
}

/**
 * Move the mark by `delta`, round the ends; nothing is sent.
 * @param {number} delta -1 up, +1 down
 */
function moveMark(delta) {
  const next = round(s.mark + delta, s.keys.length);                 // past an end: the other one
  if (next === s.mark) return;                                       // the only entry: it stays
  s.mark = next;                                                     // moved
  draw(getState(), entriesOf(getState()));                           // the classes, the mark in view
}

/**
 * Close the box, by a key, a press, or another box that takes its place (`js/closing`). `back`: the focus goes back
 * where it was before it opened; else it leaves the box for the page (a choice: the row's press decides where the keys
 * go next).
 * @param {boolean} back give the focus back
 */
export function close(back) {
  if (!s.open) return;                                               // closed already
  s.open = false;                                                    // from now on
  const was = s.back;                                                // the focus before
  s.back = null;                                                     // used
  if (parts.box.contains(document.activeElement)) document.activeElement.blur();  // out of the box
  parts.box.hidden = true;                                           // gone
  if (back) backTo(was);                                             // or the pane, when a loader had it
}

/**
 * An entry chosen: the box closes without giving the focus back, then the row's press (the agent view's own); one in a
 * window of its own has that window brought to the front.
 * @param {string} key the entry's key
 */
function choose(key) {
  if (key === undefined) return;                                     // no entry
  close(false);                                                      // the keys on the page meanwhile
  if (key === viewRow.KEY) return viewRow.press();                   // the view in the pane, the keys to it
  if (raised(key)) return;                                           // where it is shown
  parts.pick(key);                                                   // a press on its row: `select … now`
}

/**
 * A key: while the box is open every key is held here. Closed, the focus a press had before it is forgotten.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!s.open) { s.down = null; return; }                            // the page's keys as always
  const state = getState();                                          // the chords as pushed
  const chord = parts.chordOf(event);                                // the key map's name for it
  const value = chord && state.window_keys.includes(chord) ? state.keys[chord] : undefined;  // a window chord's
  if (value && value !== SWITCH) return close(true);                 // closed; it acts as anywhere
  event.preventDefault();                                            // nothing typed, nothing scrolled
  event.stopImmediatePropagation();                                  // no session, no panel, no key map
  if (value === SWITCH || chord === "down") return moveMark(1);      // down one entry
  if (chord === "up" || isBack(state, chord)) return moveMark(-1);   // up one entry
  if (chord === "enter") return choose(s.keys[s.mark]);              // the marked entry pressed
  if (chord === "esc") close(true);                                  // nothing sent, the focus back
}

/**
 * Whether a chord is the switch's with Shift held: a step back.
 * @param {object} state `model/state.State`
 * @param {string|null} chord the key map's name for the key
 * @returns {boolean} true: up one entry
 */
function isBack(state, chord) {
  return Boolean(chord) && chord.includes("shift+") && state.keys[chord.replace("shift+", "")] === SWITCH;  // as pushed
}

/**
 * Every press: where the focus was before it (the place the box gives it back to, when the press opens it). While
 * the box is open a press in it is its own; a press anywhere else is consumed whole and closes it.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") {                                // a new press
    s.down = document.activeElement;                                 // before the press moves the focus
    s.swallow = s.open && !parts.box.contains(event.target);         // elsewhere, while open
  }
  if (!s.swallow) return;                                            // a press of the box, or none
  close(true);                                                       // the box goes, the focus back
  event.preventDefault();                                            // no focus moved, no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}

/**
 * The entry's key under the pointer, or null outside every entry.
 * @param {PointerEvent} ev the press or its release
 * @returns {string|null} its key
 */
function keyAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const el = hit && hit.closest(".switcher .switch-entry");          // its entry
  return el ? el.dataset.key : null;                                 // by key
}

/**
 * One line of an entry: its cells side by side, as a list row's.
 * @param {...HTMLElement} cells left to right
 * @returns {HTMLElement} the line
 */
function line(...cells) {
  const el = document.createElement("div");                          // a line
  el.className = "line";                                             // one row of text
  el.append(...cells);                                               // in order
  return el;                                                         // placed by the caller
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element or a text node
 * @param {string} name the property
 * @param {*} value its value
 */
function set(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}
