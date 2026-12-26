// What the page says of the session that leads the others (`state.lead`, `model/lead_state`), as plain values: who
// leads, which sessions have an order out, and the words for the control and its menu (`js/lead`), for a row's class,
// its box and a screen reader (`js/row_words`, `js/row_facts`, `js/row_said`). Pure: a state in, words out.

export const ORANGE = "asks_you";                                    // a session with an order out that waits for the person
const OUT = ["typed", "waits", "working", ORANGE];                   // an order's states until its answer
const STANDS = { typed: "working", working: "working", waits: "waits", [ORANGE]: "asks you", answered: "answered",
  read: "answered", not_taken: "not taken", ended: "ended" };        // each in the menu's words

const WAITS = { unsent: "your words there are not sent", keys: "waits for your next prompt there",
  yes: "waits for your yes", first: "waits for your first prompt there", asks: "waits: it asks you something",
  work: "waits until it is done", typing: "waits: you typed there", wakes: "waits: it wakes up",
  record: "waits: its CLI does not say that it is done", untold: "waits: it may be asking you",
  failed: "waits: its last turn failed, go on there", terminal: "waits: its terminal did not open",
  list: "waits: the list could not be read", behind: "waits for the order before it", moving: "waits: it is moving",
  silent: "waits: it does not say what it does", soon: "waits: HAIDES looks again soon",
  stopped: "not taken: you stopped it", no: "not given: you said no" };

/**
 * Who leads now.
 * @param {object} state `model/state.State`
 * @returns {?object} `model/state.LeadState`; null: nobody, or one that the last end of the app stopped
 */
export function leading(state) {
  return state && state.lead && !state.lead.stopped ? state.lead : null;  // no state: before the first push
}

/**
 * Whether the person lets a session lead at all: the one place of the page that asks it.
 * @param {{control: string}} values `state.settings.values`
 * @returns {boolean} one that they pick, or any
 */
export function mayLead(values) {
  return values.control === "on" || values.control === "any";       // `model/control` `may_lead`
}

/**
 * What the person reads once their press has ended a leading: who goes on, and what was dropped.
 * @param {{over: ?{finish: string[], dropped: number}, picked: ?boolean}} result of `lead-off`, `setting`, `lead-on`
 * @returns {string} on one line
 */
export function overWords({ over = { finish: [], dropped: 0 }, picked }) {
  return ["it leads no more", ...leftWords(over), ...(picked ? ["from now on one that you pick"] : [])].join(" · ");
}

/**
 * The same without the end itself.
 * @param {{finish: string[], dropped: number}} over the names of the sessions with an order typed, and how many were not
 * @returns {string[]} no part for nothing
 */
export function leftWords({ finish, dropped }) {
  const names = finish.map((name) => `«${name}»`);                   // up to two by name
  const who = names.length > 2 ? `${names.length} sessions` : names.join(" and ");
  return [...(names.length ? [`${who} ${names.length === 1 ? "finishes its order" : "finish theirs"}`] : []),
    ...(dropped ? [`${dropped} ${dropped === 1 ? "order" : "orders"} dropped`] : [])];
}

/**
 * How a session that was given work stands.
 * @param {string} what `GivenState.state`
 * @returns {string} e.g. `working`
 */
export function stands(what) {
  return STANDS[what] ?? what;                                       // a word this page does not know, as it is
}

/**
 * The class a row has by it: `leads`. That the person is asked something first is told by its dot and its words.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {string} with a space before, or ""
 */
export function leadClass(state, key) {
  const lead = leading(state);
  return lead && lead.session === key ? " leads" : "";
}

/**
 * How many sessions are at work for the one that leads.
 * @param {object} lead `model/state.LeadState`
 * @returns {number} those with an order out
 */
export function atWork(lead) {
  return lead.given.filter((one) => OUT.includes(one.state)).length;
}

/**
 * What the box at a rest of the pointer adds for a session, its small word and what it is.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {{word: string, value: string, leads: ?boolean}} `value` "" when it has nothing to do with it; `leads`: with its sign
 */
export function leadFact(state, key) {
  const { lead } = state, own = Boolean(lead) && lead.session === key;
  if (own && lead.stopped) return { word: "stopped", value: "leading when HAIDES closed" };  // said once (`js/lead`)
  if (own) return { word: "leads", value: `${atWork(lead) || "nobody"} at work`, leads: true };
  const name = ledBy(state, key);
  return { word: "led by", value: name && `«${name}»` };
}

/**
 * The same for a screen reader, in the row's own sentence.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {string} "" when it has nothing to do with it
 */
export function leadSaid(state, key) {
  const lead = leading(state), name = ledBy(state, key);
  if (lead && lead.session === key) return lead.needs ? "leads the others and needs you" : "leads the others";
  return name && `led by ${name}`;
}

/**
 * Who leads a session, while an order of it is out.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {string} the name of the one that leads; "" for none
 */
function ledBy(state, key) {
  const lead = leading(state);
  const given = lead && lead.given.some((one) => one.session === key && OUT.includes(one.state));
  return given ? nameOf(state, lead.session) : "";
}

/**
 * What the person is asked before it goes on: the menu's first line, which says yes. A yes names the question it was
 * given to: another one may be open by the time it arrives, and is not answered by it.
 * @param {object} state `model/state.State`, with somebody leading
 * @returns {?{label: string, said: string, no: string, yes: object}} its words, for the eye and a reader, those of its
 *   no, and what an answer names;
 *   null: nothing is asked
 */
export function asked(state) {
  const { needs } = state.lead;
  if (!needs) return null;
  const its = nameOf(state, needs.session), who = its ? `«${its}»` : "it";
  const label = { account: "work on your other accounts too: allow",  // the first two once, for as long as it leads
    no_prompts: "work in sessions that ask no permission: allow",
    stopped: `you stopped ${who}: may it go on?` }[needs.kind];
  const said = needs.kind === "stopped" ? `${label} press for yes` : `${label}, for as long as this session leads`;
  const no = needs.kind === "stopped" ? "no, it stays stopped" : "no, it may not";
  return { label, said, no, yes: { session: needs.session, kind: needs.kind } };  // the one shown
}

/**
 * What an order waits for, or why it was not given (`usecases/lead_waits`).
 * @param {string} why `GivenState.why`, `LeadState.held`
 * @returns {string} "" for none: how it stands says it
 */
export function theirs(why) {
  return WAITS[why] ?? "";                                           // a word this page does not know: «waits» alone
}

/**
 * A session's name as the list has it.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {string} "" for one that is not listed
 */
export function nameOf(state, key) {
  const row = state.rows.find((one) => one.key === key);
  return row ? row.name : "";
}
