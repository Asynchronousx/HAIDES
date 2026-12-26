// «Let this session lead the others»: the sign right before help, in the line over the session and in the top bar
// while the session is alone (`js/layout`, `js/topbar`: one built for each, all drawn here), and the menu under it.
// It is there over every session whose CLI can lead (`leads`, asked of the source), and never in a session's own window.
// While the person's setting `control` is off (`js/settings_control`) a press opens a menu that says what leading means
// and turns it on by two presses (`js/lead_first`). With it on, or with any session allowed, at rest a press lets the session lead (`lead-on`); the
// first words then stand in its input, not sent (`begins`). While another one leads, the first press
// says that the lead moves here and the second does it (`js/twice`): the one before does no more. While it leads the
// sign is lit, its eyes red (js/lead_sign), and a press opens the menu: what is
// asked, each session it gave work to and how it stands (a press goes there), the first words once more,
// how many orders it gave, and the end. The menu follows every push and goes with the
// leading. The words are `js/lead_words`'; what may be done, and why not, is the backend's.
// The key map has no key for it; one bound to `lead-on` does what a press does (`js/keys`).
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { put } from "./input_text.js";                               // the first words, in the session's own input
import { aloud } from "./aloud.js";                                  // the words, heard
import { works } from "./hide_words.js";                             // whether it has something to do already
import { done, news, refused, say, unsay } from "./keymenu.js";            // a refusal; what a first press says
import { OFFER, entries as means, forget } from "./lead_first.js";  // while it is not allowed yet
import { ORANGE, asked, atWork, leading, leftWords, mayLead, nameOf, overWords, stands, theirs } from "./lead_words.js";  // who leads, in words
import { leadSign, light } from "./lead_sign.js";                    // the drawing; its eyes lit
import { control, icon, span } from "./look.js";                     // the look's small builders
import { LOADERS } from "./pane_keys.js";                            // the cards of a terminal that is on its way
import { viewOf } from "./pane_views.js";                            // a view in the pane is nobody's session
import * as popup from "./popup_menu.js";                            // the menu itself
import { offers, selectedSource } from "./sources.js";               // what the session's CLI can do
import { getState } from "./store.js";                               // the last push
import * as twice from "./twice.js";                                 // a first press that waits for its second

export const COMMAND = "lead-on";                                    // what a key of the key map can be bound to
const MOVES = "again: moves the lead here";                   // what a first press says while another one leads
const FIRST = "lead";                                                // the first press, held by `js/twice`
const ATTACH_MS = 3000;                                              // a terminal not yet on its way has as long
const LEADS = "it leads: say what you want done, then ↵";            // the words stand in its input
const AGAIN = "Tell it again that it leads";                         // the same words once more
const NONE_YET = "no order yet";                                    // in the place of their number
const s = { all: [], open: null, first: null, drawn: "", pick: () => {} };  // the controls; the one whose menu is open;
                                                                     // the session it would let lead, while it asks

/**
 * Take what goes to a session, and follow a first press.
 * @param {function(string): void} pick a session row's press (`js/keys`' `openRow`)
 */
export function mount(pick) {
  s.pick = pick;
  document.addEventListener("ade:twice", () => { if (getState()) draw(getState()); });  // pressed once, or given up
}

/**
 * A new control (each place builds its own), not drawn until a push has a session that can lead.
 * @returns {HTMLElement} the control, placed by the caller
 */
export function leadControl() {
  const el = control(leadSign(false), OFFER, () => press(el, false));
  el.classList.add("lead-ctl");                                      // named for the sheets and the checks
  el.hidden = true;
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  s.all.push(el);
  return el;
}

/**
 * Draw the pushed state; called at every push. An open menu follows it, and goes when its session leads no more.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  draw(state);
  if (!s.open) return;
  if (s.first) return may(state) || state.view.selected !== s.first || viewOf(state) ? popup.close() : undefined;
  if (!leads(state)) return popup.close();                           // it ended, or another session is in front
  const now = JSON.stringify(seen(state));
  if (now !== s.drawn) { s.drawn = now; popup.redraw(entries(state)); }  // in place, the lit line kept
}

/**
 * What a press on the sign does, or the key bound to it, for the session in front.
 * @param {?HTMLElement} [el] the control pressed; left out: the one that is seen
 * @param {boolean} [keyboard] by a key: the menu's first line lit
 */
export function press(el = s.all.find((one) => one.getClientRects().length), keyboard = true) {
  const state = getState(), { selected } = state.view;
  if (leads(state)) return el ? open(el, keyboard) : undefined;      // no control in sight: nowhere to open it
  if (!may(state) && el) return first(el, keyboard, selected);       // not allowed yet: what it means
  const held = twice.pressed();
  if (leading(state) && !(held && held.value === FIRST && held.row === selected)) {  // the lead moves: asked twice
    twice.arm(FIRST, selected);
    return say(MOVES);
  }
  twice.cancel();
  unsay(MOVES);
  sendCommand("lead-on", { session: selected })
    .then((answer) => answer.ok ? begins(selected, answer.result.over) : say(refused("lead-on", answer.error)));
}

/**
 * The session leads by a press in this window: the first words go into its input, for the person to end and to send.
 * Where nothing can be typed now the reason is said; it leads all the same, and the menu writes them later.
 * @param {string} session its row's key
 * @param {?object} [over] what the one that led before leaves (`js/lead_words`); left out: nobody did
 */
export async function begins(session, over) {
  await attached(session);
  const left = over ? leftWords(over).join(" · ") : "";
  if (!await put("lead-words", sendCommand("lead-words", { session }))) return;  // refused: said
  if (left) say(`${LEADS} · the one before: ${left}`); else done(LEADS);  // why that one was not told; else all is well
}

/**
 * The session's terminal there, for one that came in front just before the press, or has only just started: as long as
 * a loader stands over it, which goes by itself in time. Not there then, the refusal says so.
 * @param {string} session its row's key
 */
async function attached(session) {
  for (const end = Date.now() + ATTACH_MS; ; await new Promise((done) => setTimeout(done, 50))) {
    const { terminal, view } = getState(), { card } = terminal;
    if (view.selected !== session || terminal.session === session && terminal.alive && !card) return;
    if (Date.now() >= end && !(card && LOADERS.has(card.kind))) return;
  }
}

/**
 * Whether a first press waits for its second: the key that made it is not another key (`js/keys`).
 * @param {{value: string}} held the pending press
 * @returns {boolean} it is this one
 */
export function waits(held) {
  return held.value === FIRST;
}

/**
 * The box of a session was read: that it stopped leading when the app closed is said no more.
 * @param {string} key its row's key
 */
export function told(key) {
  const { lead } = getState();
  if (lead && lead.stopped && lead.session === key) sendCommand("lead-off");  // refused: gone already
}

/**
 * Whether the person lets one session lead at all.
 * @param {object} state `model/state.State`
 * @returns {boolean} one that they pick, or any
 */
function may(state) {
  return mayLead(state.settings.values);
}

/**
 * Whether the session in front leads.
 * @param {object} state `model/state.State`
 * @returns {boolean} it does
 */
function leads(state) {
  const lead = leading(state);
  return Boolean(lead) && lead.session === state.view.selected && !viewOf(state);
}

/**
 * Every control as the push has it: there or not, its colour, its words.
 * @param {object} state `model/state.State`
 */
function draw(state) {
  const { selected } = state.view, on = leads(state), needs = on ? asked(state) : null;
  const menu = on || !may(state);                                    // what a press opens
  const can = Boolean(selected) && !viewOf(state) && offers(state, "leads", selectedSource(state));
  const held = twice.pressed(), again = held && held.value === FIRST && held.row === selected;
  const words = needs ? needs.label : on ? `leads · ${atWork(state.lead) || "nobody"} at work` : again ? MOVES : OFFER;
  for (const el of s.all) {
    el.hidden = !can;
    light(el.querySelector(".icon"), on);                            // the accent, red eyes: at rest too
    el.classList.toggle("on", on);                                   // for the checks
    if (el.title !== words) el.title = words;
    write(el, { "aria-label": aloud(words), "aria-haspopup": menu ? "menu" : null,
      "aria-expanded": menu ? el === s.open : null });
  }
}

/**
 * Open the menu under a control, its right edge on the end of the control's line.
 * @param {HTMLElement} el the control
 * @param {boolean} keyboard its first line lit
 */
function open(el, keyboard) {
  popup.open(entries(getState()), under(el), { keyboard, right: true, kind: "lead",
    name: `Led by ${nameOf(getState(), getState().lead.session)}`, onClose: () => mark(null) });
  s.drawn = JSON.stringify(seen(getState()));
  mark(el);
}

/**
 * Open the menu that says what leading means, before anybody may lead, at the same place.
 * @param {HTMLElement} el the control
 * @param {boolean} keyboard its line lit
 * @param {string} session the row's key of the session in front
 */
function first(el, keyboard, session) {
  const at = { close: popup.close, begins, refused: (name, error) => say(refused(name, error)) };
  popup.open(means(session, at), under(el), { keyboard, right: true, kind: "lead means", name: OFFER,
    onClose: () => { forget(); s.first = null; mark(null); } });
  s.first = session;                                                 // after: the menu before it is closed by the opening
  mark(el);
}

/**
 * Where a menu stands: its right edge on the end of the control's line, a step under it.
 * @param {HTMLElement} el the control
 * @returns {{x: number, y: number}} its top-right corner
 */
function under(el) {
  const box = el.getBoundingClientRect(), end = el.parentElement.lastElementChild.getBoundingClientRect();
  return { x: end.right, y: box.bottom + (parseFloat(getComputedStyle(el).getPropertyValue("--s8")) || 0) };  // at the zoom
}

/**
 * The menu open under a control, or closed, told a reader.
 * @param {?HTMLElement} el the control; null: closed
 */
function mark(el) {
  s.open = el;
  draw(getState());
}

/**
 * What the menu draws, as plain values: a push that changes none of it draws nothing.
 * @param {object} state `model/state.State`
 * @returns {Array} the question, the orders given or that there is none, each session's name and how it stands
 */
function seen(state) {
  const { given, orders, held, unheard } = state.lead;
  return [asked(state), orders || noneYet(state), held, unheard,
    given.map((one) => [one.session, nameOf(state, one.session), stands(one.state), one.why])];
}

/**
 * The menu's lines (`js/popup_menu`): what is asked, the sessions, then how many orders it gave, and the end.
 * @param {object} state `model/state.State`, with the session in front leading
 * @returns {Array<?object>} its entries; null: a rule
 */
function entries(state) {
  const { given, orders, held, unheard } = state.lead, needs = asked(state);
  const listed = given.filter((one) => nameOf(state, one.session)).map((one) => session(state, one));  // the listed ones
  const yes = () => answered("lead-yes", sendCommand("lead-yes", needs.yes));
  const no = () => answered("lead-no", sendCommand("lead-no", needs.yes));  // what waited for it is dropped
  return [
    ...(needs ? [{ id: "asked", label: needs.label, said: needs.said, cls: "asks", run: yes },
      { id: "no", label: needs.no, run: no }] : []),
    ...(unheard ? [{ label: `it has not heard that ${unheard}: open it`, plain: true }] : []),
    ...listed,
    { id: "say", label: AGAIN, run: () => begins(state.lead.session) },  // it forgot: a /clear, a long conversation
    null,
    ...(theirs(held) ? [{ label: `an answer for it is here: ${theirs(held)}`, plain: true }] : []),
    { label: orders ? `${orders} ${orders === 1 ? "order" : "orders"} given` : noneYet(state), plain: true },
    { id: "stop", label: "Stop leading", run: stop },
  ];
}

/**
 * Before the first order: that there is none, and what the person does now. The second is left out once it is done: the
 * session that leads is at work on what it was told, or a question of its first order is open.
 * @param {object} state `model/state.State`, with somebody leading
 * @returns {string} the menu's words
 */
function noneYet(state) {
  const own = state.rows.find((one) => one.key === state.lead.session);  // the row of the one that leads
  return asked(state) || own && works(own) ? NONE_YET : `${NONE_YET}: tell it what you want done`;
}

/**
 * «Stop leading»: over at once; what goes on and what was dropped is said.
 */
function stop() {
  sendCommand("lead-off").then((answer) => answer.ok ? news(overWords(answer.result)) : say(refused("lead-off", answer.error)));
}

/**
 * The line of a session that was given work: its name, how it stands at the right; a press goes there.
 * @param {object} state `model/state.State`
 * @param {{session: string, state: string}} one `model/state.GivenState`
 * @returns {object} an entry of `js/popup_menu`
 */
function session(state, one) {
  const name = nameOf(state, one.session), how = theirs(one.why) || stands(one.state);
  return { id: `to ${one.session}`, label: name, said: `${name}, ${how}`,
    end: span(one.state === ORANGE ? "lead-state orange" : "lead-state", how), run: () => s.pick(one.session) };
}

/**
 * A command was sent; a refusal is said as every refusal is.
 * @param {string} name the command
 * @param {Promise<{ok: boolean, error: ?string}>} sent its answer to come
 */
function answered(name, sent) {
  sent.then((answer) => { if (!answer.ok) say(refused(name, answer.error)); });
}
