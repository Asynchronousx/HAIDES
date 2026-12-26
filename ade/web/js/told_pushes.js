// What a push changes by itself, told a screen reader (`js/told`): what a person who looks at the page sees happen
// with no key of theirs. How many sessions the filter shows, once typing rests; a part of the page whose sign of
// loading was drawn and went; the session in front whose terminal a press asked for and is there, another card in its
// place, a note over it (its attach ended, say); a list that could not be read. Nothing is told of a page that loads,
// nor of another session that comes in front: its row says it. It draws nothing and runs after every module drew the
// push (`js/main`).
import { waiting } from "./loading.js";                              // a part whose first read is under way
import { LOADERS } from "./pane_keys.js";                            // the cards of a pane that is on its way
import { getState, subscribe } from "./store.js";                    // every pushed state
import { tell } from "./told.js";                                    // the one line

const RESTS_MS = 600;                                                // typing rests: the count is told
const SIGN_MS = 300;                                                 // a sign is painted after this (loading.css)
const STANDS_MS = 500;                                               // a note is told once it has stood this long
const PARTS = { files: ["files", "Files"], diff: ["diff-tab", "Diff"] };  // each its region and its name
const MOVES = ["bringing", "waking"];                                // a wait that may end under another key
const reads = new Map();                                             // part → {session, at}: its read, as it began
let last = null;                                                     // the last push, as `follow` reads one
let resting = null;                                                  // the timer of the filter's count
let standing = null;                                                 // the timer of the pane's note

/**
 * Follow every push, once every module of the page is mounted.
 */
export function mount() {
  subscribe(follow);                                                 // after they drew it
}

/**
 * One push: what it changed by itself, told; the first one is a page that loads.
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const { terminal } = state;                                        // the pane, and whose it is
  const now = { session: state.view.selected, at: performance.now(), whose: terminal.session,  // in front, and when
    card: terminal.card ? terminal.card.kind : "", note: noteOf(terminal), pressed: false,  // what the pane shows
    asked: asked(state.view), problem: state.rows_problem ? state.rows_problem.message : "" };  // the filter, the list
  loads(state, now);                                                 // a part's read
  if (last) {                                                        // there is one to compare with
    pane(state, now);                                                // what became of the pane
    if (now.asked && now.asked !== last.asked) found();              // another question of the filter
    if (now.problem && now.problem !== last.problem) tell(now.problem);  // the list could not be read
  }
  last = now;                                                        // for the next one
}

/**
 * What narrows the list, the filter and the accounts left out, as one text.
 * @param {object} view `state.view`
 * @returns {string} "" while nothing does
 */
function asked(view) {
  const { filter, only_folder: folder, only_working: active, only_leading: led, hidden_sources: out } = view;  // words, or a choice
  const some = filter || folder || active || led || out.length;             // any of them; all but the last only in its line
  return some ? JSON.stringify([filter, folder, active, led, out]) : "";  // what it is
}

/**
 * How many sessions the filter shows, told once typing rests, as the backend counts them then.
 */
function found() {
  clearTimeout(resting);                                             // the last question counts
  resting = setTimeout(() => {                                       // it rests
    const state = getState(), hidden = state.search.hidden.length;   // the answer now
    if (!asked(state.view)) return;                                  // closed meanwhile: the whole list again
    tell(`${state.search.count} sessions shown${hidden ? `, ${hidden} in the history` : ""}`);  // `5 of 12`
  }, RESTS_MS);
}

/**
 * A part whose sign of loading was painted and went, for the same session and while the part is seen: it is there, or
 * why it is not, in the part's own words.
 * @param {object} state `model/state.State`
 * @param {{session: ?string, at: number}} now this push
 */
function loads(state, now) {
  for (const [name, [id, word]] of Object.entries(PARTS)) {          // each part
    const read = reads.get(name), under = waiting(state, name);      // as it began; still under way
    if (under && !(read && read.session === now.session)) {          // it began
      reads.set(name, { session: now.session, at: now.at });         // for whom, and when
    }
    if (under || !read) continue;                                    // nothing ended
    reads.delete(name);                                              // it ended
    const region = document.getElementById(id), seen = region.getClientRects().length > 0;  // drawn now
    if (read.session !== now.session || now.at - read.at < SIGN_MS || !seen) continue;  // never painted, or unseen
    if (state.view.collapsed.includes(name)) continue;               // folded away
    const failed = [...region.querySelectorAll(".problem")].map((el) => el.textContent).filter(Boolean);  // its words
    tell(failed.length ? failed.join(". ") : `${word} loaded`);      // why not, or there
  }
}

/**
 * The pane: the terminal a press asked for, there at last; another card of the same session, which came by itself; a
 * note over the terminal. The card a session has when an arrow reaches it is not told: its row says as much.
 * @param {object} state `model/state.State`
 * @param {{whose: ?string, card: string, note: string, pressed: boolean}} now this push; `pressed` is written
 */
function pane(state, now) {
  const same = now.whose === last.whose, waits = LOADERS.has(now.card);  // the session it was; on its way
  const began = same && !LOADERS.has(last.card) && (last.card || last.note);  // one that began at its card, or note
  const goes = same ? last.pressed : MOVES.includes(last.card);      // one that goes on, under its new key too
  now.pressed = waits && Boolean(began || goes);                     // a press asked for it: an arrow finds no card
  if (now.note && !(same && now.note === last.note)) stands(now.note);  // it came
  if (waits || (same && now.card === last.card)) return;             // the press shows it, or nothing changed
  const { card } = state.terminal, row = state.rows.find((r) => r.key === now.whose);  // what it shows; whose it is
  if (card && same) return tell([card.title, card.lines.join(" ")].filter(Boolean).join(". "));  // it failed, or ended
  if (!card && last.pressed && row) tell(`${row.name} is open`);     // there
}

/**
 * A note told once it has stood for a moment: where not the attach alone but the session itself ended, a card takes its
 * place at once, and says what can be done now.
 * @param {string} note its words
 */
function stands(note) {
  clearTimeout(standing);                                            // the last one counts
  standing = setTimeout(() => { if (noteOf(getState().terminal) === note) tell(note); }, STANDS_MS);  // still there
}

/**
 * The note drawn over a terminal (`js/terminal`): that its attach ended, that it is attached elsewhere too, how a login
 * is left. The agent view's is its row's own name.
 * @param {object} terminal `state.terminal`
 * @returns {string} its words; "" for none, or none seen
 */
function noteOf(terminal) {
  return terminal.card || terminal.kind === "agents" ? "" : terminal.note || "";  // as drawn
}
