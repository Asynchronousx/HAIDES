// The start card: the pane's card of kind `none` (nothing selected), for `js/card` only (a verdict's card has a kind
// of its own and keeps its words, with no mark). The page draws no title and no line for it: the backend's title is the
// card's accessible name. Top to bottom: in `div.card-mark-box` the mark lit with its aura (`mark.cardMark`,
// `--first-mark`; `js/start_mark` over it, which wakes) and the name under it in the text colour (`mark.wordmark`,
// `--first-wordmark`); then, in `div.start-acts`, the actions one under the other, each one line that never wraps: «New
// session» (what `page:new` does), with the folder and the account the panel would begin with dim at the right (the
// table's first folder, `start_terms.opening`: asked once when the card is drawn, and again only when what it was asked
// about changed), «Resume where I left» with the session's name dim at the right, cut with `…` (what a press on that row does,
// `keys.openRow`; drawn only while `view.last` names a listed row, and ↵ does the same: `js/keys`), «Settings» (what
// `page:settings` does), «Choose a session» (what `page:switch` does: the session switcher, `js/switcher`; drawn only
// while the list is not shown, `js/layout`'s `listShown`, and an entry exists; with sessions that need you, how many at
// its right, in their colour; its keys are the arrows', ↑↓, which
// open the box there; drawn again when the pane's size changes, so that it follows a window crossing the narrow rule
// with no push). Each shows the key map's live chord before its word (`keymenu.chordWord`); an action whose value has
// no chord shows no key and still works by a press. The block always has the height of four lines (centre.css), so
// that the mark stands in the same place with two, three or four actions. At a first start, while no list is drawn, the
// two lines left free hold the offer to bring in the sessions that run outside (`js/first_offer`).
// While that card shows the pane carries
// `data-empty`: no rule is drawn under the empty line, and the card stands with its mark's centre on the window's
// middle (centre.css); the two clamps that keep it whole inside its cell need the cell's box, measured here (`bound`,
// which also makes the mark smaller in a short window) whenever the card, the pane or the cell resize and at each
// draw, before the mark is told. The
// mark's drawing, while the card shows it, is told to `js/window_look` when it is drawn, moved (the pane or the card
// resized) or removed, for the host window's next start. Nothing is decided here.
import { aloud } from "./aloud.js";                                  // a key's sign, in a word
import { write } from "./aria.js";                                   // what a reader is told
import * as offer from "./first_offer.js";                           // the first start's: the sessions elsewhere
import { chordWord } from "./keymenu.js";                            // a value's chord, as the menu draws it
import { openRow, run } from "./keys.js";                            // a press on a row; a value as its key runs it
import { listShown } from "./layout.js";                             // the list drawn now, or not
import { span } from "./look.js";                                     // the look's small builder
import { cardMark, wordmark } from "./mark.js";                      // the mark lit, the name
import { onlyListed } from "./sources.js";                           // the one account listed
import * as startHands from "./start_hands.js";                     // the start screen's picture round it, and a hand over that
import * as startMark from "./start_mark.js";                        // the mark awake
import { opening, words } from "./start_terms.js";                   // the account New session would begin with; as said
import { needWords } from "./title.js";                              // «2 need you»
import * as windowLook from "./window_look.js";                     // what the host window keeps for its next start

const NAME = "HAIDES";                                               // the name under the mark
const RESUME = "page:type";                                          // ↵: with nothing selected it resumes (`js/keys`)
const SWITCH = "page:switch";                                        // the session switcher, as its chord opens it
const NEW = "page:new";                                              // the new-session panel
const ACTS = [[NEW, "New session"], [RESUME, "Resume where I left"], ["page:settings", "Settings"],
  [SWITCH, "Choose a session"]];                                     // in order
const PANELS = { "page:new": "new", "page:settings": "settings" };   // an action's panel, routed by `js/panel_route`
const MARK = "--first-mark";                                         // the mark's size, the card's own in a low cell
const KEPT = 0.7;                                                    // the share of it that it never gives for the gate
const BOUNDS = ["--card-x-min", "--card-x-max", "--card-y-min", "--card-y-max", "--card-w-max", MARK];  // centre.css's
const parts = { card: null, box: null, acts: null, said: null };     // built once; what was drawn last
let current = null;                                                  // the last pushed state, for a press
let asked = null;                                                    // what the account was asked for, as text; or null
let account = null;                                                  // New session's, as answered; null: not known

/**
 * Build the two parts once, inside the card: the mark's box before the title, the actions after the lines.
 * @param {HTMLElement} card `js/card`'s `.pane-card`
 */
export function mount(card) {
  parts.card = card;                                                 // its title and lines are hidden for this kind
  parts.box = document.createElement("div");                         // the mark and the name
  parts.box.className = "card-mark-box";                             // a column, centred (centre.css)
  const mark = cardMark();                                           // drawn at rest
  parts.box.append(mark, startMark.mount(mark), wordmark(NAME));     // the mark first: `js/window_look` reads it
  parts.acts = document.createElement("div");                        // the actions
  parts.acts.className = "start-acts";                               // four lines high (centre.css)
  parts.acts.addEventListener("click", pressed);                     // a press on a line runs it
  parts.box.hidden = parts.acts.hidden = true;                       // until the card of nothing selected
  card.insertBefore(parts.box, card.querySelector(".pane-card-title"));  // above the title
  card.querySelector(".pane-card-lines").after(parts.acts);          // under the lines
  startHands.mount();                                                // the empty ground answers
  const moved = new ResizeObserver(resized);                         // the card or the pane resized: the mark moved
  moved.observe(card);                                               // the card
  moved.observe(document.getElementById("pane"));                    // the pane it stands in
  moved.observe(document.getElementById("term"));                    // its cell (a note above it moves it down)
}

/**
 * The card or the pane resized: the mark told again, and the actions drawn again (the bar may have come or gone with
 * no push, and with it the switcher's line).
 */
function resized() {
  bound();                                                           // the clamps' bounds, measured again
  tell();                                                            // the mark moved
  if (current) follow(!parts.box.hidden, current);                   // and what stands over it
  if (current && !parts.acts.hidden) drawActs(current);              // the lines, when they changed
}

/**
 * Tell the mark's drawing while the card shows it, or none.
 */
function tell() {
  windowLook.cardMark(parts.box.hidden ? null : parts.box.firstElementChild);  // measured when sent
}

/**
 * The two clamps' bounds (centre.css), measured while the start card shows: its cell is the terminal's place (`#term`,
 * which keeps its box under the card), never wider than which the card is drawn; the card's middle stays between the
 * cell's left edge plus half the card and its right edge minus half; its top between the cell's top and its bottom
 * minus the card's height. In a cell shorter than the card the mark gives the pixels that are missing, never under the
 * other cards' mark. Another card, or none: the bounds removed. A cell not laid out (a panel open): kept. What hangs on
 * the cell's right and bottom edges is kept as its distance from the window's, which it keeps while the window changes
 * its size: the card then stands in its place from the first layout on, before anything is measured again.
 */
function bound() {
  const card = parts.card;                                           // `.pane-card`
  if (parts.box.hidden) return BOUNDS.forEach((name) => card.style.removeProperty(name));  // not the start card
  const cell = document.getElementById("term").getBoundingClientRect();  // the terminal's place
  if (!cell.width || !cell.height) return;                           // not laid out now
  const set = (name, px) => card.style.setProperty(name, `${px}px`);  // one bound, on the card
  const hung = (name, side, whole, px) =>                            // one that follows the window's edge
    card.style.setProperty(name, `calc(100${side} - ${whole - px}px)`);
  hung("--card-w-max", "vw", innerWidth, cell.width);                // never wider than its cell
  card.style.removeProperty(MARK);                                   // the mark at its own size, to be measured
  const over = Math.ceil(card.getBoundingClientRect().height - cell.height);  // what the cell lacks
  const whole = sizeOf(MARK);                                        // before it gives anything
  if (over > 0) set(MARK, Math.max(sizeOf("--card-mark"), whole - over));  // the mark gives it
  const lower = forGate(cell, sizeOf(MARK), whole);                  // a step or two more, where a gate then stands
  if (lower) set(MARK, lower);                                       // the start screen's picture is whole
  const { width, height } = card.getBoundingClientRect();            // its block at that width (a move keeps its size)
  set("--card-x-min", cell.left + width / 2);                        // its middle: never nearer the left edge
  hung("--card-x-max", "vw", innerWidth, cell.right - width / 2);    // nor the right one
  set("--card-y-min", cell.top);                                     // its top: never above the cell
  hung("--card-y-max", "vh", innerHeight, cell.bottom - height);     // nor so low that its bottom leaves it
}

/**
 * The mark's size with which the start screen's gate has the rows it needs over it (js/start_gate): in a low window at
 * a large zoom a few whole pixels a cell less, so that the gate stands there too, smaller. The same with a picture and
 * without one: the mark never changes its size when the picture goes.
 * @param {DOMRect} cell the terminal's place
 * @param {number} now the mark's size, px
 * @param {number} whole its size in a high window, of which it keeps `KEPT`
 * @returns {number} the largest such size under `now`, px; 0: the gate stands as it is, or no size helps
 */
function forGate(cell, now, whole) {
  const box = parts.card.getBoundingClientRect(), half = box.width / 2, ratio = devicePixelRatio || 1;  // the block
  const x = Math.max(cell.left + half, Math.min(innerWidth / 2, cell.right - half));  // its middle (centre.css)
  const stands = (size) => {                                         // with the mark that large
    const low = cell.bottom - (box.height - now + size);             // the lowest its top may be
    return startHands.gateAt(x, Math.max(cell.top, Math.min((innerHeight - size) / 2, low)) + size / 2, size);
  };
  if (stands(now)) return 0;                                         // nothing to give
  for (let px = Math.round(now / 32 * ratio) - 1; px * 32 / ratio >= whole * KEPT; px--) {  // a cell's device pixels
    if (stands(px * 32 / ratio)) return px * 32 / ratio;             // the first that does
  }
  return 0;                                                          // too little room: the mist alone
}

/** @param {string} name one of the page's measures @returns {number} its pixels, at the page's zoom */
function sizeOf(name) {
  return parseFloat(getComputedStyle(parts.card).getPropertyValue(name));  // as `model/scale` gave it
}

/**
 * Draw the mark and the actions for the card as pushed; with no card, or another kind, both hidden, the card's title
 * and lines drawn again and the pane no longer empty.
 * @param {object} state `model/state.State`
 */
export function draw(state) {
  current = state;                                                   // for a press
  const card = state.terminal.card;                                  // as pushed, or null
  const none = Boolean(card) && card.kind === "none";                // the card of nothing selected
  document.getElementById("pane").toggleAttribute("data-empty", none);  // no rule under the empty line
  parts.box.hidden = parts.acts.hidden = !none;                      // shown with that card only
  parts.card.querySelector(".pane-card-title").hidden = none;        // no title drawn for it
  parts.card.querySelector(".pane-card-lines").hidden = none;        // no line either
  write(parts.card, { "aria-label": none ? card.title : null });     // the backend's title: another card draws its own
  bound();                                                           // placed before it is told
  tell();                                                            // drawn or gone: told, sent only if it changed
  if (!none) asked = null;                                           // the next card asks anew
  if (none) { begins(state); drawActs(state); } else if (parts.said) { offer.place(null); parts.said = null; }  // the
                                                                     // actions, when they changed; or none
  follow(none, state);                                               // after the words, which the picture leaves free
}

/**
 * What stands over the card's mark: the start screen's picture while it lasts, then the mark awake or at rest.
 * @param {boolean} none whether the start card is drawn
 * @param {object} state `model/state.State`
 */
function follow(none, state) {
  startHands.follow(none ? parts.box.firstElementChild : null);      // round the mark, or gone
  startMark.follow(none, need(state));
}

/**
 * How many sessions need the person, as the window's title says it.
 * @param {object} state `model/state.State`
 * @returns {number} 0 for none
 */
function need(state) {
  return Number(state.need_you) || 0;                                // the backend's count
}

/**
 * Ask which account New session would begin with: once a card, and again when the folder, the accounts or the one that
 * the list shows alone are others. The line is drawn again at the answer.
 * @param {object} state `model/state.State`
 */
function begins(state) {
  const folder = (state.panels.folders[0] || { path: null }).path;   // the panel's first row
  const about = JSON.stringify([folder, onlyListed(state), (state.sources || []).map((one) => [one.id, one.lacks])]);
  if (about === asked) return;                                       // answered, or on its way
  asked = about; account = null;                                     // none is named that another would replace
  if (!state.sources) return;                                        // none told yet
  opening(folder).then((id) => {
    if (asked !== about) return;                                     // another card, or another question, since
    account = id;
    drawActs(current);                                               // the line says it
  });
}

/**
 * What stands at the right of an action.
 * @param {string} value the action's value
 * @param {object} state `model/state.State`
 * @param {object|null} row the session to resume
 * @returns {string} "" for nothing
 */
function besides(value, state, row) {
  if (value === RESUME) return row.name;                             // as the list names it
  if (value === SWITCH) return need(state) ? needWords(need(state)) : "";  // only when some do
  if (value !== NEW) return "";                                      // the settings: their word alone
  const folder = state.panels.folders[0];                            // where the panel opens
  return words(state, folder ? folder.shown : "", account);          // as New session says it
}

/**
 * The actions as the state gives them: each value's chord, its word, and the resumed session's name.
 * @param {object} state `model/state.State`
 */
function drawActs(state) {
  const row = lastRow(state);                                        // the session to resume, or null
  const acts = ACTS.filter(([value]) => offered(value, state, row)).map(([value, word]) => [value,  // offered
    keyOf(state.keys, value), word, besides(value, state, row)]);    // its key, its word, what it is about
  const asks = !listShown() && offer.waits(state);                   // the first start's, where no bar can say it
  const said = JSON.stringify([acts, asks]);                         // what the lines say
  if (parts.said === said) return;                                   // drawn already
  parts.said = said;                                                 // drawn now
  parts.acts.replaceChildren(...acts.map(line));                     // one line each
  offer.place(asks ? parts.acts : null);                             // under them, or in the bar
}

/**
 * Whether an action is offered now: the resume while there is a session to resume, the switcher while the list is not
 * shown and it has an entry (a session, or the agent view's place), the others always.
 * @param {string} value the action's value
 * @param {object} state `model/state.State`
 * @param {object|null} row the session to resume
 * @returns {boolean} drawn
 */
function offered(value, state, row) {
  if (value === RESUME) return Boolean(row);                         // something to resume
  if (value === SWITCH) return !listShown() && (state.rows.length > 0 || Boolean(state.view.agents));  // an entry
  return true;                                                       // always
}

/**
 * The key drawn before an action's word: its chord, or for the switcher the arrows' two, with no space (the key's
 * column is 20 px); a value with no chord draws none.
 * @param {object} keys `state.keys`
 * @param {string} value the action's value
 * @returns {string} for the eye
 */
function keyOf(keys, value) {
  if (value === SWITCH) return chordWord(keys, "page:up") + chordWord(keys, "page:down");  // `↑↓`
  return chordWord(keys, value);                                     // as the menu draws it
}

/**
 * The row `view.last` names, while the list holds it.
 * @param {object} state `model/state.State`
 * @returns {object|null} the row, or null
 */
function lastRow(state) {
  const key = state.view.last;                                       // the last session selected, kept with none
  return (key && state.rows.find((r) => r.key === key)) || null;     // listed now, or not offered
}

/**
 * One action's line: the key, the word, and what it is about.
 * @param {Array} act [value, chord, word, name]
 * @returns {HTMLElement} the line
 */
function line([value, key, word, name]) {
  const el = document.createElement("div");                          // one line
  el.className = "start-act";                                        // the raised ground under the pointer
  el.dataset.act = value;                                            // what a press runs
  el.append(span("key-key start-key", key), span("start-act-word", word));  // the key (none: empty), the word
  if (name) el.append(span(`start-act-name${value === SWITCH ? " needs" : ""}`, name));  // dim, cut with `…`; or orange
  const heard = value === NEW ? aloud(name) : name;                  // its dot as a pause; a session's name as it is
  write(el, { role: "button", "aria-label": name ? `${word}, ${heard}` : word,  // the word first,
    "aria-description": aloud(key) });                               // then its key, in a word
  return el;                                                         // placed by `drawActs`
}

/**
 * A press on a line: the resume opens the last session as a press on its row does; the switcher opens as its chord
 * does (`keys.run`); the others open their panel as their key does (`ade:panel`, routed by `js/panel_route`).
 * @param {MouseEvent} event the click
 */
function pressed(event) {
  const el = event.target instanceof Element && event.target.closest(".start-act");  // the line pressed
  if (!el || !current) return;                                       // between the lines, or nothing drawn yet
  if (el.dataset.act === RESUME) return openRow(current.view.last);  // the row, selected and opened
  if (el.dataset.act === SWITCH) return run(SWITCH);                 // the box, as the chord opens it
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: PANELS[el.dataset.act] }));  // new, or settings
}
