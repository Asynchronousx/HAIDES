// The history, a panel of its own (chosen on pictures): the hidden sessions as the backend answers `history` when
// the panel opens (the last
// hidden first, fifty at most), in the pane's place as the three other panels. Opened by its control in the Sessions
// head (`headControl`, lit while the panel is open) and by `h` (`page:history`, `js/keys`); closed by Esc, by its
// control, and by whatever closes a panel (`js/panels`); another panel taking the centre lets it go
// (`ade:panel-shown`), as the settings and help panels do.
// Drawn: a dim head (at its right, while a row is listed, «forget all»: pressed twice as a row's forget, its pending
// words «again to forget all · esc cancel» in place of the head's note, then `forget-all` once with the rows listed, no
// other forgotten), one box of rows, each `name · folder · since` (the name strong, the rest dim) and under it its
// first prompt's opening words (dim; in `text` on the highlighted row), at the right two controls: restore (one press)
// and forget (pressed twice: its pending press this module's own, five seconds, «again to forget · esc cancel»
// in place of the prompt: a push redraws the list and must not cancel it). The highlighted row is drawn by the
// panels' one chosen rule (panel.css). Each row has its CLI's sign before the name, whatever the list draws («Sessions»
// in Settings is the list's): what is hidden is of any time, and a restored one goes on in that CLI. When they are of
// several accounts the head has under it the row of signs the list has (`js/cli_signs`): a press leaves an account's
// out, or lists them again, and on the last one listed every one is. That choice is this panel's own, every sign lit at
// each opening; while one is out «forget all», which would forget those too, is not drawn. As many whole rows as the
// panel's height allows, never fewer than five, the rest under `… n more` (`js/scroll`). With none, one dim line.
// Its keys: on open the focus is in the list and its first row highlighted; ↑ ↓ move (held at the ends); ↵ restores
// the highlighted row and the panel closes, the keys to the session; after a forget the highlight stays where the row
// was (on its predecessor at the end); Esc cancels a pending press, else closes the panel, the keys back where they
// were. Its keydown stops every key but the window's chords, so that no key reaches the key map.
import { sendCommand } from "./api.js";                              // the one way out
import { aloud, many } from "./aloud.js";                            // the foot's keys, heard; how many, in words
import { listed, point, write } from "./aria.js";                    // what a reader is told
import { signs } from "./cli_signs.js";                              // the row of signs, as the list's
import { units } from "./cli_units.js";                              // what there is one sign for
import { historyRow } from "./history_row.js";                       // a row of conversations, shared
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { giveBack, lend } from "./keys_here.js";                    // who had the keys gets them back
import { gone, refused, say } from "./keymenu.js";                   // an answer the person should read
import { control, icon, span } from "./look.js";                     // the look's small builders
import * as paneKeys from "./pane_keys.js";                         // the keys of a session just restored
import { makeList } from "./scroll.js";                              // clipped, `… n more`
import { cliOf, nameOf, offers, several } from "./sources.js";       // its sign; whose an entry is; what its CLI offers
import { getState } from "./store.js";                               // the window's chords; the CLIs
import { tell } from "./told.js";                                    // the line a screen reader hears
import { place, WAIT_MS } from "./twice.js";                         // a key's press here; a second press's five seconds

const LEAST = 5;                                                     // rows in sight, never fewer
const ACTS = { restore: "rotate-ccw", trash: "trash" };            // a row's control → its drawing
const ALL = "all";                                                   // the head's «forget all», as a pending press
const NOTE = "the last first", ALL_WORDS = "again to forget all · esc cancel";  // the head's note; its pending words
const ROW_WORDS = "again to forget · esc cancel";                           // a row's
const KEPT = "; no conversation's file is deleted";                  // what the default CLI's delete leaves
const RESTORE = "↵ restore", CLOSE = "esc close";                    // the foot's two keys
const FORGET = "forget, pressed twice, removes it for good";         // what forget does
let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements, while open
let entries = [];                                                    // the hidden sessions listed: those of `every`
let every = [];                                                      // the hidden sessions, as answered
let out = new Set();                                                 // the accounts left out, of this opening alone
let at = -1;                                                         // the highlighted row; -1: none
let pending = null;                                                  // {sid, timer}: a first press of forget
let armAll = false;                                                  // opened by the key of «forget all»: pressed once
let lit = null;                                                      // the head's control, lit while open
const watch = new ResizeObserver(() => fit());                      // the panel's height, observed while open

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (region && event.detail !== null && event.detail !== "history") letGo();  // this one is gone
});

/**
 * The control of the Sessions head (`js/sessions_head` places it after the pencil): opens the panel, or closes it.
 * @returns {HTMLElement} the control
 */
export function headControl() {
  lit = control(icon("rotate-ccw-clock"), "History: the hidden sessions (h)", () => document.dispatchEvent(
    new CustomEvent("ade:panel-press", { detail: "history" })));     // a toggle (`js/panel_route`)
  lit.classList.add("history-ctl");                                  // named for the sheet and the checks
  lit.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay: the panel gives them back
  write(lit, { "aria-expanded": false });                            // the panel is not open
  return lit;                                                        // placed by `js/sessions`
}

/**
 * Show the panel over the centre pane, its list holding the keys (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  lend();                                                            // who has the keys gets them back
  clearTimeout(pending && pending.timer);                            // a panel of before: nothing pending
  entries = []; every = []; out = new Set(); at = -1; pending = null;  // fresh: every account listed
  region = el;                                                       // the panel's place
  parts = build();                                                   // its elements
  region.replaceChildren(parts.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("history", "History");                                   // it takes the centre and names it
  if (lit) lit.classList.add("on");                                  // the head's control lit
  if (lit) write(lit, { "aria-expanded": true });                    // and told so
  parts.box.focus();                                                 // the keys in the panel until the answer
  load();                                                            // the backend's answer, then the list's keys
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and control give the keys back where they were as it
 * opened; an action that leaves for something else (`js/panels`), or for the session it restored (`restore`), moves no
 * focus here.
 * @param {boolean} [focus] give the focus back (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  letGo();                                                           // closed
  if (focus) giveBack();                                             // where they were
  return true;                                                       // it was open
}

/**
 * Ask the page to open this panel (`js/panel_route` routes it, closing the one open).
 */
function ask() {
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: "history" }));  // routed by `js/panel_route`
}

/**
 * A press of «forget all» by a key bound to it: the panel opens first, so that what would go is seen.
 * @returns {boolean} true: pressed here
 */
function byKey() {
  if (!region) { armAll = true; ask(); return true; }                // pressed once its rows are drawn
  if (!parts.all.hidden) press(ALL);                                 // drawn: a press of it
  return true;
}

/**
 * Forget the panel's elements and its pending press; the head's control unlit.
 */
function letGo() {
  clearTimeout(pending && pending.timer);                            // nothing pending any more
  if (region) watch.unobserve(region);                               // no longer measured
  region = parts = pending = null;                                   // gone
  if (lit) lit.classList.remove("on");                               // unlit
  if (lit) write(lit, { "aria-expanded": false });                   // and told so
}

/**
 * The panel's elements: the head, the box of rows (its `… n more` under it), the empty line, the rule, the foot.
 * @returns {object} the elements by name
 */
function build() {
  const box = div("panel-history");                                  // one centred column
  box.tabIndex = -1;                                                 // holds the keys while nothing is listed
  write(box, { role: "group", "aria-labelledby": "pane-title" });    // named as the panel is
  box.addEventListener("keydown", onKey);                            // the panel's own: never the key map's
  const list = div("history-list");                                  // the box of rows
  list.tabIndex = -1;                                                // takes the keys; no stop for Tab
  write(list, { role: "grid", "aria-label": "Hidden sessions",       // its rows hold controls
    "aria-description": aloud([RESTORE, CLOSE, FORGET].join(" · ")) });  // what the foot says, as the keys come in
  const rows = makeList(list);                                       // clipped, `… n more`
  const more = list.querySelector(".list-more");                     // the hint, drawn under the box
  const empty = div("history-empty");                                // one dim line while none is hidden
  empty.textContent = "nothing hidden: a hidden session waits here";  // the picture's words
  const head = div("field-head");                                    // the panel's head vocabulary
  const note = span("history-note", NOTE);                           // the note, or the pending words
  const all = control(withIcon("trash", "forget all"), forgetsAll(), () => press(ALL));  // the control, and its hint
  all.classList.add("history-forget-all");                           // named for the sheet and the checks
  all.addEventListener("mousedown", (ev) => ev.preventDefault());    // the list keeps the keys
  head.append(span("history-head", "Hidden sessions"), note, all);   // name | note, the control at the right
  const { foot, keys } = footOf();                                   // the keys, and what forget does
  const row = signs({ name: "Which CLIs are listed", press: turn, leave: () => list.focus() });  // under the head
  row.el.classList.add("history-signs"); row.el.hidden = true;       // drawn with several CLIs
  box.append(head, row.el, list, more, empty, div("rule rule-last"), foot);   // the picture's order
  watch.observe(region);                                             // a new height: as many rows as fit
  return { box, list, rows, empty, note, all, keys, signs: row };    // by name
}

/**
 * The foot, as every panel's: what closes it, then what acts on the highlighted row; at the right what forget does.
 * @returns {{foot: HTMLElement, keys: HTMLElement[]}} the foot; what stands in it only while a row is listed
 */
function footOf() {
  const foot = div("settings-foot"), forget = span("dim", FORGET);   // settings.css
  const restores = pressed(RESTORE, () => at >= 0 && restore(entries[at].session_id));  // as ↵
  foot.append(pressed(CLOSE, () => close()), restores, span("spacer"), forget);
  return { foot, keys: [restores, forget] };
}

/**
 * A key of the foot with its word, pressed as the key is.
 * @param {string} words `esc close`
 * @param {function(): void} press what its key does
 * @returns {HTMLElement} the control
 */
function pressed(words, press) {
  const el = write(span("act cancel", words), { role: "button", "aria-label": aloud(words) });  // panel.css
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the list keeps the keys
  el.addEventListener("click", press);
  return el;                                                         // placed by the foot
}

/**
 * Ask for the history and draw it.
 */
function load() {
  sendCommand("history").then((answer) => {                          // the last hidden first
    if (!parts) return;                                              // the panel closed meanwhile
    if (!answer.ok) return say(refused("history", answer.error));    // said
    every = answer.result; choose();                                 // as answered; those of the accounts listed
    at = entries.length ? Math.max(0, Math.min(at, entries.length - 1)) : -1;  // the first, or the one kept
    draw();                                                          // drawn
    if (armAll && entries.length) press(ALL);                        // its key opened the panel: the first press
    armAll = false;
    const here = document.activeElement;                             // where the keys are now
    if (!here || here === document.body || parts.box.contains(here)) (entries.length ? parts.list : parts.box).focus();
  });
}

/**
 * The accounts of the hidden sessions, in the accounts' order; one the app no longer has is not among them.
 * @returns {Array<{id: string, n: number, listed: boolean, needs: boolean}>} as `js/cli_signs` draws them
 */
function accounts() {
  const count = (id) => every.filter((e) => (e.source ?? "") === id).length;  // the first account's name none
  return (getState().sources || []).map(({ id }) => ({ id, n: count(id), listed: !out.has(id), needs: false }))
    .filter((one) => one.n);                                         // those with a hidden session
}

/**
 * The hidden sessions of the accounts listed; when none is left, those of every one.
 */
function choose() {
  const has = new Set(accounts().map((one) => one.id));              // whose the answer is
  out = new Set([...out].filter((id) => has.has(id)));               // one with none left is no choice any more
  entries = every.filter((e) => !out.has(e.source ?? ""));           // in the answer's order
  if (!entries.length) { out.clear(); entries = every; }             // never an empty list by the signs
}

/**
 * A press on a sign: the sessions behind it left out, or listed again; the highlight stays on its session while that
 * is listed.
 * @param {{lists: boolean, of: object[]}} unit the sign as drawn (`js/cli_units`)
 */
function turn({ lists, of }) {
  const held = at >= 0 ? entries[at].session_id : null;              // the highlighted one
  for (const { id } of of) if (lists) out.delete(id); else out.add(id);  // the other way, each of them
  choose();                                                          // on the last one listed: every one
  at = entries.length ? Math.max(0, entries.findIndex((e) => e.session_id === held)) : -1;  // it, or the first
  if (pending) cancel(); else draw();                                // a first press is no longer waited for
}

/**
 * The rows as answered, the highlighted one by the panels' chosen rule, a pending press in place of its prompt; the
 * dim line with none.
 */
function draw() {
  if (!parts) return;                                                // closed
  parts.empty.hidden = entries.length > 0;                           // one dim line, or the rows
  parts.list.hidden = entries.length === 0;                          // and nothing else: no row
  for (const el of parts.keys) el.hidden = entries.length === 0;     // nothing to restore, nothing to forget
  parts.all.hidden = entries.length === 0 || out.size > 0;           // it forgets every one: not while some are out
  const whose = accounts(), mixed = units(getState(), whose).length > 1;  // of several CLIs: their signs
  parts.signs.el.hidden = !mixed;                                 // else there is nothing to leave out
  if (mixed) parts.signs.draw(getState(), whose);                 // lit, or left out
  const asks = pending !== null && pending !== undefined && pending.sid === ALL;  // «forget all» was pressed once
  parts.note.textContent = asks ? ALL_WORDS : NOTE;                  // its second press, or the note
  parts.note.classList.toggle("twice", asks);                        // in red: nothing brings them back (accent.css)
  write(parts.box, { "aria-description": entries.length ? null : parts.empty.textContent });  // the line, when alone
  const rows = entries.map((e, i) => row(e, i));                     // made again: the answer is short
  listed(rows, "chosen", "row");                                     // told a reader, the one the keys are on too
  point(parts.list, rows[at]);                                       // none: nothing named
  parts.rows.setRows(rows);                                          // placed
  fit();                                                             // as many rows as the panel's height allows
  if (at >= 0) parts.rows.reveal(at);                                // the highlighted one in sight
}

/**
 * As many whole rows in sight as the panel's height allows, never fewer than five: the panel's free height over one
 * row's (the rows are all two lines high), set on the list as `--history-rows` (`edit.css` bounds the box by it).
 */
function fit() {
  if (!parts || !parts.list.isConnected) return;                     // closed
  const first = parts.list.querySelector(".history-row");            // one row, for its height
  if (!first) return;                                                // none: nothing to bound
  const body = parts.list.querySelector(".list-body");               // the rows' room
  const css = getComputedStyle(region);                              // the panel's padding
  const free = region.clientHeight - parseFloat(css.paddingTop) - parseFloat(css.paddingBottom)
    - (parts.box.getBoundingClientRect().height - body.getBoundingClientRect().height);  // what the rows may take
  const n = Math.max(LEAST, Math.floor((free + 0.5) / first.getBoundingClientRect().height));  // whole rows
  if (parts.list.style.getPropertyValue("--history-rows") !== String(n)) parts.list.style.setProperty("--history-rows", String(n));
}

/**
 * One row: `name · folder · since`, under it the first prompt or the pending press's words, at the right restore and
 * forget.
 * @param {object} e `model/history_state.HiddenState`
 * @param {number} i its place
 * @returns {HTMLElement} the row
 */
function row(e, i) {
  const waiting = pending && pending.sid === e.session_id;           // its first press pending
  const acts = div("history-acts");                                  // the two controls, at the right
  acts.append(act("restore", "Restore it: back at its place in the list, selected", () => restore(e.session_id)),
    act("trash", forgets(e), () => press(e.session_id)));            // restore; forget
  const cli = cliOf(getState(), e.source ?? "");                     // its sign, whatever the list draws; none: it left
  const el = historyRow(e, i === at, acts, waiting ? ROW_WORDS : null, cli);  // the pending words, or the prompt
  if (waiting) el.querySelector(".history-sub").classList.add("twice");  // in red, as the head's
  el.addEventListener("click", () => highlight(i));                  // a press on the row highlights it
  return el;                                                         // placed by the list
}

/**
 * What forgetting an entry does, for its hint: its CLI's own delete, where that CLI has one, for a session it still
 * lists. That no conversation's file is deleted is said of the default CLI's alone: it is known of no other.
 * @param {object} e `model/history_state.HiddenState`
 * @returns {string} the hint
 */
function forgets(e) {
  const state = getState(), theirs = offers(state, "delete", e.source);  // whose it is; does it delete?
  const how = theirs ? `: ${nameOf(state, e.source)}'s own delete when it still lists it` : "";  // what runs, if any
  return `Forget it for good (pressed twice)${how}${e.source ? "" : KEPT}`;  // in one line
}

/**
 * What forgetting all of them does, for the head's hint: as `forgets`, of whichever CLIs the entries are.
 * @returns {string} the hint
 */
function forgetsAll() {
  const state = getState(), all = "Forget every hidden session listed here for good (pressed twice)";  // the act
  if (several(state)) return `${all}: its own CLI's delete for each one still listed`;  // more than one CLI
  return `${all}${offers(state, "delete") ? `: ${nameOf(state)}'s own delete for those it still lists` : ""}${KEPT}`;
}

/**
 * A row's control: its icon, its words in its hint; a press on it is not the row's.
 * @param {string} name `restore` or `trash`
 * @param {string} title its hint
 * @param {function(): void} onPress what it does
 * @returns {HTMLElement} the control
 */
function act(name, title, onPress) {
  const el = control(icon(ACTS[name]), title, (ev) => { ev.stopPropagation(); onPress(); });  // not the row's
  el.classList.add(`history-${name}`);                               // named for the sheet and the checks
  el.addEventListener("mousedown", (ev) => ev.preventDefault());     // the list keeps the keys
  return el;                                                         // placed in the row
}

/**
 * Highlight the row `i` and keep the keys in the list.
 * @param {number} i the row
 */
function highlight(i) {
  at = i;                                                            // the one
  draw();                                                            // drawn
  if (parts && entries.length) parts.list.focus();                   // the keys here
}

/**
 * The panel's keys: ↑ ↓ move, ↵ restores, Esc cancels a pending press or closes; every key but the window's chords
 * stops here.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name; the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // never the key map's
  if (state && state.keys[chord] === "forget-all") { event.preventDefault(); return byKey(); }  // the control's own
  if (event.key === "Escape") { event.preventDefault(); return pending ? cancel() : close(); }  // in that order
  if (event.key === "Enter") { event.preventDefault(); return at >= 0 && restore(entries[at].session_id); }
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;  // nothing else is the history's
  event.preventDefault();                                            // a row, not the page
  if (!entries.length) return;                                       // nothing to move over
  at = Math.max(0, Math.min(entries.length - 1, at + (event.key === "ArrowDown" ? 1 : -1)));  // held at the ends
  draw();                                                            // highlighted
}

/**
 * `restore`: the entry back at its place, selected (woken when asleep); the panel closes once it is, the keys to the
 * session.
 * @param {string} sid the conversation's id
 */
function restore(sid) {
  sendCommand("restore", { session_id: sid }).then((answer) => {     // never a start
    if (!answer.ok) return say(refused("restore", answer.error));    // said; the panel stays
    close(false);                                                    // the list shows it, selected
    paneKeys.open(answer.result.selected);                           // the keys there once the pane shows it: until
                                                                     // then it may show the session before it
  });
}

/**
 * A press of a row's forget control, or of the head's «forget all» (`ALL`): the second within five seconds sends
 * `forget` (or `forget-all`) once, a first only says what to press. After a forget the highlight stays where the row
 * was.
 * @param {string} sid the conversation's id, or `ALL`
 */
function press(sid) {
  if (pending && pending.sid === sid) {                              // its second press
    cancel();                                                        // spent
    at = entries.findIndex((e) => e.session_id === sid);             // the highlight takes its place (none: -1)
    if (sid === ALL) return forgetAll();                             // what the panel lists
    const { name } = entries[at];                                    // as its row has it
    sendCommand("forget", { session_id: sid }).then((answer) => {
      if (answer.ok) gone(`${name} is removed for good`);            // said, either way
      else say(refused("forget", answer.error));
      load();                                                        // the history as it is now; `at` kept
    });
    return;                                                          // sent once
  }
  clearTimeout(pending && pending.timer);                            // another row's pending press goes
  pending = { sid, timer: setTimeout(cancel, WAIT_MS) };             // five seconds
  draw();                                                            // its words drawn
  tell(sid === ALL ? ALL_WORDS : ROW_WORDS);                         // and heard
  if (parts && entries.length) parts.list.focus();                   // Esc reaches it
}

/**
 * Forget every session the panel lists, and no other: one hidden since it was read, or one of more than it lists, stays
 * and is listed next. What was refused is said, else how many are gone, and how many are hidden still.
 */
function forgetAll() {
  sendCommand("forget-all", { session_ids: every.map((e) => e.session_id) }).then((answer) => {
    const { failed = [], forgotten = [], left = 0 } = answer.ok ? answer.result : {};  // of each, how it went
    if (!answer.ok) say(refused("forget-all", answer.error));        // said
    else if (failed.length) say(refused("forget-all",
      `${failed.length} left: ${[...new Set(failed.map((f) => f.error))].join("; ")}`));  // why
    else gone(`${many(forgotten.length, "session")} ${forgotten.length === 1 ? "is" : "are"} removed for good${
      left ? ` · ${left} more hidden` : ""}`);                       // these were not listed before: now they are
    load();                                                          // the history as it is now
  });
}

/**
 * Forget the pending press, if any.
 */
function cancel() {
  if (!pending) return;                                              // nothing pending
  clearTimeout(pending.timer);                                       // its time too
  pending = null;                                                    // forgotten
  draw();                                                            // its prompt back
}

/**
 * Say which panel takes the centre: the line over the session hides its tabs and shows the title at their place.
 * @param {string|null} name the panel, or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the line and the others draw again
}

/**
 * An icon and its word side by side (`.with-icon`), as a control with a word shows them.
 * @param {string} name a key of `look.ICONS`
 * @param {string} word the word after it
 * @returns {HTMLElement} the face of the control
 */
function withIcon(name, word) {
  const el = span("with-icon");                                      // side by side (gap 6)
  el.append(icon(name), word);                                       // the icon, then the word
  return el;                                                         // given to `look.control`
}

/**
 * A block.
 * @param {string} cls its classes
 * @returns {HTMLElement} a div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by `edit.css` and `panel.css`
  return el;                                                         // placed by the caller
}

place("forget-all", byKey);                                          // where a key bound to it presses
