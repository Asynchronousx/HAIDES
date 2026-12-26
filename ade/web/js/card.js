// The pane's card in `#session-tab`: where the pane shows no terminal, `state.terminal.card`
// says why, centred in the tab: its title in the strong weight, its lines dim under it. While there is one the Session
// tab carries the class `carded`, which takes the widget off the screen (`centre.css`): nothing of another session
// can stay in sight, and the widget takes no focus: who has the keys meanwhile is `js/pane_keys`. A click on a card that
// `opens` is the explicit open of the selected session (`select … open`), which has the keys once it is there; whether it
// opens is the backend's, never read from the words. The card's text can be
// selected (a click that ends a selection opens nothing). The words the page says by itself when its terminal socket
// closed stay above it (`js/terminal`'s note, placed before the card). The card carries its kind (`data-kind`): the
// sheet draws the spinner of `attaching`, `bringing` and `waking`, which stays over an open pty until its first bytes.
// The card of nothing selected is the start card (`js/card_empty`): the mark, the name and the actions that start
// something, with no title or line drawn. A first-run card (Claude Code absent, too old, not signed in) has under its
// lines the one command to run in a terminal, whole and with its copy (`js/command_line`).
// A card may carry a control under its lines (`bring it here`), pressed twice: the first press arms
// `js/twice` with the value `bring` and the selected row and the control then says what the card's `armed` says; the
// second, within five seconds on the same row, sends `bring`. What cancels it is what cancels `r` (`js/keys`: another
// key, Esc, a moved selection, the five seconds) and a press of the pointer anywhere but on the control; that pointer
// rule cancels a pending `bring` only. A press on the control never takes the focus. No key arms or sends it. A
// control that carries `trust` (a resume refused for its folder) is pressed once and sends `trust` (`js/trust`); one that
// carries `login` (no account signed in, nothing selected) is pressed once and opens Claude Code's own login in the pane,
// as the account's menu does (`js/account_login`). One that carries `add` (Claude Code absent, other CLIs on this
// computer) is pressed once, or run by ↵ (`js/keys`), and adds the CLI it names, or opens the form that asks which
// (`js/accounts_menu`); it stands over the card's `foot`, the dim line on what is only missing, and its command.
// While the card is `asleep`, the cover (`state.panels.cover`, a sleeping session's last lines as the
// backend wrote them) is drawn dim above its title, wrapped, its first lines cut when it is taller than the pane (the
// sheet keeps the newest in sight). No terminal is replayed; nothing of it is decided here.
import { openLogin } from "./account_login.js";                      // Claude Code's own login, in the pane
import * as accounts from "./accounts_menu.js";                      // another CLI, added
import { sendCommand } from "./api.js";                              // the one way out
import { aloud } from "./aloud.js";                                  // a key's sign, in a word
import * as apart from "./apart_out.js";                            // a session that is in a window of its own
import { idOf, write } from "./aria.js";                            // what a reader is told
import { refused, say } from "./keymenu.js";                         // a refused answer, on the message line
import * as command from "./command_line.js";                        // the command of a first-run card, and its copy
import * as paneKeys from "./pane_keys.js";                         // the keys of a session just opened
import * as panels from "./panels.js";                              // `select`, closing an open panel first
import { control, span } from "./look.js";                           // the look's small builders
import * as trust from "./trust.js";                                 // a control pressed once: the trust act
import { tell } from "./told.js";                                    // the line a screen reader hears
import * as twice from "./twice.js";                                 // a control pressed twice
import { counts } from "./loading.js";                               // how long it has been, under the title
import * as empty from "./card_empty.js";                            // the start card's mark and actions

const BRING = "bring";                                               // the value the control arms (no key runs it)
const parts = { tab: null, card: null, cover: null, title: null, lines: null, foot: null, control: null };  // built once
let current = null;                                                  // the last pushed state
let adding = false;                                                  // a CLI was asked to join and has not answered

/**
 * Build this module's part of the page inside its region, once: the card, before the terminal.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  parts.tab = el;                                                    // `#session-tab`
  parts.card = document.createElement("div");                        // the card
  parts.card.className = "pane-card";                                // centred, no box (centre.css)
  parts.card.hidden = true;                                          // until a card is pushed
  parts.cover = document.createElement("div");                       // a sleeping session's last lines
  parts.cover.className = "pane-card-cover";                         // dim, wrapped, newest at the bottom
  parts.cover.hidden = true;                                         // until a card is `asleep` with a cover
  parts.title = span("pane-card-title");                             // strong
  parts.lines = document.createElement("div");                       // dim, one block per line
  parts.lines.className = "pane-card-lines";                         // `--s8` apart
  parts.foot = span("pane-card-foot");                               // what is only missing (centre.css)
  parts.control = control("", "", press);                            // a `.ctl` (style.css), its words drawn later
  parts.control.classList.add("pane-card-control");                  // under the lines (centre.css)
  parts.control.hidden = true;                                       // until a card carries one
  parts.control.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  parts.count = counts();                                            // the seconds of a card that counts them
  parts.card.append(parts.cover, parts.title, parts.count.el, parts.lines, parts.foot, command.mount(), parts.control);  // top to bottom
  empty.mount(parts.card);                                          // the mark, the actions
  apart.mount(parts.card);                                          // the same places, for a session that is out
  parts.card.addEventListener("click", open);                        // the explicit open, when it opens
  el.insertBefore(parts.card, document.getElementById("term"));      // where the terminal is
  document.addEventListener("pointerdown", pressedElsewhere, true);  // capture: before anything else acts on it
  document.addEventListener("ade:twice", () => { if (current) drawControl(current); });  // armed or cancelled
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // for a click
  const card = state.terminal.card;                                  // as pushed, or null
  parts.tab.classList.toggle("carded", Boolean(card));               // the widget off the screen while there is one
  parts.card.hidden = !card;                                         // the card, or nothing
  drawControl(state);                                                // the control, or none
  empty.draw(state);                                                // the start card's mark and actions, or none
  apart.draw(state);                                                // a session's own window, shown or brought back
  parts.count.draw(card);                                            // or none
  if (!card) return;                                                 // a pty is shown
  parts.card.classList.toggle("opens", card.opens);                  // a pointer that says a click opens
  if (parts.card.dataset.kind !== card.kind) parts.card.dataset.kind = card.kind;  // the sheet's spinner
  if (parts.title.textContent !== card.title) parts.title.textContent = card.title;  // its title
  read(card);                                                        // what it is, to a reader
  const lines = card.lines.map((text) => span("pane-card-line", text));  // its lines
  if (parts.lines.textContent !== card.lines.join("")) parts.lines.replaceChildren(...lines);  // when they changed
  drawFoot(card.foot ?? "");                                         // what is only missing, or nothing
  command.draw(card.command ?? "");                                  // what to run in a terminal, or none
  drawCover(card.kind === "asleep" ? state.panels.cover : []);       // the cover, while the card is `asleep`
}

/**
 * What a reader is given: a group named by the card's title; where a click opens the session, the title is a button
 * (its press is the card's) that the lines describe, so that a sleeping session's last lines are still read as text.
 * @param {object} card `state.terminal.card`
 */
function read(card) {
  write(parts.card, { role: "group", "aria-labelledby": card.kind === "none" ? null : idOf(parts.title) });
  write(parts.title, { role: card.opens ? "button" : null,           // the start card's name: `js/card_empty`
    "aria-description": card.opens ? aloud(card.lines.join(" ")) : null });  // what a click does, in words
}

/**
 * The card's foot: under the control then, which else stands last; read in the order it is drawn in.
 * @param {string} text `terminal.card.foot`, or ""
 */
function drawFoot(text) {
  parts.foot.hidden = !text;                                         // one card has it
  if (parts.foot.textContent !== text) parts.foot.textContent = text;  // when it changed
  const under = text ? parts.foot : null;                            // what the control stands over
  if (parts.control.nextSibling !== under) parts.card.insertBefore(parts.control, under);  // moved once
}

/**
 * The cover as pushed: its lines, newest last, as one text the sheet wraps; hidden when there is none.
 * @param {string[]} lines `state.panels.cover`, or none
 */
function drawCover(lines) {
  const text = lines.join("\n");                                    // as the backend wrote them
  parts.cover.hidden = !text;                                        // shown only with lines
  parts.card.classList.toggle("covered", Boolean(text));             // the sheet's layout with a cover
  if (parts.cover.textContent !== text) parts.cover.textContent = text;  // when it changed
}

/**
 * The card's control as pushed: hidden when the card carries none; its words, or what the card says armed while a
 * first press of `bring` is pending on the selected row.
 * @param {object} state `model/state.State`
 */
function drawControl(state) {
  const card = state.terminal.card;                                  // as pushed, or null
  const ctl = card && card.control;                                  // its control, or null
  parts.control.hidden = !ctl;                                       // drawn only when there is one
  if (!ctl) return;                                                  // nothing more to draw
  const armed = isArmed(state.view.selected);                        // pressed once, on this row
  const words = armed ? ctl.armed : ctl.add && adding ? "adding…" : ctl.words;  // the backend's; or under way
  const drawn = "add" in ctl && !adding ? `↵ ${words}` : words;      // the key that runs it, for the eye
  if (parts.control.textContent !== drawn) parts.control.textContent = drawn;  // when they changed
  write(parts.control, { "aria-label": words });                     // its name
  parts.control.title = words;                                       // its hint
  parts.control.classList.toggle("armed", armed);                    // the sheet's armed look
}

/**
 * True while a first press of `bring` is pending on the row `key`.
 * @param {string|null} key the selected row
 * @returns {boolean} armed
 */
function isArmed(key) {
  const held = twice.pressed();                                      // the pending press, if any
  return Boolean(held && held.value === BRING && held.row === key);  // ours, on this row
}

/**
 * A press on the control: the second within five seconds on the same row sends `bring`; any other arms it. The
 * card's own click (an open) is not run.
 * @param {MouseEvent} event the click
 */
function press(event) {
  event.stopPropagation();                                           // not the card's open
  const key = current && current.view.selected;                      // the selected row
  const card = current && current.terminal.card;                     // the card as pushed
  if (card && card.control && card.control.login) return signIn();   // the sign-in: one press, no row
  if (enter()) return;                                               // another CLI: one press, no row
  if (!key || !card || !card.control) return;                        // nothing to press
  if (card.control.trust) return trusted(card.control.trust);        // the trust act: one press (`js/trust`)
  if (!isArmed(key)) {                                               // a first press: nothing sent
    twice.arm(BRING, key);                                           // its words drawn
    return tell(card.control.armed);                                 // and heard
  }
  twice.cancel();                                                    // spent
  send(key);                                                         // the second press
}

/**
 * ↵ with nothing to type in or to resume (`js/keys`), or a press: what the control adds. The one CLI it names joins, its
 * refusal said on the message line; with none named the form asks which.
 * @returns {boolean} false: the card offers none, nothing was done
 */
export function enter() {
  const card = current && current.terminal.card, ctl = card && card.control;  // as pushed
  if (!ctl || !("add" in ctl)) return false;                         // another card
  if (adding) return true;                                           // one is unanswered
  adding = Boolean(ctl.add);                                         // the form says so itself
  drawControl(current);                                              // «adding…»
  accounts.add(ctl.add).then((said) => {                             // answered
    adding = false;                                                  // pressed again, it is sent again
    if (said) say(said);                                             // refused: why
    drawControl(current);                                            // its words, while the card stands
  });
  return true;                                                       // ↵ is spent
}

/**
 * The trust act's one press: `trust` (`js/trust`), its refused answer said on the message line, as a bring's.
 * @param {{session_id: string, folder: string}} offer the control's
 */
function trusted(offer) {
  trust.press(offer).then((answer) => { if (!answer.ok) say(refused("trust", answer.error)); });  // said
}

/**
 * The sign-in's one press: the login opened in the pane, a refusal said on the message line, as a bring's.
 */
function signIn() {
  openLogin().then((said) => { if (said) say(said); });              // nothing to say once it is open
}

/**
 * The second press: `bring` for the row, its refused answer said on the message line (as `js/keys` says one), so
 * that a failure is said even when the person moved to another row meanwhile.
 * @param {string} key the selected row
 */
function send(key) {
  const answered = sendCommand("bring", { session: key });           // ended there, resumed here
  paneKeys.open(key, answered);                                      // the keys under its loader, then in it
  answered.then((answer) => { if (!answer.ok) say(refused("bring", answer.error)); });  // said
}

/**
 * A press of the pointer anywhere but on the control cancels a pending `bring` (a pending `restart` is left alone:
 * its second press may be a click on the key menu).
 * @param {PointerEvent} event the press
 */
function pressedElsewhere(event) {
  const held = twice.pressed();                                      // the pending press, if any
  if (!held || held.value !== BRING) return;                         // not ours
  if (event.target instanceof Node && parts.control.contains(event.target)) return;  // the control itself
  twice.cancel();                                                    // cancelled, nothing else
}

/**
 * A click on the card: the explicit open of the selected session when the card opens (it restarts one that is not
 * running, which the card says); nothing when the click ended a selection of its text.
 */
function open() {
  const card = current && current.terminal.card;                     // the card as pushed
  const key = current && current.view.selected;                      // the selected row
  const picked = String(window.getSelection() || "");                 // text the person selected
  if (!card || !card.opens || !key || picked) return;                // nothing to open, or a selection
  paneKeys.open(key, panels.select({ session: key, open: true }));   // the explicit open; its keys once it is there
}
