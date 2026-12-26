// The settings panel's part «Accounts» (a part of `js/panel_settings`): a line for each account, the first one first,
// with its CLI's sign, what it is called (a number where no name tells it from another), and at its right only what is
// out of the ordinary («signed out», «your own key», «not on this computer»). A press, or ↵ on the lit one, opens it in
// place, one at a time: what can be done about it stands under it, with a dim note (`js/account_acts`, the same as in
// the box under the person icon). `rename` turns the name into a field. The last line opens the form that adds a CLI or
// an account (`js/account_form`), and the panel is there again behind it. ↓ lights the first line and ↓ ↑ walk the
// lines and what stands open, ↵ presses the lit one. Who is signed in is asked of each account's CLI as the panel
// opens, never by the clock. Nothing is decided here.
import { aloud } from "./aloud.js";                                  // the words, heard
import * as acts from "./account_acts.js";                           // what can be done about an account
import * as reads from "./account_read.js";                          // who each account said it is
import { add } from "./accounts_menu.js";                            // the form, in the box under the person icon
import { point, write } from "./aria.js";                            // what a reader is told
import { signEl } from "./cli_sign.js";                              // a CLI's sign
import { icon, span } from "./look.js";                              // the look's small builders
import { box as group, button, div } from "./settings_builders.js";  // the panel's small builders
import { offers } from "./sources.js";                       // what a CLI offers
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // the line a screen reader hears

const ADD = "Add a CLI or an account…";                              // the last line, as in the box
const s = { box: null, panel: null, open: null, stops: [], lit: -1, drawn: "", said: "" };  // this opening's:
                                                                     // whose line is open; what ↓ ↑ walk; a refusal

reads.hear(() => draw());                                            // an account answered who is signed in

/**
 * The part's box, empty until the first `draw`; each account's CLI is asked who is signed in.
 * @param {HTMLElement} panel the settings panel, which has the keys
 * @returns {HTMLElement} the box, placed by the panel
 */
export function build(panel) {
  Object.assign(s, { box: group("accounts"), panel, open: null, stops: [], lit: -1, drawn: "", said: "" });  // closed
  for (const one of acts.there()) {                                  // each that can be asked
    if (one.lacks !== "program" && offers(getState(), "account", one.id)) reads.ask(one.id);  // one bounded check
  }
  acts.look(draw);                                                   // those too that this start cannot use
  return s.box;                                                      // filled by `draw`
}

/**
 * The panel closed: nothing of it is drawn any more.
 */
export function close() {
  if (s.open !== null) acts.front(null);                             // a first press, or a name half written, forgotten
  s.box = null;                                                      // answers still on their way draw nothing
}

/**
 * Draw every account from what is known now; nothing while that is as it was.
 */
export function draw() {
  if (!s.box) return;                                                // the panel is closed
  const all = acts.there().map(shown), writing = acts.writing(s.open);  // each as it is drawn
  const key = JSON.stringify([all, s.open, writing, s.said]);        // whatever moves a pixel
  if (key === s.drawn) return;                                       // nothing under a pointer is built again
  s.drawn = key;                                                     // from now on
  const at = s.stops[s.lit] && s.stops[s.lit].at;                    // the lit one, by its name
  s.stops = [];                                                      // entered in the drawn order
  s.box.replaceChildren(...all.flatMap(lines), adder());             // each account, then one more
  s.lit = s.stops.findIndex((one) => one.at === at);                 // the same one, where it still is
  light(s.lit);                                                      // drawn so
  if (writing) acts.field().el.focus({ preventScroll: true });       // the same field: it goes on
}

/**
 * A key of the panel: ↓ ↑ walk, ↵ presses, and in the field ↵ keeps the name and Esc leaves it.
 * @param {KeyboardEvent} event the key
 * @returns {boolean} whether it was this part's
 */
export function key(event) {
  const step = { ArrowDown: 1, ArrowUp: -1 }[event.key], typed = event.target.classList.contains("account-name");
  if (typed && event.key === "Enter") acts.field().keep();           // the name is sent
  else if (typed && event.key === "Escape") acts.field().leave();    // as it was
  else if (typed || event.target instanceof HTMLInputElement) return false;  // the field's own
  else if (event.key === "Escape" && acts.disarm()) draw();          // a first press forgotten, the panel stays
  else if (step) light(Math.max(0, Math.min(s.lit + step, s.stops.length - 1)), true);  // both ends stay
  else if (event.key === "Enter" && s.stops[s.lit]) s.stops[s.lit].press();  // as a press of the pointer
  else return false;                                                 // the panel's
  event.preventDefault();                                            // nothing scrolls, nothing is typed
  return true;
}

/**
 * An account as plain values, which say whether anything must be drawn again.
 * @param {object} one of `acts.there`
 * @returns {object} what its line says; of the open one also its acts and its note
 */
function shown(one) {
  const more = s.open === one.id                                     // of the open one alone
    ? { acts: acts.acts(one).map(({ words, waits }) => ({ words, waits })), note: acts.note(one) } : {};
  return { id: one.id, name: one.full, cli: one.cli, aside: acts.aside(one), ...more };
}

/**
 * The lines of one account: its own, and what stands under it while it is open.
 * @param {object} one as `shown` gives it
 * @returns {HTMLElement[]} in order
 */
function lines(one) {
  const el = div("settings-line settings-account"), open = s.open === one.id;  // settings.css
  const word = span("settings-word settings-account-name", one.name);  // what it is called
  const name = open && acts.writing(one.id) ? acts.field().el : word;  // or its field
  const end = span("settings-end");                                  // what is out of the ordinary, the chevron
  end.append(...(one.aside ? [span("dim", one.aside)] : []), icon(open ? "chevron-down" : "chevron-right"));
  el.append(one.cli ? signEl(one.cli) : span("cli-sign"), name, end);
  write(el, { role: "button", "aria-expanded": open,                 // read as the panel's other folds
    "aria-label": aloud([one.name, one.aside].filter(Boolean).join(", ")) });
  const press = () => turn(one.id);                                  // opens it, or folds it
  el.addEventListener("click", (event) => { if (event.target !== name || !acts.writing(one.id)) press(); });
  stop(el, `line ${one.id}`, press);                                 // walked by the keys
  return [el, ...(open ? under(one) : [])];                          // its acts right under it
}

/**
 * What can be done about the open account, and what that means.
 * @param {object} one as `shown` gives it
 * @returns {HTMLElement[]} the acts on their line, the note, a refusal
 */
function under(one) {
  const row = write(div("settings-account-acts"), { role: "group", "aria-label": aloud(one.name) });  // settings.css
  one.acts.forEach(({ words, waits }, i) => {                    // in their order
    const press = () => act(one.id, i), el = button("settings-btn", words, press);  // as the panel's other buttons
    if (waits) el.classList.add("twice");                            // its second press is waited for: yellow
    row.append(el);
    stop(el, `act ${i}`, press);
  });
  const note = div("settings-note settings-account-note"), said = div("problem settings-account-note");
  note.textContent = one.note; said.textContent = s.said;            // the words are the acts'; a refusal as written
  return [row, note, ...(s.said ? [said] : [])];
}

/**
 * The last line: one more CLI, or one more account.
 * @returns {HTMLElement} the line
 */
function adder() {
  const el = div("settings-import"), press = () => add(null);        // the box's form, and back to here
  el.textContent = ADD;                                              // as worded
  write(el, { role: "button" });                                     // read as one
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay with the panel
  el.addEventListener("click", press);
  return stop(el, "add", press);                                     // the last one walked
}

/**
 * Enter an element among those the keys walk.
 * @param {HTMLElement} el the element
 * @param {string} at its name, for the next drawing
 * @param {function(): void} press what ↵ does
 * @returns {HTMLElement} the element
 */
function stop(el, at, press) {
  s.stops.push({ el, at, press });                                   // in the drawn order
  return el;
}

/**
 * Light one stop: the one ↵ presses.
 * @param {number} n its place; -1: none
 * @param {boolean} [seen] bring it into the panel's view
 */
function light(n, seen = false) {
  s.lit = n;                                                         // from now on
  s.stops.forEach((one, i) => one.el.classList.toggle("lit", i === n));  // one at most
  point(s.panel, n < 0 ? null : s.stops[n].el);                      // told to a reader
  if (seen && n >= 0) s.stops[n].el.scrollIntoView({ block: "nearest" });  // under the panel's edge
}

/**
 * A press on an account's line: it opens and the one that was open folds, or it folds.
 * @param {string} id the account
 */
function turn(id) {
  s.open = s.open === id ? null : id;                                // one at a time
  s.said = "";                                                       // nothing said of this one
  acts.front(s.open, HOST);                                          // nothing armed, no name half written
  draw();
}

/**
 * A press on one of the open account's acts.
 * @param {string} id the account
 * @param {number} i the act's place
 */
function act(id, i) {
  s.said = "";                                                       // the last refusal is over
  if (!acts.inFront(id, HOST)) acts.front(id, HOST);                 // the box had another account in front meanwhile
  const one = acts.there().find((other) => other.id === id), all = one ? acts.acts(one) : [];  // as they stand
  if (all[i]) all[i].press();                                        // gone meanwhile: nothing
}

const HOST = {                                                       // who draws the acts here (`acts.front`)
  draw: (at) => {                                                    // the lit one stays, but after a name was written
    if (at === "name") s.panel.blur();                               // the field takes the focus
    if (at && at !== "name" && s.box) s.panel.focus({ preventScroll: true });  // it is gone: the keys are the panel's again
    draw();
  },
  say: (words) => { s.said = words; draw(); tell(words); },          // under the note, and heard
  left: () => { s.open = null; draw(); },                            // the account left: the others' lines
};
