// What can be done about an account, for the two places that offer it: its own view in the box under the person icon
// (`js/accounts_menu`) and its line in Settings (`js/settings_accounts`). Each draws these acts, this note and this
// field in its own shape; the words, what a press does and what waits for a second press are here alone.
// `rename` puts a field in its place: ↵ keeps what it says (nothing: the CLI's name stands for the account), Esc leaves
// it. `sign in` and `sign in as someone else` open the CLI's own login in the pane (`js/account_login`): the second one
// takes the place of the sign-in there is, and says so. Where a CLI keeps several sign-ins by itself it is `add another
// sign-in`, and `choose another sign-in` opens the CLI's own choice among them. `sign out` runs the
// CLI's own sign-out and `forget` takes an added account out of the list: each asks for a second press within five
// seconds, and the note says meanwhile what that one does. A CLI with a login and no line that signs out says that a
// session of it does. HAIDES reads no login file for any of it.
import { openLogin, signOut } from "./account_login.js";             // a CLI's own login, and its sign-out
import * as reads from "./account_read.js";                          // who each account said it is
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { cliOf, clis, defaultOf, grouped, joined, nameOf, offers, several, shortName }
  from "./sources.js";                                              // the accounts
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // the line a screen reader hears
import { WAIT_MS } from "./twice.js";                                // how long a first press waits for its second

const AGAIN = { forget: "again to forget · esc cancel", out: "again to sign out · esc cancel" };  // after a first press
const LEAVES = "A press on any session leaves it.";                  // the login's way out, while the list holds one
const KEPT = "Sessions already running may keep the old account until you reopen them.";  // but when signed out
const STAYS = "Its sessions leave the list. Its folder, its login and its conversations stay on this computer.";
const STAYS_OUT = "Its sessions, its folder and its conversations stay.";  // a sign-out takes the login alone
const UNSIGNED = "Used without a sign-in.";                          // the person's word, taken away by `sign in`
const PLACE = "It takes the place of this sign-in. To keep both, add an account.";  // `sign in as someone else`
const LACKS = { login: "signed out", program: "not on this computer" };  // what an account is without, in a line
const s = {                                                          // the page's one account that is acted on
  id: null, host: null, armed: "", timer: null, sending: false,      // whose, drawn by whom; the act pressed once
  field: null, known: [], more: null,                                // the name while it is written; `accounts`' last
};

/**
 * One account in front, nothing asked of it and nothing armed.
 * @param {?string} id the account; null: none
 * @param {?{draw: function(string=): void, say: function(string): void, left: function(): void}} host who draws it: again
 *   (told which stop the keys go to), a refusal's words, and what is left once the account was forgotten
 */
export function front(id, host = null) {
  clearTimeout(s.timer);                                             // a first press forgotten
  Object.assign(s, { id, host, armed: "", field: null });            // as nobody touched it
}

/**
 * Whether an account is the one in front, for whoever draws it.
 * @param {string} id the account
 * @param {object} host as `front` took it
 * @returns {boolean} false: another one is, or the other place has it
 */
export function inFront(id, host) {
  return s.id === id && s.host === host;                             // both
}

/**
 * Whether an account's name is being written: the field has the keys.
 * @param {?string} [id] whose (left out: the one in front)
 * @returns {boolean} true: `field` gives it
 */
export function writing(id = s.id) {
  return s.field !== null && s.id === id;                            // until ↵ or Esc
}

/**
 * Ask which accounts there are, those too that this start cannot use: nothing is run for it.
 * @param {function(): void} then called once they are known
 */
export function look(then) {
  sendCommand("accounts").then((answer) => {                         // names, folders, what is wrong
    if (!answer.ok) return;                                          // the pushed ones are there
    s.known = answer.result.accounts;                                // kept until the next opening
    s.more = answer.result.addable;                                  // and which CLI can have one more
    then();                                                          // drawn by who asked
  });
}

/**
 * The accounts, by CLI: those of the pushed state, then the added ones that this start cannot use.
 * @returns {object[]} `id`, `name` (in the box, where its CLI stands beside it or over it), `full` (in Settings),
 *   `cli` (its CLI, for the sign; undefined: nobody here has it), `of` (its CLI's command), `lacks` as pushed,
 *   `unsigned`, `problem` in words where it cannot be used
 */
export function there() {
  const state = getState(), pushed = state.sources || [{ id: "" }];  // the last push; nothing said: the one there is
  const own = new Set(s.known.filter((one) => one.unsigned).map((one) => one.source));  // used with their person's key
  const lost = s.known.filter((one) => one.problem && !pushed.some((other) => other.id === one.source));  // unused
  const all = pushed.map(({ id, lacks, account, number }) => {       // its CLI, then the name it was given, if any:
    const full = joined(nameOf(state, id), account, number);  // of a CLI's only one too; else its number
    return { id, lacks, full, name: shortName(state, id), cli: cliOf(state, id), unsigned: own.has(id) };
  });
  const every = [...all.map((one) => ({ ...one, of: one.cli ? one.cli.cli : "" })),
    ...lost.map((one) => ({ id: one.source, name: one.name, full: one.name, problem: one.problem,  // in words
      of: one.cli, cli: clis(state).find((cli) => cli.cli === one.cli) }))];      // its CLI's sign, while another account has it
  return grouped(every, (one) => one.of);                            // as in every list of them
}

/**
 * Whether nothing can start on an account, so that a press on it only says why.
 * @param {object} one of `there`
 * @returns {boolean} its CLI is not here, or this start cannot use it
 */
export function barred(one) {
  return Boolean(one.problem) || one.lacks === "program";
}

/**
 * Whether nobody is signed in to an account that needs it.
 * @param {object} one of `there`
 * @returns {boolean} as pushed, or as its CLI answered; not where its person uses it without a sign-in
 */
export function isOut(one) {
  return aside(one) === LACKS.login;                                 // as its line says it
}

/**
 * Whether the CLI of an account can hold one account more.
 * @param {object} one of `there`
 * @returns {boolean} as the backend answered; until then, whether its sessions can go on with another one
 */
export function holdsMore(one) {
  if (!one.cli) return false;                                        // nothing here can add it
  if (!s.more) return offers(getState(), "carry", one.id);           // asked at the first opening
  return s.more.some((cli) => cli.cli === one.of && cli.found && cli.several);
}

/**
 * Whether a sign-in more to an account keeps those it has: its CLI holds them all.
 * @param {object} one of `there`
 * @returns {boolean} as its CLI's file says; not where nothing can be run for it
 */
export function addsSignIn(one) {
  return !barred(one) && offers(getState(), "login_adds", one.id);
}

/**
 * What a line says of an account beside its name: what is out of the ordinary, else that it is the default one and the
 * plan it is on, where its CLI tells one.
 * @param {object} one of `there`
 * @returns {string} `default · team`; "" for one of which there is nothing to say, or not known
 */
export function aside(one) {
  const answer = reads.answerOf(one.id), out = one.lacks === "login" || (answer && answer.state === "out");  // or asked
  if (one.problem) return "cannot be used";                          // its own words are in the note
  if (one.lacks === "program") return LACKS.program;                 // nothing starts on it
  if (one.unsigned || (answer && answer.unsigned)) return "your own key";  // its person said so: not signed out
  if (out) return LACKS.login;                                       // «signed in» is said nowhere
  return [defaultOf(getState()) === one.id ? "default" : "", answer ? answer.plan : ""].filter(Boolean).join(" · ");
}

/**
 * What an account is called under its CLI's own line, where that CLI has others: its name; for one that nobody named,
 * which would be called as the line over it, what tells it apart.
 * @param {object} one of `there`
 * @returns {string} `work`, `Claude Code 2`; else its plan, else its folder's name (`.claude`), else «no name yet»
 */
export function under(one) {
  if (!one.cli || one.name !== one.cli.name) return one.name;        // named, or told apart by its number
  const { plan } = reads.answerOf(one.id) || {}, { folder } = s.known.find((other) => other.source === one.id) || {};
  return plan || (folder || "").split(/[\\/]/).filter(Boolean).pop() || "no name yet";
}

/**
 * Who is signed in, as far as it is known now.
 * @param {object} one of `there`
 * @returns {string} `in`, `out`, `unknown`; "": its CLI was not asked yet, or has nothing to say
 */
export function standing(one) {
  const answer = reads.answerOf(one.id);                             // its CLI's last word
  return answer ? answer.state : one.lacks === "login" ? "out" : several(getState()) ? "" : "unknown";  // or the check's
}

/**
 * What can be done about an account, in the order drawn.
 * @param {object} one of `there`
 * @returns {{words: string, press: function(): void, says: string}[]} the acts; `says`: what a press does
 */
export function acts(one) {
  const state = getState(), can = (what) => !one.problem && offers(state, what, one.id);  // what its CLI offers
  const now = standing(one), known = now !== "" && one.lacks !== "program" && can("account");  // there is a login
  const all = [...chooser(one), { words: "rename", press: rename, says: "What it is called here, nothing else." }];
  if (now === "" && one.lacks !== "program" && can("account")) return all;  // asked: nothing comes under a pointer later
  const name = nameOf(state, one.id);                                // its CLI, as it is called
  if (known && now === "out") all.push({ words: "sign in", press: login,
    says: `Opens ${name}'s own login in the pane.` });
  if (known && now !== "out") all.push(addsSignIn(one)
    ? { words: "add another sign-in", press: login, says: `Opens ${name}'s own login in the pane. ${beside(name)}` }
    : { words: "sign in as someone else", press: login, says: `${PLACE} ${KEPT}` });
  if (known && now !== "out" && can("chooses")) all.push({ words: "choose another sign-in", press: pick,
    says: `Opens ${name}'s own list of its sign-ins in the pane. `
      + `The one you choose holds for all sessions of ${name}.` });
  if (known && now !== "out" && can("logout")) all.push(twice(one.id, "out", "sign out", leave, losing(one, name)));
  if (one.id) all.push(twice(one.id, "forget", "forget", forget, STAYS));    // the first account never leaves
  return all;
}

/**
 * The default account: chosen, or taken back; nothing where there is no other account to choose, nor for one that no
 * session can start on and that is not it.
 * @param {object} one of `there`
 * @returns {{words: string, press: function(): void, says: string}[]} the act, or none
 */
function chooser(one) {
  const is = defaultOf(getState()) === one.id;                       // as pushed
  if (one.problem || !several(getState()) || (!is && one.lacks === "program")) return [];
  return [{ words: is ? "no longer the default" : "make it the default", press: () => choose(one.id, !is),
    says: is ? "New session then goes by the folder again." : "New session then starts with it, in every folder." }];
}

/**
 * Its press: sent once; the push draws it, a refusal is said.
 * @param {string} id the account
 * @param {boolean} on it is the default from now on; false: none is
 */
async function choose(id, on) {
  if (s.sending) return;                                             // one is unanswered
  const whom = s.host;                                               // who says a refusal
  s.sending = true;                                                  // until its answer
  const answer = await sendCommand("account-default", { ...(id ? { source: id } : {}), on });
  s.sending = false;                                                 // answered
  if (!answer.ok) whom.say(answer.error);                            // it could not be kept
}

/**
 * The dim words under the acts.
 * @param {object} one of `there`
 * @returns {string} what a press does, or what the second one will do; "": its CLI's first answer is on its way
 */
export function note(one) {
  const state = getState(), name = nameOf(state, one.id), now = standing(one);  // its CLI, as it is called
  const armed = s.id === one.id ? s.armed : "";                      // a first press is one account's
  if (writing(one.id)) return `With no name it is called ${bare(one.id, name)}.`;  // what an empty field means
  if (armed === "forget") return STAYS;                              // what a second press leaves
  if (armed === "out") return losing(one, name);                     // what it takes
  if (one.problem) return one.problem;                               // why, in the backend's words
  if (one.lacks === "program") return `${name} was not found on this computer.`;
  if (!offers(state, "account", one.id)) return `${name} runs without an account here.`;  // none to sign in to
  if (!now) return "";                                               // asked a moment ago
  const own = one.unsigned || (reads.answerOf(one.id) || {}).unsigned;
  const inside = now !== "out" && !offers(state, "logout", one.id) ? `${name} signs out inside a session.` : "";
  const more = addsSignIn(one), opens = now === "out" ? `Sign in opens ${name}'s own login in the pane.`
    : more ? `Add another sign-in opens ${name}'s own login. ${beside(name)}` : `Sign in as someone else ${PLACE.slice(3)}`;  // `It` is the act
  return [now === "out" && own ? UNSIGNED : "", opens, state.rows.length ? LEAVES : "",
    now === "out" || more ? "" : KEPT, inside].filter(Boolean).join(" ");
}

/**
 * What the box says under an account's acts while none of them is lit: each says by itself what it does.
 * @param {object} one of `there`
 * @returns {string} the note, where a press waits for its second one, or something is wrong; else one short sentence
 */
export function rest(one) {
  const state = getState(), now = standing(one), waits = s.id === one.id && (s.armed || s.field);
  if (waits || barred(one) || !now || now === "out" || !offers(state, "account", one.id)) return note(one);
  if (offers(state, "chooses", one.id)) return "The sign-in you choose holds for all its sessions.";  // one account's
  return offers(state, "logout", one.id) ? "Each session keeps its own account."
    : `${nameOf(state, one.id)} signs out inside a session.`;        // no act of its own here
}

/**
 * What one more sign-in does to those that a CLI holds already.
 * @param {string} name its CLI, as it is called
 * @returns {string} the sentence
 */
function beside(name) {
  return `The sign-ins that ${name} has stay as they are.`;           // none of them goes
}

/**
 * What an account is called once it has no name.
 * @param {string} id the account
 * @param {string} name its CLI, as it is called
 * @returns {string} `Claude Code 2`; the first of its CLI, and one that has no other beside it: `Claude Code`
 */
function bare(id, name) {
  const { unnamed } = s.known.find((one) => one.source === id) || {};  // as the backend counts them
  return unnamed || name;                                            // as its maker writes it
}

/**
 * What a sign-out takes: only the words that are true of this account.
 * @param {object} one of `there`
 * @param {string} name its CLI, as it is called
 * @returns {string} the sentences
 */
function losing(one, name) {
  const state = getState(), source = state.sources.find((other) => other.id === one.id) || {};  // as pushed
  const open = state.rows.filter((row) => (row.source ?? "") === one.id && row.pid !== null).length;  // at work, or at rest
  const everywhere = " on this computer, in every terminal that uses this account, not only here";  // as it is there
  const usual = !one.id || source.usual, where = usual ? everywhere : " of this account";  // or a folder of its own
  const first = offers(state, "logout_asks", one.id)                 // the person chooses there
    ? `Opens ${name}'s own sign-out in the pane: what you choose there is signed out${usual ? where : ""}.`
    : `${name} will be signed out${where}.`;
  return [first, open === 1 ? "1 session of it is open: it may stop until you sign in again." : open
    ? `${open} sessions of it are open: they may stop until you sign in again.` : "", STAYS_OUT].filter(Boolean).join(" ");
}

/**
 * The field for a new name, the same one at each drawing.
 * @returns {{el: HTMLInputElement, keep: function(): void, leave: function(): void}} the field; what ↵ and Esc do
 */
export function field() {
  return { el: s.field, keep, leave: () => { s.field = null; s.host.draw(renaming()); } };  // the name as it was
}

/**
 * Where the keys go once the field is gone: back to `rename`.
 * @returns {string} the stop, as both places name an act's
 */
function renaming() {
  const one = there().find((other) => other.id === s.id);            // the one in front
  const at = one ? acts(one).findIndex((act) => act.press === rename) : 0;  // its place among the acts
  return at > 0 ? `act ${at}` : "act";                               // the first one has no number
}

/**
 * `rename`: the field, with the name there is.
 */
function rename() {
  const one = (getState().sources || []).find((other) => other.id === s.id);  // as pushed
  const known = s.known.find((other) => other.source === s.id), el = document.createElement("input");  // or unused
  el.className = "account-name";                                     // accounts.css, settings.css
  el.value = one ? one.account : known ? known.name : "";            // to be changed, not typed again
  el.placeholder = "a name, or leave it empty";                      // both are fine
  el.maxLength = 40;                                                 // `model/accounts.NAME_MAX`
  el.spellcheck = false;                                             // a name, not words
  s.field = write(el, { "aria-label": "A name for this account", autocomplete: "off" });
  disarm();                                                          // another act's first press forgotten
  s.host.draw("name");                                               // the field has the keys
  el.select();                                                       // typed over, or kept
}

/**
 * ↵ in the field: the name sent once; a refusal leaves it there to be mended.
 */
async function keep() {
  if (s.sending || !s.field) return;                                 // one is unanswered
  const id = s.id, name = s.field.value, whom = s.host;              // whose, as it was pressed
  s.sending = true;                                                  // until its answer
  const answer = await sendCommand("account-rename", { ...(id ? { source: id } : {}), name });
  s.sending = false;                                                 // answered
  if (s.id !== id) return;                                           // left meanwhile: renamed all the same, or not
  if (!answer.ok) return whom.say(answer.error);                     // a name that is taken
  s.known = s.known.map((one) => (one.source === id ? { ...one, name: answer.result.name } : one));  // an unused one's
  s.field = null;                                                    // done
  tell(`it is called ${answer.result.name}`);                        // the push says it to the eye
  whom.draw(renaming());                                             // its acts again
}

/**
 * An act that asks for a second press.
 * @param {string} id whose
 * @param {string} what `out` or `forget`
 * @param {string} words what it is called
 * @param {function(): void} run what the second press does
 * @param {string} says what it takes
 * @returns {{words: string, press: function(): void, says: string, waits: boolean}} the act, as it stands
 */
function twice(id, what, words, run, says) {
  const waits = s.armed === what && s.id === id;                     // pressed once
  return { says, waits, words: waits ? AGAIN[what] : words, press: () => {
    if (s.sending) return;                                           // one is unanswered
    if (s.armed === what) { disarm(); return run(); }                // the second press
    disarm();                                                        // the other act's first press forgotten
    s.armed = what;                                                  // the first press
    s.timer = setTimeout(() => { disarm(); s.host.draw(); }, WAIT_MS);  // left alone: as it was
    s.host.draw();                                                   // the act's words, and the note's
    tell(`${AGAIN[what]}. ${note(there().find((one) => one.id === s.id) || { id: s.id })}`);  // heard at once
  } };
}

/**
 * Forget a first press.
 * @returns {boolean} whether there was one
 */
export function disarm() {
  const was = s.armed !== "";                                        // one waited
  clearTimeout(s.timer);                                             // for its second
  s.armed = "";                                                      // no more
  return was;
}

/**
 * `sign in` or `sign in as someone else`: the login opened, which closes whatever stood over the pane; refused, said.
 */
function login() {
  const whom = s.host;                                               // who says a refusal
  openLogin(s.id).then((said) => { if (said) whom.say(said); });     // nothing to say once it is open
}

/**
 * `choose another sign-in`: the CLI's own choice, in the login's place.
 */
function pick() {
  const whom = s.host;                                               // who says a refusal
  openLogin(s.id, true).then((said) => { if (said) whom.say(said); });  // nothing to say once it is open
}

/**
 * The second press of `sign out`: the CLI's own sign-out, then what it says of the account.
 */
async function leave() {
  const id = s.id, whom = s.host;                                    // whose, as it was pressed
  s.sending = true;                                                  // until its answer
  whom.draw();                                                       // the act as it was
  const said = await signOut(id);                                    // here, or in the pane; a refusal's words
  s.sending = false;                                                 // answered
  reads.ask(id);                                                     // what is true now, drawn as it comes
  if (said && s.id === id) whom.say(said);                           // it is still signed in, or nobody knows
}

/**
 * The second press of `forget`: the account leaves the app.
 */
async function forget() {
  const id = s.id, whom = s.host;                                    // whose, as it was pressed
  s.sending = true;                                                  // until its answer
  const answer = await sendCommand("account-forget", { source: id });  // its sessions leave the list
  s.sending = false;                                                 // answered
  if (!answer.ok) return s.id === id ? whom.say(answer.error) : undefined;  // sessions at work, by name
  s.known = answer.result;                                           // those left
  reads.drop(id);                                                    // another account may take its id
  if (s.id === id) { front(null); whom.left(); }                     // what is left
}
