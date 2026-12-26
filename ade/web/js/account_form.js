// One more CLI, or one more account of one that is here: a form in the box under the person icon (`js/account_box`),
// opened by the last line of its first view (`js/accounts_menu`). A button for each CLI that can still give something,
// as the backend has just told them (`accounts`): not one that this computer does not have, not one whose only account
// is here. The first one not here yet is chosen, else the first; ← → choose another. One not here yet joins with the
// account it has on this computer: `↵ add` and a note that says so. One that is here gets a second account: a field for
// its name, which has the focus, `↵ sign in` and a note that says what the login does and what stays as it is.
// ↵ sends `account-add` once, from the field and from the buttons; what follows is its caller's (`joined`), and a
// refusal is said here in the backend's own words, the name still in its field. A CLI whose file cannot be used is no
// choice: a dim line says why. The field may stay empty, and the line under it says what the account is called then
// («Claude Code 2», as the backend counts them); no name is ever filled in: a wrong guess would call a company's account
// «personal». Under the act stand the CLIs that were not found, each with how its maker says to get it
// (`js/account_install`). While the form is open the computer is looked at again every 3 s, never else: one installed
// meanwhile becomes a button by itself, and what was typed stays. The folders a program is looked for in are those the
// app was started with, which the last line says. The form stays while the window is left, so that a name can be looked
// up.
import { mute, point, write } from "./aria.js";                      // what a reader is told
import * as box from "./account_box.js";                             // the box, and what its lines are made with
import * as install from "./account_install.js";                     // how one that is not here is got
import { sendCommand } from "./api.js";                              // the one way out
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { icon, span } from "./look.js";                              // the chevron; a button

const TITLE = "Add a CLI or an account";                             // the view's name, and its first line's
const FOUND = "Found on this computer. It joins with the account it has here. Your sessions stay as they are.";
const STAY = "Your sessions and the account you have stay as they are.";  // the login changes nothing that is here
const NAME = "a name, or leave it empty";                            // what the field takes
const ABSENT = "Not on this computer. Run a line in a terminal: HAIDES runs none of them.";  // over those not found
const LATER = "One you installed appears here by itself. If it does not, quit HAIDES and open it again.";
                                                                     // its PATH is read once, at its start
const AGAIN_MS = 3000;                                               // between two looks, while the form is open
const s = { offer: [], broken: [], absent: [], cli: "", field: null, sending: false, view: null, to: null };  // drawn

/**
 * Ask what can be added, and draw the form once that is known. Nothing is run for the answer.
 * @param {{back: function(boolean): void, joined: function(object, boolean): void, first: ?boolean, cli: ?string}} to
 *   the way back to the view before
 *   (told whether by the keys); who goes on once an account was added (what the backend said of it; whether its login
 *   was asked for); `first`: it is the box's first view, asked for with the box closed; `cli`: the one it is asked for
 */
export async function open(to) {
  const answer = await sendCommand("accounts");                      // those here, those that can be, those that cannot
  if (!answer.ok) return box.say(refused("accounts", answer.error));  // said in the view it was asked from
  if (!box.isOpen() && !to.first) return;                            // closed meanwhile
  told(answer.result);                                               // what there is now
  const wanted = s.offer.find((one) => one.cli === to.cli);          // the one it is asked for, else one not here yet,
  const first = wanted || s.offer.find((one) => !one.added) || s.offer[0];  // else one more account
  Object.assign(s, { cli: first ? first.cli : "", field: field(), to });  // chosen
  s.view = { name: TITLE, form: true, lines, back: to.back };        // a new form: nothing typed
  const get = s.absent.find((one) => one.cli === to.cli);            // it is asked how that one is got
  const keys = first && first.added ? "name" : "clis";               // the field has them, else the buttons
  box.show(s.view, get ? `${get.install ? "copy" : "page"} ${get.cli}` : keys);  // its install line, brought in sight
  later(s.view);                                                     // looked at again while it is open
}

/**
 * Keep what the backend told.
 * @param {{addable: object[], unusable: object[]}} result of `accounts`
 */
function told({ addable, unusable }) {
  s.offer = addable.filter((one) => one.found && (!one.added || one.several));  // something to give
  s.absent = addable.filter((one) => !one.found && !one.added);      // looked for as this was asked
  s.broken = unusable;                                               // files that describe none
}

/**
 * Look again in a while, and go on as long as this very form is open; drawn anew only when something changed.
 * @param {object} view the form
 */
function later(view) {
  setTimeout(async () => {
    if (!box.shows(view)) return;                                    // closed, or another view: no look, and no more
    const answer = s.sending ? { ok: false } : await sendCommand("accounts");  // not under an answer that is awaited
    if (!box.shows(view)) return;                                    // left meanwhile
    const was = JSON.stringify([s.offer, s.absent, s.broken]);       // as drawn
    if (answer.ok) told(answer.result);                              // a look that failed changes nothing
    if (JSON.stringify([s.offer, s.absent, s.broken]) !== was) fresh();  // one came, or went
    later(view);                                                     // the next one
  }, AGAIN_MS);
}

/**
 * The form drawn with what there is now: the CLI chosen, or being installed, stays in front while it is there.
 */
function fresh() {
  const came = s.offer.find((one) => one.cli === s.to.cli && !one.added);  // the one the form was opened for
  if (came) s.to.cli = "";                                           // chosen once: from then on the person chooses
  if (came || !chosen()) s.cli = (came || s.offer.find((one) => !one.added) || s.offer[0] || { cli: "" }).cli;
  box.draw();                                                        // the keys where they were
}

/**
 * The form's lines, for the chosen CLI.
 * @returns {HTMLElement[]} the way back, the buttons, the field where there is one, the act, the note
 */
function lines() {
  const one = chosen();                                              // null: nothing can be added
  const top = [box.line([icon("chevron-left"), span("tb-menu-words", TITLE)], to => s.to.back(to),
    { tone: "account", name: `${TITLE}, back` })];                   // the view before; no rule: `accounts_menu`, `own`
  const broken = s.broken.map(({ file, why }) => box.note(`${file} cannot be used: ${why}`));  // no choice, but why
  const get = [box.rule(), box.note(ABSENT), ...s.absent.flatMap(install.lines), box.note(LATER)];  // those not here
  const absent = s.absent.length ? get : [];                         // none: nothing said
  const none = "No coding CLI that can be added was found on this computer.";
  if (!one) return [...top, box.note(none), ...absent, ...broken];
  const parts = [buttons(), ...(one.added ? [named(), box.note(`Leave it empty and it is called ${one.called}.`)] : [])];
  const note = one.added ? box.note(`Opens ${one.label}'s own login in the pane.`, STAY) : box.note(FOUND);
  return [...top, ...parts, act(one), note, ...absent, ...broken];  // what ↵ does and leaves alone, what is not here
}

/**
 * The chosen CLI, as the backend told it.
 * @returns {?object} `cli`, `label`, `added`; null: none can be added
 */
function chosen() {
  return s.offer.find((one) => one.cli === s.cli) || null;           // by its command
}

/**
 * The buttons, one for each CLI: a press chooses, ← → choose while they have the keys, stopping at the ends.
 * @returns {HTMLElement} their row
 */
function buttons() {
  const row = box.text("tb-menu-clis");                              // wraps (accounts.css)
  row.tabIndex = -1;                                                 // takes the focus by the box's keys
  write(row, { role: "radiogroup", "aria-label": "CLI" });           // one choice
  for (const one of s.offer) {                                       // as offered
    const el = span(`choice-btn${one.cli === s.cli ? " chosen" : ""}`, one.label);  // panel.css
    write(el, { role: "radio", "aria-checked": one.cli === s.cli }); // the one chosen
    el.addEventListener("click", () => choose(one));                 // by the pointer: on to the field
    row.append(el);                                                  // in order
  }
  point(row, row.querySelector(".chosen"));                          // the one its keys are on, to a reader
  const turn = (by) => {                                             // the one beside, or none
    const next = s.offer[s.offer.findIndex((one) => one.cli === s.cli) + by];
    if (next) choose(next, "clis");                                  // the keys stay on the buttons
  };
  return box.stop(row, { run: send, holds: true, turn, at: "clis" });  // ↵ does what the act says
}

/**
 * A CLI chosen: the form drawn for it; what was typed stays.
 * @param {object} one the CLI
 * @param {string} [at] who has the keys then (left out: the field, where there is one)
 */
function choose(one, at = one.added ? "name" : "clis") {
  s.cli = one.cli;                                                   // from now on
  box.draw(at);                                                      // its act, its note
}

/**
 * The field for a second account's name, made once for each opening of the form.
 * @returns {HTMLInputElement} the field
 */
function field() {
  const el = document.createElement("input");                        // one line
  el.className = "tb-menu-field";                                    // accounts.css
  el.placeholder = NAME;                                             // what it takes, by an example
  el.spellcheck = false;                                             // a name, not words
  return write(el, { "aria-label": "A name for this account", autocomplete: "off" });  // nothing offered from before
}

/**
 * The field on its line.
 * @returns {HTMLElement} the line
 */
function named() {
  const line = box.text("tb-menu-name");                             // its room (accounts.css)
  line.append(box.stop(s.field, { run: send, holds: true, at: "name" }));  // the same field at each drawing
  return line;                                                       // placed by `lines`
}

/**
 * What ↵ does, as a button.
 * @param {object} one the chosen CLI
 * @returns {HTMLElement} its line
 */
function act(one) {
  const words = s.sending ? "adding…" : one.added ? "sign in" : "add", line = box.text("tb-menu-act");  // or under way
  const el = span("act start", words);                               // filled, as every panel's (panel.css)
  if (!s.sending) el.prepend(mute(span("", "↵ ")));                  // its key, for the eye
  write(el, { role: "button" });                                     // read as one, by its word
  el.addEventListener("click", send);                                // as ↵
  line.append(el);                                                   // its room
  return line;                                                       // placed by `lines`
}

/**
 * The act: the account added, once; a refusal said here, the form as it was.
 */
async function send() {
  const one = chosen(), view = s.view;                               // what was chosen as it was pressed
  if (s.sending || !one) return;                                     // one is unanswered
  s.sending = true;                                                  // until its answer
  box.draw();                                                        // «adding…»: its CLI is asked who it is
  const answer = await sendCommand("account-add", { name: one.added ? s.field.value : "", cli: one.cli });
  s.sending = false;                                                 // answered
  if (!box.shows(view)) return;                                      // left meanwhile: added all the same, or not
  if (!answer.ok) return box.say(answer.error);                      // why, in the backend's words
  s.to.joined(answer.result, one.added);                             // its login, its own view, or its sessions
}
