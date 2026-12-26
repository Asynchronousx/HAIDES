// The Shell tab `#shell-tab`: the selected session's own shell over the pane's whole height, the third tab beside
// Session and Diff, apart from the drawer's shells. One widget (`js/shell_widget`) on the tab's own socket
// (`api.openShellTab`), drawn while `state.shell_tab.running`; else its session's last note and under it the
// tab's words, on which ↵ or a press starts one (`tab` with `shell`, which only a page's act sends: the `tab` key never
// starts a shell). A click on «Shell» in the line starts one too (`js/topline`, then `ask`). `js/layout` shows and
// hides this region with the tab; this module draws inside it. A key, a press or a wheel turn in the widget is reported
// on its socket before its bytes (`pressed`: the page then owns the shell's size). The focus goes into the widget once
// its tail is written and acknowledged, when this page asked for it (`ask`); a tab hidden with the focus inside gives
// the keys to the session's terminal on the Session tab, else to the list; a shell that ended with the focus inside
// gives them to the words, so that ↵ starts another. A note is said once in the key menu's line.
import { openShellTab } from "./api.js";                             // the tab's socket
import { write } from "./aria.js";                                   // what a reader is told
import { refused, say } from "./keymenu.js";                         // a refusal or an end, said once
import * as panels from "./panels.js";                               // `tab`, closing an open panel first
import { idle, keepLines, makeWidget, pressed, screen, theme } from "./shell_widget.js";  // the widget

const t = { el: null, words: null, box: null, w: null, current: null, note: null, asked: false };  // the tab's parts

/**
 * Build the tab inside its region, once: the words, the widget's box, the widget and its socket.
 * @param {HTMLElement} el `#shell-tab`
 */
export function mount(el) {
  t.el = el;                                                         // the region
  t.words = document.createElement("div");                           // what the tab says with no shell
  t.words.className = "tab-words";                                   // shell.css: the drawer's words' look
  t.words.tabIndex = 0;                                              // ↵ on it starts one
  write(t.words, { role: "button" });                                // named by what it says (`render`)
  t.words.addEventListener("click", start);                          // a press starts one
  t.words.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); start(); } });
  t.box = document.createElement("div");                             // the widget's box
  t.box.hidden = true;                                               // until a shell runs
  el.append(t.words, t.box);                                         // the words, then the widget
  t.w = makeWidget(t.box, openShellTab, { onAcked: takeFocus, onOpen });  // its terminal, socket, paste, size
  for (const kind of ["keydown", "pointerdown", "wheel"]) window.addEventListener(kind, press, true);  // reported first
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  t.current = state;                                                 // for a start and the focus
  const inside = t.el.contains(document.activeElement);              // read first: the keys were the tab's
  const waited = document.activeElement === t.words;                 // and on its words, which a shell takes away
  const part = state.shell_tab || null;                              // absent until the backend pushed it
  if (part) keepLines(t.w, part.scrollback);                         // its history, in lines
  theme(state.settings);                                             // as the terminal's
  const running = !!(part && part.running);                          // a shell for the selected session
  t.box.hidden = !running;                                           // the widget, while one runs
  t.words.hidden = running || !part;                                 // the words, where none runs
  idle(t.words, part);                                               // the last note, and what to do
  if (part && part.note !== t.note) { t.note = part.note; if (part.note) say(part.note); }  // said once
  if (inside && t.el.hidden) {                                       // the tab left with the keys in it
    document.dispatchEvent(new CustomEvent("ade:focus", { detail: state.view.tab === "session" ? "terminal" : "list" }));
  } else if (inside && !running) {                                   // its shell ended under the keys
    queueMicrotask(() => t.words.focus());                           // ↵ starts another
  } else if (waited && running) t.asked = true;                      // it runs now: the keys go on to it, never lost
  takeFocus();                                                       // asked by this page, once the shell is drawn
}

/**
 * Put the keyboard focus in the tab: the widget while a shell runs, else the words.
 */
export function focus() {
  if (!t.box.hidden) t.w.term.focus(); else t.words.focus();         // where the keys go
}

/**
 * Ask for the focus in the widget once its shell is drawn with its tail written (a click on «Shell», a start).
 */
export function ask() {
  t.asked = true;                                                    // asked
  takeFocus();                                                       // now, if it is drawn already
}

/**
 * The widget's screen as text, one line per row, for the browser harness.
 * @returns {string} the rows joined by line feeds
 */
export function screenText() {
  return screen(t.w);                                                // its visible rows
}

/**
 * The focus into the widget when this page asked for it and its shell is drawn with its tail written and
 * acknowledged: a key typed earlier would be dropped by the backend.
 */
function takeFocus() {
  const part = t.current && t.current.shell_tab;                     // as last pushed
  if (!t.asked || t.el.hidden || !part || !part.running || !t.w.tail.acked) return;  // not yet
  t.asked = false;                                                   // once
  queueMicrotask(focus);                                             // after this draw
}

/**
 * ↵ or a press on the tab's words: the Shell tab asked for by the person, which starts its shell; the focus into it
 * once drawn. A refusal is said.
 */
function start() {
  panels.tab({ tab: "shell" }).then((answer) => {                    // shown, and its shell started or refused
    if (!answer.ok) return say(refused("tab", answer.error));        // said
    ask();                                                           // into the widget once drawn
  });
}

/**
 * A key, a pointer press or a wheel turn inside the widget: reported on the tab's socket before its bytes (the owner
 * of the shell's size); without it the widget sends no byte.
 * @param {Event} ev the event
 */
function press(ev) {
  if (t.box.contains(ev.target)) pressed(t.w);                       // this page takes the size with it
}

/**
 * The tab's socket opened, the first time or again (after a close it opens by itself, `js/api`; the page says that
 * once, for every socket, `js/main`): the tab's words and its box drawn from the state again.
 */
function onOpen() {
  if (t.current) render(t.current);                                  // as the state says
}
