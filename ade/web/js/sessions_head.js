// The Sessions head, the section's first line (`js/sessions` places it): the label, which folds the list; the count;
// the head's icon controls standing together as one group (`plus` for the new-session panel, the edit mode's pencil,
// the history, the filter's `search`, the CLIs' robot, and in the edit mode, while a session is drawn, the red trash
// that hides every session listed, `js/edit_all`, its armed words drawn after it), their 24 px boxes touching; the edit
// mode's tag; a spacer; «n need you» in its orange box, the oldest wait after it; the chevron that hides the bar. While
// the bar is the edge peek's (`js/peek`) a bar not shown cannot be hidden: in its place the head draws the arrow that
// keeps the list, the drawing and the action of «Show the left bar» (`js/topline`), titled «Keep the left bar». Both
// are built here, one drawn at a time by the sheets (bar.css hides the keep arrow, peek.css swaps the two in a peek);
// the chevron stays the head's last child. Built once; its words, the backend's, are patched. The label is drawn as the
// bar's other headings are, on the same line, whatever the room (style.css, bar.css). The head fits its room, a drawing
// of this page's own: no part shrinks, and when the line is too short for all of them they give way whole, never cut,
// in this order (`GIVES_WAY`): the oldest wait, the gaps between the parts (10 px to 3), the count, the words of «n
// need you» (its box then shows the number alone, its title the full words), the edit mode's tag, the air in the
// controls' boxes (only as much as is needed, never under 24 real pixels, nor nearer to a sign than 3 at its sides:
// from 24 units to 18 where the zoom allows it), then the pencil and the history's icon together, which go behind three
// dots, the last of the icons: a menu with the two of them, each its drawing, its words and its key. In the edit mode
// the pencil stands in the dots' place: it is the way out. The boxes give back what that frees. `+`, the lens, the
// robot, the number and the arrow always stay, and each part comes back with the room. The room of «n need you» is kept
// when nobody needs you too (`parts.room`, two digits and the words, measured and never seen; the digits alone once the
// words are given away), so that neither the count nor an icon moves, comes or goes with it: how they stand is the
// bar's width's alone. What has gone comes back only once the bar is as wide as it was when it went, the count too
// where the words' going would make room for it: a bar dragged one way takes each part away once, or brings it once.
// Only past all that the capitals lose their tracking, then some of their size, in every heading of the bar at once,
// and when even that is too long (a large font at the narrowest bar) the label is cut with an ellipsis. A part given
// away for room keeps its words (`no-room`, bar.css), while `hidden` stays what the state says: nothing to say. The
// head fits again when its room changes (the bar dragged, the window, the zoom), when its words or the settings change,
// when the edit mode comes or goes, when a font arrives, and at the first push that finds it drawn after a fit that
// found it not drawn (the push that shows the bar: fitted before its first frame); each time the heads' icons are set
// on the label's capitals again (`js/head_caps`).
import { sendCommand } from "./api.js";                              // the label's one command
import { aloud } from "./aloud.js";                                  // the words, heard
import { mute, write } from "./aria.js";                             // what a reader is told, or not
import * as cliRow from "./cli_row.js";                              // the CLIs' control, a robot
import * as edit from "./edit.js";                                   // the edit mode's pencil and tag
import * as editAll from "./edit_all.js";                            // the edit mode's trash for every row
import * as filter from "./filter.js";                               // the filter's control, a lens
import { refused, say } from "./keymenu.js";                         // a refused fold, said once
import { wingArrow } from "./layout.js";                             // the arrows that hide and keep the bar
import { control, icon, span } from "./look.js";                     // the look's small builders
import { align } from "./head_caps.js";                              // the heads' icons on the label's capitals
import { headControl as historyControl } from "./panel_history.js";  // the history's control
import * as popup from "./popup_menu.js";                            // the dots' menu
import { dotted } from "./row_line.js";                              // a wait, its dot dim
import { changed } from "./same.js";                                 // what was drawn last
import { narrowed, outside } from "./whole_order.js";                // whether the list draws every session; who needs you beside

const LAST = ["tag", "boxes", "tools", "tracking", "size"];          // what goes last, whatever the list shows
const GIVES_WAY = ["waited", "gaps", "count", "words", ...LAST];     // for room, in this order, each once
const FOUND = ["waited", "words", "gaps", "count", ...LAST];         // while the list is narrowed: `n of m` says what
                                                                     // was found, it stays longer
const LEAST = 0.75, REAL = 24;                                       // a control's box at its narrowest: of its width;
                                                                     // and never under this many real pixels
const parts = { head: null, label: null, count: null, need: null, room: null, number: null, words: null, waited: null,
  roomWords: null,
  tag: null, pencil: null, history: null, dots: null, keep: null, hide: null };  // the head and its parts, built once
let order = GIVES_WAY;                                               // the one in force
let fitted = false;                                                  // the last fit measured a drawn head

/**
 * Build the head once: its parts in their order, and what makes it fit again.
 * @param {function(): boolean} isFolded whether the list is folded now (the label asks for the other way)
 * @returns {HTMLElement} the head, placed by `js/sessions`
 */
export function build(isFolded) {
  const head = document.createElement("div");                        // the section's first line
  head.className = "section-head";                                   // the label, its notes, its controls
  parts.head = head;                                                 // measured by `fit`
  parts.label = span("label label-sessions", "Sessions");            // the purple box: a click folds the list
  parts.label.addEventListener("click", () => sendCommand("collapse", { section: "sessions", collapsed: !isFolded() })
    .then((answer) => { if (!answer.ok) say(refused("collapse", answer.error)); }));  // the other way; a refusal said
  write(parts.label, { role: "button", "aria-label": "Sessions" });  // a press folds the list; its state: `draw`
  parts.count = span("dim");                                         // how many
  const [pencil, tag] = edit.headParts();                            // the edit mode's pencil and tag
  Object.assign(parts, { pencil, tag, history: historyControl() });  // each gives way whole
  parts.need = needBox();                                            // orange means needs you
  parts.room = mute(span("label label-need need-room", "00"));       // its room, kept with nobody in it: never seen
  parts.room.append(parts.roomWords = span("", " need you"));   // as wide as «1 needs you» and «12 need you»
  parts.waited = span("need-waited");                                // the oldest wait, after the box
  parts.waited.hidden = true;                                        // until a wait reaches a minute
  parts.keep = wingArrow("bar", true, icon("panel-left-open"), "Keep the left bar");  // in a peek: the list stays
  parts.keep.classList.add("bar-keep");                              // drawn in a peek only (bar.css, peek.css)
  parts.hide = wingArrow("bar", false, icon("bar-hide"), "Hide the left bar");  // the bar goes; ctrl+q: back
  parts.hide.classList.add("bar-hide");                              // not drawn in a peek (peek.css)
  head.append(parts.label, parts.count, tools(), tag, span("spacer"), parts.need, parts.waited, parts.room,
    parts.keep, parts.hide);                                         // the chevron last, the keep arrow before it
  new ResizeObserver(() => fit()).observe(head);                     // a new room: the bar, the window, the zoom
  document.addEventListener("ade:edit", () => fit());                // the edit mode's tag came or went
  if (document.fonts) document.fonts.addEventListener("loadingdone", () => fit());  // a font arrived: new widths
  return head;                                                       // placed by `js/sessions`
}

/**
 * The head's icon controls, one group: the plus, the pencil, the history, the search, the robot, the dots, the edit mode's
 * trash for every row (drawn in the mode only).
 * @returns {HTMLElement} the group
 */
function tools() {
  const panel = () => document.dispatchEvent(new CustomEvent("ade:panel", { detail: "new" }));  // `js/main` opens it
  const plus = control(icon("plus"), "New session (n)", panel);      // the new-session panel
  plus.classList.add("plus");                                        // named for the harness and the style
  plus.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay: the panel gives them back
  const group = span("head-tools");                                  // side by side, their boxes touching (bar.css)
  parts.dots = dotsControl();                                        // for the two that have no room
  group.append(plus, parts.pencil, parts.history, filter.headControl(), cliRow.headControl(), parts.dots,  // the lens, the
    ...editAll.headParts());                                         // robot, the dots, then the trash for every row
  return group;                                                      // placed by `build`
}

/**
 * The three dots that stand for the pencil and the history where those have no room.
 * @returns {HTMLElement} the control, not drawn until `giveWay` says so
 */
function dotsControl() {
  const el = control(icon("dots"), "Edit the list, or its history", (event) => menu(event));  // a menu
  el.classList.add("dots-ctl", "no-room");                           // named for the sheet and the checks; not needed yet
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  return write(el, { "aria-haspopup": "menu", "aria-expanded": false });  // read as what opens one
}

/**
 * The dots' menu: what the two controls do, pressed there.
 * @param {MouseEvent} event the press; one by a key has no count, and lights the first entry
 */
function menu(event) {
  const { dots, pencil, history } = parts, at = dots.getBoundingClientRect();  // under them
  const entry = (name, label, key, el) => ({ mark: icon(name), label, key, run: () => el.click() });  // the control's own
  popup.open([entry("pencil", "Edit the list", "page:edit", pencil),
    entry("rotate-ccw-clock", "History", "page:history", history)],  // left to right, as they stood
    { x: at.left, y: at.bottom }, { name: "Sessions", keyboard: !event.detail, onClose: () => opened(false) });  // told
  opened(true);                                                      // lit while it is open
}

/**
 * The dots while their menu is open, or not.
 * @param {boolean} on open
 */
function opened(on) {
  parts.dots.classList.toggle("on", on);                             // lit
  write(parts.dots, { "aria-expanded": on });                        // and told so
}

/**
 * «n need you»: the number and its words, each in an element of its own, so that the words can give way whole.
 * @returns {HTMLElement} the box, hidden until someone needs you
 */
function needBox() {
  const box = span("label label-need");                              // orange means needs you
  parts.number = span("need-n");                                     // the number: always drawn
  parts.words = span("need-words");                                  // ` need you`: gives way for room
  box.append(parts.number, parts.words);                             // read together: `2 need you`
  box.hidden = true;                                                 // until someone needs you
  return box;                                                        // placed by `build`
}

/**
 * The head's words as pushed: how many rows, in the label's hint too (the count is the first to give way), «n need you»
 * while n is not zero (its title the whole words; every session counts, whatever the list shows, so with an account
 * left out the title says how many of its own), and after it the oldest wait; the head fits again when they or the
 * settings (font, size, zoom) changed.
 * Whether the label folded the list is told a reader with them.
 * @param {object} state `model/state.State`
 */
export function draw(state) {
  editAll.follow(state);                                             // the trash for every row: only with a row
  write(parts.label, { "aria-expanded": !state.view.collapsed.includes("sessions") });  // the list under it, or not
  const n = state.need_you;                                          // rows that need the person
  order = narrowed(state) ? FOUND : GIVES_WAY;                       // what goes first
  const count = narrowed(state) ? state.search.count : String(state.rows.length);  // `n of m`
  const n_out = outside(state), out = n_out ? `${n_out} outside this list` : "";  // how many of them the list leaves out
  const words = changed("sessions.head", [count, n, state.waited, out]);  // the words differ from those drawn
  const look = changed("sessions.head-look", [state.settings.values, state.settings.vars]);  // their widths may
  if (words) {                                                       // the words changed: patched
    const said = n ? `${n} ${n === 1 ? "needs" : "need"} you` : "";  // «n need you», whole
    set(parts.count, "textContent", count);                          // how many
    set(parts.label, "title", `${count} ${count === "1" ? "session" : "sessions"}`);  // and with no room for it
    set(parts.number, "textContent", n ? String(n) : "");            // the number
    set(parts.words, "textContent", n ? said.slice(String(n).length) : "");  // ` need you`
    set(parts.need, "title", n ? [said, state.waited, out].filter(Boolean).join(" · ") : said);  // whole, on hover
    set(parts.need, "hidden", !n);                                   // takes no room at zero
    dotted(parts.waited, n && state.waited ? ` · ${state.waited}` : "");  // the oldest wait, its words
    set(parts.waited, "hidden", !(n && state.waited));               // under a minute: nothing
  }
  if (words || look || !fitted) fit();                               // the parts as wide as they are now; a head
                                                                     // not measured since it was hidden: now
}

/**
 * Give the head's parts the room there is: all of them at their own widths while they fit; else, one after the
 * other, the parts of `GIVES_WAY` give way (a part is not drawn, a gap or a box shrinks, the tracking goes) until
 * the arrow at the end stands inside the head's content edge (its right side, read from the sheet, left out: a part
 * that does not shrink would run into that side first); past that the label is let shrink (`squeezed`, bar.css). A
 * head not drawn (its bar hidden) measures nothing and gives nothing away: its parts stay as last fitted (all of them
 * before a first fit); the push that shows it fits it before its first frame (`draw`), and its room observed fits it
 * again (a box of nothing measured would give all of it away, drawn so for one frame at the next show).
 * Then the heads' icons are set on the label's capitals (`js/head_caps`).
 */
function fit() {
  if (!parts.head || !parts.head.isConnected) return;                // not built or not placed yet
  fitted = parts.head.getClientRects().length > 0;                   // drawn now, or measured at a later push
  if (!fitted) return;                                               // not drawn: nothing to measure, nothing given
  room();                                                            // the parts that fit
  const bare = parts.words.classList.contains("no-room");            // its number stands alone, for the whole words
  write(parts.need, { role: bare ? "img" : null, "aria-label": bare ? aloud(parts.need.title) : null });  // read so
  align(parts.label, parts.head);                                    // the icons on the capitals
}

/**
 * The parts of `GIVES_WAY` given away, one after the other, until the arrow stands inside the head's content edge;
 * past that the label is squeezed (`fit`'s rule).
 */
function room() {
  const { head } = parts, arrow = endArrow();                        // the line and its drawn last part
  head.classList.remove("squeezed");                                 // every part at its own width
  for (let step = 0; step <= order.length; step += 1) {              // nothing given away, then one more each time
    order.forEach((name, at) => giveWay(name, at < step));           // the first `step` go
    head.style.removeProperty("--slim");                             // each box as wide as it gets
    const over = arrow.getBoundingClientRect().right - edge() + kept() - left();  // what does not fit
    if (over <= 0.5 || (step > order.indexOf("boxes") && slim(over))) return;  // fits now, or with narrower boxes
  }
  head.classList.add("squeezed");                                    // nothing else can go: the label gives way
}

/**
 * Where the head's content ends.
 * @returns {number} its right side, from the window's left
 */
function edge() {
  return parts.head.getBoundingClientRect().right - parseFloat(getComputedStyle(parts.head).paddingRight);  // the sheet's
}

/**
 * The room nothing takes: the spacer's.
 * @returns {number} in pixels; 0 when the parts fill the line
 */
function left() {
  return parts.head.querySelector(":scope > .spacer").getBoundingClientRect().width;  // it grows, the parts do not
}

/**
 * The room kept for «n need you», as far as what is drawn does not take it: two digits, its words while the line has
 * them, and, with nobody, the gap before them.
 * @returns {number} in pixels; 0 while the number, or its words, take as much
 */
function kept() {
  const room = parts.room.getBoundingClientRect().width;             // in the box they stand in
  if (parts.need.hidden) return room + parseFloat(getComputedStyle(parts.head).columnGap);  // nobody: all of it
  return Math.max(0, room - parts.need.getBoundingClientRect().width);  // one digit: the other's
}

/**
 * Narrow the controls' boxes by what does not fit and no more, alike, down to their least width.
 * @param {number} over the pixels that do not fit
 * @returns {boolean} true: it fits now
 */
function slim(over) {
  const all = [...parts.head.querySelectorAll(".ctl")].filter((el) => el.getClientRects().length);  // those drawn
  const whole = parseFloat(getComputedStyle(parts.head).getPropertyValue("--control"));  // a box's own width
  const sign = all[0].querySelector(".icon").getBoundingClientRect().width;  // as wide as they are drawn now
  const air = parseFloat(getComputedStyle(parts.head).getPropertyValue("--s6"));  // between two of them, at the zoom
  const least = Math.min(whole, Math.max(whole * LEAST, REAL, sign + air));  // under it a press misses, or they touch
  const width = Math.max(least, Math.floor((whole - over / all.length) * 4) / 4);  // in quarters of a pixel
  parts.head.style.setProperty("--slim", `${width}px`);              // bar.css
  return (whole - width) * all.length >= over - 0.5;                 // enough, or not
}

/**
 * The arrow at the head's end as drawn now: the keep arrow while the bar is a peek, else the chevron (`fit` measures a
 * drawn head only). Both have the same 24 px box.
 * @returns {HTMLElement} the one of the two the sheets draw
 */
function endArrow() {
  return parts.keep.getClientRects().length ? parts.keep : parts.hide;  // a box only while it is drawn
}

/**
 * One step of `GIVES_WAY` given away or back: the gaps between the parts (`near`), the air in the controls' boxes
 * (`slim`), the tracking of every heading of the bar (`tight`), some of their size (`small`), the pencil and the
 * history behind the dots (`tools`), or a part not drawn (`no-room`); never the pencil while the edit mode is on: it is
 * the way out, and there are no dots then.
 * @param {string} name a name of `GIVES_WAY`
 * @param {boolean} away given away
 */
function giveWay(name, away) {
  const bar = parts.head.closest("#bar");                            // whose headings are alike
  if (name === "tracking") bar.classList.toggle("tight", away);      // their capitals without their spacing
  else if (name === "size") bar.classList.toggle("small", away);     // and nearer to the text's size
  else if (name === "gaps") parts.head.classList.toggle("near", away);  // 3 px for 10
  else if (name === "boxes") parts.head.classList.toggle("slim", away);  // narrower (`slim`), their drawings whole
  else if (name === "words") for (const el of [parts.words, parts.roomWords]) el.classList.toggle("no-room", away);
  else if (name === "tools") {                                       // two for one
    const held = edit.isOn();                                        // the pencil stays
    parts.history.classList.toggle("no-room", away);                 // behind the dots, or by its key
    parts.pencil.classList.toggle("no-room", away && !held);         // behind them, or in their place
    parts.dots.classList.toggle("no-room", !away || held);           // where they are needed
  } else parts[name].classList.toggle("no-room", away);              // its words kept
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element
 * @param {string} name the property
 * @param {*} value its value
 */
function set(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}
