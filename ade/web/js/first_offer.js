// The first start's one offer: «3 sessions run outside HAIDES», «add them», «not now». One line in two places, never in
// both: on the start card, under its actions, while no list is drawn, as at a first start (`place`, `js/card_empty`),
// else in the left bar where a CLI's own trouble is said (`js/sessions`, the same look). Whether there is one, how many
// and every word are the backend's (`state.first_offer`); a trouble of the list has the place first. A press sends
// `first-offer` once, and the line in the bar stays as it is until the answer. After «add them» what was done stands in
// the bar (the answer's own words) until the person selects a session or the page is loaded again, and on the message
// line when it was pressed on the start card; it is this page's alone. Both answers are buttons: Tab goes from one to
// the other (`take`, asked by `js/keys`), ↵ and Space press them, and no other key is held back. After an answer the
// keys that stood on a button go to the list. A screen reader is told the line when it comes, and what was done.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { fill } from "./command_line.js";                            // words that are never broken
import { news, refused, say } from "./keymenu.js";                   // an answer the person should read
import { span } from "./look.js";                                    // the look's small builders
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // the line a screen reader hears

const parts = { el: null, words: null, answers: null, add: null, later: null };  // built once
let left = null;                                                     // what keeps its place in the bar; or null
let sent = false;                                                    // an answer is on its way
let shown = null;                                                    // the offer as drawn, kept until it is answered
let done = null;                                                     // {words, selected}: what was done, and what was in
                                                                     // front then

/**
 * Build the line, hidden until there is something to say.
 * @returns {HTMLElement} the line, placed by `js/sessions`
 */
export function build() {
  const el = document.createElement("div");                          // in the bar, over the rows
  el.className = "first-offer"; el.hidden = true;                    // laid out as a trouble, dim; none yet (elsewhere.css)
  parts.el = write(el, { role: "group", "aria-label": "Sessions outside HAIDES" });  // two buttons, one question
  parts.words = span("first-offer-words"); parts.answers = span("first-offer-answers");  // what it says; the two
  parts.add = button("add"); parts.later = button("not-now");        // the answers the backend takes
  parts.answers.append(parts.add, parts.later);  // side by side
  el.append(parts.words, " ", parts.answers);                        // the answers go to the next line together
  return el;                                                         // placed by the caller
}

/**
 * Draw the pushed state; called at every push.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (done && state.view.selected !== done.selected) done = null;    // the person went on
  if (!sent) shown = state.first_offer || null;                      // as pushed; a press keeps what it was made on
  const text = done ? done.words : shown ? shown.words : "";         // what was done, or the offer
  if (!done && shown && parts.el.hidden) tell(text);                 // it comes: heard once
  show(parts.el, text && !state.rows_problem);                       // a trouble has the place
  fill(parts.words, text);                                           // its words whole
  show(parts.answers, shown && !done);                               // else nothing left to answer
  if (!shown) return;                                                // the buttons keep their words
  for (const [el, word] of [[parts.add, shown.add], [parts.later, shown.later]]) {
    if (el.textContent !== word) el.textContent = word;              // one, or several
  }
}

/**
 * Whether the offer is to be answered, for the start card.
 * @param {object} state `model/state.State`
 * @returns {boolean} it is drawn
 */
export function waits(state) {
  return Boolean(state.first_offer) && !done && !state.rows_problem;  // as `render` draws it
}

/**
 * Where the line stands from now on: on the start card while no list is drawn, else in its own place in the bar.
 * @param {?HTMLElement} card the card's actions, or null: the bar
 */
export function place(card) {
  if (card) {
    if (!left) parts.el.before(left = document.createComment("first-offer"));  // to come back to
    card.append(parts.el);                                           // under the actions
  } else if (left) {
    left.replaceWith(parts.el); left = null;                         // back
  }
}

/**
 * Tab with no session open: the keys go to the offer's first answer, then from one answer to the other.
 * @returns {boolean} false: none is in sight
 */
export function take() {
  if (!parts.add.getClientRects().length) return false;              // no offer, or answered
  (document.activeElement === parts.add ? parts.later : parts.add).focus();  // the next one
  return true;
}

/**
 * Draw an element or not, written only when that changes: a push that says nothing new touches nothing.
 * @param {HTMLElement} el the element
 * @param {*} on whether it is drawn
 */
function show(el, on) {
  if (el.hidden === !!on) el.hidden = !on;                           // the other way than it stands
}

/**
 * One of the two answers.
 * @param {string} answer the word `first-offer` takes
 * @returns {HTMLButtonElement} the button
 */
function button(answer) {
  const el = document.createElement("button");                       // Tab reaches it
  el.type = "button"; el.className = "first-offer-answer";           // bar.css
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press of the pointer takes no focus
  el.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") event.stopPropagation(); });
                                                                     // its own press, never the list's
  el.addEventListener("click", () => press(answer));                 // sent once
  return el;                                                         // placed by `build`
}

/**
 * A press: the answer sent, then what was done drawn, or why it was not.
 * @param {string} answer the word `first-offer` takes
 */
function press(answer) {
  if (sent) return;                                                  // one on its way
  sent = true;                                                       // the line stays until it is answered
  const heard = left ? news : tell;                                   // on the start card no bar says it
  sendCommand("first-offer", { answer }).then((said) => {            // kept by the backend, for good
    sent = false;                                                    // answered
    const state = getState();                                        // as pushed meanwhile
    if (!said.ok) say(refused("first-offer", said.error));           // another page was first, or they all ended
    else if (said.result.words) {                                    // some were added
      done = { words: said.result.words, selected: state.view.selected };  // until another one is in front
      heard(done.words);                                             // read on the message line, or heard alone
    }
    if (parts.el.contains(document.activeElement)) document.getElementById("sessions").focus();  // its button goes
    render(state);                                                   // drawn now
  });
}
