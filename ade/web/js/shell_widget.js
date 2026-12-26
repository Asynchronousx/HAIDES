// One shell widget: the vendored xterm in a box (its history set by the pushed state), the fit addon, the GPU when the
// browser gives it, a socket of its own, its cleaned paste, its tail. Made for each place of the drawer (`js/shell`)
// and for the Shell tab (`js/shell_tab`): each owner gives it the function that opens its socket and two hooks (its
// tail written and acknowledged; its socket closed), and keeps its own words, focus and press listener. A key, a press
// or a wheel turn of the person is reported by the owner (`pressed`) before its bytes: a widget sends bytes only while
// this page owns its shell's size, or has just pressed. The tail the backend sends after a `reset` is written whole, each
// part on the grid it was drawn on (`js/term_replay`), and only then acknowledged: what the widget answers to the
// queries in it never reaches the shell. A paste is given to
// the widget with ESC and every other C0 control but TAB, CR and LF removed (`pasteInto`), in chunks. The palette, the
// font and the size, the terminal's, reach every widget made here (`theme`).
import { FitAddon } from "../vendor/addon-fit.mjs";                  // fits the grid to its place
import { Terminal } from "../vendor/xterm.mjs";                      // the widget, as the tarball ships it
import { aloud } from "./aloud.js";                                  // the words, heard
import { write } from "./aria.js";                                   // what a reader is told
import { pasteRead, wire } from "./clipboard.js";                    // a paste with no text; copy, right press
import { useGpu } from "./gpu.js";                                   // drawn by the GPU when the browser gives WebGL2
import { linkHandler } from "./link_open.js";                        // a terminal's own links: Shift+click only
import { beside } from "./press_beside.js";                          // a press on its margin
import { changedIn } from "./same.js";                               // what was written last
import { followConsole } from "./term_console.js";                   // how it follows a new grid, by the system
import { LINE_HEIGHT } from "./term_look.js";                        // a row's height, shared with the session's
import { replay } from "./term_replay.js";                           // a tail written again

const RESIZE_DELAY = 120;                                            // ms after the last change, as the terminal's
const PASTE_CHUNK = 64 * 1024;                                       // bytes per frame: under the backend's bound
const UNSAFE = /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/g;              // C0 but TAB, LF, CR (ESC among them); DEL; C1
const enc = new TextEncoder();                                       // keys are sent as UTF-8 bytes
const made = [];                                                     // every widget, for the theme
const last = { handed: "" };                                         // the theme given

/**
 * Make one widget in its box: the terminal, its fit, the GPU, its socket, its paste, its size watched.
 * @param {HTMLElement} host its box
 * @param {function(object): object} open opens its socket with `{onOutput, onFrame, onClose, onOpen}` (an
 *   `api.openShell…`), which opens again by itself after a close
 * @param {{onAcked?: function(): void, onClose?: function(): void, onOpen?: function(): void}} hooks its tail written
 *   and acknowledged; its socket closed; its socket opened, the first time or again (the widget has started over)
 * @returns {{host: HTMLElement, term: Terminal, tail: object, pasteInto: function(string): void}} the widget, with
 *   `pasteInto(text)`: the text given to the widget as a paste, cleaned of ESC and the other controls
 */
export function makeWidget(host, open, hooks = {}) {
  const term = new Terminal({ scrollback: 0, allowProposedApi: false, fontFamily: cssVar("--font") || "monospace",
    fontSize: parseInt(cssVar("--size"), 10) || 13, lineHeight: LINE_HEIGHT, linkHandler });  // its history set by the
                                                                     // first state; the app's link rule
  const w = { host, term, fit: new FitAddon(), socket: null, timer: 0, hooks,  // its parts
              own: { owner: false, pressed: false },                 // whose size its shell has
              tail: { n: null, chunks: null, acked: false, grid: null, refit: false } };  // `grid`: its own while a
                                                                     // tail is written, else null; `refit`: owed then
  w.pasteInto = (text) => { if (text) term.paste(text.replace(UNSAFE, "")); };  // bracketed by the widget, cleaned
  host.classList.add("shell-box");                                   // shell.css: a widget's box
  term.loadAddon(w.fit);                                             // the fit addon, attached
  term.open(host);                                                   // drawn into its box
  useGpu(term, () => refit(w));                                      // the GPU, or xterm's own renderer
  wire(term, w.pasteInto);                                           // copy on select; a right press pastes cleaned
  beside(host, () => term.focus());                                  // round its text
  term.onData((data) => sendBytes(w, enc.encode(data)));             // keys, replies to queries
  term.onBinary((data) => sendBytes(w, Uint8Array.from(data, (c) => c.charCodeAt(0) & 255)));  // mouse, binary mode
  host.addEventListener("paste", (ev) => onPaste(w, ev), true);      // capture: before the widget's own paste
  w.socket = open({ onOutput: (b) => onOutput(w, b), onFrame: (f) => onFrame(w, f),  // its own frames
                    onClose: () => { if (hooks.onClose) hooks.onClose(); },          // told to its owner
                    onOpen: () => opened(w) });                                      // a new join: started over
  new ResizeObserver(() => refit(w)).observe(host);                  // any change of its box
  made.push(w);                                                      // the theme reaches it
  return w;                                                          // the owner's
}

/**
 * A widget's socket opened, the first time or again: a new join for the backend, so the widget owns nothing until
 * told and waits for a new `reset` and its tail; its owner hears it.
 * @param {object} w a widget of `makeWidget`
 */
function opened(w) {
  w.own.owner = false;                                               // told by the backend's `owner` frame
  w.own.pressed = false;                                             // a press before the close counts no more
  w.tail.n = null;                                                   // no tail asked yet
  w.tail.chunks = null;                                              // bytes written live until the next `reset`
  w.tail.acked = false;                                              // the next tail is acknowledged anew
  if (w.hooks.onOpen) w.hooks.onOpen();                              // its owner's words and box, again
}

/**
 * The person's key, press or wheel turn in a widget: reported on its socket before its bytes (this page takes the
 * shell's size with it).
 * @param {object} w a widget of `makeWidget`
 */
export function pressed(w) {
  w.own.pressed = true;                                              // its bytes may go until the owner frame
  w.socket.report({ type: "input", value: true });                   // no content
}

/**
 * The history a widget keeps, in lines, as pushed, and how it follows a new grid on the system the push names.
 * @param {object} w a widget of `makeWidget`
 * @param {number} lines `scrollback` of the pushed part
 */
export function keepLines(w, lines) {
  if (w.term.options.scrollback !== lines) w.term.options.scrollback = lines;  // set when it changed
  followConsole(w.term);                                             // told once
}

/**
 * A widget's screen as text, one line per row, for the browser harness.
 * @param {object} w a widget of `makeWidget`
 * @returns {string} the visible rows joined by line feeds, trailing blanks cut
 */
export function screen(w) {
  const term = w.term, b = term.buffer.active, rows = [];            // the widget; its buffer; its rows
  for (let y = 0; y < term.rows; y++) rows.push((b.getLine(b.viewportY + y) || { translateToString: () => "" })
    .translateToString(true));                                       // each visible row, trailing blanks cut
  return rows.join("\n");                                            // one string
}

/**
 * The palette, the font and the size as drawn, the terminal's (`state.settings`), given to every widget when they
 * changed.
 * @param {object} settings `state.settings`
 */
export function theme(settings) {
  const font = settings.vars["--font"] || null, size = Number(settings.drawn_px) || null;  // as pushed
  const given = JSON.stringify([settings.ansi, font, size]);         // what the widgets would be handed
  if (given === last.handed) return;                                 // unchanged: no refit
  last.handed = given;                                               // remembered
  for (const w of made) {                                            // every widget
    if (settings.ansi) w.term.options.theme = settings.ansi;         // recoloured
    if (font) w.term.options.fontFamily = font;                      // the family
    if (size) w.term.options.fontSize = size;                        // the size
    refit(w);                                                        // the grid follows
  }
}

/**
 * A widget's bytes, while this page owns its shell's size (or has just pressed); a large one in several frames.
 * @param {object} w the widget
 * @param {Uint8Array} bytes what the widget emitted
 */
function sendBytes(w, bytes) {
  if (!w.own.owner && !w.own.pressed) return;                        // another page owns it
  for (let at = 0; at < bytes.length; at += PASTE_CHUNK) w.socket.sendBytes(bytes.subarray(at, at + PASTE_CHUNK));
}

/**
 * A paste in a widget: kept from the widget, then given to it cleaned, through its `pasteInto`; one that
 * brings no text (a copied file, a picture) asks the clipboard for it (`js/clipboard`).
 * @param {object} w the widget
 * @param {ClipboardEvent} ev the paste
 */
function onPaste(w, ev) {
  ev.preventDefault();                                               // the widget's own paste never sees it
  ev.stopImmediatePropagation();                                     // nor its listeners
  const text = ev.clipboardData ? ev.clipboardData.getData("text/plain") : "";  // what it brings
  if (text) w.pasteInto(text); else pasteRead(w.pasteInto);          // cleaned, then pasted; or asked for
}

/**
 * Bytes of a widget's shell: held while a tail is received or written, else written at once (a hidden window too).
 * @param {object} w the widget
 * @param {Uint8Array} bytes one binary frame
 */
function onOutput(w, bytes) {
  if (w.tail.chunks) w.tail.chunks.push(bytes); else w.term.write(bytes);  // the tail whole, or live
}

/**
 * A text frame of a widget's socket: `reset` clears the widget and starts a tail; `grid` says what its next bytes were
 * drawn on; `tail` ends it: it is written; `owner` and `size` as the terminal's.
 * @param {object} w the widget
 * @param {object} frame the frame
 */
function onFrame(w, frame) {
  const tail = w.tail;                                               // its tail's state
  if (frame.type === "reset") { w.term.reset(); tail.n = frame.n; tail.chunks = []; tail.acked = false; }  // tail next
  if (frame.type === "grid" && tail.chunks) tail.chunks.push([frame.cols, frame.rows]);  // before its bytes
  if (frame.type === "tail" && tail.chunks) writeTail(w);            // the tail ends here
  if (frame.type === "owner") { w.own.owner = frame.owner; w.own.pressed = false; if (frame.owner) reportSize(w); }
  if (frame.type !== "size" || w.own.owner || !frame.cols || !frame.rows) return;  // the owner fits its own box
  if (!tail.grid) return w.term.resize(frame.cols, frame.rows);      // another page's grid, taken
  tail.grid = [frame.cols, frame.rows];                              // a tail is being written: its own from now on…
  tail.chunks.push(tail.grid);                                       // …taken in its turn
}

/**
 * The tail a widget was sent, written and acknowledged: its parts, then the widget's own grid. What its shell draws
 * meanwhile comes after the acknowledgement, so that the widget's answers to the queries in it reach the shell. A
 * `reset` meanwhile ends it: the next tail is another shell's.
 * @param {object} w the widget
 */
async function writeTail(w) {
  const tail = w.tail, n = tail.n, sent = tail.chunks, live = [];    // its state; its number; its parts; what follows
  const asked = () => tail.chunks === live;                          // no other tail came
  tail.chunks = live;                                                // waits its turn from now on
  tail.grid = tail.grid || [w.term.cols, w.term.rows];               // the widget's own, or that of a tail cut short
  if (!await replay(w.term, [...sent, tail.grid], asked)) return;    // the next tail goes on
  w.socket.report({ type: "ack", n });                               // told: its bytes may go from now on
  tail.acked = true;                                                 // written
  if (w.hooks.onAcked) w.hooks.onAcked();                            // the owner's focus, if it asked
  if (!await replay(w.term, live, asked)) return;                    // what came meanwhile, in order
  tail.chunks = tail.grid = null;                                    // live bytes and grids are taken at once again
  if (tail.refit) refit(w);                                          // its box changed meanwhile
}

/**
 * A widget refits; its shell is told once, 120 ms after the last change; a hidden box is ignored, and while a tail is
 * written the change waits for its end.
 * @param {object} w the widget
 */
function refit(w) {
  w.tail.refit = Boolean(w.tail.grid);                               // owed
  if (w.tail.refit) return;                                          // on the grids of the tail's parts now
  if (w.host.clientWidth === 0 || w.host.clientHeight === 0) return; // hidden: nothing to fit
  w.fit.fit();                                                       // cols and rows from the cell size
  clearTimeout(w.timer);                                             // told once…
  w.timer = setTimeout(() => reportSize(w), RESIZE_DELAY);           // …after the last change
}

/**
 * Tell the backend a widget's grid (it takes the owner's, or any page's while none owns), on its socket: its own, never
 * one of a tail that is being written.
 * @param {object} w the widget
 */
function reportSize(w) {
  const [cols, rows] = w.tail.grid || [w.term.cols, w.term.rows];    // its own
  w.socket.report({ type: "resize", cols, rows });                   // a text frame: never a shell
}

/**
 * A style variable of the document's root.
 * @param {string} name e.g. `--font`
 * @returns {string} its value, trimmed
 */
function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();  // as js/theme sets it
}

/**
 * What stands where no shell runs: what happened last, then under it what to do, each on its own line.
 * @param {HTMLElement} el the words' element, a button
 * @param {?{words: string, note: ?string}} part as pushed; null: nothing is known yet
 */
export function idle(el, part) {
  const lines = part ? [part.note, part.words].filter(Boolean) : [];  // the note first: it came before
  if (!changedIn(el, lines)) return;                                 // as written already
  el.replaceChildren(...lines.map((words) => {                       // one block each
    const line = document.createElement("div");
    line.textContent = words;                                        // as written
    return line;
  }));
  write(el, { "aria-label": lines.map(aloud).join(". ") || null });  // and as heard
}
