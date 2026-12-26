// The session list in `#sessions`: its head (`js/sessions_head`: the count, `+`, «n need you»); rows with
// the status dot, the folder, the state words and `+n,-n`, all as pushed in `state.rows`. A click or ↵ sends `select`.
// A click does what ↵ does (`select … now`, the backend opening the row from a fresh read and
// waking one that is not running); the keys follow it to the terminal when it gets a pty (`js/keys`, `openRow`).
// The page draws what changed: the head is built once and its words patched; a row's element lives
// as long as its key is listed, and a push changes only the parts of it that changed; one listener on the list takes
// a press by the row key under the pointer at its down and at its up, whatever a push did to the elements between.
// The label folds the list (`collapse sessions`, as Files' label does): the backend keeps the fold in
// `view.collapsed`; while it holds `sessions` the rows and `… n more` are hidden and the head stays whole. The keys do
// what they do unfolded, as with Files folded: ↑ ↓ still move the selection (the top line names it), ↵ opens it.
// How long who waits has waited is the backend's words (`row.waited`, `state.waited`), each drawn in an element of its
// own after the words and after «n need you», which keep exactly their text.
// A first press of restart (`js/twice`) is drawn in place of its row's words and wait, the folder (or a layer's own
// start of the line) before them kept: `r again to restart · esc cancel`, the chord as the menu draws it; the list
// draws again when the pending press changes (`ade:twice`); `d again to hide · esc cancel` the same way, or what it
// ends, whole at every width (`js/hide_words`).
// The edit mode (`js/edit`): its pencil and tag stand beside `+`; in the mode a press on a row selects it (its name
// too) and opens nothing. A double press on a name renames it, the mode on or off; the name of the row being renamed
// is left alone by a push, and a press or a double press in its field is no row's.
// Claude Code's agent view keeps a row of its own first in the list (`js/view_row`, `data-key` `agents`), before every
// session row, while the backend keeps its place; a press on it is its own (never a session's, never renamed), and
// while it is lit the list shows its top.
// A right press on a row or on the list's ground opens its menu (`js/sessions_menu`, which listens itself); a row drawn
// again while its menu is open gets its band back (`menu.row`, after its class is written).
// A pinned row (`js/pin`) is drawn where the backend puts it, its class `pinned`, the pin before its dot (the mark,
// drawn by the sheet from that class); in the edit mode its pin control stands there instead, before its
// trash, and a press on it is no row's. A pin or an unpin of the selected row brings it into view.
// A press that moves up or down drags the row (`js/row_drag`): it opens nothing then, and while the row is held a push
// patches the rows where they are; the real order is drawn when the hold ends (`drag.turn`). In the edit mode a row has
// two arrows too (`js/row_move`), the last of its first and of its second line.
// What a screen reader is told of the list, its rows and the one the keys are on is written after each draw
// (`js/sessions_said`); what it says of a row is written with the row, its dot kept from it.
import { mute, write } from "./aria.js";                             // what a reader is told, or not
import "./breath.js";                                                // one phase for every working mark (no call)
import { show } from "./apart_out.js";                               // a session's own window
import { openRow } from "./keys.js";                                 // a click: the open, the keys after it
import { chordWord } from "./keymenu.js";                            // a chord as drawn
import * as lines from "./group_line.js";                            // the groups' lines among the rows
import { drawn as nameDrawn, naming } from "./group_name.js";        // a new group's field waits for its line
import { blocks, every, fronts } from "./group_rows.js";             // which rows stand under a group, which are drawn
import * as edit from "./edit.js";                                   // the edit mode: a press, a rename
import * as filter from "./filter.js";                               // the filter's line and its hidden entries
import * as offer from "./first_offer.js";                           // the first start's: the sessions elsewhere
import * as folders from "./filter_folders.js";                      // the folders offered before the rows
import { stand, stopped } from "./line_stop.js";                     // the group's line the arrows are on
import { anew } from "./list_top.js";                                // the person changed what the list shows
import { span } from "./look.js";                                    // the look's small builder
import { fitRow, rowForms } from "./hide_words.js";                  // what a hide pressed once says, whole
import * as head from "./sessions_head.js";                          // the head: its words, its controls, its room
import * as reader from "./sessions_said.js";                        // the list as a screen reader hears it
import * as menu from "./sessions_menu.js";                          // the rows' menu: a redrawn row's band
import * as pin from "./pin.js";                                     // the edit mode's pin control; the mark
import * as apart from "./row_apart.js";                             // a row whose session has its own window
import * as drag from "./row_drag.js";                               // a row dragged up or down
import { holds } from "./row_drag_out.js";                           // the one carried out of the bar
import * as move from "./row_move.js";                               // its arrows, the way back
import { changed } from "./same.js";                                 // what was drawn last
import { makeNativeList } from "./scroll_native.js";               // scrolled by the browser, no thumb drawn
import { viewOf } from "./pane_views.js";                            // a view in the pane: no row drawn selected
import * as problemLine from "./problem_line.js";                    // what is wrong, over the rows
import { beforeDot, put } from "./row_marks.js";                     // the marks before its dot; the sign of its CLI
import { getState } from "./store.js";                               // the last push, drawn again for a pending press
import { tell } from "./told.js";                                    // the line a screen reader hears
import { pressed as pendingPress } from "./twice.js";                // a first press of restart
import * as rowLine from "./row_line.js";                            // its second line, the state under its dot
import { drawn } from "./row_words.js";                              // a row's words and marks, one rule
import * as viewRow from "./view_row.js";                             // the agent view's row, first
import { byCli, drawnRows } from "./whole_order.js";                 // under headings; the rows there are, or those left

let list = null;                                                     // the rows
let region = null;                                                   // `#sessions`, which takes the focus
let wantFocus = false;                                               // asked while the bar was hidden
let rowsEl = null;                                                   // the list's region (`.rows`)
let lastSelected;                                                    // the selection at the last draw (none yet)
let lastPinned = false;                                              // whether that row was pinned at the last draw
let selectedAt = -1;                                                 // its element's index at the last draw
let elements = [];                                                   // the list's elements, as placed last
let toReveal = true;                                                 // the selection still to bring into view
let viewLit = false;                                                 // the agent view's row lit at the last draw
let keep = false;                                                    // brought into view, not scrolled away since
const rowEls = new Map();                                            // a row's key → its element, while listed
let pressed = null;                                                  // the row key under the pointer at its down
let folded = false;                                                  // the view folds the list (as last drawn)
let emptyLine = null;                                                // the line of a list with no own session

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  region = el;                                                       // kept for `focus`
  el.tabIndex = 0;                                                   // focus in the bar: the key map applies
  const problem = problemLine.build();                               // the list's problem, said, never hidden
  const rows = document.createElement("div");                        // the list itself
  rows.className = "rows";                                           // fills what is left
  el.append(head.build(() => folded), filter.line(), problem, rows);  // in the region; the filter's line
  emptyLine = Object.assign(document.createElement("div"), { className: "empty-own", hidden: true });  // no own session
  problem.after(offer.build(), emptyLine);                           // where the rows would be, under the problem
  list = makeNativeList(rows);                                       // scrolled by the browser; keys reveal
  rowsEl = rows;                                                     // read for `list-overflow` (js/scroll_native)
  drag.mount(rows, list, { lifted: () => { pressed = null; }, draw: () => render(getState()) });  // no press any more
  move.mount(el);                                                    // the way back, under the rows
  lines.mount(rows, drag.dragged);                                              // a group's line: folded, or open again
  reader.mount(el);                                                  // every part is there
  rows.addEventListener("pointerdown", (ev) => {                     // by key
    pressed = ev.button === 0 ? keyAt(ev) : null;                    // the row it may press
    if (lines.second(ev)) pressed = null;                            // a name's second press, whatever is under it now
    else if (!apart.asks(ev)) drag.press(ev, pressed ?? (ev.button === 0 ? lines.lineAt(ev) : null));  // or lift it,
                                                                     // once it moves; a group's line
  });
  rows.addEventListener("mousedown", (ev) => { if (apart.asks(ev)) ev.preventDefault(); });  // the keys stay where they were
  rows.addEventListener("pointerup", (ev) => {                       // the same row under it: a press
    const key = ev.button === 0 ? keyAt(ev) : null;                  // the row under the pointer now
    const onName = !!(ev.target instanceof Element && ev.target.closest(".name"));  // on its name (selects there too)
    if (key !== null && key === pressed) pressRow(key, onName, ev);  // a press on that row
    pressed = null;                                                  // used
  });
  rows.addEventListener("dblclick", (ev) => {                        // a double press: on a name, the rename
    const key = apart.asks(ev) || naming() !== null ? null : keyAt(ev);  // as a press takes it; none in a field,
                                                                     // nor where this press opened a group's
    if (key !== null && key !== viewRow.KEY && ev.target instanceof Element && ev.target.closest(".name")) {
      edit.doublePress(key);                                         // on or off; the view's row is never renamed
    }
  });
  new ResizeObserver(() => follow(keep)).observe(rows);              // a new room: a selection to show, or kept
  rows.addEventListener("wheel", () => { keep = false; }, { passive: true });  // the person scrolls: the place is theirs
  window.addEventListener("resize", () => { keep = false; });        // a new window keeps the place, as always
  document.addEventListener("ade:twice", () => { if (getState()) render(getState()); });  // a pending press changed
  document.addEventListener("ade:line-stop", () => { toReveal = true; render(getState()); });  // the arrows reached one
  el.addEventListener("focusout", (ev) => { if (!el.contains(ev.relatedTarget)) stand(getState(), null); });  // left
  document.addEventListener("ade:edit-armed", () => { if (getState()) render(getState()); });  // a row's control
  document.addEventListener("ade:folders", (event) => {              // the filter's rest turned, or ↓ left the offer
    if (event.detail === "reveal") toReveal = true;                  // onto the row selected already: into view
    if (getState()) render(getState());                              // drawn now
  });
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  drag.check(state);                                                 // a held row dropped, or gone: the hold ends
  head.draw(state);                                                  // the count, «n need you»
  filter.render(state);                                              // the line, while the view holds a text
  drawFold(state.view.collapsed.includes("sessions"));               // the label folded the list, or not
  problemLine.draw(state.rows_problem);                              // the list failed or changed shape
  offer.render(state);                                               // in its place, at a first start
  drawEmpty(state);                                                  // no own session, and nothing failed
  const rows = drawnRows(state), stood = blocks(state, rows);        // all, or what is left; the groups among them
  const lit = viewOf(state) ? null : state.view.selected;            // none drawn selected while a view runs
  const heads = lines.views(stood, lit), views = rowViews(state, stood, lit);  // what each line and row shows
  const extra = filter.hiddenRows(state), agents = viewRow.drawn(state);  // the history's matches; the view's row
  const now = [views, heads, state.search, agents, folders.offer(state), drag.turn(), state.settings.vars];  // drawn
  if (changed("sessions.rows", now)) {                               // a row, the offer changed; a hold began or ended
    const seated = edit.follow(state);                               // a session being renamed may be on a new row
    if (drag.holding()) {                                            // a row is held: words and dots, no row moved
      views.filter((v) => rowEls.has(v.key)).forEach(patched);       // the rows drawn already
      lines.patch(heads);                                            // and the groups' lines
      drag.patched();                                                // the held one's look, written over
    } else {
      const first = agents ? [menu.row(viewRow.element(agents), viewRow.KEY)] : [];  // first, before every session row
      const byKey = new Map(views.map((view) => [view.key, view]));  // each row's
      const own = lines.elements(stood, heads, (row) => patched(byKey.get(row.key)));  // the rows, the groups' lines
      elements = [...first, ...folders.elements(state), ...own, ...extra];  // the offer before them
      list.setRows(elements, drag.anchor());                         // a dropped one in sight
      nameDrawn(); seated();                                         // a group just made: its name can be typed
      lines.fit();                                                   // a CLI's heading: its name whole, or its sign alone
      for (const key of [...rowEls.keys()]) if (!rowEls.get(key).isConnected) rowEls.delete(key);  // rows gone
    }
  }
  const armed = [...views, agents].find((v) => v && v.pending);      // a press that waits for its second
  const one = armed && rowEls.has(armed.key) && state.rows.find((row) => row.key === armed.key);  // on a session
  const place = one ? rowEls.get(one.key) : armed && armed === agents && viewRow.element(agents);  // or the view's row
  if (place) fitRow(place, one ? asked(state, one) : viewRow.forms());  // its words whole, whatever the bar's width
  if (changed("sessions.armed", armed ? [armed.key, armed.pending] : null) && armed) tell(armed.pending);  // heard once
  move.draw(state);                                                  // the arrows that lead somewhere, the way back
  fromTop(state);                                                    // narrowed, widened, or standing another way
  const pinnedNow = state.rows.some((row) => row.key === state.view.selected && row.pinned);  // the selected row's pin
  if (move.arrived(state) || state.view.selected !== lastSelected || pinnedNow !== lastPinned) toReveal = true;  // a
  lastPinned = pinnedNow;                                            // new selection, or it moved: to bring into view
  if (agents && agents.lit && !viewLit) toReveal = true;             // the view's row lit now: the list's top
  viewLit = Boolean(agents && agents.lit); lastSelected = state.view.selected;  // for the next draw
  const shown = stopped(state, stood) || (viewLit ? viewRow.KEY : fronts(stood, lastSelected) || lastSelected);
                                                                     // kept in sight: a line stood on, or folded over it
  selectedAt = elements.findIndex((el) => el.matches(".row, .group-line") && el.dataset.key === shown);  // where it is
  follow(); drag.drawn();                                            // in view, when it moved; a drop's rows slid there
  reader.draw();                                                     // the rows as they stand now
  if (wantFocus && !document.getElementById("bar").hidden) focus();  // shown for real now (a peek: not)
}

/**
 * What each row drawn shows, from the top.
 * @param {object} state `model/state.State`
 * @param {object[]} stand `group_rows.blocks` of the rows the list shows
 * @param {?string} lit the row drawn selected, if any
 * @returns {object[]} `row_words.drawn` of each, a group's session a step to the right; by CLI none has its CLI's sign,
 *   which its heading has once
 */
function rowViews(state, stand, lit) {
  const by = byCli(state) && !state.view.only_leading;                                           // under headings
  const extra = (row, group) => `${group ? " in-group" : ""}${holds(row.key) ? " outside" : ""}`;  // its group's line; dim
  return every(stand).flatMap(({ group, shown, inner }) => (inner ? [] : shown).map((row) => {  // none inside a folded
                                                                     // one; a heading's are its blocks'
    const view = drawn(row, row.key === lit, asked(state, row)[0] || "");  // its words and marks
    return { ...view, ...(by ? { cli: null } : {}), cls: view.cls + extra(row, group) };  // where it is
  }));
}

/**
 * The words of a press that waits for its second on a row, the longest first: a hide's say what it ends.
 * @param {object} state `model/state.State`
 * @param {object} row `model/state.RowState`
 * @returns {string[]} [] with none
 */
function asked(state, row) {
  const held = pendingPress();                                       // a first press waiting for its second
  const runs = held && held.row === row.key && held.words && Object.values(state.keys).includes(held.value);  // a
                                                                     // command for this row's session, not `bring`
  if (runs && held.value !== "hide") return pendingForms(state.keys, held);
  if (runs) return rowForms(row, chordWord(state.keys, "hide"));     // `d`
  return edit.armedRow() === row.key ? rowForms(row, "") : [];       // its trash pressed once
}

/**
 * The list from its first row when the person changed what it shows (`js/list_top`), and when the filter's line opens,
 * so that its offer is first in view; the selection is then no longer held in view at the room the line itself takes, nor
 * brought there by the offer's own lines when it was waiting for a list that scrolls (`follow`). One made in the same
 * push is. Never while a row is held or a name is typed: the rows stay under the hand.
 * @param {object} state `model/state.State`
 */
function fromTop(state) {
  if (!anew(state) || drag.holding() || edit.renaming() !== null || naming() !== null) return;  // as it is
  list.scrollTo(0);                                                  // the first row, or the offer's first line
  keep = toReveal = false;                                           // neither the selection shown nor one that waits
}

/**
 * A press on a row: the agent view's row presses itself, the list's keys first (never `edit.press`: in the edit mode
 * it sends nothing); a session row is selected in the edit mode, else opened as ↵ opens it. Either way the filter's
 * highlight ends first (`filter.pressed`). A press with Ctrl, or Cmd on macOS, asks for the session's own window
 * (`js/row_apart`) and changes nothing here, the edit mode or not.
 * @param {string} key the row pressed
 * @param {boolean} onName the press was on its name
 * @param {PointerEvent} ev its release
 */
function pressRow(key, onName, ev) {
  if (key !== viewRow.KEY && apart.asks(ev)) return show(key);       // opened, or brought to the front; a refusal said
  filter.pressed();                                                  // the filter's highlight, if any, ends
  if (key === viewRow.KEY) { focus(); return viewRow.press(); }      // the view's own; the pane may take the keys
  if (!edit.press(key, onName)) { focus(); openRow(key); }           // ↵'s, outside the mode. The list first: a session
                                                                     // that is open already has the keys at once
}

/**
 * Bring the selected row into view at the first draw and when the selection changed since the last draw (a click, an
 * arrow, a selection made elsewhere); a push that leaves the selection where it was never moves the list. A
 * selection made while every row fits (the panels re-rooting after a click, the bar hidden) waits, here
 * and at each new room of the list, until the list scrolls: only then is there a place to bring it to. Which
 * selection is still to show is this page's own. A selection brought into view stays in view at a new room of the list
 * (the bar's split follows the other sections' contents, which arrive after the selection) until the person scrolls
 * or the window changes size (the place is kept then, as it always was).
 * @param {boolean} [kept] a new room, the selection kept in view since it was brought there
 */
function follow(kept = false) {
  if (!(toReveal || kept) || selectedAt < 0 || region.offsetParent === null) return;  // nothing to show, not listed,
                                                                     // bar hidden
  if (folded || drag.holding()) return;                              // folded: shown once the list is back (its size);
                                                                     // a row held: once it is dropped
  if (!rowsEl.classList.contains("list-overflow")) return;           // every row in view: it waits
  list.reveal(selectedAt);                                           // wholly in view
  toReveal = false; keep = true;                                     // until the selection moves again; kept in view
}

/**
 * Put the keyboard focus in the list (the key map then applies). Asked while the bar is hidden (the reserved
 * chord sends `unfold`, whose state arrives a moment later), it is taken once the list is drawn on screen.
 */
export function focus() {
  if (!region) return;                                               // not mounted
  wantFocus = region.offsetParent === null;                          // hidden: a hidden element takes no focus
  if (!wantFocus) region.focus();                                    // `js/keys` reads keys outside the terminal
}

/**
 * The fold as the view holds it: the section gives its room away (`#sessions.collapsed`, bar.css) and its rows and
 * `… n more` are hidden; the head stays. Unfolded, the list lays itself out again where it was (its size observed).
 * @param {boolean} on the view folds the list
 */
function drawFold(on) {
  if (on === folded) return;                                         // drawn already
  folded = on;                                                       // as the view says
  region.classList.toggle("collapsed", on);                          // its room to the others
  rowsEl.hidden = on;                                                // the rows and their hint
}

/**
 * The line of a list with no own session: one dim line, never while the list could not be
 * read (a failure is said, never drawn as an empty state); the chord is the key map's.
 * @param {object} state `model/state.State`
 */
function drawEmpty(state) {
  const none = state.rows.length === 0 && !state.rows_problem;      // nothing own, and the list was read
  set(emptyLine, "hidden", !none);                                   // drawn only then
  const key = chordWord(state.keys, "page:new") || "+";              // the new-session panel's chord
  set(emptyLine, "textContent", none ? `no session here yet: ${key} starts one, or opens one that runs elsewhere` : "");
}

/**
 * The words a pending first press draws in place of its row's words: `r again to restart · esc cancel`.
 * @param {object} keys `state.keys`
 * @param {{value: string, words: string}} held the value pressed once (`restart`), and what its second press does
 * @returns {string[]} the page's own words, the longest first
 */
function pendingForms(keys, held) {
  const again = `${chordWord(keys, held.value)} again`;              // the chord as the menu draws it
  return [`${again} to ${held.words} · esc cancel`, `${again} to ${held.words}`, `${again}: ${held.words}`];
}

/**
 * The element of one row, the one kept for its key patched in place (only its parts that changed), or a new one.
 * @param {object} v what the row shows (`drawn`)
 * @returns {HTMLElement} the row, placed by the list
 */
function patched(v) {
  let el = rowEls.get(v.key);                                        // kept since the last push
  if (!el) {                                                         // a new row
    el = document.createElement("div");                              // one row, two lines
    el.dataset.key = v.key;                                          // read by the list's listener and the harness
    el.append(line(span("name"), ...beforeDot(), mute(span("dot")), pin.pinControl(v.key), edit.rowControl(v.key),
      move.arrow(v.key, -1)), line(rowLine.made(true), move.arrow(v.key, 1)));  // the two lines; the
                                                                     // edit mode's controls after the dot, its arrows
    rowEls.set(v.key, el);                                           // kept
  }
  const [first, second] = el.children;                               // the two lines
  const name = first.firstElementChild, dot = first.querySelector(":scope > .dot");  // the marks between them are the sheet's
  put(el, v.cli);                                                    // its CLI's sign, before both lines
  const pinned = dot.nextElementSibling;                             // the pin control
  const where = second.querySelector(":scope > .where");             // the folder, the counts, the state
  set(el, "className", v.cls);                                       // inverse, still
  write(el, { "aria-label": v.said, "aria-description": v.more });   // heard; no hint: `js/row_box` has its facts
  menu.row(el, v.key);                                               // its band back while its menu is open
  pin.drawControl(pinned, v.pinned);                                 // «Pin …» or «Unpin …»
  if (edit.renaming() !== v.key) set(name, "textContent", v.name);   // a field in its place survives a push
  set(dot, "className", v.dotCls); set(dot, "textContent", v.dot);   // its dot
  rowLine.write(where, v);                                           // the folder, its state, or a pending press
  return el;                                                         // placed by the list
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

/**
 * The row key under the pointer, or null.
 * @param {PointerEvent} ev the press or its release
 * @returns {string|null} the row's key
 */
function keyAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const row = hit && !hit.closest(`input, .row-act, .${pin.CONTROL}, .${move.CONTROL}`) && hit.closest("#sessions .row");
                                                                     // its row; a field's or a row control's press is
                                                                     // no row's
  return row ? row.dataset.key : null;                               // by key, whatever was redrawn
}

/**
 * One line of a row: its parts side by side.
 * @param {...HTMLElement} parts left to right
 * @returns {HTMLElement} the line
 */
function line(...parts) {
  const el = document.createElement("div");                          // a line
  el.className = "line";                                             // one row of text
  el.append(...parts);                                               // in order
  return el;                                                         // placed by the caller
}


