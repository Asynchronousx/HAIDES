// The terminal widget in `#term`: xterm with `scrollback: 0` (or the lines a `reset` frame names, whose program the
// backend answers: `js/terminal_replies`), the fit addon, one write per animation
// frame, the pty told its size 120 ms after the last change, a zero-size container ignored. Its key handler keeps the
// reserved chord from the session and sends a line feed for Shift+Enter: the one rule of keys the page holds. It writes
// to its socket (`api.openTerminal`) only while its page owns the size, and clears itself on a `reset` frame (a pty
// closed or opened). The note beside it is the backend's, shown only beside a pty: where the pane shows none,
// `js/card` draws its card and the widget is not displayed; a click on the note does what
// `state.terminal.note_click` says, never what its words seem to say.
// Proven against real sessions: the key handler, the frame writes, the delayed size report and the screen read. A press
// anywhere in the page is reported before its bytes (a capture listener runs first), so this page owns the size by the time they arrive.
// The size it tells is always a grid it has just fitted: once after the join's frames of each open of its socket, at
// each report 120 ms after a change, when it becomes the owner and when its window is shown again; a host with no box
// tells nothing. A `size` frame (the size the pty holds, another page's echo) is obeyed and never answered: two pages
// that own nothing would answer each other for ever. A grid that was another one for an instant, for a bar that came
// and went, has lost what stood in the part cut off, and its size is no news to the program: `cut` says so beside it.
import { FitAddon } from "../vendor/addon-fit.mjs";                  // fits the grid to the container
import { Terminal } from "../vendor/xterm.mjs";                      // the widget, as the tarball ships it
import { openTerminal, sendCommand } from "./api.js";               // the terminal socket; `unfold`
import { again as attachAgain } from "./apart_out.js";              // in a session's own window
import { wire } from "./clipboard.js";                               // copy on select, paste on a right press
import { id as ownWindow } from "./own_window.js";                  // a session's own window, or null
import { useGpu } from "./gpu.js";                                   // drawn by the GPU when the browser gives WebGL2
import { chordOf } from "./keys.js";                                 // the key map's name for a key
import { linkHandler } from "./link_open.js";                        // a terminal's own links: Shift+click only
import { followConsole } from "./term_console.js";                   // how it follows a new grid, by the system
import { LINE_HEIGHT } from "./term_look.js";                        // a row's height, shared with the shells
import * as leave from "./login_leave.js";                           // the way out of a CLI's sign-in
import * as note from "./pane_note.js";                              // the line beside the widget
import { beside } from "./press_beside.js";                          // a press on its margin
import { shows, wireReplies } from "./terminal_replies.js";          // who answers the program that is shown

const RESIZE_DELAY = 120;                                            // ms after the last change
const enc = new TextEncoder();                                       // keys are sent as UTF-8 bytes
const PASTE_CHUNK = 64 * 1024;                                       // bytes per frame: a large paste is split
const t = { term: null, fit: null, socket: null, host: null, note: null, current: null, closed: false };  // the widget
const own = { owner: false, pressed: false };                        // told by the backend; this page just pressed
const out = { pending: [], asked: false };                           // output chunks of this animation frame
const last = { visible: null, onScreen: null, front: null, resizeTimer: 0, opened: false, joined: false };  // reported
const grid = { told: "", strayed: false };                           // the one the pty has; another one since
const program = { number: 0, strayed: false };                       // the one shown, counted; it left its session
const AGENT_VIEW = /(^| · )claude agents$/;                          // how Claude Code's agent view names its window
const CONTROL = /[\u0000-\u001f\u007f-\u009f]/;                      // what is a key, or an order to the screen

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  t.host = el;                                                       // `#term`
  t.term = new Terminal({ scrollback: 0, allowProposedApi: false,    // no scrollback of its own
    fontFamily: cssVar("--font") || "monospace", fontSize: parseInt(cssVar("--size"), 10) || 13,
    lineHeight: LINE_HEIGHT, linkHandler });                         // air between the rows; the app's link rule
  t.fit = new FitAddon();                                            // the fit addon
  t.term.loadAddon(t.fit);                                           // attached to the widget
  t.term.open(el);                                                   // drawn into the pane
  wireReplies(t.term);                                               // its own answers, or none
  useGpu(t.term, refit);                                             // the GPU draws it, or xterm's own renderer
  wire(t.term, (text) => t.term.paste(text));                        // a right press pastes as Ctrl+V does
  beside(el, focus);                                                 // round its text
  t.term.attachCustomKeyEventHandler(onKey);                         // Shift+Enter, the reserved chord, a paste
  t.term.onData((data) => sendBytes(enc.encode(data)));              // keys, paste, replies to queries
  t.term.onResize(() => { grid.strayed = true; });                   // until it is told
  t.term.onTitleChange((title) => { program.strayed ||= AGENT_VIEW.test(title); });  // for good
  t.term.onBinary((data) => sendBytes(Uint8Array.from(data, (c) => c.charCodeAt(0) & 255)));  // mouse in binary mode
  t.note = document.createElement("div");                            // what the pane says beside the widget
  t.note.className = "term-note";                                    // above the widget
  t.note.hidden = true;                                              // silent until a state speaks: its room, none
  t.note.addEventListener("click", noteClick);                       // what the backend says a click does
  el.parentElement.insertBefore(t.note, el);                         // in the Session tab, over the terminal
  t.socket = openTerminal({ onOutput, onFrame, onClose, onOpen });   // one per page, opened again by itself
  window.addEventListener("keydown", (ev) => press(ev), true);       // capture: before the widget sends bytes
  window.addEventListener("pointerdown", (ev) => press(ev), true);   // a pointer button anywhere in the page
  // a wheel turn over the terminal is the person acting in it, reported before the report it causes;
  // only while its program asked for the mouse: with none, xterm makes ↑ ↓ of a turn
  window.addEventListener("wheel", (ev) => {                         // capture: before the widget's own listener
    if (t.host.contains(ev.target) && t.term.modes.mouseTrackingMode !== "none") reportInput(true);  // then its report
  }, true);                                                          // anywhere else in the page: nothing
  document.addEventListener("visibilitychange", shown);             // a hidden window: the slow poll, no `keys`
  for (const kind of ["focus", "blur"]) window.addEventListener(kind, () => reportFront());  // in front, or not
  new ResizeObserver(refit).observe(el);                             // any change of the pane, hidden included
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  t.current = state;                                                 // the keys map and the pane's facts
  followConsole(t.term);                                             // the state names the system
  if (!t.closed) {                                                   // while closed, drawn again at the next open
    note.draw(t.note, state.terminal);                               // the backend's words alone
  }
  reportPlace();                                                     // a panel or a wing may have moved it
}

/**
 * Put the keyboard focus in the terminal.
 */
export function focus() {
  if (t.term) t.term.focus();                                        // keys go to the pane
}

/**
 * The number of the program the pane shows: another one, or the same attached again, counts one more.
 * @returns {number} what `typeText` compares
 */
export function paneNumber() {
  return program.number;                                             // counted at each `reset`
}

/**
 * Type a text for the person into the program the pane shows, as one paste of theirs, never sent. Refused, with
 * nothing typed: a text that holds a control character (a line's end would send it), a page with no socket, another
 * program in the pane since the person asked, a pane that went to Claude Code's agent view (another session may be
 * shown there), and a program that takes no paste as one piece (each character would be a key, and a key can answer).
 * @param {string} text one line, as the backend gave it
 * @param {number} number `paneNumber()` when the person asked
 * @returns {string} "" once typed, else why not
 */
export function typeText(text, number) {
  if (CONTROL.test(text)) return "the text holds a control character";  // never the backend's own answer
  if (t.closed) return "the window is reconnecting";                 // said by js/main too
  if (number !== program.number) return "the terminal shows something else now";  // its session changed meanwhile
  if (program.strayed) return "the terminal went to Claude Code's agent view: press the session in the list first";
  if (!t.term.modes.bracketedPasteMode) return "this session shows no input now";  // it would be read as keys
  reportInput(true);                                                 // this page writes from here
  t.term.paste(text);                                                // one piece, as Ctrl+V gives it
  return "";                                                         // typed
}

/**
 * Type what the person typed before this terminal was there, as if they typed it now: characters, never a paste, for a
 * CLI reads a «/» or a «!» at the beginning only then. A text with a line break is one piece where the program takes a
 * paste so; elsewhere each break is a line feed, as Shift+Enter gives it, and sends nothing. No other control character.
 * @param {string} text the words
 * @returns {string} "" once typed, else why not
 */
export function typeAhead(text) {
  if (t.closed) return "the window is reconnecting";                 // nothing would reach it
  const plain = text.replace(/\r\n?/g, "\n").replace(/\t/g, " ").replace(/[^\P{Cc}\n]/gu, "");  // what a person types
  reportInput(true);                                                 // this page writes from here
  if (plain.includes("\n") && t.term.modes.bracketedPasteMode) t.term.paste(plain);  // one piece
  else t.term.input(plain, true);                                    // in this turn, before any later key
  return "";                                                         // typed
}

/**
 * The visible screen as text, one line per row: read by `links` and by the browser harness.
 * @returns {string} the rows joined by line feeds
 */
export function screenText() {
  const b = t.term.buffer.active;                                    // normal or alternate buffer
  const rows = [];                                                   // the rows
  for (let y = 0; y < t.term.rows; y++) {                            // every visible row
    const line = b.getLine(b.viewportY + y);                         // the buffer line
    rows.push(line ? line.translateToString(true) : "");             // its text, trailing blanks cut
  }
  return rows.join("\n");                                            // one string
}

const WRAP_ROWS = 64;                                                // a line is joined over this many rows each way

/**
 * The whole line a visible row belongs to, read-only, for `links`: the rows the widget
 * wrapped (xterm marks a row that continues the one above) joined back, each full width but the last; over
 * `WRAP_ROWS` rows each way at most, so that a line of a megabyte (a large paste echoed back) is never joined
 * whole at every write while the pointer rests on it: what stands under the pointer is always inside.
 * @param {number} row a visible row
 * @returns {{text: string, before: number}} the line's text, and how many of its characters come before `row`
 */
export function lineAt(row) {
  const b = t.term.buffer.active, at = b.viewportY + row;            // the buffer, the row's line in it
  let first = at, last = at;                                         // the line's first and last rows
  while (first > 0 && at - first < WRAP_ROWS && b.getLine(first) && b.getLine(first).isWrapped) first--;  // up to
  // where it began, within the bound
  while (last - at < WRAP_ROWS && b.getLine(last + 1) && b.getLine(last + 1).isWrapped) last++;  // down to its end
  let text = "", before = 0;                                         // the joined text; the row's offset in it
  for (let y = first; y <= last; y++) {                              // each row of the line
    if (y === at) before = text.length;                              // where the clicked row starts
    text += b.getLine(y) ? b.getLine(y).translateToString(y === last) : "";  // full width but the last
  }
  return { text, before };                                           // nothing written, nothing kept
}

/**
 * Recolour and refit the widget at once.
 * @param {object} theme `state.settings.ansi`: background, foreground, cursor and the 16 colours
 * @param {string} font the font family
 * @param {number} size the font size in pixels
 */
export function setTheme(theme, font, size) {
  if (theme) t.term.options.theme = theme;                           // the widget recolours at once
  if (font) t.term.options.fontFamily = font;                        // the family
  if (size) t.term.options.fontSize = size;                          // the size
  refit();                                                           // the grid follows the new cell size
}

/**
 * Call `listener` whenever what the screen shows may have changed: output written, the grid resized, the view
 * scrolled (`js/link_hover` keeps its answers until then).
 * @param {function(): void} listener called with nothing
 */
export function onScreenChange(listener) {
  t.term.onWriteParsed(listener);                                    // output written
  t.term.onResize(listener);                                         // another grid
  t.term.onScroll(listener);                                         // another part of the buffer
}

/**
 * The grid, for the browser harness.
 * @returns {{cols: number, rows: number}} columns and rows
 */
export function size() {
  return { cols: t.term.cols, rows: t.term.rows };                   // the grid
}

/**
 * The widget itself, for the browser harness only: the checks of the terminal's stream count on it its resets, its
 * new grids and its renders. Nothing of the page calls it.
 * @returns {object} the xterm `Terminal` of the pane
 */
export function widget() {
  return t.term;                                                     // read by the harness, never replaced
}

/**
 * Where cells are, in CSS pixels, for the browser harness.
 * @returns {{x: number, y: number, w: number, h: number}} origin and cell size
 */
export function cell() {
  const r = t.host.querySelector(".xterm-screen").getBoundingClientRect();  // the drawn grid
  return { x: r.left, y: r.top, w: r.width / t.term.cols, h: r.height / t.term.rows };  // origin and cell size
}

/**
 * The widget's own selection, for the browser harness: its first cell and the cell after its last (0-based, on the
 * screen), with where cells are (`cell`); null without one. The GPU draws it on its canvas, not in boxes of the page.
 * @returns {{start: {x: number, y: number}, end: {x: number, y: number}, cell: object}|null} the selection
 */
export function selection() {
  const p = t.term.getSelectionPosition(), top = t.term.buffer.active.viewportY;  // buffer rows; the screen's first
  return p ? { start: { x: p.start.x, y: p.start.y - top }, end: { x: p.end.x, y: p.end.y - top }, cell: cell() } : null;
}

/**
 * The widget's key handler: Shift+Enter is a line feed, Ctrl+J's byte; the reserved chord stays in
 * the page: it unfolds the manager and puts the focus in the list. Esc ends a CLI's sign-in (`js/login_leave`). Beside
 * an attach that ended ↵ does what the note says, as in the list. A chord that pastes in the system's own terminals
 * (`state.paste_keys`: Ctrl+V on the third) is left to the browser, whose paste the widget takes as one piece where the
 * program asks for it so; elsewhere there is none, and the program gets the key.
 * @param {KeyboardEvent} ev the key
 * @returns {boolean} false when the widget must not encode it
 */
function onKey(ev) {
  if (ev.type !== "keydown") return true;                            // only presses are special
  if (ev.key === "Enter" && ev.shiftKey && !ev.ctrlKey && !ev.altKey) {  // Shift+Enter
    ev.preventDefault();                                             // else `keypress` sends Enter after it
    sendBytes(enc.encode("\n"));                                     // a line feed, Ctrl+J's byte
    return false;                                                    // not the widget's plain Enter
  }
  const chord = chordOf(ev);                                         // the key map's name for it
  leave.typed(chord);                                                // Ctrl+C ends a sign-in too
  if (chord === "esc" && leave.escapes(t.current)) { leave.cancel(); return false; }  // a sign-in: Esc ends it
  if (chord === "enter" && t.current && t.current.terminal.note_click === "open") {  // no program reads it any more
    ev.preventDefault();                                             // nor does the one that comes
    noteClick();                                                     // «↵ attaches again»
    return false;
  }
  if (chord && t.current && t.current.keys[chord] === "unfold") {    // the reserved chord
    sendCommand("unfold");                                           // the manager comes back
    document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the focus goes to the list
    return false;                                                    // kept from the session
  }
  if (chord && t.current && (t.current.paste_keys || []).includes(chord)) return false;  // a paste here: the browser's
  return true;                                                       // everything else: the widget encodes it
}

/**
 * A key or a pointer button pressed anywhere in the page: reported (no content; whether it was in the terminal).
 * @param {Event} ev the press
 */
function press(ev) {
  reportInput(t.host.contains(ev.target));                          // before the bytes it may cause
}

/**
 * The widget's bytes, while this page owns the size (or has just pressed and is about to).
 * @param {Uint8Array} bytes what the widget emitted
 */
function sendBytes(bytes) {
  if (!own.owner && !own.pressed) return;                            // a page that does not own it is silent
  if (isMouseReport(bytes)) reportInput(true);                      // a wheel turn or a move in the pane
  for (let at = 0; at < bytes.length; at += PASTE_CHUNK) {           // a large paste: several frames, in order
    t.socket.sendBytes(bytes.subarray(at, at + PASTE_CHUNK));        // each under the backend's frame bound
  }
}

/**
 * True for the bytes the widget sends for the mouse (an SGR `ESC [ <` or an X10 `ESC [ M` report).
 * @param {Uint8Array} bytes what the widget emitted
 * @returns {boolean} a mouse report
 */
function isMouseReport(bytes) {
  return bytes.length > 2 && bytes[0] === 0x1b && bytes[1] === 0x5b && (bytes[2] === 0x3c || bytes[2] === 0x4d);
}

/**
 * Report that the person acted in the page, before the bytes it causes.
 * @param {boolean} inTerminal whether it was in the terminal
 */
function reportInput(inTerminal) {
  own.pressed = true;                                                // this page takes the size with it
  t.socket.report({ type: "input", value: inTerminal });             // no content, only where
}

/**
 * Bytes of the pty: queued and written once per animation frame.
 * @param {Uint8Array} bytes one binary frame
 */
function onOutput(bytes) {
  out.pending.push(bytes);                                           // queued for this frame
  if (!out.asked) { out.asked = true; requestAnimationFrame(flush); }  // one write per frame
}

/**
 * Write this frame's output at once.
 */
function flush() {
  out.asked = false;                                                 // the next chunk asks again
  const all = new Uint8Array(out.pending.reduce((n, c) => n + c.length, 0));  // one buffer
  let at = 0;                                                        // write offset
  for (const c of out.pending) { all.set(c, at); at += c.length; }   // concatenated in order
  out.pending = [];                                                  // emptied
  t.term.write(all);                                                 // one write per frame
}

/**
 * A text frame of the backend: `reset` clears the widget and is acknowledged with its number (bytes the
 * widget sent before are dropped by the backend), `owner` says whether this page writes, `size` is the size the pty
 * holds (a page that does not own it draws at that size).
 * @param {object} frame the frame
 */
function onFrame(frame) {
  if (!last.opened) { last.opened = true; reportPlace(true); }       // the socket is open: the first reports
  if (frame.type === "reset") {                                      // a new pty: the old screen goes
    out.pending = [];                                                // its bytes are no longer drawn
    program.number += 1;                                             // another program from here on
    program.strayed = false;                                         // on its own session
    t.term.reset();                                                  // the widget is clear
    const other = shows(t.term, frame);                              // who answers it, and the lines above it
    t.socket.report({ type: "ack", n: frame.n });                    // only now may this page's bytes reach it
    if (!last.joined || other) { last.joined = true; reportSize(); }  // the join's last frame, or a bar that came or
                                                                     // went: its grid, fitted
  }
  if (frame.type === "owner") { own.owner = frame.owner; own.pressed = false; if (frame.owner) reportSize(); }
  if (frame.type === "size" && !own.owner && frame.cols && frame.rows) {
    t.term.resize(frame.cols, frame.rows);
    toldGrid();                                                      // it is the pty's
  }
}

/**
 * The socket closed: it opens again by itself (`js/api`); the page says so only after 2 s, in one place for every
 * socket (`js/main`). A click on the note does nothing meanwhile.
 */
function onClose() {
  t.closed = true;                                                   // until the next open
}

/**
 * The socket opened, the first time or again: a new join for the backend, so the page starts over as at its first
 * open (the first reports, its grid fitted and told after the join's frames, owning nothing until told), and the
 * note is drawn from the state again.
 */
function onOpen() {
  last.opened = false;                                               // the first reports, at the first frame
  last.joined = false;                                               // the grid, after the join's `reset`
  own.owner = false;                                                 // told by the backend's `owner` frame
  own.pressed = false;                                               // a press before the close counts no more
  t.closed = false;                                                  // open
  if (t.current) render(t.current);                                  // the note as the state says it
}

/**
 * The widget refits continuously; the pty is told once, 120 ms after the last change; a zero-size container is
 * ignored (it is reported as not on screen instead).
 */
function refit() {
  reportPlace();                                                     // on screen or not
  if (t.host.clientWidth === 0 || t.host.clientHeight === 0) return;  // hidden: nothing to fit
  t.fit.fit();                                                       // cols and rows from the cell size
  clearTimeout(last.resizeTimer);                                    // the pty is told once…
  last.resizeTimer = setTimeout(reportSize, RESIZE_DELAY);           // …120 ms after the last change
}

/**
 * Fit the widget, then tell the backend that grid (it takes the owner's, or any page's while none owns); a host with
 * no box tells nothing (a grid a `size` frame set is never told back).
 */
function reportSize() {
  if (t.host.clientWidth === 0 || t.host.clientHeight === 0) return;  // no box: nothing fitted, nothing told
  t.fit.fit();                                                       // the grid the widget has now
  t.socket.report({ type: "resize", cols: t.term.cols, rows: t.term.rows });  // a text frame: never the pty
  if (toldGrid()) t.socket.report({ type: "cut", value: true });     // the program draws it all again
}

/**
 * The widget has the grid that the pty has, or is told of now.
 * @returns {boolean} whether it is the one of before, and was another one meanwhile
 */
function toldGrid() {
  const now = `${t.term.cols}x${t.term.rows}`, cut = grid.strayed && now === grid.told;
  grid.told = now;
  grid.strayed = false;
  return cut;
}

/**
 * The window shown or hidden: reported; shown with a box, the grid is fitted and told again.
 */
function shown() {
  reportPlace();                                                     // the poll's speed, `keys`
  if (!document.hidden) reportSize();                                // a window back in sight tells its grid
}

/**
 * Report whether this page's window is visible and whether its terminal is laid out in sight, when either
 * changed (or always, with `force`).
 * @param {boolean} [force] report even when nothing changed
 */
function reportPlace(force = false) {
  const visible = !document.hidden;                                  // the window
  const laidOut = t.host.offsetWidth > 0 && t.host.offsetHeight > 0;  // no panel, no subagent's view over it
  const onScreen = visible && laidOut && !(t.current && t.current.terminal.card);  // and no card: it keeps its box
  if (force || visible !== last.visible) t.socket.report({ type: "visible", value: visible });  // the poll's speed
  if (force || onScreen !== last.onScreen) t.socket.report({ type: "on_screen", value: onScreen });  // for `keys`
  last.visible = visible;                                           // reported
  last.onScreen = onScreen;                                         // reported
  reportFront(force);                                               // and who has the keyboard
}

/**
 * In a session's own window: report whether that window has the keyboard, when it changed (or always, with `force`).
 * What happens in a session is not noticed while its person has it in front.
 * @param {boolean} [force] report even when nothing changed
 */
function reportFront(force = false) {
  const front = !document.hidden && document.hasFocus();            // the desktop's answer
  if (ownWindow === null || (!force && front === last.front)) return;  // the main window's notices ask it by itself
  last.front = front;                                               // reported
  t.socket.report({ type: "front", value: front });
}

/**
 * A click on the note: what `state.terminal.note_click` says, nothing else. `open` is the explicit open of the
 * selected session (beside an attach that ended: «↵ attaches again»); `redraw` tells the attached session the pane's
 * size again (beside a session attached in another terminal too).
 */
function noteClick() {
  const pane = t.current && !t.closed ? t.current.terminal : null;   // the pane as pushed; nothing once closed
  const key = t.current && t.current.view.selected;                  // the selected row
  const open = Boolean(pane && pane.note_click === "open" && key);  // attached again
  if (open && ownWindow !== null) attachAgain();                    // in the session's own window
  if (open && ownWindow === null) sendCommand("select", { session: key, open: true });  // explicit
  if (pane && pane.note_click === "redraw") sendCommand("redraw");   // its size, told again
}

/**
 * A style variable of the document's root.
 * @param {string} name e.g. `--font`
 * @returns {string} its value, trimmed
 */
function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();  // as style.css or js/theme set it
}
