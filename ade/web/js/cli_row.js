// Which CLIs the list shows: a robot in the Sessions head, beside the lens (a face with a short antenna, drawn here on
// the icons' grid), and the row of signs it opens under the head, above the filter's line
// (`js/cli_signs` draws the signs, the backend decides: `view.cli_row`, `view.hidden_sources`).
// The row is the same with one CLI, one account or five: a sign for each CLI of the app, whatever its accounts, in the
// accounts' order, those with no drawing of their own together in the last one (`js/cli_units`); then, faint, each CLI
// that HAIDES knows of and that is not in the app (`js/cli_away`), whose press opens the form that adds it. A press on
// a sign leaves its sessions out, those of all its accounts, or lists them again. All of them may be left out: a line
// in the list's place says so, with the row closed too, and lists every one again in one press.
// Pressing the robot again closes the row and keeps the choice. With the row closed the robot itself says that something is
// left out: it is teal, orange while a session that is left out needs the person, and its hint names them. The choice narrows beside the lens, whose words, folder and «Working» stand as they are.
// At its right end stand two controls, always: the one that puts the list under headings, one for each account of a CLI
// (`js/heading`), or back in one list, by the setting «Sessions»; and the button «add», a stop of its own for Tab, which
// opens the form.
// `a` (`page:cli-row`) opens the row and gives its first sign the keys; with the row open it gives them back to it, and
// pressed among the signs it closes the row. Esc gives them back to the list, the row staying open.
import { aloud } from "./aloud.js";                                  // the words, heard
import { offer } from "./accounts_menu.js";                          // the form that adds a CLI or an account
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { away, look } from "./cli_away.js";                          // the CLIs that are not in the app
import { units } from "./cli_units.js";                              // what there is one sign for
import { signs } from "./cli_signs.js";                              // the row of signs itself
import { turn as turnBy } from "./heading.js";                       // the list by CLI, or not
import { chordWord, refused, say } from "./keymenu.js";              // the key as drawn; an answer to read
import { control, icon, span } from "./look.js";                     // the small control; a sign; words
import { listable, whose } from "./sources.js";                      // the accounts, and what one is called
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // the line a screen reader hears
import { BY_CLI, ONE_LIST, outside } from "./whole_order.js";        // the two ways, in words; who needs you beside

const NONE = "every CLI is left out";                                // why the list is empty
const VALUE = "page:cli-row";                                        // its value in the key map
const s = { ctl: null, line: null, row: null, more: null, by: null, none: null,  // the robot; the row, its signs, its
  asked: false, open: false, bare: null };                           // last two; the line of a list with all left out;
                                                                     // the keys asked for, given once drawn; as drawn;
                                                                     // whether all is left out, null: not known yet

/**
 * The robot of the Sessions head (`js/sessions_head` places it after the lens), always there: opens the row, or closes
 * it, what it leaves out as it was. A press never takes the keys. Lit while the row is open, or something is left out.
 * @returns {HTMLElement} the control
 */
export function headControl() {
  s.ctl = control(icon("clis"), hint(""), () => send(!isOpen()));  // one way or the other
  s.ctl.classList.add("robot-ctl");                                  // named for the sheet and the checks
  s.ctl.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  write(s.ctl, { "aria-expanded": false });                          // closed, until a push says otherwise
  return s.ctl;                                                      // placed by the caller
}

/**
 * Build the row, once, under the head of the list.
 * @param {HTMLElement} region `#sessions`, its own parts placed already
 */
export function mount(region) {
  s.row = signs({ name: "Which CLIs are listed", press: turn, leave: toList, chord: again });  // the signs
  s.line = document.createElement("div");                            // the row of the list
  s.line.className = "cli-row"; s.line.hidden = true;                // cli_row.css; nothing drawn while closed
  s.more = word("cli-more", "add", () => offer());                   // the form, whichever it offers first
  s.more.title = "Add a CLI or an account";                          // what the form is for
  s.more.dataset.stop = "own";                                       // Tab stops at it too (js/cli_signs)
  s.by = byControl();                                                // the list by CLI, or not
  s.line.append(s.row.el);                                           // the signs, the one part of it
  s.none = document.createElement("div");                            // while every session is left out
  s.none.className = "cli-none"; s.none.hidden = true;               // cli_row.css
  s.none.append(span("dim", NONE),                                   // said, and the way back
    word("cli-all", "list all", () => heard("filter-source", sendCommand("filter-source", {}))));
  region.querySelector(".section-head").after(s.line, s.none);       // above the filter's line
}

/**
 * A word that is pressed, in the list's own type; a press never takes the keys.
 * @param {string} cls its class (cli_row.css)
 * @param {string} words what it says
 * @param {function(): void} press told of a press
 * @returns {HTMLElement} the button
 */
function word(cls, words, press) {
  const el = document.createElement("button");                       // ↵ and space press it too
  el.type = "button"; el.className = cls; el.textContent = words;    // as worded
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  el.addEventListener("click", press);                               // the caller's
  return el;                                                         // placed by the caller
}

/**
 * Draw the pushed state: the robot lit or not, the row while it is open.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const open = state.view.cli_row, out = leftOut(state), waits = out.length ? outside(state) : 0;  // as pushed
  const need = waits ? [`${waits} ${waits === 1 ? "needs" : "need"} you`] : [];  // of those left out
  const words = [hint(chordWord(state.keys, VALUE)), ...(out.length ? [`left out: ${out.join(", ")}`] : []), ...need].join(" · ");
  s.ctl.classList.toggle("on", open);                                // bright, as what is on beside it
  s.ctl.classList.toggle("out", out.length > 0);                     // in the accent: a choice is in force
  s.ctl.classList.toggle("waits", !open && waits > 0);               // orange: open, the signs' own dots say it
  if (s.ctl.title !== words) s.ctl.title = words;                    // written only when it changed
  write(s.ctl, { "aria-label": aloud(words), "aria-expanded": open });  // read so
  if (!open && s.row.has()) toList();                                // closed under the keys: the list's
  if (open) { look(state, !s.open, redraw); draw(state); }           // the signs, before they are seen
  s.open = open;                                                     // from now on
  const bare = state.rows.length > 0 && accounts(state).every((one) => !one.n || !one.listed);  // all left out
  if (s.none.hidden === bare) s.none.hidden = !bare;                 // said in the list's place
  if (bare && s.bare === false) tell(NONE);                          // and heard, as it comes about
  s.bare = bare;                                                     // from now on
  if (s.line.hidden === open) s.line.hidden = !open;                 // under the head, or gone
  if (open && s.asked) { s.asked = false; s.row.focus(); }           // drawn now: the keys go there
}

/**
 * `a`: the row opened, its first sign with the keys; open already, the first sign takes them again.
 */
export function key() {
  if (isOpen()) return void s.row.focus();                           // drawn already
  s.asked = true;                                                    // given when the push draws the row
  send(true);                                                        // opened
}

/**
 * The control beside «add»: the list under one heading for each CLI, or in the person's own order.
 * @returns {HTMLElement} the button
 */
function byControl() {
  const but = document.createElement("button");                      // placed by `draw`
  but.type = "button"; but.className = "cli-by";                     // cli_row.css
  but.append(icon("by-cli", "cli-by-mark"));                         // drawn once
  but.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  but.addEventListener("click", () => turnBy(!but.classList.contains("on")));  // the other way
  return but;                                                        // kept
}

/**
 * The row drawn again, once the CLIs that are not in the app are known.
 */
function redraw() {
  if (isOpen()) draw(getState());                                    // closed meanwhile: at the next opening
}

/**
 * The signs, those that are not in the app, and the two controls after them.
 * @param {object} state `model/state.State`
 */
function draw(state) {
  const on = state.settings.values.by_cli === "on", hint = `Sessions: ${on ? ONE_LIST : BY_CLI}`;  // Settings' own words
  s.by.classList.toggle("on", on);                                   // lit, or grey
  if (s.by.title !== hint) s.by.title = hint;                        // what a press does
  write(s.by, { "aria-label": `Sessions ${BY_CLI}`, "aria-description": hint, "aria-pressed": on });  // read so
  s.row.draw(state, accounts(state), { away: away(state), more: [s.by, s.more] });  // lit, or left out; then those
}

/**
 * The accounts the list can show sessions of, with one in it or not, in their order.
 * @param {object} state `model/state.State`
 * @returns {Array<{id: string, n: number, listed: boolean, needs: boolean}>} as `js/cli_signs` draws them
 */
function accounts(state) {
  const of = (id) => state.rows.filter((row) => (row.source ?? "") === id);  // the first account's rows name none
  return listable(state).map(({ id }) => ({ id, n: of(id).length, listed: !state.view.hidden_sources.includes(id),
    needs: of(id).some((row) => row.orange) }));                     // orange: it needs the person
}

/**
 * What is left out of the list, in words: a CLI with all its accounts, or one account of several.
 * @param {object} state `model/state.State`
 * @returns {string[]} in the signs' order; [] with every session listed
 */
function leftOut(state) {
  return units(state, accounts(state)).flatMap(({ listed, full, of }) => (listed  // some of it is in the list
    ? of.filter((one) => !one.listed).map((one) => whose(state, one.id)) : [full]));  // the others, or the whole of it
}

/**
 * A press on a sign: the sessions behind it all listed, or all left out, one account after the other; on one that is
 * not in the app the form, that CLI first in it; on one with no session, that is said.
 * @param {{id: string, full: string, n: number, lists: boolean, of: object[], away: (string[]|undefined)}} unit the
 *   sign as drawn (`js/cli_units`, `js/cli_away`)
 */
async function turn({ id: which, full, n, lists, of, away: absent }) {
  if (absent) return offer(which);                                   // how it is added, or got
  if (!n) return say(`${full} has no session in the list`);          // nothing to leave out
  for (const { id } of of.filter((one) => one.n && one.listed !== lists)) {  // those not so yet
    await heard("filter-source", sendCommand("filter-source", { source: id, shown: lists }));  // the other way
  }
}

/**
 * The key that opens the row, pressed among the signs: it closes it.
 * @param {string} chord a key's name
 * @returns {boolean} true: it was that key
 */
function again(chord) {
  if (getState().keys[chord] !== VALUE) return false;                // another key
  send(false);                                                       // what is left out stays; the keys to the list
  return true;                                                       // held
}

/**
 * Whether the row is open, as last pushed.
 * @returns {boolean} open
 */
function isOpen() {
  const state = getState();                                          // the last push
  return Boolean(state) && state.view.cli_row;                       // the choice in force
}

/**
 * Open the row, or close it.
 * @param {boolean} on open
 */
function send(on) {
  if (!on) s.asked = false;                                          // no keys for a row that goes
  heard("filter-clis", sendCommand("filter-clis", { on }));          // the push draws it
}

/**
 * A command's answer: a refusal is said, the push draws the rest.
 * @param {string} name the command
 * @param {Promise<{ok: boolean, error: (string|undefined)}>} sent its answer, coming
 * @returns {Promise<void>} once it is here
 */
function heard(name, sent) {
  return sent.then((answer) => { if (!answer.ok) say(refused(name, answer.error)); });  // above the key menu
}

/**
 * The keys back to the list.
 */
function toList() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // `js/main` routes it
}

/**
 * The robot's hint.
 * @param {string} chord its key, as the key menu draws it; "" with none
 * @returns {string} the words
 */
function hint(chord) {
  return `Which CLIs are listed${chord ? ` (${chord})` : ""}`;       // as the others' hints
}
