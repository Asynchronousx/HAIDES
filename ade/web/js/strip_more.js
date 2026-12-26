// The list behind the strip's «… n more»: the subagents the strip's one
// line does not hold, opened above the strip, at most eight rows (`js/scroll.makeList` says `… n more` under them),
// each its words and its mark, drawn and pressed by key as the session list's rows are.
// While it is open the focus is in the list, out of the terminal: Esc closes it and reaches neither the session (Esc
// interrupts Claude Code) nor the key map's `page:back`; a plain key goes nowhere (no command, no byte); a chord with
// Ctrl or Alt closes it and goes on as anywhere else (zoom, the reserved chord). A click on an entry shows it and
// closes the list; a click anywhere else closes it and does nothing else. On closing, the focus goes back where it
// was. The page decides nothing here: which entries, their order and their marks are the backend's.
// A screen reader is given a box named by what it holds, its rows as buttons (no arrow moves over them).
import { marked } from "./aloud.js";                                 // a mark in a word
import { write } from "./aria.js";                                   // what a reader is told
import { drawMark, span } from "./look.js";                          // the look's small builders
import { place } from "./same.js";                                   // rows kept in the page
import { makeList } from "./scroll.js";                              // no native scroll bar

const parts = { box: null, list: null, pick: null, told: null };     // built once; a press on an entry; an opening
const rows = new Map();                                              // agent → its row, kept while listed
const state = { open: false, back: null, down: null, items: [], swallow: false, pressed: null };  // open; the focus

/**
 * Build the list inside the strip's region, once, hidden.
 * @param {HTMLElement} strip the strip's region (`#strip`), above which the list opens
 * @param {function(string): void} pick what a press on an entry does (`show-subagent`, the panels' rule)
 * @param {function(boolean): void} told called when the list opens or closes
 */
export function mount(strip, pick, told) {
  Object.assign(parts, { pick, told });                              // the strip's own
  parts.box = document.createElement("div");                         // the list's box
  parts.box.className = "strip-list";                                // above the strip (files.css)
  parts.box.tabIndex = -1;                                           // takes the focus while open
  write(parts.box, { role: "dialog", "aria-label": "More subagents" });  // what it holds
  parts.box.hidden = true;                                           // until «… n more» is pressed
  const body = document.createElement("div");                        // the rows and their `… n more`
  body.className = "strip-rows";                                     // at most eight rows high
  parts.box.append(body);                                            // in the box
  strip.append(parts.box);                                           // inside the strip's region
  parts.list = makeList(body);                                       // scrolls by the wheel
  parts.box.addEventListener("pointerdown", (ev) => { state.pressed = ev.button === 0 ? agentAt(ev) : null; });
  parts.box.addEventListener("pointerup", (ev) => {                  // the same entry under it: a press
    const agent = ev.button === 0 ? agentAt(ev) : null;              // by key, whatever was redrawn
    if (agent !== null && agent === state.pressed) choose(agent);    // shown, and the list closes
    state.pressed = null;                                            // used
  });
  window.addEventListener("keydown", onKey, true);                   // before the page's own listeners
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup", "click"]) {
    window.addEventListener(kind, onPointer, true);                  // a press elsewhere, consumed whole
  }
}

/**
 * The entries the line does not hold, as the strip measured them; drawn when the list is open, which closes when
 * none is left.
 * @param {{agent: string, words: string, mark: string, on: boolean}[]} items in the strip's order
 */
export function render(items) {
  state.items = items;                                               // kept for the next opening
  if (!state.open) return;                                           // nothing drawn while closed
  if (!items.length) return close();                                 // every entry fits now
  draw();                                                            // patched in place
}

/**
 * Open the list (or close it when open): the focus moves into it, out of the terminal.
 */
export function toggle() {
  if (state.open) return close();                                    // a second press closes
  if (!state.items.length) return;                                   // nothing behind it
  state.back = state.down || document.activeElement;                 // where the focus was before the press
  state.open = true;                                                 // from now on
  parts.box.hidden = false;                                          // above the strip
  draw();                                                            // its rows
  parts.box.focus({ preventScroll: true });                          // out of the terminal
  parts.told(true);                                                  // open, to a reader too
}

/**
 * Close the list; the focus goes back where it was when it opened.
 */
export function close() {
  if (!state.open) return;                                           // closed already
  state.open = false;                                                // from now on
  parts.box.hidden = true;                                           // gone
  parts.told(false);                                                 // and said so
  const back = state.back;                                           // the focus before
  state.back = null;                                                 // used
  if (back && back.isConnected && typeof back.focus === "function") back.focus({ preventScroll: true });
}

/**
 * The rows of the open list, each kept by its agent and patched only where it changed.
 */
function draw() {
  const kept = state.items.map(row);                                 // in the strip's order
  for (const key of [...rows.keys()]) if (!kept.includes(rows.get(key))) rows.delete(key);  // gone
  parts.list.setRows(kept);                                          // placed without taking a kept one out
}

/**
 * One row: the entry's words, then its mark; the shown one inverse. Kept by agent, patched where it changed.
 * @param {{agent: string, words: string, mark: string, on: boolean}} item the entry
 * @returns {HTMLElement} the row
 */
function row(item) {
  let el = rows.get(item.agent);                                     // kept since the last draw
  if (!el) {                                                         // a new one
    el = document.createElement("div");                              // one line
    write(el, { role: "button" });                                   // read as a button
    el.dataset.agent = item.agent;                                   // read by the listener and the harness
    el.append(span("words"), span("mark"));                          // the label; the mark
    rows.set(item.agent, el);                                        // kept
  }
  const cls = `strip-row${item.on ? " on" : ""}`;                    // inverse while shown
  if (el.className !== cls) el.className = cls;                      // when it changed
  write(el, { "aria-label": marked(item.words, item.mark), "aria-current": item.on ? true : null });  // as the strip's
  const [words, mark] = el.children;                                 // its two parts
  if (words.textContent !== item.words) words.textContent = item.words;  // the label
  drawMark(mark, item.mark);                                         // how it stands
  return el;                                                         // placed by the list
}

/**
 * The agent of the row under the pointer, or null outside every row.
 * @param {PointerEvent} ev the press or its release
 * @returns {string|null} its agent
 */
function agentAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const el = hit && hit.closest(".strip-list .strip-row");           // its row
  return el ? el.dataset.agent : null;                               // by key
}

/**
 * An entry pressed: shown (the strip's own `pick`), and the list closes.
 * @param {string} agent the subagent's id
 */
function choose(agent) {
  close();                                                           // the focus back first
  parts.pick(agent);                                                 // `show-subagent`
}

/**
 * A key while the list is open: Esc closes it, a plain key goes nowhere, a chord closes it and goes on.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!state.open) return void (state.down = null);                  // the page's keys as always; no press opens it now
  const chord = event.ctrlKey || event.altKey || event.metaKey;      // zoom, the reserved chord, the browser's
  if (chord) return close();                                         // closed; the chord acts as anywhere else
  event.preventDefault();                                            // nothing typed, nothing scrolled
  event.stopImmediatePropagation();                                  // no panel, no widget, no key map
  if (event.key === "Escape") close();                               // never the session's, never `page:back`
}

/**
 * Every press: where the focus was before it moved (the place the list gives it back to). While the list is open, a
 * press inside it is its own; a press anywhere else is consumed whole (down, up and click: nobody else hears it) and
 * the list closes, so that the press does nothing else.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") {                                // a new press
    state.down = document.activeElement;                             // before the press moves the focus
    state.swallow = state.open && !parts.box.contains(event.target); // elsewhere, while open
  }
  if (!state.swallow) return;                                        // a press of the list, or none
  close();                                                           // the list goes (the focus back)
  event.preventDefault();                                            // no focus moved, no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}
