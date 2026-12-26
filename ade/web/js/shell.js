// The shell drawer `#shell`: the person's own shells of the selected session, under the shown tab's content, one over
// the drawer's width or two side by side (`state.shell.slots`, left to right). Each place has a widget of its own (the
// vendored xterm keeping `state.shell.scrollback` lines, the fit addon, the GPU when the browser gives it, the palette
// and the font the terminal is handed), made by `js/shell_widget`, and a socket of its own (`api.openShell` for the first,
// `api.openShellSlot` for the second); the drawer's words where no shell runs (a press or ↵ on them starts one); the
// grip at the middle of its top edge; and the head above the widgets, `js/shell_pair`'s (the «+», each shell's «✕»).
// It imports nothing of `js/terminal`. A widget, its socket, its tail and its paste are `js/shell_widget`'s, shared with
// the Shell tab. A key, a press or a wheel turn in a widget is reported on that place's socket before its bytes: the
// page that does it owns that shell's size, and the backend gives that place the keys of the pair. Drawn while the
// view's `shell` is true and a session is selected; `shell.css` hides it under a panel and with a file in the centre's
// place. `toggle` is the chord's and the control's: the focus moves in this page only, after the command's answer:
// into the shell that has the keys once drawn, or back to the session's terminal.
import { openShell, openShellSlot, sendCommand } from "./api.js";    // the two places' sockets; `shell`
import { write } from "./aria.js";                                   // what a reader is told
import { refused, say } from "./keymenu.js";                         // a refusal or an end, said once
import * as pair from "./shell_pair.js";                             // the head: the «+» and each shell's «✕»
import { idle, keepLines, makeWidget, pressed, screen, theme } from "./shell_widget.js";  // one place's widget

const s = { el: null, words: null, panes: null, current: null };     // the drawer, its words, the widgets' row
const widgets = [];                                                  // place → its widget (`placeWidget`)
const last = { note: null, focus: false, min: 1 };                   // the note said; a focus asked, once at least
                                                                     // `min` shells are drawn

/**
 * Build the drawer inside its region, once: the grip, the head, the words, the two places' widgets and sockets.
 * @param {HTMLElement} el `#shell`
 */
export function mount(el) {
  s.el = el;                                                         // the region
  const grip = document.createElement("div");                        // the handle's visible part
  grip.className = "shell-grip";                                     // shell.css: a short bar at the edge's middle
  el.querySelector("#handle-shell").append(grip);                    // inside the drag's band (js/layout)
  s.words = document.createElement("div");                           // what the drawer says with no shell
  s.words.className = "shell-words";                                 // shell.css
  s.words.tabIndex = 0;                                              // ↵ on it starts one
  write(s.words, { role: "button" });                                // named by what it says (`render`)
  s.words.addEventListener("click", start);                          // a press starts one
  s.words.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); start(); } });
  s.panes = document.createElement("div");                           // the widgets, side by side
  s.panes.className = "shell-panes";                                 // shell.css
  const first = el.querySelector("#shell-term");                     // the first place's box (index.html)
  const second = document.createElement("div");                      // the second place's box
  s.panes.append(first, second);                                     // left to right as made; `order` draws them
  pair.mount(el, ask);                                               // the head, under the edge
  el.append(s.words, s.panes);                                       // under the head
  widgets.push(placeWidget(first, 0), placeWidget(second, 1));       // one widget and socket per place
  for (const kind of ["keydown", "pointerdown", "wheel"]) window.addEventListener(kind, press, true);  // reported first
}

/**
 * The widget of one place in its box (`js/shell_widget`), on that place's socket, its focus asked once its tail is
 * written, the drawer's words when its socket closes.
 * @param {HTMLElement} host the place's box
 * @param {number} slot the place, 0 or 1
 * @returns {object} the widget, with `slot`
 */
function placeWidget(host, slot) {
  const open = (handlers) => (slot === 0 ? openShell(handlers) : openShellSlot(slot, handlers));  // one per place
  const w = makeWidget(host, open, { onAcked: takeFocus, onOpen });   // its terminal, socket, paste, size
  w.slot = slot;                                                     // its place, for the drawn order
  return w;                                                          // the place's widget
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  s.current = state;                                                 // for a start and a toggle
  const part = state.shell, slots = part.slots || [];                // the backend's facts; the places, in order
  for (const w of widgets) keepLines(w, part.scrollback);            // both widgets keep the same history, in lines
  theme(state.settings);                                             // as the terminal's
  const inside = !s.el.hidden && s.el.contains(document.activeElement);  // the keys were the drawer's
  const typing = widgets.find((w) => !w.host.hidden && w.host.contains(document.activeElement));  // in a shell
  s.el.hidden = !(state.view.shell && state.view.selected);          // the drawer: shown, for a session
  if (inside && s.el.hidden) document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // a shell
  // that ended, a drawer hidden from elsewhere: the keys go back to the session, never to the list's key map
  for (const w of widgets) place(w, slots.indexOf(w.slot));          // each widget at its place, or hidden
  s.panes.hidden = !part.running;                                    // the widgets, beside a shell
  s.words.hidden = part.running;                                     // the words, where none runs
  idle(s.words, part);                                               // the last note, and what to do
  if (part.note !== last.note) { last.note = part.note; if (part.note) say(part.note); }  // said once
  pair.render(part);                                                 // the head: «+», each «✕»
  height(state);                                                     // the height kept, or the rule
  if (typing && typing.host.hidden && part.running && !s.el.hidden) return ask(1);  // its shell ended: the other
  takeFocus();                                                       // asked by this page, once the shell is drawn
}

/**
 * Ask for the focus in the shell that has the keys, once at least `min` shells are drawn with its tail written.
 * @param {number} min how many shells must be drawn first (after the «+»: two)
 */
function ask(min) {
  last.focus = true;                                                 // asked
  last.min = min;                                                    // when
  takeFocus();                                                       // now, if it is drawn already
}

/**
 * Draw one widget at its index in the drawn order (left to right), or hide it when its place runs no shell.
 * @param {object} w a widget of `makeWidget`
 * @param {number} at its index in `state.shell.slots`, -1 when not there
 */
function place(w, at) {
  w.host.hidden = at < 0;                                            // no shell in this place
  w.host.style.order = String(Math.max(at, 0));                      // left to right as pushed
  w.host.classList.toggle("shell-right", at > 0);                    // the rule at its left (shell.css)
  write(w.host, { role: "group", "aria-label": `Shell ${at + 1}` }); // which of the two, to a reader
}

/**
 * Put the keyboard focus in the drawer: the widget of the shell that has the keys (`state.shell.focus`), else the
 * first drawn, else the drawer's words.
 */
export function focus() {
  const w = keyed();                                                 // the shell that has the keys, if any
  if (w) w.term.focus(); else s.words.focus();                       // where the keys go
}

/**
 * The widget of the shell that has the keys: the pushed focus's place, or the first drawn; null when none is drawn.
 * @returns {object|null} a widget of `makeWidget`
 */
function keyed() {
  const part = s.current && s.current.shell, slots = (part && part.slots) || [];  // the places drawn
  const slot = part && slots.includes(part.focus) ? part.focus : slots[0];  // the keys' place, or the first
  const w = widgets[slot];                                           // its widget
  return w && !w.host.hidden ? w : null;                             // only one drawn
}

/**
 * The chord's and the control's: the `shell` command; after its answer the focus goes into the drawer once it is
 * drawn, or back to the session's terminal when it was hidden. A refusal is said.
 */
export function toggle() {
  sendCommand("shell").then((answer) => {                            // shown or hidden, by the backend
    if (!answer.ok) return say(refused("shell", answer.error));      // said, nothing moves
    if (answer.result.shell) ask(1);                                 // into it once drawn
    else document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // back to the session
  });
}

/**
 * The focus into the drawer when this page asked for it (`toggle`, a start, the «+», a shell that ended beside the
 * one typed in) and the shell that has the keys is drawn with its tail written and acknowledged: a key typed earlier
 * would be dropped by the backend.
 */
function takeFocus() {
  const w = keyed(), drawn = ((s.current && s.current.shell.slots) || []).length;  // the keys' shell; how many
  if (!last.focus || s.el.hidden || !w || !w.tail.acked || drawn < last.min) return;  // not yet
  last.focus = false;                                                // once
  queueMicrotask(focus);                                             // after this draw
}

/**
 * The first place's screen as text, one line per row, for the browser harness.
 * @returns {string} the rows joined by line feeds
 */
export function screenText() {
  return slotScreen(0);                                              // the first place's widget
}

/**
 * One place's screen as text, one line per row, for the browser harness.
 * @param {number} slot the place, 0 or 1
 * @returns {string} the rows joined by line feeds
 */
export function slotScreen(slot) {
  return screen(widgets[slot]);                                      // its visible rows
}

/**
 * A press or ↵ on the drawer's words: the selected session's shell is started (the person's act).
 */
function start() {
  sendCommand("shell", { shown: true }).then((answer) => {           // started, or refused in words
    if (!answer.ok) return say(refused("shell", answer.error));      // said
    ask(1);                                                          // into the widget once drawn
  });
}

/**
 * A key, a pointer press or a wheel turn inside a widget (or on the words, the first place's): reported on that
 * place's socket before its bytes (the owner of that shell's size). One in the head reports nothing.
 * @param {Event} ev the event
 */
function press(ev) {
  if (!s.el.contains(ev.target)) return;                             // elsewhere: the terminal's, or nobody's
  const w = widgets.find((x) => x.host.contains(ev.target)) || (s.words.contains(ev.target) ? widgets[0] : null);
  if (!w) return;                                                    // the head or the edge: no shell's input
  pressed(w);                                                        // this page takes the size with it
}

/**
 * A socket opened, the first time or again (after a close it opens by itself, `js/api`; the page says that once, for
 * every socket, `js/main`): the drawer's words and its panes drawn from the state again.
 */
function onOpen() {
  if (s.current) render(s.current);                                  // as the state says
}

/**
 * The drawer's height: the kept one (`view.widths.shell`, in the 100 % scale) times the zoom, or 35 % of the pane;
 * at least six lines under the head, at most 70 % (shell.css applies the bounds).
 * @param {object} state `model/state.State`
 */
function height(state) {
  if (document.documentElement.classList.contains("dragging-rows")) return;  // a drag draws its own (js/layout)
  const kept = state.view.widths.shell, zoom = Number(state.settings.vars["--zoom"]) || 1;  // px; the factor
  if (kept === null || kept === undefined) s.el.style.removeProperty("--shell-height");  // the sheet's rule
  else s.el.style.setProperty("--shell-height", `${Math.round(kept * zoom)}px`);  // the person's height
}
