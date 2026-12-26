// The edit mode's act on every session row at once (in the person's words: «a delete button (maybe red in palette
// with HAIDES) after the lens when pressing edit mode? So it's clear it's a nuke option»): a trash in the Sessions
// head after the filter's lens, in the palette's `red`, drawn only while the mode is on (`#sessions.editing`,
// edit.css) and a session row is drawn (`no-rows`: with an empty list, or a filter that keeps none, there is nothing
// it would hide). Pressed twice, as a row's trash (`js/edit`): a first press arms it for five seconds (`WAIT_MS`):
// the control lit, every session row's trash red (`#sessions.all-armed`, edit.css; never the agent view's), and under
// the head, over the row of the CLIs' signs, a line of its own that says what the second press does: how many sessions
// go, and how many of them it stops at work (`js/hide_words`), whole at every width. The second press sends
// `hide-all` once (a key of one's own bound to it is a press of the control, in the mode or not); the control stays lit and takes no press until the answer; a refusal is said, and so are the rows
// that failed, joined as the history joins them. The pending press is cancelled by the five seconds, any key but a
// window chord (Esc then does nothing else), a press anywhere but on this control, leaving the mode, a change of the
// selection or of the filter, any change of the set of session rows drawn, and a row's own first press
// (`ade:edit-armed`); a first press here cancels a row's (`edit.cancelArmed`) and a pending key (`js/twice`). The
// head stays as it is between the two presses, so the control does not move under the pointer; the list goes down by
// the line.
import { sendCommand } from "./api.js";                              // the one way out
import * as edit from "./edit.js";                                   // the mode; a row's pending press
import { chordOf, runsHere } from "./keys.js";                       // a key's name in the key map; what it runs
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { allForms, fitLine } from "./hide_words.js";                 // what the line says, whole
import { control, icon } from "./look.js";                           // the look's small builders
import { getState, subscribe } from "./store.js";                    // the last push: the rows, the view, the chords
import { drawnRows } from "./whole_order.js";                        // the rows there are, or those left of them
import { tell } from "./told.js";                                    // the line a screen reader hears
import * as twice from "./twice.js";                                 // a pending key, cancelled at a first press
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const HINT = "Hide every session listed: each goes to the history, where it can be restored; running ones are stopped "
  + "(pressed twice)";                                               // the control's hint
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock", "OS"]);  // no key
let ctl = null;                                                      // the head's control
let line = null;                                                     // what the second press does, under the head
let armed = null;                                                    // {keys, selected, filter, timer}: pressed once
let held = false;                                                    // a press elsewhere is down: the line keeps its room
let busy = false;                                                    // sent: no press until the answer

/**
 * The head's part, built once (`js/sessions_head` places it after the robot, in the controls' group).
 * @returns {HTMLElement[]} the control
 */
export function headParts() {
  ctl = control(icon("trash"), HINT, press);                         // its two presses
  ctl.classList.add("hide-all");                                     // named for the sheet and the checks
  ctl.addEventListener("mousedown", (ev) => ev.preventDefault());    // the focus stays where it was
  return [ctl];                                                      // placed by `js/sessions_head`
}

/**
 * Build the line, once, right under the head of the list: the row of the CLIs' signs comes after it.
 * @param {HTMLElement} region `#sessions`, its own parts and that row placed already
 */
export function mount(region) {
  line = document.createElement("div");                              // a line of its own (edit.css)
  line.className = "hide-all-line"; line.hidden = true;              // nothing until a first press
  region.querySelector(".section-head").after(line);                 // the first thing under it
  new ResizeObserver(() => { if (armed) write(); }).observe(line);   // another width of the bar, another zoom
}

/**
 * The keys of the session rows the list draws now, in order: all of them, or what the filter and the CLIs left
 * out leave of them (as
 * `js/sessions` draws them; the backend's `drawn_rows` reads the same).
 * @param {object|null} state `model/state.State`, or null before the first push
 * @returns {string[]} the keys
 */
function drawnKeys(state) {
  if (!state) return [];                                             // nothing pushed yet
  return drawnRows(state).map((row) => row.key);                     // all of them, or the results
}

/**
 * The control drawn only while a session row is (edit.css). Called by the head at every push, before it fits its room.
 * @param {object} state `model/state.State`
 */
export function follow(state) {
  ctl.classList.toggle("no-rows", drawnKeys(state).length === 0);    // nothing to hide: not drawn
}

/**
 * A press of the control by its key, in the mode or not.
 * @returns {boolean} false: the list is not in sight, nothing done
 */
function byKey() {
  if (!line || !line.parentElement.getClientRects().length) return false;  // nowhere to say it
  press();
  return true;
}

/**
 * A press of the control: ignored while an answer is awaited; a second within five seconds sends
 * `hide-all`; a first arms it when a session row is drawn (none: nothing).
 */
function press() {
  if (busy) return;                                                  // inert until the answer
  if (armed) {                                                       // its second press
    disarm();                                                        // spent
    return send();                                                   // once
  }
  const state = getState(), keys = drawnKeys(state);                 // what would go
  if (!keys.length) return;                                          // nothing to hide: nothing armed
  edit.cancelArmed();                                                // one pending press on the page
  twice.cancel();                                                    // a pending key too
  armed = { keys: keys.join("\n"), selected: state.view.selected, filter: state.view.filter,
    alone: alone(state), timer: setTimeout(disarm, WAIT_MS) };       // as the rows were red; 5 s
  draw();                                                            // the rows red, the line
  tell(`${allForms(drawnRows(state)).one} · esc cancel`);              // heard whole, and what takes it back
}

/**
 * Send `hide-all` once; the control lit and inert until the answer; a refusal said, and the rows that failed.
 */
function send() {
  busy = true;                                                       // presses ignored meanwhile
  ctl.classList.add("on");                                           // lit
  sendCommand("hide-all").then((answer) => {                         // every drawn row, hidden
    busy = false;                                                    // pressable again
    ctl.classList.remove("on");                                      // as at rest
    if (!answer.ok) say(refused("hide-all", answer.error));          // refused: said
    else if (answer.result.failed.length) say(refused("hide-all", answer.result.failed
      .map((f) => f.error).join("; ")));                            // those not hidden, in their own words
  });
}

/**
 * Forget the pending press, if any: the rows' trashes, the line and the control as at rest.
 */
function disarm() {
  if (!armed) return;                                                // nothing armed
  clearTimeout(armed.timer);                                         // its time too
  armed = null;                                                      // forgotten
  draw();                                                            // drawn at rest
}

/**
 * The pending press drawn, or taken away: `#sessions.all-armed` (the rows' trashes red), the control lit, the line
 * under the head.
 */
function draw() {
  document.getElementById("sessions").classList.toggle("all-armed", armed !== null);  // the sheet's rules
  ctl.classList.toggle("on", armed !== null || busy);                // lit while pending or sent
  line.hidden = armed === null && !held;                             // there while pending, and until a press is let go
  if (armed) write();                                                // what the second press does
}

/**
 * The line's words, from the rows as they stand now (one may have begun, or ended, its work since the first press).
 */
function write() {
  fitLine(line, allForms(drawnRows(getState())));                    // on one line, or on two
}

/**
 * What narrows the list besides the filter's words: its folder, «Working», «Leading», the accounts left out.
 * @param {object} state `model/state.State`
 * @returns {string} the four as one text
 */
function alone(state) {
  const { only_folder: folder, only_working: active, only_leading: led, hidden_sources: out } = state.view;
  return JSON.stringify([folder, active, led, out]);                 // to compare
}

/**
 * Whether the page changed since the first press in a way that cancels it: the selection, the filter's words, its
 * folder or «Working» (chosen or let go: the drawn keys alone miss one whose rows were all drawn), the accounts left
 * out, or the set of session rows drawn (a row came, a row left), so that the second press hides exactly the rows that were red.
 * @param {object} state `model/state.State`
 * @returns {boolean} cancelled
 */
function moved(state) {
  return state.view.selected !== armed.selected || state.view.filter !== armed.filter
    || alone(state) !== armed.alone                                  // a choice made or let go
    || drawnKeys(state).join("\n") !== armed.keys;                   // any of the four
}

/**
 * What cancels a pending press besides the time: a push that moved it (`moved`); a key, in the capture phase (Esc
 * then does nothing else; the window's chords act as anywhere); a press anywhere but on the control, the line leaving
 * once it is let go (the list goes up by it: gone sooner, the release would fall on another row than the press);
 * leaving the mode; a row's own first press.
 */
function watch() {
  subscribe((state) => {                                             // a push
    if (armed && moved(state)) disarm();                             // the selection, the filter, its folder, the rows
    else if (armed) write();                                         // the same rows: how many are at work now
  });
  document.addEventListener("keydown", (event) => {                  // a key, wherever the focus is
    if (!armed || MODIFIERS.has(event.key)) return;                  // nothing armed, or no key at all
    const chord = chordOf(event), state = getState();                // the window's chords act as anywhere
    if (chord && state && state.window_keys.includes(chord)) return;  // (zoom, the reserved chord): left alone
    if (runsHere(event) === "hide-all") return;                      // the control's own key: its second press
    disarm();                                                        // cancelled
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); }  // Esc does nothing else
  }, true);                                                          // capture: before the field's and the map's
  document.addEventListener("pointerdown", (event) => {              // a press anywhere
    if (!armed || (event.target instanceof Node && ctl.contains(event.target))) return;  // the control's own
    held = true; disarm();                                           // cancelled; nothing moves under the pointer
  }, true);                                                          // capture: before the row's listener
  for (const end of ["pointerup", "pointercancel"]) document.addEventListener(end, () => {  // let go
    if (held) setTimeout(() => { held = false; draw(); });           // after the click it makes
  }, true);
  document.addEventListener("ade:edit", (event) => { if (!event.detail) disarm(); });  // the mode left
  document.addEventListener("ade:edit-armed", (event) => { if (event.detail) disarm(); });  // a row pressed once
}

watch();                                                             // once, at load
twice.place("hide-all", byKey);                                      // a key bound to it presses here
