// The person icon of the window's top bar (the shade, `user`, the right group's last control, built here and placed by
// `js/topbar`) and when an account is asked who it is. It is the one place for the CLIs and their accounts, and always
// there. A press opens the box under it (`js/account_box`), which `js/accounts_menu` fills; so does its key, `c` in the
// default map, with the keys in the list. The icon lights while the box is open; its name and its hint say the key.
// It carries a state on `data-state`: `out` draws a mark, a round orange dot at the icon's top right with a ring of the
// ground (topbar.css), `in` and `unknown` draw none. With one account that is what its CLI answers (`js/account_read`),
// read at three moments and nowhere else: once after the page's first frame (never holding it back), at each opening of
// the box (the last answer drawn at once, the fresh one in its place when it comes), and once at every push where the
// pane stops running a CLI's login, whoever had started it. Which CLI can hold one more account is asked after the
// first frame too: nothing is run for that. With several accounts none of them is asked for the icon:
// the dot is there while a session waits for a sign-in, as its row says, and not for an account that is signed out with
// nobody waiting. A reader is told what the dot says.
// Of one account of a CLI that has none to read nothing is asked: its box says so, and offers one more.
import * as acts from "./account_acts.js";                           // which CLI can have one more account
import * as box from "./account_box.js";                             // the box that the icon opens
import * as login from "./account_login.js";                         // a login that ended in the pane
import * as reads from "./account_read.js";                          // who the one account said it is
import * as menu from "./accounts_menu.js";                          // what the box shows
import { write } from "./aria.js";                                   // what a reader is told
import { chordWord } from "./keymenu.js";                            // the key, as the key menu draws it
import { control, icon } from "./look.js";                           // the small control, its icon
import { offers, several } from "./sources.js";                      // what the CLI offers; one account, or several
import { getState, subscribe } from "./store.js";                    // the pushed state

const SVG = "http://www.w3.org/2000/svg";                            // the dot is an inline drawing
const TITLE = "CLIs and accounts";                                   // the icon's name; its hint adds the key
const WAITS = "sign-in needed";                                      // a row's wait: `model/session.WAITING_SIGN_IN`
const s = { ctl: null, looked: false, seen: false, zoom: null };     // the icon; asked and read once; the zoom it was
                                                                     // placed at

/**
 * Build the icon and the box, once; follow every push.
 * @returns {HTMLElement} the icon's control, for the bar's right group
 */
export function mount() {
  s.ctl = control(icon("user"), TITLE, () => menu.toggle());         // a 24 px control, as the bar's others
  s.ctl.classList.add("tb-account");                                 // named for the sheets and the checks
  s.ctl.dataset.state = "unknown";                                   // no answer yet: no dot
  write(s.ctl, { "aria-haspopup": "menu", "aria-expanded": false }); // it opens one
  s.ctl.append(dot());                                               // drawn only at `out` (topbar.css)
  s.ctl.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  box.mount(s.ctl);                                                  // under it
  reads.hear((id) => { draw(getState()); menu.answered(id); });      // the dot; the view it was asked for
  subscribe(follow);                                                 // the first frame, a login's end, the zoom
  return s.ctl;                                                      // placed by `js/topbar`
}

/**
 * Open the box by its key: its first line is lit. The box holds every key while it is open, so the key never closes it.
 */
export function open() {
  menu.toggle(true);                                                 // as a press on the icon, but for that line
}

/**
 * The dot: an orange circle ringed with the ground, on a 10-unit grid (topbar.css sizes it).
 * @returns {SVGElement} the drawing
 */
function dot() {
  const svg = document.createElementNS(SVG, "svg");                  // its box
  svg.setAttribute("viewBox", "0 0 10 10");                          // the dot and its ring
  svg.setAttribute("class", "tb-dot");                               // placed, filled and ringed by the sheet
  svg.setAttribute("aria-hidden", "true");                           // the state is said in words
  const circle = document.createElementNS(SVG, "circle");            // the dot
  for (const [key, value] of [["cx", "5"], ["cy", "5"], ["r", "4"]]) circle.setAttribute(key, value);  // ring outside
  svg.append(circle);                                                // in the drawing
  return svg;                                                        // placed by the caller
}

/**
 * Every push: the icon's hint; the one account read once after its frame is drawn, and once more when a login
 * ended; a change of zoom closes the box; what stands open in it follows the accounts.
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const chord = chordWord(state.keys, "page:clis"), hint = chord ? `${TITLE} (${chord})` : TITLE;  // as the map has it
  if (s.ctl.title !== hint) { s.ctl.title = hint; write(s.ctl, { "aria-label": hint }); }  // its name too
  if (!s.looked) { s.looked = true; requestAnimationFrame(() => setTimeout(() => acts.look(() => {}), 0)); }  // no run
  const ended = login.ended(state);                                  // at this push, whoever had started it
  reads.follow(state);                                               // answers that this push makes old go first
  if (several(state) || !offers(state, "account")) s.seen = false;  // each says what it lacks, or has none
  else if (!s.seen) { s.seen = true; requestAnimationFrame(() => setTimeout(() => reads.ask(""), 0)); }  // drawn first
  const zoom = state.settings ? state.settings.vars["--zoom"] : null;  // the pushed factor
  if (s.zoom !== null && zoom !== s.zoom) box.close(true);           // it was placed at the old one
  s.zoom = zoom;                                                     // kept for the next push
  if (ended) menu.loginEnded();                                      // it ended, or was cancelled: asked once
  menu.follow(state);                                                // an account that came, or left
  draw(state);                                                       // the dot
}

/**
 * The icon's state, read by the sheet (the dot), and the dot in words.
 * @param {object} state `model/state.State`
 */
function draw(state) {
  const many = several(state), waits = many && state.rows.some((row) => row.orange && row.waiting_for === WAITS);
  const answer = reads.answerOf(""), one = answer ? answer.state : "unknown";  // what the one account said last
  const now = many ? (waits ? "out" : "unknown") : one;              // a session that waits, or the one account
  if (s.ctl.dataset.state !== now) s.ctl.dataset.state = now;        // only on a change
  const words = many ? "a session needs a sign-in" : "not signed in";  // whose the dot is
  write(s.ctl, { "aria-description": now === "out" ? words : "" });  // the dot, in words
}
