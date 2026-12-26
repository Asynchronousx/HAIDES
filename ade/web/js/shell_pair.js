// The shell drawer's head: one line under its top edge, drawn while a shell runs. One cell over each shell's place, in
// the order the places are drawn (`state.shell.slots`, left to right), with that shell's «✕» (`x`) at the
// cell's right end; the «+» (`plus`) at the head's right end while one shell runs (`state.shell.add_words`), which opens a second beside it
// (`open-shell`). A «✕» is pressed twice: its first press arms it (its words, `state.shell.end_armed`, drawn in its
// cell, in the warning's role) and nothing ends; its second within the app's two-press time (`js/twice`'s five
// seconds) sends `end-shell` for that place, which ends that shell as the app's own end does. The time, a key (Esc
// then does nothing else), a press anywhere but on that «✕», another session selected or that shell's end cancel the
// armed press. A press on a control never takes the focus from the shell typed in. Every word comes from the state.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { refused, say } from "./keymenu.js";                         // a refusal, said on the message line
import { control, icon, span } from "./look.js";                     // the small control, an icon, a span
import { getState, subscribe } from "./store.js";                    // the last push: the selection
import { tell } from "./told.js";                                    // the line a screen reader hears
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const SLOTS = [0, 1];                                                // the drawer's two places
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock", "OS"]);  // no key
const h = { head: null, cells: [], plus: null, part: null, focused: null };  // the head, its parts, the last part
let armed = null;                                                    // {slot, selected, timer}: a «✕» pressed once

/**
 * Build the head at the end of the drawer, once: a cell for each place, the «+», and what cancels an armed «✕».
 * @param {HTMLElement} el `#shell`
 * @param {function(number): void} focused asks the drawer to put the focus in the shell that has the keys once at
 *   least that many shells are drawn (after the «+»: one more than now)
 */
export function mount(el, focused) {
  h.focused = focused;                                               // the drawer's own focus rule
  h.head = document.createElement("div");                            // one line
  h.head.className = "shell-head";                                   // shell.css
  h.cells = SLOTS.map(cell);                                         // one per place
  h.plus = control(icon("plus"), "", plus);                          // a `.ctl` (style.css), its words drawn later
  h.plus.classList.add("shell-plus");                                // named for the sheet and the checks
  h.plus.addEventListener("mousedown", (ev) => ev.preventDefault()); // the focus stays where it was
  h.head.append(...h.cells.map((c) => c.el), h.plus);                // the cells, then the «+» at the right end
  el.append(h.head);                                                 // under the edge
  watchArmed();                                                      // the time, a key, a press, the selection
}

/**
 * One place's cell: the armed words, then its «✕».
 * @param {number} slot the place
 * @returns {{slot: number, el: HTMLElement, words: HTMLElement, end: HTMLElement}} the cell and its parts
 */
function cell(slot) {
  const el = document.createElement("div");                          // over the place's widget
  el.className = "shell-cell";                                       // shell.css
  el.dataset.slot = String(slot);                                    // for the checks
  const words = span("shell-armed");                                 // the armed press's words
  const end = control(icon("x"), "", () => pressEnd(slot));          // a `.ctl` holding the «✕», `x`
  end.classList.add("shell-end");                                    // named for the sheet and the checks
  end.addEventListener("mousedown", (ev) => ev.preventDefault());    // the focus stays in the shell
  el.append(words, end);                                             // the words left of the «✕»
  return { slot, el, words, end };                                   // kept for each draw
}

/**
 * Draw the pushed part; called by `js/shell` at every push. Nothing is decided here.
 * @param {object} part `state.shell`
 */
export function render(part) {
  h.part = part;                                                     // for the presses
  h.head.hidden = !part.running;                                     // no shell, no head
  if (armed && !(part.slots || []).includes(armed.slot)) disarm();   // its shell ended meanwhile
  draw();                                                            // the cells, the «+»
}

/**
 * Draw the cells in the pushed order, each «✕» armed or not, and the «+» when it is pushed.
 */
function draw() {
  const part = h.part, slots = (part && part.slots) || [];           // the places, in order
  if (!part) return;                                                 // no state yet
  for (const c of h.cells) {                                         // each place
    const at = slots.indexOf(c.slot), on = armed !== null && armed.slot === c.slot;  // where; pressed once
    c.el.hidden = at < 0;                                            // no shell there
    c.el.style.order = String(Math.max(at, 0));                      // left to right as pushed
    c.el.classList.toggle("shell-right", at > 0);                    // the rule at its left (shell.css)
    c.words.textContent = on ? part.end_armed || "" : "";            // what the armed press says
    c.words.hidden = !on;                                            // only while armed
    c.end.classList.toggle("armed", on);                             // the warning's role (shell.css)
    named(c.end, (on ? part.end_armed : part.end_words) || "");      // its hint and name
  }
  h.plus.hidden = !part.add_words;                                   // beside one shell only
  named(h.plus, part.add_words || "");                               // its hint and name
}

/**
 * A control's hint and accessible name.
 * @param {HTMLElement} el the control
 * @param {string} words what it says
 */
function named(el, words) {
  if (el.title !== words) el.title = words;                          // when it changed
  write(el, { "aria-label": words });                                // the same, once
}

/**
 * A press on the «+»: `open-shell`; once the second shell is drawn the focus goes into it. A refusal is said.
 */
function plus() {
  const now = ((h.part && h.part.slots) || []).length;               // the shells drawn now
  sendCommand("open-shell").then((answer) => {                       // opened beside, or refused in words
    if (!answer.ok) return say(refused("shell", answer.error));      // said
    h.focused(now + 1);                                              // into the new one once drawn
  });
}

/**
 * A press on a place's «✕»: the second within the time on the same place sends `end-shell`; any other arms it.
 * @param {number} slot the place
 */
function pressEnd(slot) {
  if (armed && armed.slot === slot) {                                // its second press
    disarm();                                                        // spent
    sendCommand("end-shell", { slot }).then((answer) => {            // that shell ends
      if (!answer.ok) say(refused("shell", answer.error));           // said
    });
    return;                                                          // sent once
  }
  disarm();                                                          // another place's first press goes
  const state = getState();                                          // the selection now
  armed = { slot, selected: state ? state.view.selected : null, timer: setTimeout(disarm, WAIT_MS) };  // five seconds
  draw();                                                            // its words drawn
  if (h.part) tell(h.part.end_armed || "");                          // and heard
}

/**
 * Forget the armed press, if any.
 */
function disarm() {
  if (!armed) return;                                                // nothing armed
  clearTimeout(armed.timer);                                         // its time too
  armed = null;                                                      // forgotten
  draw();                                                            // the cell as before
}

/**
 * What cancels an armed press besides the time and its shell's end: another session selected, a key (Esc then does
 * nothing else), a press anywhere but on that «✕».
 */
function watchArmed() {
  subscribe((state) => { if (armed && state.view.selected !== armed.selected) disarm(); });  // the selection moved
  document.addEventListener("keydown", (event) => {                  // a key, wherever the focus is
    if (!armed || MODIFIERS.has(event.key)) return;                  // nothing armed, or no key at all
    disarm();                                                        // cancelled
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); }  // Esc does nothing else
  }, true);                                                          // capture: before the shell's widget
  document.addEventListener("pointerdown", (event) => {              // a press anywhere
    const on = event.target instanceof Element ? event.target.closest(".shell-end") : null;  // on a «✕»
    if (armed && on !== h.cells[armed.slot].end) disarm();           // elsewhere
  }, true);                                                          // capture: before the control's click
}
