// What the box under the person icon shows (`js/account_box`). With several accounts a list of them all
// (`js/accounts_list`): a press there goes on with one, its three dots open its own view in the list's place. With one account its view is
// there at once, and adds another of its CLI. An account's own view says how it is signed in, as its CLI answers
// (`js/account_read`): «signed in» with its plan, or its method, at the right; «show the address» dim when it has one;
// not signed in, «Not signed in» in orange where the view is the only one; unknown, the CLI's word dim. Under a rule
// stands what can be done, and one dim note that says what the lit act does: the acts, their words and their second
// press are `js/account_acts`', the same as in Settings. Who is signed in is asked as the box opens, of every account
// at the same time, and once an opening; what was answered last stands there meanwhile. An address is never in the page
// until «show the address» is pressed: that line then shows it, until the view goes. While a name is written the view
// is a form, so that a look into another window loses nothing. `add` beside a CLI, and the last line, «Add a CLI…»,
// open the form (`js/account_form`), which Settings opens too.
import * as acts from "./account_acts.js";                           // what can be done about an account
import * as box from "./account_box.js";                             // the box, and what its lines are made with
import * as form from "./account_form.js";                           // one more CLI, one more account
import * as listed from "./accounts_list.js";                        // every account of every CLI
import { openLogin } from "./account_login.js";                      // a CLI's own login, in the pane
import * as reads from "./account_read.js";                          // who each account said it is
import { sendCommand } from "./api.js";                              // the one way out
import { done } from "./keymenu.js";                                 // the message line
import * as loading from "./loading.js";                             // the sign of a first read
import { icon, span } from "./look.js";                              // a chevron; a line's pieces
import { changed } from "./same.js";                                 // what was drawn last
import { offers, several } from "./sources.js";                      // the accounts, and what each offers
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // the line a screen reader hears

const TO = { own: open, add: more };                                     // where the list leads
const LIST = { name: "Accounts", lines: () => listed.lines(TO) };    // the first view, with several accounts
const ALONE = { name: "Account", lines: () => own(""), said: () => refusal(""),  // the first view, with one
  get form() { return acts.writing(); } };                           // a form while its name is written
const s = {                                                          // the module's page-local state
  view: null, id: "", shown: false, sign: null,                      // the view, its account; asked; the reading sign
  late: false,                                                       // its account is not in the pushed state yet
};

/**
 * A press on the icon: the box opens on its first view, the accounts; open on another (an account's own, the form), it
 * comes back to it; on that one, the press closes it. Every account is asked who it is at each opening, all at the
 * same time, the last answers drawn meanwhile.
 * @param {boolean} [keys] opened by its key: the first thing to do is lit
 */
export function toggle(keys = false) {
  if (box.isOpen() && box.shows(home())) return box.close(true);     // the second press
  const fresh = !box.isOpen();                                       // or back from another view of this opening
  quiet(""); listed.fresh();                                         // nothing asked, nothing armed
  show(home(), keys ? (home() === LIST ? listed.start() : first()) : null);  // the list, or its acts
  if (!fresh) return;                                                // asked a moment ago
  for (const one of getState().sources || [{ id: "" }]) if (asks(one)) reads.ask(one.id);  // one bounded check each
  acts.look(known);                                                  // those a start cannot use; what can be added
}

/**
 * The first act of the only account.
 * @returns {string} its stop
 */
function first() {
  return acts.holdsMore(acts.there()[0]) ? "another" : "act";        // as `own` names them
}

/**
 * Whether an account can be asked who is signed in to it.
 * @param {object} one as pushed
 * @returns {boolean} its CLI is here and can say
 */
function asks(one) {
  return one.lacks !== "program" && offers(getState(), "account", one.id);
}

/**
 * The form, in the place of the view it is opened from.
 * @param {string} cli the CLI that gets one more account; "": the person chooses
 * @param {string} at the stop that is lit again behind it
 * @param {boolean} keys opened by the keys
 */
function more(cli, at, keys) {
  form.open({ back: (by) => show(home(), by ? at : null), joined, cli }, keys);
}

/**
 * The first screen without the app's own CLI (`js/card`): the one it names joins at once; with none named, the form
 * asks which, and closes back on that screen.
 * @param {?{name: string, cli: string}} one as `account-add` takes it
 * @returns {Promise<string>} why it was refused; "" when it was not
 */
export async function add(one) {
  if (!one) {                                                        // which one is the person's to say
    await form.open({ back: () => box.close(true), joined, first: true });  // behind it stands that screen
    return "";                                                       // it says its refusals itself
  }
  const answer = await sendCommand("account-add", one);              // its CLI is asked who it is
  if (!answer.ok) return answer.error;                               // in the backend's words
  joined(answer.result, false);                                      // its rows, or how to sign in to it
  return "";                                                         // the pushed state draws the rest
}

/**
 * The form, asked for from elsewhere in the window; behind it stands what stood there.
 * @param {string} [cli] the CLI it is asked for: chosen in it, or its install line in sight; left out: as ever
 */
export function offer(cli = "") {
  if (box.isOpen()) box.close(false);                                // another view of it: the form comes alone
  form.open({ back: () => box.close(true), joined, first: true, cli });  // it says its refusals itself
}

/**
 * Follow a push: what stands open is drawn again when the accounts, or the way out of a login, changed.
 * @param {object} state `model/state.State`
 */
export function follow(state) {
  if (!changed("accounts", [state.sources, state.rows.length > 0, listed.drawnFrom()])) return;  // from these alone
  if (!s.view || !box.shows(s.view)) return;                         // closed, or the form, which stands by itself
  if ((s.view === LIST || s.view === ALONE) && s.view !== home()) return show(home());  // one more, or one alone now
  if (s.late && arrived(state, s.id)) {                              // the one added a moment ago is in the state now
    s.late = false;                                                  // asked once, as at any opening of its view
    if (offers(state, "account", s.id)) reads.ask(s.id);             // where its CLI can say who it is
  }
  box.draw();                                                        // the same view
}

/**
 * Whether the pushed state holds an account yet. One that was added a moment ago comes with a push of its own, which
 * can arrive after the answer that names it.
 * @param {object} state `model/state.State`
 * @param {string} id the account
 * @returns {boolean} it is there
 */
function arrived(state, id) {
  return (state.sources || []).some((one) => one.id === id);         // nothing said: none
}

/**
 * An account answered who it is: the list, or its own view, whichever is open, is drawn from it.
 * @param {string} id the account
 */
export function answered(id) {
  if (s.view && (s.view === LIST || s.id === id) && box.shows(s.view)) box.draw();  // the fresh answer in place
}

/**
 * A login ended in the pane, whoever had opened it: the one account is asked again, or the one whose view is open.
 */
export function loginEnded() {
  if (!several(getState())) return offers(getState(), "account") ? reads.ask("") : undefined;  // the icon says it
  if (s.view && s.view !== LIST && box.shows(s.view)) reads.ask(s.id);  // the list's words come with a push,
                                                                     // over any older answer (`js/account_read` `follow`)
}

/**
 * The first view there is now.
 * @returns {object} the list, or the one account's own
 */
function home() {
  return several(getState()) ? LIST : ALONE;                         // nothing to list with one
}

/**
 * Put a view in the open box.
 * @param {object} view as `js/account_box` draws it
 * @param {?string} [at] the stop lit in it
 */
function show(view, at = null) {
  s.view = view;                                                     // followed from now on
  box.show(view, at);                                                // its lines
}

/**
 * A new account in front: nothing asked of it and nothing armed.
 * @param {string} id the account
 */
function quiet(id) {
  acts.front(id, { draw, say: box.say, left: () => { quiet(""); show(home()); } });  // what is left once it is forgotten
  Object.assign(s, { id, shown: false, sign: null, late: false });   // as nobody touched it
}

/**
 * The account's view again, for `js/account_acts`: a form while its name is written, which box and keys are told of.
 * @param {string} [at] the stop the keys go to; left out: where they are
 */
function draw(at) {
  if (!s.view || !box.shows(s.view)) return;                         // left meanwhile
  if (at) box.show(s.view, at); else box.draw();                     // read anew, or its lines alone
}

/**
 * Every account is known now: drawn when that is more, or says more.
 */
function known() {
  if (box.shows(LIST) || (s.view && s.view !== LIST && box.shows(s.view) && !acts.writing())) box.draw();
}

/**
 * An account's own view, in the list's place. Its CLI was asked who it is as the box opened; one that joined since is
 * asked now.
 * @param {object} one of `acts.there`
 * @param {boolean} keys opened by the keys: the first thing to do is lit
 */
function open(one, keys) {
  quiet(one.id);                                                     // nothing asked of it yet
  s.late = !one.problem && !arrived(getState(), one.id);             // added just now: `follow` asks once it is there
  show({ name: one.name, lines: () => own(one.id), said: () => refusal(one.id),  // its lines, at each drawing
    get form() { return acts.writing(); },                           // its name has the keys
    back: (by) => { quiet(""); show(home(), by ? `dots ${one.id}` : null); } }, keys ? "act" : null);  // where it was
  if (!s.late && !one.problem && asks(one) && !reads.asked(one.id)) reads.ask(one.id);  // one bounded check
}

/**
 * The lines of an account's own view: the way back with its name (none where it is the only one), how it is signed in,
 * what can be done about it, with one account the list's last line, and the note. No rule under its first line: it
 * would stand at the height of the line under the open session's bar, and that line would seem to run through the box.
 * @param {string} id the account
 * @returns {HTMLElement[]} the lines, built in this order: so do the keys walk them
 */
function own(id) {
  const alone = s.view === ALONE;                                    // the only view, or one behind the list
  const one = acts.there().find((other) => other.id === id) || { id, name: s.view.name };  // or the next push has it
  const top = alone ? [] : [box.line([icon("chevron-left"), span("tb-menu-words", one.name)],
    (keys) => s.view.back(keys), { tone: "account", name: `${one.name}, back to the accounts` })];  // to what, in words
  const how = s.late ? [s.sign ||= loading.sign()] : standing(one, alone);
  const can = s.late ? [] : acts.writing() ? [named()] : [...(alone ? another(one) : []), ...acts.acts(one).map(
    ({ words, press, says, waits }, i) => box.line(words, press, { at: i ? `act ${i}` : "act", says,
      tone: waits ? "twice" : "" }))];                               // or the field; one pressed once is yellow
  const rule = how.length && can.length ? [box.rule()] : [];         // between what is so and what can be
  const last = alone ? [box.rule(), listed.adder(TO)] : [];
  return [...top, ...how, ...rule, ...can, box.foot(...last, box.hint(s.late ? "" : acts.rest(one), "own"))];
}

/**
 * The first act of the only account: one more beside it.
 * @param {object} one of `acts.there`
 * @returns {HTMLElement[]} its line; none where its CLI holds one account alone
 */
function another(one) {
  if (!acts.holdsMore(one)) return [];
  const says = `One more account of ${one.cli.name}, beside this one.`;
  return [box.line("add another account", (keys) => more(one.of, "another", keys), { at: "another", says })];
}

/**
 * The field for the account's name, on its line.
 * @returns {HTMLElement} the line
 */
function named() {
  const { el, keep, leave } = acts.field(), line = box.text("tb-menu-name");  // the same field at each drawing
  el.classList.add("tb-menu-field");                                 // accounts.css
  line.append(box.stop(el, { run: keep, leave, holds: true, at: "name" }));  // ↵ keeps it, Esc leaves it
  return line;                                                       // placed by `own`
}

/**
 * How an account stands, by its last answer, or by what was pushed of it until its CLI answers.
 * @param {object} one of `acts.there`
 * @param {boolean} alone it is the only one: its state is said here, no line before did
 * @returns {HTMLElement[]} the lines; none where the list, or the note, says it all
 */
function standing(one, alone) {
  const state = getState(), answer = reads.answerOf(one.id), now = acts.standing(one);  // its CLI's last word
  if (one.problem || (one.lacks === "program" && !alone) || !offers(state, "account", one.id)) return [];  // the note
  if (!now) return [s.sign ||= loading.sign()];                      // its first answer is on its way
  if (now === "out") return alone ? [box.head(span("tb-menu-strong orange", "Not signed in"))] : [];
  return now === "in" ? signedIn(answer) : [box.head(span("dim", (answer && answer.shown) || "unknown"))];
}

/**
 * The lines of a signed-in account: the head, and the address's line when there is one.
 * @param {object} answer `method`, `who`
 * @returns {HTMLElement[]} the lines
 */
function signedIn(answer) {
  const said = answer.who || answer.method ? "signed in" : answer.shown;  // `signed in with a token`: it has no name
  const how = answer.plan || answer.method, words = [span("", said), ...(how ? [span("tb-menu-end", how)] : [])];
  if (!answer.who) return [box.head(...words)];                      // no address to show
  const reveal = () => { s.shown = true; box.draw(); };              // until the view goes
  return [box.head(...words), s.shown ? box.address(answer.who)      // asked: the address itself
    : box.line("show the address", reveal, { tone: "dim", at: "address" })];  // not asked: the line that asks
}

/**
 * A refused read's words, said under the view's lines.
 * @param {string} id the account
 * @returns {string} "" when its last answer was one
 */
function refusal(id) {
  const answer = reads.answerOf(id);                                 // what it said last
  return answer ? answer.said : "";                                  // the command named once
}

/**
 * The form added an account: its login opens, where one was asked for and it has none; signed out, or signed in already
 * where a login was asked for, its own view says so; else the box closes on its sessions.
 * @param {object} one the backend's answer: `source`, `name`, `signed_in` (null: not known)
 * @param {boolean} asked one more account of a CLI that was here: the person is about to sign in to it
 */
function joined(one, asked) {
  const view = () => open({ id: one.source, name: one.name }, false);  // where it is said how it stands
  const login = asked && one.signed_in === false;                    // one follows, and says how it ended
  (login ? tell : done)(`${one.name} is added`);                     // heard, or seen too
  if (!asked && one.signed_in !== false) return box.close(true);     // it has the account it had
  if (!login) return view();                                         // signed in already, or to sign in to by hand
  openLogin(one.source).then((said) => { if (said) { view(); box.say(said); } });  // the pane is the login's now
}
