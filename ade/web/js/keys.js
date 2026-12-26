// Key map → commands: with the focus in the bar, a chord of `state.keys` either runs a `page:` action
// of this page or sends its command. The names come from the key map the backend has checked, which is why this
// module alone may pass `sendCommand` a name that is not a literal (guard).
// A chord's name is written as the key map writes it: `ctrl+`, `alt+`, `shift+` in that order, then a named key
// (`up`, `down`, `enter`, `tab`, `esc`) or the character typed (Shift is part of a character, never a modifier). Meta
// has the name `meta+`, before them, where it is the main key (`js/host`); where it is the system's own key alone, a
// chord held with it is no chord of the app's; on the first system it is not looked at. Nothing here waits for a key's
// release: with Meta held the second system may never tell of one.
// The chords of `state.window_keys` act wherever the focus is: one listener in the capture phase takes
// them before a panel, either terminal's widget or the key map, so each runs once and reaches no session and no shell
// (zoom; the shell's drawer, through `js/shell`'s `toggle`, which moves the focus after the answer); it
// also takes the reserved chord pressed inside a panel or the shell's drawer (the panel's own
// listener stopped it there; the drawer's widget has no handler of its own). The shell's drawer keeps its keys from
// the key map as the terminal does. A chord's name: Shift is named beside Ctrl or Alt and a letter (`ctrl+shift+s` is
// not `ctrl+s`), and the dead backquote of a `us+intl` layout (`key` `Dead`, `code` `Backquote`) reads as `` ` ``.
// Two presses are the third system's own for the window itself: Alt+F4 closes it, Alt+Space opens its menu. It acts on
// them only when nothing in the page has taken them, and a terminal's widget turns both into bytes: they are kept from
// every listener of the page. (The first system's desktop takes them before a program sees any.)
// A key map's value that asks to look at something else closes the open panel first (`js/panels`); Esc outside
// the terminal and outside a panel is `page:back`: it closes a panel, or asks the backend's `unfold`.
// A click on a row does what ↵ does: the key map holds every key until the page has drawn what that did (the letters
// typed meanwhile are meant for the session, and kept for it: `js/type_ahead`), then the keys are the pane's if it shows
// that row's loader or its terminal, else they stay in the list (`js/pane_keys`); under the loader what is typed
// is kept, and every other key but the reserved one does nothing.
// Arrows and Ctrl+Q leave the focus in the list.
// `run` is the one path from a value of the key map to what it does: a key calls it,
// and so does a click on the key menu's entry (`js/main` hands it to `js/keymenu`: no import cycle). The reserved
// command puts the focus in the list, as its chord does from the terminal. A mode of the list (the edit mode,
// the filter's line) is asked first whether it holds the value, through the functions `js/main` hands `useModes`
// (this module imports neither); Esc goes back in this order: a pending second press, the filter's line, an open
// panel, the edit mode, the key menu opened by its chord (`js/quick_bar`), then `unfold` (a rename field and the
// filter's field take their own Esc first).
// Which commands are pressed twice stands in the command table (`js/command_table`): restart, hide (`d`: «d always
// hides»), and every act that cannot be taken back, whatever key of a person's own it is bound to. A first
// press, by key or by a click, only arms: at the act's own place where it has one (`twice.place`), else in the row of
// the session it is for, else on the message line; the second within five seconds sends it once.
// Any other key only cancels it and does nothing else (a modifier alone is no key; the window's chords act as anywhere
// and leave it alone); Esc cancels it and nothing else. A selection that moved, or a focus that left the list, cancels
// it too. `restart` run while the keys are the session's (the key menu's `restart to update`, pressed from the
// terminal; where the keys go is read at the press): with the list shown the keys go to the list FIRST, then the press
// arms (armed first, the focus leaving the terminal would cancel it); with the list not shown it arms in place and no
// focus moves, and a second press of the entry sends it.
// The agent view's row (`js/view_row`) is the place above the first session row: ↑ there opens it as a press does,
// the keys staying in the list. While it is lit, ↓ selects the first session row (sent even when that row is the
// hidden selection), ↑ does nothing, ↵ gives the keys to the pane (in the edit mode too: nothing is renamed), and a
// command that acts on the selected session sends nothing (`s`, `r`, `d`). With no place every key is as before.
// While the list is not shown (`js/layout`'s `listShown`: the session alone, a start with no wing, a window too narrow
// for the bar) ↑ and ↓ open the session switcher (`js/switcher`) instead of selecting unseen; `page:switch`, a chord
// of `state.window_keys`, opens it wherever the focus is. Neither opens it while an open is not drawn.
// `page:view`, the open file's other view, acts only while the file has the keys (`js/file_views`): anywhere else its
// chord is a paste, the browser's own in a field, and is left alone.
import { sendCommand } from "./api.js";                             // the one way out
import * as apartOut from "./apart_out.js";                         // a session in a window of its own
import * as fileViews from "./file_views.js";                       // the open file's other view
import * as offer from "./first_offer.js";                           // the first start's: its two answers
import * as table from "./command_table.js";                         // what a command takes, and asks
import { chordWord, gone, refused, say, unsay } from "./keymenu.js";  // an answer the person should read, named once
import { isOut } from "./own_window.js";                            // which sessions are out
import * as paneKeys from "./pane_keys.js";                         // the keys of a session just opened
import * as panelNew from "./panel_new.js";                          // the new-session panel
import * as quick from "./quick_bar.js";                             // the key menu opened by the reserved chord
import * as panels from "./panels.js";                              // the panels' rule: what closes the open one
import { holds as panelHolds } from "./panel_tab.js";               // an open panel holds `tab`
import { toggle as toggleShell } from "./shell.js";                  // the shell's drawer, its focus
import { edits, take as takeAhead } from "./type_ahead.js";          // what is typed before a session is there
import { pointed } from "./pointed.js";                              // the highlighted file (`o`)
import { stepSelected } from "./row_move.js";                        // the selected session one place up or down
import { getState } from "./store.js";                               // the pushed state, in a session's own window too
import * as twice from "./twice.js";                                 // a key pressed twice
import * as viewRow from "./view_row.js";                             // the agent view's row, above the first
import { byKey as groupByKey, turn } from "./group_acts.js";         // a group folded, or open again
import { next, stand, stopped } from "./line_stop.js";               // where ↑ and ↓ stop
import * as lead from "./lead.js";                                    // the session that leads the others
import { listShown, showBarHere } from "./layout.js";                // the list drawn now, or not
import { where } from "./keys_here.js";                              // where the keys go, read at a press
import * as switcher from "./switcher.js";                           // the box to choose a session
import { host, MACOS, WINDOWS } from "./host.js";                    // whose keys these are

const NAMED = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", Enter: "enter", Tab: "tab",
  Escape: "esc" };                                                   // keys by a word
let current = null;                                                  // the last pushed state
let asked = "";                                                      // a first press's words on the message line
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock", "OS"]);  // no key
let modes = { takes: () => false, closeLine: () => false, leaveMode: () => false, enter: () => false, edit() {},
  filter() {}, clis() {}, cliRow() {} };                                          // until `js/main` hands them over

/**
 * Take the list's modes, handed by `js/main`: `takes(value)` (a mode holds it: nothing else runs),
 * `closeLine()` and `leaveMode()` (Esc's steps, each true when it closed something), `enter()` (↵ with nothing to type
 * in or to resume, true when the pane's card took it), `edit()`, `filter()`, `clis()` and `cliRow()` (`m`, `/`, `c`, `a`).
 * @param {object} given the functions of `js/edit`, `js/filter`, `js/card` and `js/account_menu`
 */
export function useModes(given) {
  modes = { ...modes, ...given };                                    // the ones given replace the defaults
}

/**
 * The key map's name for a key event, or null for a key the map cannot name (a modifier alone, F-keys, a chord of the
 * third system's own key).
 * @param {KeyboardEvent} event the key pressed
 * @returns {string|null} e.g. `ctrl+q`, `up`, `shift+tab`, `+`; `meta+0` where Meta is the main key
 */
export function chordOf(event) {
  const system = host(), meta = system === MACOS && event.metaKey;   // the main key held, where it is Meta
  if (system === WINDOWS && event.metaKey) return null;              // the system's own key held: its chord, not ours
  const named = NAMED[event.key];                                    // a key named by a word
  const typed = event.key === "Dead" && event.code === "Backquote" ? "`" : event.key;  // us+intl's dead backquote
  const key = named || (typed.length === 1 ? typed.toLowerCase() : null);  // or one character
  if (!key || key === " ") return null;                              // nothing the map can name
  const mods = meta ? ["meta"] : [];                                 // in the key map's order
  if (event.ctrlKey) mods.push("ctrl");                              // ctrl first
  if (event.altKey) mods.push("alt");                                // then alt
  if (event.shiftKey && (named || (mods.length && /^[a-z]$/.test(key)))) mods.push("shift");  // a named key, or a
                                                                     // held letter
  return [...mods, key].join("+");                                   // e.g. `ctrl+q`
}

/**
 * Whether a key is a chord that acts wherever the focus is. The rule of every box over the page that holds the keys: at
 * one of these it closes and lets the key go on, so that the chord does there what it does anywhere.
 * @param {KeyboardEvent} event the key pressed
 * @returns {boolean} one of `state.window_keys`: Ctrl+Q, the zoom, the shell's, the switch
 */
export function isWindowChord(event) {
  const chord = chordOf(event), state = getState();                  // its name; the state as pushed
  return Boolean(chord && state && state.window_keys.includes(chord));  // kept from the session
}

/**
 * A press the third system answers for the window itself, unless something in the page takes it: Alt+F4, Alt+Space.
 * @param {KeyboardEvent} event the key pressed
 * @returns {boolean} the system's own there; never on the other two
 */
export function systemsOwn(event) {
  return host() === WINDOWS && event.altKey && !event.ctrlKey && !event.metaKey && (event.key === "F4" || event.key === " ");
}

/**
 * Keep one of those from every listener after this one: the widget would send it to the session and cancel it.
 * @param {KeyboardEvent} event the key pressed, or the character it typed
 */
function leaveToSystem(event) {
  if (systemsOwn(event)) event.stopImmediatePropagation();           // its default left as it is: the system acts
}

/**
 * Listen for keys on the document, once.
 */
export function mount() {
  for (const kind of ["keydown", "keypress"]) document.addEventListener(kind, leaveToSystem, true);  // before all
  document.addEventListener("keydown", onWindowKey, true);          // capture: before a panel and the widget
  document.addEventListener("keydown", onKey);                       // bubbling: the terminal and panels act first
  for (const kind of ["focusin", "focusout"]) document.addEventListener(kind, leftList);  // a pending press's end
  document.addEventListener("ade:twice", (event) => {                // a first press spent, or forgotten
    if (!event.detail && asked) { unsay(asked); asked = ""; }        // its words go with it
  });
  table.learn();                                                     // who takes a session, who asks twice
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // the keys and the selection, as pushed
  const held = twice.pressed();                                      // a first press waiting for its second
  if (held && held.row !== state.view.selected) twice.cancel();      // the selection moved: cancelled
}

/**
 * A click on a row: what ↵ does for it. `select … now` is sent (the backend opens a
 * background row from a fresh read, waking one that is not running; an interactive row gets its card); the key map
 * holds every key until that is drawn, then they are the pane's if it shows that row's loader or its terminal.
 * @param {string} key the row clicked
 */
export function openRow(key) {
  awaited(key, panels.select({ session: key, now: true }));          // a panel closed first
}

/**
 * A row is being opened: every key is held until the page has drawn it, not only until the answer (the letters are meant
 * for that session), and the pane has the keys as soon as it shows that row (`js/pane_keys`: `awaits`, `open`); a refusal
 * is said, the keys stay where they are.
 * @param {string} key the row
 * @param {Promise<{ok: boolean, error?: string}>} answered the select that opens it
 */
function awaited(key, answered) {
  paneKeys.open(key, answered, true);                                // held; then under its loader, or in its terminal
  answered.then((answer) => { if (!answer.ok) say(refused("select", answer.error)); });  // why not
}

/**
 * A chord of `state.window_keys`, wherever the focus is: its default prevented (the browser's own zoom), the key
 * stopped (no panel, no widget, no `onKey`: nothing reaches the session or the shell) and its command sent once:
 * `shell` through `js/shell` (the focus after the answer), a page action through `run` (the switch), any other as it
 * is. The reserved chord keeps its two paths (the terminal's handler, `onKey`), and is taken here inside a panel or
 * the shell's drawer.
 * @param {KeyboardEvent} event the key
 */
function onWindowKey(event) {
  if (!current) return;                                              // nothing pushed yet
  const chord = chordOf(event);                                      // the key map's name for it
  const value = chord && current.window_keys.includes(chord) ? current.keys[chord] : undefined;  // kept from the session
  if (value === "unfold" && inPanel(event)) return leavePanel(event); // the reserved chord inside a panel or the shell
  if (value === "unfold" && inSession(event)) { event.preventDefault(); event.stopPropagation(); return commands(); }
  if (!value || value === "unfold") return;                          // not a window chord, or the reserved one's paths
  event.preventDefault();                                            // not the browser's zoom
  event.stopPropagation();                                           // reaches no panel, no widget, no `onKey`
  if (value === "shell") return toggleShell();                       // the drawer: the focus moves after the answer
  if (value.startsWith("page:")) return run(value);                  // the page's own (the switch), never sent
  sendCommand(value).then((answer) => { if (!answer.ok) say(refused(value, answer.error)); });  // once
}

/**
 * True when a key was pressed inside the panel's region (`#panel`) or the shell's drawer (`#shell`).
 * @param {KeyboardEvent} event the key
 * @returns {boolean} inside a panel or the drawer
 */
function inPanel(event) {
  return event.target instanceof Element && !!event.target.closest("#panel, #shell, #shell-tab");  // a field, a shell
}

/**
 * True when a key was pressed in the session's terminal.
 * @param {KeyboardEvent} event the key
 * @returns {boolean} inside `#term`
 */
function inSession(event) {
  return event.target instanceof Element && !!event.target.closest("#term");  // the widget's own field
}

/**
 * The reserved chord: from the session, the manager back and the keys in the list, with the key menu open where the
 * setting keeps it closed; pressed again there, the menu closed and the keys back to who had them (`js/quick_bar`).
 */
function commands() {
  if (quick.close(true)) return;                                     // open: closed, the keys back
  quick.open();                                                      // before the keys move: it reads who had them
  panels.unfold().then((answer) => { if (!answer.ok) say(refused("unfold", answer.error)); });  // a panel closed first
  focusList();                                                       // the list takes the keys
}

/**
 * The reserved chord pressed inside a panel: kept from the panel, which closes, then `unfold` once, and the focus
 * in the list, as the chord does from the terminal. Elsewhere the terminal and `onKey` act on it already.
 * @param {KeyboardEvent} event the key
 */
function leavePanel(event) {
  event.preventDefault();                                            // nothing typed into the field
  event.stopPropagation();                                           // the panel's listener and `onKey` never see it
  quick.open();                                                      // its keys, where the setting keeps them closed
  panels.unfold().then((answer) => { if (!answer.ok) say(refused("unfold", answer.error)); });  // closed, then sent
  focusList();                                                       // the manager's list
}

/**
 * A key pressed outside the terminal and outside a panel: run what the key map says.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!current || event.defaultPrevented) return;                    // nothing drawn yet, or taken already
  const target = event.target instanceof Element ? event.target : null;  // where the key was pressed
  if (target && target.closest("#term, #panel, #shell, #shell-tab")) return;  // the terminal, a panel, a shell keep theirs
  if (paneKeys.awaits() && !paneKeys.holds()) { event.preventDefault(); return takeAhead(event); }  // the session's
  const chord = chordOf(event);                                      // the key map's name for it
  const value = chord ? current.keys[chord] : undefined;             // a command or a page action
  if (paneKeys.holds() && value !== "unfold") return edits(event) ? undefined : drop(event);  // the session's: kept
  if (onlyCancels(event, chord, value)) { event.preventDefault(); return; }  // a pending press: cancelled, nothing else
  if (value?.startsWith("page:group-") && where() !== "list") return; // ← → scroll a pane that has the keys
  if (!value && apartOut.takes(chord)) return event.preventDefault();  // the card's own key: `b`
  if (!value || (value === "page:view" && !fileViews.withKeys())) return;  // not in the map, or a paste: the browser's
  event.preventDefault();                                            // the map's, not the browser's
  run(value);                                                        // done
}

/**
 * What a key pressed outside a field, a panel and a terminal runs, for a place that waits for its second press.
 * @param {KeyboardEvent} event the key
 * @returns {string|undefined} the key map's value
 */
export function runsHere(event) {
  const taken = event.target instanceof Element && event.target.closest("input, textarea, #term, #panel, #shell, #shell-tab");
  return current && !taken ? current.keys[chordOf(event)] : undefined;  // as `onKey` will read it
}

/**
 * A key for a session that cannot take it yet: nothing comes of it, here or later. With Meta held it is a menu's or the
 * system's, and is left to them as the terminal leaves it.
 * @param {KeyboardEvent} event the key
 */
function drop(event) {
  if (!event.metaKey) event.preventDefault();                        // neither the page's nor the browser's
}

/**
 * Run one value of the key map exactly as its key does: a page action, or a command with the selected session when it
 * takes one (a key and the key menu's entry both come here).
 * @param {string} value a command's name or `page:<action>`
 */
export function run(value) {
  if (value === "shell") return toggleShell();                       // the drawer: the focus after the answer
  if (!table.known() && value !== "unfold" && !value.startsWith("page:")) return void table.learn()  // not guessed
    .then((error) => (error ? say(refused(value, error)) : run(value)));  // read first, then run as any
  const viewLit = viewRow.lit(current);                              // the agent view's row lit: no session's
  if (!(viewLit && value === "page:type") && modes.takes(value)) return;  // a mode of the list holds it (never ↵
                                                                     // on the view's row: nothing to rename)
  if (panelHolds(value)) return;                                     // `tab` while a panel is open: nothing
  if (value === "tab" && !current.view.selected) return void (offer.take() || say("tab: no session is selected"));
                                                                     // the first start's answers, or the screen stays
  if (value === "unfold") return commands();                         // the reserved command
  if (value.startsWith("page:")) return pageAction(value.slice(5));  // stays in this page
  const onRow = table.takesSession(value);                           // it acts on the selected session
  if (viewLit && onRow) return;                                      // the hidden selection is not acted on
  const selected = panels.chosen();                                  // the row the key acts on
  if (onRow && !selected) return say(`${value}: no session is selected`);  // said, not sent
  if (value === "restart" && where() === "term" && listShown()) focusList();  // the session's keys: to the list first
  if (value === lead.COMMAND) return lead.press();                   // as a press on its sign
  if (table.secondDoes(value)) {                                     // an act that asks for a second press
    if (twice.pressPlace(value)) return twice.cancel();              // at its own control's place, which sends it
    if (!secondPress(value, selected, onRow)) return;                // a first press: nothing sent, said
  }
  if (value === "out") return apartOut.show(selected);                // as large as the terminal is here
  const args = onRow ? { session: selected } : {}; // the session when the command takes one
  if (panels.LEAVING.has(value)) panels.closeOpen();                // it asks to look at something else
  const named = onRow && (current.rows.find((row) => row.key === selected) || {}).name;  // as it is called now
  sendCommand(value, args).then((answer) => {                        // its answer
    if (!answer.ok) say(refused(value, answer.error));
    else if (value === "delete") gone(`${named} is removed for good`);  // as from the history
  });
}

/**
 * With a first press pending, a key other than its second only cancels it: the map's or not, Esc
 * included. A modifier alone is no key; the window's chords (`state.window_keys`) act as anywhere and leave it alone.
 * @param {KeyboardEvent} event the key
 * @param {string|null} chord its name in the key map
 * @param {string|undefined} value what the map runs for it
 * @returns {boolean} true: the key cancelled the pending press and does nothing else
 */
function onlyCancels(event, chord, value) {
  const held = twice.pressed();                                      // a first press waiting for its second
  if (!held || MODIFIERS.has(event.key)) return false;               // nothing pending, or no key at all
  if (chord && current.window_keys.includes(chord)) return false;    // zoom, the reserved chord: as anywhere
  if (value === held.value || (value === lead.COMMAND && lead.waits(held))) return false;  // its second press: `run`
  twice.cancel();                                                    // any other key only cancels
  return true;                                                       // and does nothing else
}

/**
 * The press of a value pressed twice on `row`: the second one when its first is pending for the same row (it is
 * spent, and the command goes), else a first press, which only arms `js/twice`: the row says it, or for an act on no
 * session the message line.
 * @param {string} value the command
 * @param {?string} row the selected row's key
 * @param {boolean} onRow the act is for that row's session
 * @returns {boolean} true: send it now
 */
function secondPress(value, row, onRow) {
  const held = twice.pressed();                                      // a first press, if any
  if (held && held.value === value && held.row === row) {            // its second, within five seconds
    twice.cancel();                                                  // spent
    return true;                                                     // sent once
  }
  const does = table.secondDoes(value);                              // `sign out`
  twice.arm(value, row, onRow ? does : "");                          // a first press: nothing sent
  if (!onRow) say(asked = `${chordWord(current.keys, value)} again to ${does} · esc cancel`.trim());
  return false;                                                      // the list, or the line, says what to press
}

/**
 * A focus that moved out of the list cancels a pending press: read from `document.activeElement`.
 */
function leftList() {
  const el = document.activeElement;                                 // where the keys go now
  if (twice.pressed() && !(el && el.closest("#sessions"))) twice.cancel();  // left the list
}

/**
 * Ask the page to put the focus in the list (`js/main` routes it), as the reserved chord does from the terminal.
 */
function focusList() {
  showBarHere();                                                     // a window too narrow for it shows it now
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the manager's list
}

/**
 * The actions of the key map that stay local to the page.
 * @param {string} action `up`, `down`, `move-up`, `move-down`, `group-fold`, `group-unfold`, `type`, `open`, `new`,
 *   `settings`, `help`, `history`, `back`, `waiting`, `switch`, `view`, `edit`, `filter`, `clis`, `cli-row`
 */
function pageAction(action) {
  if (action === "back") return back();                              // Esc outside the terminal and the panels
  if (action === "edit") return modes.edit();                        // the list's edit mode
  if (action === "filter") return modes.filter();                    // the filter's line
  if (action === "clis") return modes.clis();                        // the box of the CLIs and the accounts
  if (action === "cli-row") return modes.cliRow();                   // the row of the CLIs' signs
  if (action === "waiting") return nextWaiting();                    // the next session that needs you
  if (action === "switch") return void (paneKeys.awaits() || switcher.open(1));  // the box, unless an open is not drawn
  if ((action === "up" || action === "down") && !listShown()             // the list not shown: the box (refused in
    && (paneKeys.awaits() || switcher.open(action === "up" ? -1 : 1))) return;  // the edit mode, or with no entry)
  if (action === "up" || action === "down") return move(action === "up" ? -1 : 1);  // the selection moves
  if (action === "move-up" || action === "move-down") {              // the selected session itself, in a list on screen
    if (listShown() && !viewRow.lit(current)) stepSelected(action === "move-up" ? -1 : 1);  // one place, or why not
    return;                                                          // the view's row stays first
  }
  if (action === "group-fold" || action === "group-unfold") return groupByKey(action === "group-fold");  // ← →
  if (action === "type") return typeOrOpen();                        // into the session, or open it
  if (action === "new") return panelNew.open(document.getElementById("panel"));  // the new-session panel
  if (action === "settings" || action === "help" || action === "history") return panel(action);  // the other
                                                                     // panels (settings, help, the history)
  if (action === "open") return openPointed();                       // the highlighted file
  if (action === "view") return fileViews.press();                   // the open file's other view
  say(`${action}: not an action of this page`);                      // a key map the backend let through
}

/**
 * `w`: the backend selects the next session that needs you, the longest wait first, as an arrow does;
 * the focus stays where it is.
 */
function nextWaiting() {
  panels.nextWaiting().then((answer) => { if (!answer.ok) say(refused("next-waiting", answer.error)); });  // said
}

/**
 * `o`: open the highlighted file (the line the pointer rests on in Files or the Diff tab), or say there is none.
 */
function openPointed() {
  const path = pointed();                                            // its path in the checkout, or null
  if (!path) return say("open: no file is highlighted: rest the pointer on one in Files or the Diff tab");
  panels.openFile({ path }).then((answer) => {                     // the pane shows it
    if (!answer.ok) say(refused("open", answer.error, "open-file"));  // refused: said, the name once
  });
}

/**
 * A panel's key: it opens, or closes when it is the open one (`js/panel_route`, as its control).
 * @param {string} name `settings`, `help` or `history`
 */
function panel(name) {
  document.dispatchEvent(new CustomEvent("ade:panel-press", { detail: name }));  // `js/panel_route`
}

/**
 * The stop above or below (js/line_stop): a row is selected at once (the attach waits for the rest), a group's line or
 * a heading only stood on. The agent view's row is above the first stop: ↑ there opens it as a press does, the keys
 * staying here; while it is lit ↓ goes to the first stop (sent even when it is the hidden selection), ↑ does nothing.
 * @param {number} delta -1 up, +1 down
 */
function move(delta) {
  const lit = viewRow.lit(current), to = next(current, delta, lit);  // the view's row in front; where it goes
  if (!to) return delta < 0 && !lit && viewRow.shown(current) ? viewRow.press({ focus: false }) : undefined;  // the end
  if (to.line) return stand(current, to.line);                       // nothing is selected there
  if (to.row === current.view.selected && !lit) return stand(current, null);  // back on the row in front
  panels.select({ session: to.row });                                // passing over: never an explicit open
}

/**
 * ↵: on a group's line, fold it or open it; else type in the selected session when its terminal is live, else open it
 * (the explicit open, which restarts a session that is not running: the pane says so before); one that is out has its
 * own window brought to the front. With nothing selected, the start card's «Resume where I left»: the last session
 * selected, opened as a press on its row, while the list holds it; else what the pane's card adds, where it offers
 * another CLI. With the agent view's row lit, the keys go to the pane and nothing is sent.
 */
function typeOrOpen() {
  const line = stopped(current);                                     // the arrows are on a group's line
  if (line) return turn(line);                                       // as a press on it
  if (viewRow.lit(current)) return viewRow.toPane();                 // the view's row lit: its pane, nothing sent
  const key = panels.chosen();                                       // the selected row, though not drawn yet
  const last = current.view.last;                                    // the last one selected, kept with none
  if (!key && last && current.rows.some((r) => r.key === last)) return openRow(last);  // resumed, as the card says
  if (!key && modes.enter()) return;                                 // the first screen's own: a CLI to add
  if (!key) return say("no session is selected");                    // nothing to type into
  if (isOut(current, key)) return apartOut.show(key);      // in its own window: that one to the front
  const t = current.terminal;                                       // what the pane runs
  if (t.kind === "attach" && t.session === key && t.alive) return (panels.closeOpen(), focusTerminal());  // there: its
                                                                     // terminal, or its loader until it goes
  awaited(key, panels.select({ session: key, open: true }));         // the explicit open, a panel closed first
}

/**
 * Esc (`page:back`): the filter's line closes; else an open panel closes exactly as its own Esc closes it (the keys
 * back where they were); else the edit mode is left; else `unfold` is sent and the backend decides (what the last
 * fold hid, the three wings, or nothing while something is shown). The page holds no rule about when to unfold.
 */
function back() {
  if (modes.closeLine()) return;                                     // the filter's line was open: closed
  if (panels.closeOpen(true)) return;                                // a panel was open: closed
  if (modes.leaveMode()) return;                                     // the edit mode was on: left
  if (quick.close(true)) return;                                     // the key menu was open: closed, the keys back
  panels.unfold().then((answer) => { if (!answer.ok) say(refused("unfold", answer.error)); });  // the backend decides
}

/**
 * Ask the page to put the focus in the terminal.
 */
function focusTerminal() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // `js/main` routes it
}

