// The line of a group in the session list: a chevron in the signs' column and the group's name; folded, how many
// sessions it has, in words, the dot of the one that asks most and «needs you» in the words of the list's head; open it
// has none of these: its rows stand there. A press on it folds the group or opens it again, at once; the second of a
// double press on its name puts the fold back and opens the name's field, as on a session's (not on a CLI's heading). A
// press on «needs you» opens the session that waits, as a press on its row does. Folded over the session in front its
// name is strong. Its sessions begin a step to the right of its name (groups.css), and a free step ends them
// (`.group-end`): that is where the group ends for the eye and for a drag (js/row_drag).
//
// While the list shows only what matches some words, a folder or «Working» the name is a plain word over the rows
// found: no chevron, no press, nothing folded (js/group_rows). In the edit mode the line has a row's two arrows
// (js/row_move) and one press on its name opens the name's field; it has no trash.
//
// A CLI's heading, while the list stands by CLI, is drawn here too (js/heading): the same line with its sign before one
// word, the CLI's name or its account's, the same in every width. Its loose sessions and the groups under it begin
// under that word, and it has the two arrows too. A group with sessions of two CLIs has a line under each: each part has
// an id of its own.
//
// The elements live as long as their group is drawn and are patched in place, as the rows are (js/sessions, which asks
// for them and places them). A press on the line leaves the keys where they are.
import { mute, write } from "./aria.js";                             // what a reader is told, or not
import * as edit from "./edit.js";                                   // the edit mode: a press on a name
import * as acts from "./group_acts.js";                             // the one way out
import { stopped } from "./line_stop.js";                            // the one the arrows are on
import * as names from "./group_name.js";                            // the field of a name
import { every, urgent, within } from "./group_rows.js";             // both levels; what one says; who is in it
import { signEl } from "./cli_sign.js";                              // a CLI's sign, on its heading
import { heading } from "./heading.js";                              // what a CLI's heading has of its own
import { openRow } from "./keys.js";                                 // a press on «needs you»: a row's
import { icon, span } from "./look.js";                              // the look's small builders
import { pinMark } from "./pin.js";                                  // a pinned row's mark, here after the count
import { arrow, CONTROL } from "./row_move.js";                      // a row's two arrows
import { getState } from "./store.js";                               // the rows as last pushed

const MENU = "menu-open";                                            // the class of the line whose menu is open
const lines = new Map();                                             // a group's id → its line, while drawn
const ends = new Map();                                              // a group's id → the free step under its sessions
const TWICE = 500, NEAR = 6;                                         // ms and px: a second press belongs to the first
let first = null;                                                    // the last press that folded by a name: its group,
                                                                     // how the fold was, when, where, what was sent

/**
 * Listen for the presses on the lines, once (`js/sessions`).
 * @param {HTMLElement} rows the list's region
 * @param {function(): boolean} dragged whether the press that ended carried something: it is no line's press then
 */
export function mount(rows, dragged) {
  rows.addEventListener("click", (ev) => {                           // a line's, or the second one of its name
    if (dragged()) return;                                           // it carried something
    if (second(ev)) return rename();                                 // wherever the fold has moved the line
    const id = lineAt(ev);                                           // the line under it
    if (id) press(id, ev);                                           // folded, open again, or who waits
  });
  rows.addEventListener("mousedown", (ev) => {                       // the keys stay where they are …
    if (lineAt(ev) && !document.activeElement.matches("input")) ev.preventDefault();  // … but for a field, left by it
  });
  new ResizeObserver(fit).observe(rows);                             // another width of the bar
  document.addEventListener("ade:edit", fit);                        // the edit mode's arrows came or went
  if (document.fonts) document.fonts.addEventListener("loadingdone", fit);  // a font arrived: new widths
}

/**
 * What gives way where a line is short of room for its name: «needs you». Its dot says it alone (`tight`, groups.css)
 * and a press on it opens the one that waits. A name that is still too long ends in dots; how many it has stays.
 */
export function fit() {
  const all = [...lines.values()];                                   // drawn now, or a moment ago
  all.forEach((el) => el.classList.remove("tight"));                 // measured as they would stand, all in one layout
  all.filter((el) => el.parts.need.textContent && !named(el)).forEach((el) => el.classList.add("tight"));  // the dot
}

/**
 * Whether the name on a line has the room it takes.
 * @param {HTMLElement} el the line
 * @returns {boolean} false: it ends with three dots
 */
function named({ parts: { name } }) {
  const words = document.createRange(); words.selectNodeContents(name);  // its text, whole
  const takes = words.getBoundingClientRect().width, has = name.getBoundingClientRect().width;  // one, and the other
  return !name.getClientRects().length || takes <= has + 0.5;        // to a rounding; one not drawn lacks nothing
}

/**
 * What each line shows, as plain values: a push that changes none of them draws nothing.
 * @param {object[]} blocks `group_rows.blocks`
 * @param {?string} lit the selected session, when the list draws one so
 * @returns {object[]} one for each group drawn
 */
export function views(blocks, lit) {
  const line = stopped(getState(), blocks);                          // the arrows are on it, or null
  return every(blocks).filter((one) => one.group).map(({ group, plain, folded, rows, shown, inner }) => ({
    stop: group.id === line,                                         // the arrows are on it
    heading: heading(getState(), group),                             // a CLI's: its sign and what goes with it, or null
    id: group.id, name: group.name, count: rows.length, pinned: Boolean(group.pinned), plain, folded,  // as pushed
    hides: inner && !folded ? 0 : rows.length - shown.length,        // those not drawn; a heading's parts say theirs
    ...urgent(rows), front: folded && rows.some((row) => row.key === lit),  // folded over the session in front
  })).map((one) => (one.heading ? { ...one, name: one.heading.name } : one));  // a CLI's name, or its account's
}

/**
 * The list's elements with the groups' lines among them, each patched to what it shows now; the lines and the ends of
 * the groups that are gone forgotten.
 * @param {object[]} blocks `group_rows.blocks`
 * @param {object[]} shown `views` of the same blocks
 * @param {function(object): HTMLElement} rowOf the element of a row
 * @returns {HTMLElement[]} from the top
 */
export function elements(blocks, shown, rowOf) {
  const byId = new Map(shown.map((view) => [view.id, view]));        // what each line shows
  for (const kept of [lines, ends]) for (const id of [...kept.keys()]) if (!byId.has(id)) kept.delete(id);  // gone
  const drawn = ({ group, shown: rows, inner }) => {                 // a loose row, a group, a heading: `namesOf`
    if (!group) return rows.map(rowOf);                              // a loose row
    const inside = inner ? inner.flatMap(drawn) : rows.map(rowOf);   // under its line
    return [patched(byId.get(group.id)), ...inside, ...(inner || inside.length ? [endOf(group.id)] : [])];  // the step
  };                                                                 // under it; none under a group's line alone
  return blocks.flatMap(drawn);                                      // from the top
}

/**
 * The lines already on the page, patched where they are (a row is held: no element moves).
 * @param {object[]} shown `views`
 */
export function patch(shown) {
  shown.filter((view) => lines.has(view.id)).forEach(patched);       // their words and dots
}

/**
 * The line whose menu is open keeps the band a pointer gives it (`js/group_menu`).
 * @param {?string} id the group, or null: no menu open
 */
export function band(id) {
  for (const [each, el] of lines) el.classList.toggle(MENU, each === id);  // that one alone
}

/**
 * A press on a line: «needs you» opens the session that waits; anywhere else the group is folded, or open again; in the
 * edit mode a press on the name opens its field.
 * @param {string} id the group
 * @param {MouseEvent} ev the press
 */
function press(id, ev) {
  const group = acts.find(id), on = ev.target;                       // as last pushed; what was pressed
  if (!group) return;                                                // it is gone
  if (edit.isOn() && !group.sources && on.closest(".group-name")) return names.open(id);  // renamed, as a row is there
  const asks = on.closest(".group-need, .tight > .dot");             // the words, or the dot that stands for them
  const waits = asks && getState().rows.filter(within(getState(), id)).find((row) => row.orange);  // who
  if (!waits) return fold(group, ev);                                // the other way
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the keys then follow it to its pane,
  openRow(waits.key);                                                // as at a press on its row
}

/**
 * A group folded, or open again, at once; a press on a name is kept a moment, for a second one there (`second`).
 * @param {object} group the group as pushed
 * @param {MouseEvent} ev the press
 */
function fold({ id, folded, sources }, ev) {
  const sent = acts.set(id, { folded: !folded });                    // no waiting for a second press
  const named = !sources && ev.target.closest(".group-name");        // a CLI's heading has no name to give
  first = named ? { id, folded, at: ev.timeStamp, x: ev.clientX, y: ev.clientY, sent } : null;  // for the second
}

/**
 * Whether a press is the second one on a group's name. The fold may have moved the rows under the pointer meanwhile (a
 * list that got shorter at its end): the press is no row's then either (js/sessions asks at its down).
 * @param {MouseEvent} ev the press
 * @returns {boolean} true: right after the first one, at its place
 */
export function second(ev) {
  return Boolean(first) && (ev.detail === 2 || ev.timeStamp - first.at < TWICE)  // the desktop's count, or soon after:
                                                                     // the count begins anew over another element
    && Math.hypot(ev.clientX - first.x, ev.clientY - first.y) < NEAR;  // the hand has not gone elsewhere
}

/**
 * The second press on a name: the fold as it was before the first, once that one was answered, and the name's field.
 */
async function rename() {
  const { id, folded, sent } = first;                                // the one pressed
  first = null;                                                      // a third press is a new one
  names.open(id);                                                    // typed at once
  await sent;                                                        // two commands never pass each other
  acts.set(id, { folded });                                          // as it was
}

/**
 * The group whose line is under a press; none for a field, an arrow or a plain word.
 * @param {MouseEvent} ev the press
 * @returns {?string} its id
 */
export function lineAt(ev) {
  const on = ev.target instanceof Element ? ev.target : null;        // where it landed
  if (!on || on.closest(`input, .${CONTROL}`)) return null;          // theirs
  const line = on.closest(".group-line:not(.plain)");                // a line that answers
  return line ? line.dataset.key : null;                             // by its id
}

/**
 * The line of a group, the one kept for it patched in place, or a new one.
 * @param {object} view what it shows (`views`)
 * @returns {HTMLElement} the line, placed by the list
 */
function patched(view) {
  const el = lines.get(view.id) || built(view), { parts } = el;      // kept since the last push
  el.classList.toggle("plain", view.plain);                          // a word, or a line that answers
  el.classList.toggle("stop", view.stop);                            // the arrows are here
  el.classList.toggle("folded", view.folded);                        // its end is said, its sessions are not drawn
  el.classList.toggle("front", view.front);                          // it stands over the session in front
  el.classList.toggle("pinned", view.pinned && !view.plain);         // the pin after its count
  if (el.dataset.holds !== String(view.hides)) el.dataset.holds = view.hides;  // «… n more» counts sessions
  const face = view.folded ? "chevron-right" : "chevron-down";       // which way it goes
  if (parts.mark.dataset.face !== face) { parts.mark.dataset.face = face; parts.mark.replaceChildren(icon(face)); }
  if (names.naming() !== view.id) set(parts.name, view.name);        // a field in its place survives a push
  const many = `${view.count} session${view.count === 1 ? "" : "s"}`;  // how many, in words
  set(parts.count, view.folded ? many : "");                         // open: they stand there themselves
  if (view.heading) headed(el, view.heading);                        // a CLI's: its sign, its hint
  const says = view.folded ? view : { words: "", dot: "", tone: "dim" };  // open: its sessions say it themselves
  set(parts.need, says.words);                                       // «needs you», «2 need you», or nothing
  set(parts.dot, says.dot);                                          // the one that asks most
  if (parts.dot.className !== `dot ${says.tone}`) parts.dot.className = `dot ${says.tone}`;  // in its tone
  const need = view.need ? `, ${view.need} ${view.need === 1 ? "needs" : "need"} you` : "";  // who waits, open or not
  const called = view.heading ? said(view.heading) : view.name;      // whose, in one breath
  write(el, { role: view.plain ? null : "button", "aria-expanded": view.plain ? null : !view.folded,
    "aria-label": view.plain ? null : `${called}, ${many}${need}${view.front ? ", the one in front inside" : ""}` });
                                                                     // a plain word is read as it stands
  return el;                                                         // placed by the caller
}

/**
 * What a CLI's heading has of its own: its sign before the word, and what a rested pointer is told.
 * @param {HTMLElement} el the line
 * @param {{cli: ?object, hint: string}} head as `js/heading` says it
 */
function headed(el, { cli, hint }) {
  const { sign } = el.parts, face = JSON.stringify(cli);             // where it stands; what is to be drawn
  if (sign.dataset.face !== face) { sign.dataset.face = face; sign.replaceChildren(...(cli ? [signEl(cli)] : [])); }
  if (el.title !== hint) el.title = hint;                            // written only when it changed
}

/**
 * A heading's name as it is heard, where no sign says the CLI: whole, with no dot in it; «Others» with those it is of.
 * @param {{name: string, whole: string, hint: string}} head as `js/heading` says it
 * @returns {string} `Claude Code work`, `Others codex, pi`
 */
function said({ whole, hint }) {
  return [whole.replace(" · ", " "), hint === whole ? "" : hint].filter(Boolean).join(" ");  // in one breath
}

/**
 * A new line, its parts empty.
 * @param {{id: string, heading: ?object}} view the group; a CLI's heading has a sign, and no pin
 * @returns {HTMLElement} the line; its parts are kept on it as `parts`
 */
function built({ id, heading: head }) {
  const el = document.createElement("div");                          // one line of the list
  el.className = "group-line";                                       // groups.css
  el.dataset.key = id;                                               // read by the listeners and by the list
  const parts = { mark: span("group-mark"), name: span("group-name"), count: span("group-count"),
    need: span("group-need"), dot: mute(span("dot")), sign: span("group-sign") };
  const left = head ? [parts.sign, parts.name, parts.count] : [parts.name, parts.count, pinMark()];
  el.append(parts.mark, ...left, span("spacer"), parts.need, parts.dot, arrow(id, -1), arrow(id, 1));  // the
                                                                     // arrows in the edit mode alone (order.css)
  el.parts = parts;                                                  // for `patched`
  lines.set(id, el);                                                 // kept
  return el;                                                         // filled by the caller
}

/**
 * The free step under a group's sessions.
 * @param {string} id the group
 * @returns {HTMLElement} the step
 */
function endOf(id) {
  if (!ends.has(id)) {                                               // a new one
    const el = mute(document.createElement("div"));                  // nothing to read
    el.className = "group-end";                                      // its height (groups.css)
    el.dataset.key = `${id}:end`;                                    // a name of its own, for the list's place
    el.dataset.holds = "0";                                          // no session
    ends.set(id, el);                                                // kept
  }
  return ends.get(id);                                               // placed by the caller
}

/**
 * Write a text only when it differs.
 * @param {HTMLElement} el the element
 * @param {string} text its text
 */
function set(el, text) {
  if (el.textContent !== text) el.textContent = text;                // only what changed
}
