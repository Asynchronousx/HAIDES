// The pane's keys while something stands over its terminal, so that they come back to whom they belong.
// A loader (`LOADERS`: «Attaching…», «Bringing it here…», «Waking it…») goes by itself. While it stands a field in the
// pane's card has the keys, for the session (`js/type_ahead`: nothing acts on the list), and once the loader goes the
// terminal has them, and what was typed. Not where that could answer a question nobody has read (`asks`): a session that
// needs its person, one that has never had a turn, whatever is no session's terminal; it is dropped whole then, and said.
// What was typed is gone too once another session comes in front, the person does something else, or the pane waits for
// them; a session at rest between two processes keeps it for a few seconds. So it is for a session the person opened
// (`open`) or started, and for the one whose terminal had the keys when its own loader came. For any other session, one a
// script selected say, and under a card that waits for the person, they go to the list. A session that rests for a
// moment between two processes has such a card: the keys come back with its next loader.
// A file that takes the pane's place (a narrow window, the file alone) hides the terminal, or the shell, that had the
// keys: `js/layout` gives them to the list and says so here (`covered`), and the file pane's × gives them back.
// A press that brings the session's terminal in front, from a subagent or another tab, gives it the keys (`toFront`), as
// one on its row does.
// Whatever the person does in between ends it: a press or a key anywhere else leaves the keys where that put them. Two
// kinds of key put them nowhere, and they still come, unless someone else has them by then: one typed while nobody has
// them (a session chosen in the switcher, its pane not there yet), and one the key map holds back, typed before the page
// has drawn the session that was opened (`js/keys`, `awaits`: it was meant for that one, and too early).
// The keys come to the pane from elsewhere through `ade:focus`, as every module asks them (a rename keeps them by
// holding it, `js/edit`); between the loader and the terminal they move here. Nothing is sent, nothing decided of a row.
import { isDrawn } from "./api.js";                                  // whether what a command did is on the page
import { where } from "./keys_here.js";                              // where the list's keys work
import * as typeAhead from "./type_ahead.js";                        // what is typed before the terminal is there

export const LOADERS = new Set(["attaching", "bringing", "waking"]);  // the cards that go by themselves (`model/pane`)
const OPEN_MS = 5000;                                                // once its command answered, an opened session is in
                                                                     // the pane by then, or its keys stay where they are
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock"]);  // no key by itself
const RESTS = new Set(["asleep", "not_open"]);                        // the cards between two processes
const s = { term: null, card: null, toWidget: null, state: null,     // the regions; the widget's focus; the last push
  shown: null, owed: null, asked: null, behind: null, front: null,  // what the pane showed then; the session whose
                                                                     // keys the list has meanwhile; the one just opened;
                                                                     // who had them before a file took the pane's place;
                                                                     // the one a press brings in front again
  anew: null, keeps: 0, held: null };                                // the row that had not begun as it was opened; until
                                                                     // when a session at rest keeps what was typed; the
                                                                     // open the key map waits for (`awaits`)

/**
 * Follow what the person does, once: any key or press but one on the loader ends what is owed.
 * @param {HTMLElement} el `#session-tab`, which holds the terminal and the pane's card
 * @param {function(): void} toWidget give the terminal the keys (`js/terminal`)
 * @param {function(string): string} types types a text into it, "" or why not (`js/terminal`)
 */
export function mount(el, toWidget, types) {
  s.term = el.querySelector("#term");                                // the widget's region
  s.card = el.querySelector(".pane-card");                           // `js/card`'s, built before
  s.toWidget = toWidget;                                             // where the keys go once the loader went
  typeAhead.build(s.card, types);                                    // the field that has them until then
  s.card.addEventListener("focus", () => focus());                   // a press on the loader: the field's again
  for (const kind of ["keydown", "pointerdown"]) window.addEventListener(kind, acted, true);  // whatever takes it
  document.addEventListener("focusin", moved);                       // the reserved chord, a script
}

/**
 * The keys went elsewhere while a loader had them: what was typed there is for nobody any more, and is not seen.
 * @param {FocusEvent} event what has them now
 */
function moved(event) {
  const pane = s.term.contains(event.target) || s.card.contains(event.target);  // its terminal, or the field itself
  if (!pane && s.state && loading(s.state.terminal) && !awaited()) typeAhead.empty();
}

/**
 * The person did something: nothing is owed any more. A modifier alone is no key; what is pressed or typed on the
 * loader is the session's; reading the file that stands in the pane's place moves no keys; what is typed while nobody
 * has them, or too early for a session, does not either (`still`).
 * @param {Event} event a key or a press
 */
function acted(event) {
  const at = event.target instanceof Element ? event.target : document.body;  // where
  if (event.type === "pointerdown") s.front = null;                  // this press says where they go
  if (MODIFIERS.has(event.key) || s.card.contains(at)) return;       // nothing done elsewhere
  if (event.type === "keydown" && (at === document.body || early())) {  // nobody's key, or one held back
    for (const one of [s.owed, s.asked]) if (one) one.from = at;     // owed as long as they stay there, or nobody's
  } else { s.owed = s.asked = null; typeAhead.empty(); }             // the keys are where that put them
  if (event.type === "keydown" || at.closest("#sessions")) s.behind = null;  // the list used
}

/**
 * Whether what is typed now is held back for the session just opened: where the list's keys work, until it is drawn.
 * @returns {boolean} meant for that session, and too early
 */
function early() {
  return s.asked !== null && s.asked === s.held && awaits() && where() === "list";  // nothing else done since
}

/**
 * Whether the key map holds every key back (`js/keys`): a row was opened from the list, and the page has not drawn yet
 * what that did. The answer alone does not say so: the push may come after it, and until it is drawn the list's keys act
 * on the session that was selected before (`s` stops one).
 * @returns {boolean} true until then, or for `OPEN_MS` after the answer; false once it was refused
 */
export function awaits() {
  const one = s.held;                                                // the last one opened there
  return one !== null && Date.now() <= one.until && !(one.answer && isDrawn(one.answer));
}

/**
 * Draw the pushed state; called at every push, once the card is drawn. It moves the keys, never what is shown. The
 * browser takes them from what a draw hides, a loader that went say, while the draw still runs: so whoever had them as
 * it began counts, unless someone else has them by now.
 * @param {object} state `model/state.State`
 * @param {?Element} [was] what had them as this draw began
 */
export function render(state, was = null) {
  const pane = state.terminal, here = document.activeElement;        // what is shown; where the keys are
  const at = here === document.body && was ? was : here;             // or were, until this draw hid it
  const typing = s.term.contains(at), had = typing || at === s.card || typeAhead.has(at);  // in the terminal; or under
                                                                     // its loader
  const now = shownBy(state);                                        // what it shows
  const whose = had ? s.shown : still(s.owed);                       // the session whose keys they are
  const opened = still(s.asked) && Date.now() <= s.asked.until && same(s.asked, now);  // the one just opened
  Object.assign(s, { state, shown: now });                           // for `focus`, and for the next push
  if (rowOf(now.key)?.unbegun) s.anew = now.key;                     // until its terminal has the keys
  if (loading(pane)) s.card.tabIndex = -1; else s.card.removeAttribute("tabindex");  // it takes the keys only then
  typeAhead.show(loading(pane));                                     // its words are kept until they are typed, or let go
  uncovers(state);                                                   // a file closed by its ×
  if (takes(state) && (opened || same(whose, now))) give(had, typing);  // the pane's
  else if (had && pane.card) leave(at, whose, now);                  // a card that waits, another session's loader
  if (!typeAhead.has(document.activeElement) && !awaited()) typeAhead.empty();  // for nobody any more
  inFront();                                                         // brought back by a press
}

/**
 * Whether what was typed still waits for its session, with the keys elsewhere: one just opened, or one at rest.
 * @returns {boolean} it does
 */
function awaited() {
  const until = still(s.asked) ? s.asked.until : still(s.owed) ? s.keeps : 0;  // for so long
  return Date.now() <= until;
}

/**
 * A row as listed now.
 * @param {?string} key its key
 * @returns {object|undefined} `model/state.RowState`
 */
function rowOf(key) {
  return s.state?.rows.find((r) => r.key === key);                   // by its key alone
}

/**
 * Whether the program in the pane may ask something that nobody has read, so that a line typed before would answer it: a
 * session that needs its person or has never had a turn, or no listed session's terminal (a start, a sign-in, a view).
 * @returns {boolean} nothing is typed into it
 */
function asks() {
  const pane = s.state.terminal, row = rowOf(pane.session);          // whose terminal it is
  return pane.kind !== "attach" || !row || row.orange || Boolean(row.unbegun) || row.key === s.anew;
}

/**
 * Whether the pane has something the keys can go to: its loader while that is in front, or its terminal.
 * @param {object} state `model/state.State`
 * @returns {boolean} it has
 */
function takes(state) {
  const pane = state.terminal;                                       // what it shows
  return loading(pane) ? state.view.tab === "session" : !pane.card && pane.kind !== null;
}

/**
 * What is owed, if it still is: after a key that put the keys nowhere, only while they are where it was typed, or nobody
 * has them.
 * @param {?object} one `s.owed` or `s.asked`
 * @returns {?object} it, or null
 */
function still(one) {
  return one && (!one.from || [one.from, document.body].includes(document.activeElement)) ? one : null;
}

/**
 * What the pane shows, as far as its keys go: the session's row (a start or a view names none: the selected one it
 * stands over) and its conversation, which stays when the row's key changes; while a start runs, the rows there were
 * before it.
 * @param {object} state `model/state.State`
 * @returns {{key: ?string, talk: ?string, before: ?Set<string>}} no session: none of the three
 */
function shownBy(state) {
  const key = state.terminal.session || state.view.selected;         // whose it is
  const row = state.rows.find((r) => r.key === key), last = s.shown;  // as listed; what the pane showed before
  const talk = row ? talkOf(row) : last && last.key === key ? last.talk : null;  // gone from the list: as it was
  const before = last && last.before;                                // the rows as the start in the pane began
  return { key, talk, before: state.terminal.kind === "launch" ? before || new Set(state.rows.map((r) => r.key)) : null };
}

/**
 * A row's conversation, whatever its key: its CLI and account, and its id there.
 * @param {object} row `model/state.RowState`
 * @returns {?string} null for one that names none
 */
function talkOf(row) {
  return row.session_id ? `${row.source || ""} ${row.session_id}` : null;  // no id has a space
}

/**
 * Whether the pane shows the session `from` was: the same row, the same conversation under a new key, or the one the
 * start in the pane has made.
 * @param {?{key: ?string, talk: ?string, before: ?Set<string>}} from what the pane showed (`shownBy`), or none
 * @param {{key: ?string, talk: ?string}} now what it shows
 * @returns {boolean} the same one
 */
function same(from, now) {
  if (!from || !now.key) return false;                               // nothing owed, or no session
  if (from.before && !from.before.has(now.key)) return true;         // a row that was not there: the start's
  return now.key === from.key || Boolean(now.talk && now.talk === from.talk);  // the row, or the conversation
}

/**
 * True for a pane whose card goes by itself.
 * @param {object} pane `state.terminal`
 * @returns {boolean} a loader
 */
function loading(pane) {
  return Boolean(pane.card) && LOADERS.has(pane.card.kind);          // one of the three
}

/**
 * The pane has its session's keys: its loader, else its terminal. From elsewhere they are asked as every module asks.
 * @param {boolean} had the pane had them already
 * @param {boolean} typing its terminal did
 */
function give(had, typing) {
  s.asked = s.owed = null;                                           // given
  if (!had) document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // `js/main` routes it
  else if (loading(s.state.terminal)) focus();                       // from the terminal under its loader
  else if (!typing) { s.toWidget(); land(); }                        // from the loader to the terminal
}

/**
 * The terminal in the pane has the keys, or gets them in this same turn: what was typed for its session goes into it.
 */
function land() {
  if (!s.state || s.state.terminal.card || (s.asked && !same(s.asked, s.shown))) return;  // no terminal, or another's
  typeAhead.land(asks());
  s.anew = null;                                                     // what it asks from here on is read
}

/**
 * The pane shows nothing the keys may go to: no key reaches it from here on, and the list has them. The session they
 * were of has them again once it is back, a session between two processes say, if the person did nothing until then.
 * @param {HTMLElement} at what has the focus, in the pane
 * @param {?object} whose that session, as `shownBy` said it
 * @param {object} now what the pane shows
 */
function leave(at, whose, now) {
  const rests = same(whose, now) && RESTS.has(s.state.terminal.card.kind);  // between two processes, it may be
  s.keeps = rests ? Date.now() + OPEN_MS : 0;                        // what was typed stays that long, or not at all
  s.owed = whose;                                                    // its keys
  at.blur();                                                         // out of the pane
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the list takes them
}

/**
 * The person opens the row `key`: once the pane shows its loader or its terminal the keys are there; when it shows
 * anything else they stay where they are.
 * @param {string} key the row's key
 * @param {Promise<{ok: boolean}>} [answered] the command that opens it (left out: it was granted)
 * @param {boolean} [held] the key map holds every key back until that is drawn (`awaits`)
 */
export function open(key, answered = Promise.resolve({ ok: true }), held = false) {
  const state = s.state, row = state && state.rows.find((r) => r.key === key);  // as listed now
  const mine = { key, talk: row ? talkOf(row) : null, until: Infinity, answer: null };
  s.asked = mine;                                                    // in place of one asked before
  if (held) s.held = mine;                                           // whatever else is done meanwhile
  s.anew = row && row.unbegun ? key : null;                          // it asks again what it asked before
  typeAhead.empty();                                                 // what is typed from here on is for this one
  answered.then((answer) => {
    mine.answer = answer;                                            // it names what is to be drawn
    mine.until = answer.ok ? Date.now() + OPEN_MS : 0;               // for so long; refused: never
    if (!answer.ok && s.asked === mine) typeAhead.empty();           // nor what was typed for it
  });
  if (state && same(mine, s.shown)) render(state);                   // the pane shows it already
}

/**
 * The keys asked for the pane (`ade:focus`): its loader's field takes them while one stands.
 * @returns {boolean} whether one does; if not, the terminal is asked
 */
export function focus() {
  if (!s.state || !loading(s.state.terminal)) { land(); return false; }  // the terminal's
  typeAhead.focus();                                                 // until it goes
  return true;                                                       // taken
}

/**
 * A press brings the session's own terminal in front again, from a subagent or another tab: the keys are the
 * terminal's as soon as it is drawn, as after a press on the session's row. The next letter typed is meant for what
 * stands there, and in the list `s` stops the session.
 * @param {Promise<{ok: boolean}>} answered the command that brings it
 */
export function toFront(answered) {
  const mine = { key: s.state && s.state.view.selected };            // whose terminal; none: a view's
  s.front = mine;                                                    // until something else is pressed
  answered.then((answer) => {
    if (s.front !== mine) return;                                    // the person went on
    if (answer.ok) { mine.granted = true; inFront(); } else s.front = null;  // drawn already, or at the next push
  });
}

/**
 * The keys to what a press brought in front, once it stands there and can take them; not from a field that somebody
 * types in by now (a double press on the session's name renames it).
 */
function inFront() {
  if (!s.front || !s.front.granted || !s.state) return;              // nobody asked, or not answered yet
  const { view } = s.state, mine = view.selected === s.front.key;    // else another one was chosen meanwhile
  if (mine && (view.tab !== "session" || view.subagent)) return;     // not drawn yet
  s.front = null;                                                    // once
  if (mine && takes(s.state)) queueMicrotask(() => {                 // after this draw
    if (where() !== "list" || document.activeElement instanceof HTMLInputElement) return;  // somebody has them
    document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // `js/main` routes it
  });
}

/**
 * Whether a loader has the keys now: what is typed is kept there (`js/type_ahead`), and runs nothing (`js/keys`).
 * @returns {boolean} it does
 */
export function holds() {
  return typeAhead.has(document.activeElement);                      // it can have them only as a loader
}

/**
 * A file takes the pane's place while it, or a shell, has the keys: whose they are.
 * @param {string} whose `terminal` or `shell`, as `ade:focus` names them
 */
export function covered(whose) {
  s.behind = { whose, closing: false };                              // until the × or something the person does
}

/**
 * The file pane's × was pressed: who had the keys has them again once the file is gone.
 */
export function uncover() {
  if (s.behind) s.behind.closing = true;                             // at the push that closes it
}

/**
 * The file that took the pane's place is gone by its ×, and the person did nothing in between: the keys go back.
 * @param {object} state `model/state.State`
 */
function uncovers(state) {
  if (!s.behind || state.view.file !== null) return;                 // nobody's, or a file is still there
  const { whose, closing } = s.behind;                               // who had them; by the ×, or by a script
  s.behind = null;                                                   // once
  if (closing) document.dispatchEvent(new CustomEvent("ade:focus", { detail: whose }));  // back
}
