// A click on a path or an address of the session's screen (the person asked that clicking a path open the file, and
// that Ctrl+click show it in its folder). While the pointer rests on a candidate (`js/links` finds them) that the
// backend confirmed (`link`: a `file` the selected session's checkout holds, an http address, or a path `outside` the
// checkout that exists), an overlay of this page lies over the candidate's cells inside `#term`: its bottom edge is
// the underline, its cursor the hand, the same for the three kinds but that an `outside` path's line is dashed (its
// segments carry the kind, `data-kind`; files.css): its click shows a folder, not the file. The press lands on the
// overlay, so the widget never sees it whatever the session asked of the mouse, and neither the press nor its release
// reaches the session. A plain
// click on a file or an address opens it (`open-link`, as a Shift+click does); Ctrl+click (Cmd+click on macOS) on a
// file, and any click on an outside path, shows it selected in its folder (`reveal-link`); an outside path so shown
// with no problem is then said on the message line until the next press (`keymenu.sayHeld`); Ctrl+click on an address
// is the plain click (an address has no folder). A candidate not confirmed takes no overlay, and its click, any key,
// is the session's as before; no more does a word of a program's own link (OSC 8), whatever it looks like: the hint
// there says where that leads (`js/link_leads`). Shift+click keeps `js/links`'s rule for every candidate. A wheel turn
// over the overlay is handed on to what lies under it (the session scrolls, or gets its report). The rest belongs to
// the candidate: it is counted from the pointer's arrival on it, and neither a move inside it nor a write of the
// session begins it again (Claude Code at work writes to the screen six to ten times a second, more often than the
// rest lasts).
// The backend is asked once per text and place on a screen. When the screen changes (`terminal.onScreenChange`) its
// answers go, but the one for the candidate still under the pointer, the same text at the same place, which a click
// would still open: its overlay stays, laid again; any other overlay goes, and the candidate now under the pointer
// begins its rest.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { fileManager } from "./host.js";                             // what the system calls it
import { say, sayHeld } from "./keymenu.js";                         // the page's message line; one held to a press
import { wordsOpen } from "./link_leads.js";                         // a program's own link under the pointer
import { came } from "./link_open.js";                               // what a followed link came to
import { candidates } from "./links.js";                             // the candidates of a line
import { reveal } from "./reveal.js";                                // the one way to the file manager
import { cell, lineAt, onScreenChange, size } from "./terminal.js";  // where cells are; a row's whole line

const REST_MS = 150;                                                 // the pointer rests this long before asking
const SHOWN_OUT = "outside this session's folder: shown in ";       // an outside path's click, said; then where
const known = new Map();                                             // `row \n text` → `{kind}` confirmed, or null
const s = { host: null, layer: null, timer: 0, pending: null, shown: null, at: null, point: null };  // the region,
// the overlay, the candidate resting (its key) and the one drawn, the one under the pointer and the pointer's place

/**
 * Build the overlay's layer inside `#term`, once, and follow the pointer over the terminal.
 * @param {HTMLElement} el `#term`
 */
export function mount(el) {
  s.host = el;                                                       // the terminal's region
  s.layer = document.createElement("div");                           // the overlay: one segment per row it covers
  s.layer.className = "link-hover";                                  // files.css
  s.layer.hidden = true;                                             // until a confirmed candidate is under the pointer
  el.append(s.layer);                                                // beside the widget, not inside it
  el.addEventListener("mousemove", onMove);                          // where the pointer rests
  el.addEventListener("mouseleave", () => { s.point = s.at = null; hide(); });  // the pointer left the terminal
  for (const kind of ["pointerdown", "mousedown", "pointerup", "mouseup", "dblclick"]) {
    s.layer.addEventListener(kind, (ev) => { ev.stopPropagation(); if (kind === "mousedown") ev.preventDefault(); });
  }                                                                  // never the widget's; the keys stay where they are
  s.layer.addEventListener("click", onClick);                        // the plain click opens it
  s.layer.addEventListener("wheel", handOn, { passive: false });     // the session's wheel
  onScreenChange(screenChanged);                                     // the answers were for another screen
}

/**
 * The pointer moved over the terminal: the candidate under it followed.
 * @param {MouseEvent} event the move
 */
function onMove(event) {
  if (s.layer.contains(event.target)) return;                        // on the overlay: it stays
  s.point = { clientX: event.clientX, clientY: event.clientY };      // where the pointer is now
  follow(false);                                                     // the candidate under it
}

/**
 * The screen changed: its answers go but the one for the candidate still standing under the pointer (the same key is
 * the same text at the same place, so the backend's answer for it holds); the overlay follows.
 */
function screenChanged() {
  const hit = s.point ? under(s.point) : null;                       // what stands under the pointer now
  const same = hit && s.at && hit.key === s.at.key && known.has(hit.key);  // the candidate it rested on, answered
  const kept = same ? known.get(hit.key) : undefined;                // its answer
  known.clear();                                                     // the others were for another screen
  if (same) known.set(hit.key, kept);                                // that one still stands there
  follow(true);                                                      // kept and laid again, or gone
}

/**
 * The candidate under the pointer's last place: the one drawn stays (laid again after a change of the screen, which may
 * have moved the grid); the one resting keeps its rest; one refused on this screen begins none; any other candidate
 * begins its rest, and is asked about once it ends. Nothing there: no overlay.
 * @param {boolean} relay lay the drawn overlay again
 */
function follow(relay) {
  const hit = s.point ? under(s.point) : null;                       // the candidate there, or null
  s.at = hit;                                                        // where the pointer is
  if (!hit) return hide();                                           // nothing to underline
  if (s.shown && s.shown.key === hit.key) return relay ? show({ ...hit, kind: s.shown.kind }) : undefined;  // drawn
  if (s.pending === hit.key) return;                                 // its rest runs: not begun again
  hide();                                                            // another candidate, or none drawn
  if (known.get(hit.key) === null) return;                           // refused on this screen: nothing to ask
  s.pending = hit.key;                                               // resting on it from now
  s.timer = setTimeout(() => { s.pending = null; askLink(hit); }, REST_MS);  // asked once the rest ends
}

/**
 * The candidate under a pointer's place: the screen row its line begins on, its columns in that whole line, its text;
 * null when none.
 * @param {{clientX: number, clientY: number}} event the pointer's place
 * @returns {{key: string, first: number, start: number, end: number, text: string}|null} the candidate
 */
function under(event) {
  const grid = cell(), width = size().cols;                          // origin and cell size; the grid's columns
  if (!(grid.w > 0 && grid.h > 0 && width > 0)) return null;         // no grid drawn
  const col = Math.floor((event.clientX - grid.x) / grid.w), row = Math.floor((event.clientY - grid.y) / grid.h);
  if (col < 0 || row < 0 || col >= width) return null;               // outside the grid
  const { text, before } = lineAt(row);                              // the whole line, wrapped rows joined
  const hit = candidates(text).find((c) => c.start <= before + col && before + col < c.end);  // the one under it
  if (!hit || !wordsOpen(hit.text)) return null;                     // a plain word, nothing, or a program's link
  const first = row - Math.floor(before / width);                    // the screen row its line begins on
  return { ...hit, first, key: `${first}\n${hit.start}\n${hit.text}` };  // one per text and row
}

/**
 * Ask the backend about a candidate (once per text and row on this screen), then draw it if the pointer is still on it.
 * @param {object} hit the candidate
 */
function askLink(hit) {
  const was = known.get(hit.key);                                    // asked already on this screen
  if (was !== undefined) return was ? show({ ...hit, kind: was.kind }) : undefined;  // its answer
  sendCommand("link", { text: hit.text }).then((answer) => {         // read-only: nothing is opened
    const seen = answer.ok && answer.result ? { kind: answer.result.kind } : null;  // file, browser, outside, or none
    known.set(hit.key, seen);                                        // kept for this screen
    if (seen && s.at && s.at.key === hit.key) show({ ...hit, kind: seen.kind });  // still under the pointer
  });
}

/**
 * Lay the overlay over the candidate's cells: one segment per row of the screen it covers (a wrapped line), each the
 * candidate's columns there, from the drawn grid.
 * @param {object} hit the candidate
 */
function show(hit) {
  const grid = cell(), width = size().cols, first = hit.first;       // where cells are; the columns; the line's row
  const parts = [];                                                  // the segments
  for (let at = Math.floor(hit.start / width); at * width < hit.end; at += 1) {  // each row the candidate covers
    const from = Math.max(hit.start, at * width) - at * width, to = Math.min(hit.end, (at + 1) * width) - at * width;
    const row = first + at;                                          // that row on the screen
    const seg = document.createElement("div");                       // one segment
    seg.className = "link-seg";                                      // underlined, the hand (files.css)
    seg.dataset.kind = hit.kind;                                     // the backend's kind: `outside` drawn dashed
    seg.style.left = `${grid.x + from * grid.w}px`;                  // the candidate's first cell there
    seg.style.top = `${grid.y + row * grid.h}px`;                    // its row
    seg.style.width = `${(to - from) * grid.w}px`;                   // its cells
    seg.style.height = `${grid.h}px`;                                // one row: its bottom edge is the underline
    parts.push(seg);                                                 // in order
  }
  s.layer.replaceChildren(...parts);                                 // drawn
  s.layer.title = hit.text;                                          // what a click opens
  write(s.layer, { role: "link", "aria-label": hit.text, "aria-description": "" });  // and what a reader is told
  s.layer.hidden = false;                                            // shown
  s.shown = hit;                                                     // the one drawn
}

/**
 * Take the overlay away.
 */
function hide() {
  clearTimeout(s.timer);                                             // nothing asked later
  s.pending = null;                                                  // no rest runs
  if (!s.shown) return;                                              // none drawn
  s.layer.hidden = true;                                             // gone
  s.layer.replaceChildren();                                         // no segment left
  s.shown = null;                                                    // none
}

/**
 * A click on the overlay (a Shift+click is `js/links`'s, which took it first): `reveal-link` for an outside path, and
 * for a file with Ctrl or Meta held; `open-link` otherwise. Both are said the same way (`told`); an outside path's
 * showing is said once more.
 * @param {MouseEvent} event the click
 */
function onClick(event) {
  event.stopPropagation();                                           // the widget never sees it
  if (event.shiftKey || !s.shown) return;                            // Shift: `js/links` opened it already
  const { kind, text } = s.shown;                                    // what the backend confirmed it as
  const folder = kind === "outside" || (kind === "file" && (event.ctrlKey || event.metaKey));  // shown in its folder
  const out = kind === "outside";                                    // the path leads out of the checkout
  if (folder) reveal((more) => sendCommand("reveal-link", { text, ...more })).then((answer) => told(answer, out));  // shown
  else sendCommand("open-link", { text }).then((answer) => told(answer, false));  // checked and opened by the backend
}

/**
 * What came back from `open-link` or `reveal-link`, on the message line: a refusal, a problem or an opened browser
 * (`js/link_open.came`), else the line cleared;
 * then, for an outside path shown with no problem, what the click did, held until the next press (`keymenu.sayHeld`).
 * @param {{ok: boolean, result: object, error: string}} answer the backend's answer
 * @param {boolean} out the path was an `outside` one
 */
function told(answer, out) {
  const problem = answer.ok ? answer.result.problem : null;          // a browser or a file manager not started
  say(answer.ok ? came(answer.result) : answer.error);               // said, or the line cleared
  if (out && answer.ok && !problem) sayHeld(SHOWN_OUT + fileManager());  // shown in its folder: said why, no timer
}

/**
 * A wheel turn over the overlay: the overlay goes, and the same turn is handed to what lies under it (the widget
 * scrolls, or reports it to a session that asked for the mouse).
 * @param {WheelEvent} event the turn
 */
function handOn(event) {
  event.preventDefault();                                            // the page itself never scrolls
  event.stopPropagation();                                           // handed on below instead
  hide();                                                            // the overlay goes first
  const below = document.elementFromPoint(event.clientX, event.clientY);  // the widget's screen
  if (!below || !s.host.contains(below)) return;                     // not the terminal any more
  below.dispatchEvent(new WheelEvent("wheel", { bubbles: true, cancelable: true, clientX: event.clientX,
    clientY: event.clientY, screenX: event.screenX, screenY: event.screenY, deltaX: event.deltaX, deltaY: event.deltaY,
    deltaZ: event.deltaZ, deltaMode: event.deltaMode, ctrlKey: event.ctrlKey, shiftKey: event.shiftKey,
    altKey: event.altKey, metaKey: event.metaKey, buttons: event.buttons }));  // the same turn
}
