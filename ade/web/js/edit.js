// The session list's edit mode (in the person's words: «a pencil near the plus», «Pressing esc would make
// the state go normal again»): the page's own state, like which panel is open. A pencil beside `+` in the Sessions head
// and the page action `page:edit` (`m`) turn it on and off; while on, a tag `edit` stands in the head. In the mode ↑ ↓
// move as always, ↵ renames the selected row, `d` hides it (pressed twice, as outside the mode: `js/keys`), `p` pins
// or unpins it (`js/pin`, one press, as outside the mode), Esc leaves
// (`page:back`, after a pending press, a rename field, the filter's line and an open panel); every other key of the
// list does nothing. A press on a row only selects it, on its name too (`select` with neither `open` nor `now`: the
// arrows' rule, which wakes and restarts nothing); a double press on its name renames it.
// Rename in place (a double press on a name, the mode on or off; ↵ in the mode): the name becomes a field (empty for a
// session that nobody has named, what it is called the field's hint); ↵ sends
// `rename` (an empty field gives Claude Code's name back: the backend decides), Esc cancels, and so does a focus that
// leaves it; the terminal's request for the keys, once the presses attached the row, does not take them from it.
// Its keydown stops every key but the window's own chords
// (`state.window_keys`: the reserved one and the zoom, which act as anywhere) and never prevents a default: a letter of
// the key map typed there is the field's. `js/sessions` leaves the name of the row being renamed alone, so the field
// survives a push of the list, and a press inside it is no row press. While the mode is on every row carries a
// trash after its dot (`rowControl`), pressed twice, its pending press this module's
// own; what the second press sends and the words of the row pressed once are the control's act (a session's hide by
// default; the agent view's row gives its own, `js/view_row`), sent by `removeAct`, the one path the session rows'
// menu (`js/sessions_menu`) takes too. `js/keys` asks this module, through the
// functions `js/main` hands it (no import cycle), whether the mode holds a key; `js/keymenu` hears `ade:edit`.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { chordOf, runsHere } from "./keys.js";                       // what a key runs; a key's name in the key map
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { control, icon, span } from "./look.js";                     // the look's small builders
import * as panels from "./panels.js";                               // a row's select, a panel closed first
import { getState, subscribe } from "./store.js";                    // the last push: the selection, the chords
import { tell } from "./told.js";                                    // the line a screen reader hears
import * as twice from "./twice.js";                                 // a pending second press, cancelled first
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const LETS = new Set(["page:up", "page:down", "page:edit", "page:back", "page:filter", "page:clis", "page:cli-row", "page:history",
  "page:group-fold", "page:group-unfold",                            // a group folded, or open again
  "hide", "page:move-up", "page:move-down", "pin", "delete", "unfold", "zoom-in", "zoom-out", "zoom-reset"]);  // values
                                                                     // that act in the mode as outside
                                                                     // it (`h`, the history's panel)
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock", "OS"]);  // no key
const HIDE = "Hide this session: it stops and goes to the history, where it can be restored (d, twice)";  // the
                                                                     // trash's hint on a session row
let armed = null;                                                    // {key, act, selected, timer}: pressed once
let on = false;                                                      // the mode, this page's own
let tag = null;                                                      // the head's tag `edit`
let pencil = null;                                                   // the pencil beside `+`
let field = null;                                                    // the rename field, while open
let renamingKey = null;                                              // the row it renames
let renamed = null;                                                  // that row, as pushed when the field opened
let before = "";                                                     // the name it stands in for

/**
 * The head's two parts, built once (`js/sessions_head` places them beside `+`): the pencil, and the tag hidden
 * until on.
 * @returns {HTMLElement[]} the pencil, then the tag
 */
export function headParts() {
  pencil = control(icon("pencil"), "Edit the list: rename and hide (m)", toggle);  // a small control
  pencil.classList.add("pencil");                                    // named for the harness and the sheet
  write(pencil, { "aria-pressed": on });                             // on or off, to a reader too
  tag = span("label label-edit", "edit");                            // the head's label vocabulary
  tag.hidden = true;                                                 // nothing of the mode outside it
  return [pencil, tag];                                              // placed by `js/sessions_head`
}

/**
 * Whether the mode is on.
 * @returns {boolean} on
 */
export function isOn() {
  return on;                                                         // the page's own state
}

/**
 * Turn the mode on, or off (the pencil, `m`).
 */
export function toggle() {
  if (on) leave(); else draw(true);                                  // the other way
}

/**
 * Leave the mode (Esc, after what comes before it), a rename field closed first.
 * @returns {boolean} whether it was on
 */
export function leave() {
  if (!on) return false;                                             // nothing to leave
  cancel(false);                                                     // a field goes with it
  draw(false);                                                       // off
  return true;                                                       // it was on
}

/**
 * Whether the mode holds a value of the key map (`js/keys` asks before it runs one): ↵ renames the selected row;
 * the moves, hide, delete, Esc, `m`, `/` and the window's chords act as outside the mode; every other value does
 * nothing.
 * @param {string} value a value of the key map
 * @returns {boolean} true: held here, nothing else runs
 */
export function takes(value) {
  if (!on || LETS.has(value)) return false;                          // as outside the mode
  if (value === "page:type") rename(getState().view.selected);       // ↵: the selected row's name, in place
  return true;                                                       // held: nothing else runs
}

/**
 * The row being renamed, or null (`js/sessions` leaves its name alone).
 * @returns {string|null} its key
 */
export function renaming() {
  return renamingKey;                                                // while the field is open
}

/**
 * A press on a row (`js/sessions`): in the mode any press selects it as an arrow does, one on its name too (a
 * double press on the name renames, `doublePress`); outside the mode nothing is held here.
 * @param {string} key the row pressed
 * @param {boolean} onName the press was on its name: not read here (one press selects wherever it
 *   lands); kept, the signature is frozen
 * @returns {boolean} true: held here (no open, no wake)
 */
export function press(key, onName) {
  if (!on) return false;                                             // the click's open, as always
  panels.select({ session: key }).then((answer) => { if (!answer.ok) say(refused("select", answer.error)); });
  focusList();                                                       // the list keeps the keys
  return true;                                                       // selected, nothing opened
}

/**
 * A double press on a row's name (`js/sessions`): the field opens in place of the name, the edit mode on or off. Its
 * two presses did first what a press does where it landed: in the mode they selected the row; outside it they opened
 * the row twice, as a click does, and the field keeps the focus when the pane then attaches it (`holdFocus`).
 * @param {string} key the row, as its presses took it (never null: `js/sessions` sends nothing for none)
 * @returns {boolean} true: the field opened here
 */
export function doublePress(key) {
  rename(key);                                                       // the field in place of its name
  return true;                                                       // held
}

/**
 * The mode drawn: the tag, the pencil lit, and `ade:edit` told (the key menu draws again).
 * @param {boolean} value on or off
 */
function draw(value) {
  on = value;                                                        // the page's own state
  tag.hidden = !on;                                                  // nothing of it outside the mode
  pencil.classList.toggle("on", on);                                 // lit while on
  write(pencil, { "aria-pressed": on });                             // and told so
  document.getElementById("sessions").classList.toggle("editing", on);  // the rows' controls drawn
  document.dispatchEvent(new CustomEvent("ade:edit", { detail: on }));  // the menu's entries follow
  tell(`edit mode ${on ? "on" : "off"}`);                            // the keys do other things now: heard
}

/**
 * Open the rename field in place of the row's name, its text the name drawn, all of it selected; a session that nobody
 * has named has none to edit: what it is called, its id, is the field's hint.
 * @param {string|null} key the row to rename
 */
function rename(key) {
  const name = key ? document.querySelector(`#sessions .row[data-key="${CSS.escape(key)}"] .name`) : null;
  if (!name) return say("rename: no session is selected");           // nothing to rename
  cancel(false);                                                     // one field at a time
  const row = getState().rows.find((r) => r.key === key);            // as last pushed
  before = name.textContent;                                         // what it stands in for
  field = document.createElement("input");                           // the field
  field.className = "rename-field";                                  // styled by `edit.css`
  renamed = row || null;                                             // whose conversation it is
  if (row && row.unnamed) field.placeholder = before;                // an id: a name is typed, not edited
  else field.value = before;                                         // the name as drawn
  field.setAttribute("aria-label", "Rename the session");            // its name
  field.addEventListener("keydown", onFieldKey);                     // ↵, Esc; nothing else leaves it
  field.addEventListener("blur", onBlur);                            // a focus that leaves cancels
  renamingKey = key;                                                 // `js/sessions` leaves it alone
  name.replaceChildren(field);                                       // in place
  tellRenaming();                                                    // before the focus comes
  field.focus();                                                     // typing goes there
  field.select();                                                    // the whole name, to type over
}

/**
 * A push, before its rows are drawn: a session asleep that is being renamed may have woken under another key, on a row
 * of its own. The field goes there with what was typed; what is typed next would act on the list.
 * @param {object} state `model/state.State`
 * @returns {function(): void} what is left to do once the rows are drawn
 */
export function follow(state) {
  const same = (row) => row.session_id === renamed.session_id && row.source === renamed.source;  // its conversation
  const stays = !field || !renamed || state.rows.some((row) => row.key === renamingKey);  // none, or its row is there
  const now = stays || !renamed.session_id ? null : state.rows.find(same);
  if (!now) return () => {};                                         // it stays, or it is gone and the field with it
  const f = field, at = [f.selectionStart, f.selectionEnd];          // as it is being typed
  f.removeEventListener("blur", onBlur);                             // taken off its old row: no cancel
  renamingKey = now.key;                                             // `js/sessions` leaves that name alone
  return () => {
    const name = document.querySelector(`#sessions .row[data-key="${CSS.escape(now.key)}"] .name`);
    if (!name) return cancel(false);                                 // not listed: the filter holds it back
    name.replaceChildren(f);                                         // in its place there
    f.focus();
    f.setSelectionRange(...at);                                      // the caret where it was
    f.addEventListener("blur", onBlur);                              // a focus that leaves cancels again
  };
}

/**
 * The field's keys: ↵ saves, Esc cancels (a pending second press first), the window's chords go on to the page;
 * every other key is the field's own (propagation stopped, no default prevented).
 * @param {KeyboardEvent} event the key
 */
function onFieldKey(event) {
  const chord = chordOf(event);                                      // its name in the key map
  const state = getState();                                          // the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // the key map is not asked
  if (event.key === "Escape" && twice.pressed()) return twice.cancel();  // a pending press first
  if (event.key === "Escape") return cancel(true);                   // cancelled, the list's keys back
  if (event.key === "Enter") save();                                 // saved
}

/**
 * A focus that left the field cancels it (the list's focus is not moved: the person put it elsewhere).
 */
function onBlur() {
  cancel(false);                                                     // as Esc, the focus where it went
}

/**
 * Send `rename` with the field's text (the backend trims it, refuses what is out of bounds in words, and gives
 * Claude Code's name back for an empty one); the field closes, the list keeps the keys.
 */
function save() {
  const key = renamingKey, label = field.value;                      // which row, what was typed
  close();                                                           // the name back until the push
  focusList();                                                       // the list's keys
  sendCommand("rename", { session: key, label }).then((answer) => {  // the label, or its refusal
    if (answer.ok) return;                                           // the push draws it
    say(refused("rename", answer.error));                            // said, the name unchanged
    if (!field && document.activeElement?.closest("#sessions")) again(key, label);  // nobody went on meanwhile
  });
}

/**
 * The field open again on what was refused, to be mended: nothing typed is lost to a name that is taken or too long.
 * @param {string} key the row
 * @param {string} typed what was refused
 */
function again(key, typed) {
  rename(key);                                                       // in place, if its row is still there
  if (!field) return;                                                // it is not
  field.value = typed;                                               // as it was typed
  field.setSelectionRange(typed.length, typed.length);               // the caret at its end
}

/**
 * Close the field, if open, with nothing sent; the list's keys back when asked.
 * @param {boolean} toList give the focus back to the list
 */
function cancel(toList) {
  if (!field) return;                                                // none open
  close();                                                           // the name as it was
  if (toList) focusList();                                           // the list's keys
}

/**
 * The field taken away and the row's name drawn again as last pushed (a push meanwhile left it alone).
 */
function close() {
  const f = field, name = f.parentElement, key = renamingKey;        // the field, its place, its row
  field = renamingKey = null;                                        // closed first: a blur now does nothing
  f.removeEventListener("blur", onBlur);                             // not a cancel any more
  const row = (getState() ? getState().rows : []).find((r) => r.key === key);  // as last pushed
  if (name) name.textContent = row ? row.name : before;              // its name as the list draws it
  tellRenaming();                                                    // a name again
}

/**
 * Tell the page that a row's name became the rename field, or a name again (`ade:rename`): `js/sessions_said` listens.
 */
function tellRenaming() {
  document.dispatchEvent(new CustomEvent("ade:rename", { detail: renamingKey }));  // the row, or null
}

/**
 * Ask the page to put the focus in the list (`js/main` routes it).
 */
function focusList() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the manager's list
}

/**
 * The edit mode's control of one row: a trash at the right of its first
 * line, drawn only while the mode is on (`#sessions.editing`, edit.css). Its first press arms THAT row (the act's
 * words in place of the row's, as a pending `d`'s); its second within five seconds sends the act's command for that
 * row directly: by default `hide`. A press on it is no row's press (`js/sessions` `keyAt` leaves it alone): it
 * selects, opens and attaches nothing.
 * @param {string} key the row's key
 * @param {object} [act] what it does: `title` (its hint), `command` (the name a refusal is said with), `send()` (the
 *   call itself, its name a literal where it is written, as the guard reads every name), `again` (the armed words),
 *   `keyed` (true: a key bound to the command presses this control);
 *   default: the session's hide
 * @returns {HTMLElement} the control, placed by `js/sessions` after the row's dot
 */
export function rowControl(key, act = hideAct(key)) {
  const el = control(icon("trash"), act.title, () => pressControl(key, act));  // its two presses
  el.classList.add("row-act");                                       // named for the sheet and the checks
  el.addEventListener("mousedown", (ev) => ev.preventDefault());     // the focus stays where it was
  return el;                                                         // in the row's first line
}

/**
 * Send what a row's control sends at its confirmed second press (by default the session's `hide`); a refusal said in
 * the act's command's words. The one path: the trash and the session rows' menu (`js/sessions_menu`) both take it.
 * @param {string} key the row's key
 * @param {object} [act] the act `rowControl` takes; default: the session's hide
 */
export function removeAct(key, act = hideAct(key)) {
  act.send().then((answer) => {                                      // the row leaves the list
    if (!answer.ok) say(refused(act.command, answer.error));         // said
  });
}

/**
 * A session row's act: `hide` for it, pressed twice.
 * @param {string} key the row's key
 * @returns {object} the act `rowControl` takes
 */
function hideAct(key) {
  return { title: HIDE, command: "hide", send: () => sendCommand("hide", { session: key }),  // its hint, its call
    again: "" };                                                     // its words are `js/hide_words`', as `d`'s
}

/**
 * Cancel a row's pending press, if any (`js/edit_all`: a first press on the head's control, so that one press is
 * pending on the page at a time); its words back, `ade:edit-armed` told.
 */
export function cancelArmed() {
  disarm();                                                          // forgotten, drawn again
}

/**
 * The row whose control was pressed once and waits for its second press, or null (`js/sessions` draws its words).
 * @returns {string|null} its key
 */
export function armedRow() {
  return armed ? armed.key : null;                                   // as armed
}

/**
 * The words the row pressed once draws in place of its own (its act's), or "" with none armed.
 * @returns {string} e.g. `again to remove · esc cancel`; "" for a session's hide too (`js/sessions` has its words)
 */
export function armedWords() {
  return armed ? armed.act.again : "";                               // as its act says
}

/**
 * A press of a row's control: the second on the same row within five seconds sends its act's command, once; a first
 * arms that row, keeping the selection as it is now (a change of it cancels).
 * @param {string} key the row
 * @param {object} act what its second press does (`rowControl`)
 */
export function pressControl(key, act) {
  if (armed && armed.key === key) {                                  // its second press
    disarm();                                                        // spent
    return removeAct(key, act);                                      // sent once, by the one path
  }
  disarm();                                                          // another row's first press goes
  const state = getState();                                          // the selection now
  armed = { key, act, selected: state ? state.view.selected : null, timer: setTimeout(disarm, WAIT_MS) };  // 5 s
  tellArmed();                                                       // its words drawn
}

/**
 * Forget the armed press, if any.
 */
function disarm() {
  if (!armed) return;                                                // nothing armed
  clearTimeout(armed.timer);                                         // its time too
  armed = null;                                                      // forgotten
  tellArmed();                                                       // the row's words back
}

/**
 * Tell the list the armed press changed (`ade:edit-armed`): it draws again.
 */
function tellArmed() {
  document.dispatchEvent(new CustomEvent("ade:edit-armed", { detail: armedRow() }));  // `js/sessions`
}

/**
 * What cancels an armed press besides the time: a change of the selection since it was armed (never a push alone), a
 * key (Esc then does nothing else), a press anywhere but on that control.
 */
function watchArmed() {
  subscribe((state) => { if (armed && state.view.selected !== armed.selected) disarm(); });  // the selection moved
  document.addEventListener("keydown", (event) => {                  // a key, wherever the focus is
    if (!armed || MODIFIERS.has(event.key)) return;                  // nothing armed, or no key at all
    const chord = chordOf(event), state = getState();                // the window's chords act as anywhere
    if (chord && state && state.window_keys.includes(chord)) return;  // (zoom, the reserved chord): left alone
    if (armed.act.keyed && runsHere(event) === armed.act.command) return;  // its own key: the second press
    disarm();                                                        // cancelled
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); }  // Esc does nothing else
  }, true);                                                          // capture: before any other listener
  document.addEventListener("pointerdown", (event) => {              // a press anywhere
    const on = event.target instanceof Element && event.target.closest("#sessions .row-act");  // on a control
    if (armed && !(on && on.closest(".row") && on.closest(".row").dataset.key === armed.key)) disarm();  // elsewhere
  }, true);                                                          // capture: before the row's listener
}

/**
 * While the rename field is open it keeps the focus against a request to give it to the terminal (`ade:focus`): a
 * double press outside the mode opened the row twice, and the pane asks for the keys once it attaches the row, after
 * the field opened. Taken in the capture phase on the window, before `js/main` routes the request; a request for the
 * list, and every request once the field is closed, go on as always.
 */
function holdFocus() {
  window.addEventListener("ade:focus", (event) => {                  // a module asks where the keys go
    if (field && event.detail === "terminal") event.stopPropagation();  // the field keeps them
  }, true);                                                          // capture: before `js/main`'s listener
}

watchArmed();                                                        // once, at load
holdFocus();                                                         // once, at load
