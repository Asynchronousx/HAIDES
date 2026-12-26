// A session row dragged up or down (the person: «dragging the session up and down to change their position in the
// session list»). A press that moves `LIFT_PX` up or down lifts the row: it follows the pointer up and down only, inside
// the list, the others make way (js/row_slide). Letting go puts it where it is shown, or, on another session's box, in a
// group with that one (js/drag_hold). How long each movement takes is one table (js/drag_motion). Esc,
// a pointer or a focus that leaves the window, a second button, or a changed window put it back, and nothing is sent.
// A press that does not move is a row's press, as it always was (`js/sessions`); once lifted it is none any more: a drag
// never opens, wakes or selects, and the keys go back to whatever had them before the press.
//
// A group is taken by its line and carried whole, as that line alone; it never enters another (js/row_slide). By CLI the
// same rows and groups are moved in the same order, each under its own heading, whose ends stop it; a heading is taken by
// its line too, and goes over whole headings. What may be
// lifted: a line, and a session row that names a conversation (one known by its process only has nothing to keep a
// place by), while the lens does not narrow the list (`js/whole_order`: with a filter, two rows drawn one under the other
// may have others between them). Never the agent view's row. By mouse or pen: a finger scrolls the list.
//
// The pinned rows stand first. Above a pinned row the held one is pinned, elsewhere it is not, and the pin before its
// dot says so before it is let go; at its own place it is as it was. In a group's place it is drawn a step to the
// right, as that group's sessions are. What is sent is what was shown: the nearest of that kind above it, else under it,
// which kind, and in which group (js/row_places).
//
// Meanwhile a push changes words and dots in place and moves no row (`holding`, `patched`): the picture is the person's
// until they let go. It ends at once, with nothing sent, when the row is gone or the list is no longer whole (`check`).
// After a drop the picture stays until the row has slid onto its place and the push that holds the new order is here,
// so that nothing is seen to jump; then the list is drawn, the dropped row kept where the eye is (`anchor`). One let go on
// a session stays under the hand until then, and all of it is one movement from there (js/drag_landing). A press
// that comes before that opens its session as any other; one that moves is a drag already, and lifts its row right after.
// Right of the bar, or out of the window, a session is no row any more: `js/row_drag_out` has it until it is back.
import { follow, gauge } from "./drag_follow.js";                    // the row under the hand; the list's own scroll
import * as hold from "./drag_hold.js";                              // a session held over another: a group
import * as landing from "./drag_landing.js";                        // what is seen after a drop
import { calm, TIMES, toSheet } from "./drag_motion.js";             // how long each movement takes
import { group } from "./group_acts.js";                             // the way out for it
import { sayOver, unsay } from "./keymenu.js";                       // how a person finds it out
import { arrived, liftable, outside, pinnedNow, shows, standing, stands, wanted } from "./drag_rules.js";  // asked of the push
import { blocks, namesOf } from "./group_rows.js";                   // the rows as they stand with the groups
import { send, sendGroup } from "./row_move.js";                     // the one way out
import { live } from "./row_places.js";                              // the places, one after the other
import * as away from "./row_drag_out.js";                           // a session carried out of the bar
import * as slide from "./row_slide.js";                             // the picture while a row is held
import { getState } from "./store.js";                               // the rows as last pushed
import { KEY as VIEW } from "./view_row.js";                         // the agent view's row: never moved

const LIFT_PX = 5;                                                   // up or down: less is a press
const HINT = "drop it on a session to group them, between two to move it · esc puts it back";  // while one is held
const LATE_MS = 3000;                                                // a drop's answer waited for, never longer
const FRAME_MS = 20;                                                 // after a slide: its last frame is drawn
const HOOKS = { dress, carried: (h) => s.held === h && !h.over, list: null };  // what following a hand needs (js/drag_follow)
const s = { el: null, body: null, list: null, hooks: null, press: null, held: null, anchor: null, turn: 0,
  dragged: false, again: false, stood: null, all: false };           // the list; a press; the held row; for `render`;
                                                                     // where the rows stood before a drop is drawn, all of them to glide or not

/**
 * Listen, once (`js/sessions`).
 * @param {HTMLElement} el the list's region (`.rows`)
 * @param {object} list the list (`js/scroll_native`)
 * @param {{lifted: function(): void, draw: function(): void}} hooks the press is no row's any more; draw the list
 */
export function mount(el, list, hooks) {
  Object.assign(s, { el, list, hooks, body: el.querySelector(".list-body") });  // the parts
  HOOKS.list = list;                                                 // what scrolls
  toSheet(el.closest("#sessions"));                                  // the times, for order.css
  away.mount({ leave, again, draw: hooks.draw });                    // first: a row out of the bar is not this one's
  window.addEventListener("pointermove", onMove);                    // wherever the pointer goes, from the press on
  window.addEventListener("pointerup", onUp);                        // let go
  for (const kind of ["pointercancel", "blur", "resize"]) window.addEventListener(kind, back);  // taken away
  el.addEventListener("lostpointercapture", back);                   // the browser gave the pointer to another
  window.addEventListener("contextmenu", (ev) => { if (carried()) taken(ev); }, true);  // a second button; its press
  window.addEventListener("mousedown", (ev) => { if (carried()) ev.preventDefault(); }, true);  // moves no focus
  window.addEventListener("keydown", (ev) => { if (carried() && ev.key === "Escape") taken(ev); }, true);  // Esc first
  s.body.addEventListener("scroll", () => { if (carried()) { gauge(s.held); follow(s.held, HOOKS); } }, { passive: true });
  el.addEventListener("dblclick", (ev) => { if (s.again) ev.stopPropagation(); }, true);  // a drag, then one press:
}                                                                    // no double press

/**
 * A press on the list (`js/sessions`), before anything is known of it: the row it may lift.
 * @param {PointerEvent} ev the press
 * @param {string|null} key the row under it, as a press takes it; null: none, or another button
 */
export function press(ev, key) {
  [s.again, s.dragged] = [s.dragged, false];                         // whether the press before this one was a drag
  const hand = key !== null && key !== VIEW && ev.pointerType !== "touch";  // a row, not a finger
  away.press(ev, hand ? key : null);                                 // or it is taken out of the bar
  s.press = hand && liftable(key) ? { key, id: ev.pointerId, y: ev.clientY, had: document.activeElement } : null;  // before
}                                                                    // the press itself moves the focus

/**
 * Whether the press that ended last carried something: what comes after it is no press on what it was taken by.
 * @returns {boolean} true: a drag
 */
export function dragged() {
  return s.dragged;                                                  // until the next press
}

/**
 * Whether the rows are held where they are: a push patches them in place and moves none.
 * @returns {boolean} true from the lift until the real order is drawn
 */
export function holding() {
  return s.held !== null;                                            // carried, or let go and not drawn yet
}

/**
 * A number that changes when a hold begins and when it ends, so that the list is drawn then.
 * @returns {number} for `same.changed`
 */
export function turn() {
  return s.turn;                                                     // no push says it
}

/**
 * Where the row dropped last stands, for the first draw after it, once: the list keeps it under the eye.
 * @returns {?{row: HTMLElement, name: string, at: number}} an anchor of `js/scroll_native`, or null
 */
export function anchor() {
  if (landing.moving()) s.stood = s.stood || landing.pause(s.body);  // a push while the last drop's rows still glide:
                                                                     // the list measures them in their places
  const kept = s.anchor;                                             // set as the hold ended
  s.anchor = null;                                                   // for one draw
  return kept;                                                       // null: the list's own rule
}

/**
 * A push, before the rows are drawn from it: the hold ends when its drop has arrived, or when it can no longer stand.
 * @param {object} state `model/state.State`
 */
export function check(state) {
  away.check();                                                      // one carried outside may have left
  const h = s.held;                                                  // the held row
  if (h && (arrived(h) || !stands(h, state))) release(h);            // the draw under way draws the real order
}

/**
 * A push was patched into the rows while they are held (`js/sessions`, after the last of them): the held row's look and
 * pin, and the others' step under their groups' lines, which its new class wrote over, put back.
 */
export function patched() {
  const h = s.held;                                                  // the held one
  slide.kept(h.picture);                                             // the others under the lines that are drawn
  dress(h);                                                          // as it would be when let go here
  hold.dress();                                                      // and who it is held over
  if (h.over) return;                                                // let go: it follows no hand
  gauge(h);                                                          // the list's room may be another
  if (h.picture.el.offsetHeight !== h.picture.high) back();          // the text grew: no place is where it was
}

/**
 * The list was drawn (`js/sessions`, once it is scrolled where it stays): after a drop its rows slide from where they
 * stood to where they are now.
 */
export function drawn() {
  if (s.stood) landing.glide(s.body, s.stood, s.all);                // into a group: all of them, in one movement
  s.stood = null;                                                    // once
}

/**
 * The row is carried: between the lift and the letting go.
 * @returns {boolean} whether the pointer holds a row
 */
function carried() {
  return s.held !== null && !s.held.over;                            // not let go yet
}

/**
 * The pointer moves: a pressed row is lifted once it moved enough, a held one follows. A button found up was let go
 * where the page could not hear it: put back, never dropped on a guess.
 * @param {PointerEvent} ev the move
 */
function onMove(ev) {
  const down = (ev.buttons & 1) === 1;                               // the main button, still down
  if (carried() && ev.pointerId === s.held.id) {                     // a held row
    if (!down || outside(ev)) return back();                         // let go unheard, or out of the window
    s.held.y = ev.clientY;                                           // up and down only
    return follow(s.held, HOOKS);                                    // the row, its place, the edge
  }
  if (!s.press || ev.pointerId !== s.press.id) return;               // nothing pressed
  if (!down) s.press = null;                                         // released unheard: a press no more
  else if (Math.abs(ev.clientY - s.press.y) >= LIFT_PX) lift(ev);    // moved up or down enough
}

/**
 * Lift the pressed row: it is no press any more, the keys go back where they were, the picture begins. A list that
 * changed since the press so that the row may not be lifted keeps the press as it was; while the row dropped before it
 * is not drawn on its place yet, it waits for a later move.
 * @param {PointerEvent} ev the move that lifts it
 */
function lift(ev) {
  if (s.held) { s.hooks.lifted(); s.dragged = true; return; }        // one picture at a time; a drag opens nothing
  const { key, id, y, had } = s.press;                               // as pressed
  landing.rest();                                                    // the last drop's rows in their places
  landing.bare();                                                    // and no ground of theirs
  s.press = null;                                                    // lifted, or never
  const now = blocks(getState());                                    // the rows and the groups
  const names = now.flatMap(namesOf);                                // drawn: each once
  const rows = new Map([...s.body.children].filter((el) => el.matches(".row[data-key], .group-line, .group-end")
    && el.dataset.key !== VIEW).map((el) => [el.dataset.key, el]));  // on the page
  if (!liftable(key) || !rows.has(key) || rows.size !== names.length || !names.every((one) => rows.has(one))) return;  // not
                                                                     // the whole order now
  s.hooks.lifted();                                                  // nothing opens when it is let go
  s.dragged = true;                                                  // nor as half of a double press
  keysTo(had);                                                       // as before the press
  const box = rows.get(key).getBoundingClientRect();                   // as it stands on the screen
  const grab = Math.max(0, Math.min(box.height, y - box.top));       // where in the row the pointer took it
  s.el.setPointerCapture(id);                                        // the moves come, wherever the pointer is
  document.documentElement.classList.add("row-held");                // the closed hand (order.css)
  s.held = { key, id, grab, y: ev.clientY, picture: slide.lift(s.body, now, key), shows: shows(getState()), ends: [0, 0],
    pinned: pinnedNow(key), over: false, slid: false, late: false, joins: false, place: null, group: null, pull: 0,
    frame: 0, view: null };
  document.getElementById("bar").classList.add("rows-open");         // an open box is seen past the rows (order.css)
  s.turn += 1;                                                       // the rows are the picture's now
  if (hold.begin(s.held.picture)) sayOver(HINT);                     // nothing else tells of it
  gauge(s.held);                                                     // the list's room, once
  dress(s.held);                                                     // its pin, its group
  follow(s.held, HOOKS);                                             // under the pointer
}

/**
 * The keys back to what had them before the press.
 * @param {?Element} had what that was
 */
function keysTo(had) {
  if (had instanceof HTMLElement && had !== document.body && had.isConnected) had.focus({ preventScroll: true });
}

/**
 * The pointer took the session out of the bar (`js/row_drag_out`), its row held or only pressed: the rows as they were.
 * @param {?Element} had what had the keys before the press
 */
function leave(had) {
  s.hooks.lifted();                                                  // nothing opens when it is let go
  s.dragged = true;                                                  // nor as half of a double press
  keysTo(had);                                                       // as a lift does
  back();                                                            // put back, nothing sent
}

/**
 * The pointer brought it back over the bar: its row is held again, where it can be moved.
 * @param {{key: string, id: number, y: number, had: ?Element}} press the press it began with
 * @param {PointerEvent} ev the move
 */
function again(press, ev) {
  s.press = liftable(press.key) ? press : null;                      // else the pointer holds nothing here
  if (s.press) lift(ev);                                             // at once, or once the last slide is over
}

/**
 * The held one's look: lifted, a step to the right in a group, and the pin before its dot as it would be when let go
 * here: at its own place as it is, elsewhere pinned over a pinned one.
 * @param {object} h the held one
 */
function dress(h) {
  const p = h.picture, own = p.now === p.own, { to } = standing(h);  // where it stands
  h.pinned = own ? pinnedNow(h.key) : to.pinned;                     // what is shown is what is sent
  p.el.classList.add("held");                                        // its ground (order.css)
  p.el.classList.toggle("pinned", h.pinned);                         // the mark is the class's (bar.css)
  if (!p.whole) slide.step(p, Boolean(to.into));                     // with the thin line of its group
  if (p.whole && !p.open) p.held.slice(1).forEach((key) => p.parts.get(key).el.classList.add("away"));  // a push wrote it
}

/**
 * The button is up: the row dropped where it is shown, or put back when that is its own place or the pointer is out of
 * the window.
 * @param {PointerEvent} ev the release
 */
function onUp(ev) {
  s.press = null;                                                    // a press that never moved is the row's
  if (!carried() || ev.pointerId !== s.held.id) return;              // nothing held
  const h = s.held, p = h.picture, out = outside(ev);                // where it is let go
  if (!out) { h.y = ev.clientY; follow(h, HOOKS); }                  // the release says it last
  if (!carried()) return;                                            // put back meanwhile
  const on = out ? null : hold.ready();                              // on another session, or a group
  const mate = on && live([on], getState(), h.key)[0].session;       // a session that names it, still listed
  const to = out || mate ? null : wanted(h);                         // else whom it stands beside
  if (!to && !mate) return back();                                   // as it was
  if (mate) join(h, on); else land(h);                               // with the one it is on; onto its place
  setTimeout(() => { h.late = true; finish(h); }, LATE_MS);          // never held for longer
  const asking = mate ? group(h.key, mate) : p.whole ? sendGroup({ group: h.key, ...to }) : send({ session: h.key, ...to });
  asking.then((answer) => {                                          // what was shown
    if (s.held !== h) return;                                        // the wait was over: the list is drawn
    if (answer.ok) {                                                 // the push may be here already
      h.place = answer.result.place;                                 // where the row stands now, a group's first one
      h.group = answer.result.group || null;                         // and in which group
      h.late = h.late || h.place === null;                           // no longer listed: nothing to wait for
      return finish(h);                                              // drawn, once the row stands there
    }
    p.el.classList.remove("joining");                                // seen again
    home(h);                                                         // refused, and said: back where it was
  });
}

/**
 * Let go on a session or a group. It stays where it is, its target lit, until the push with the group is here (some
 * milliseconds): what follows is one movement, for all of them (js/drag_landing). Into a folded group it goes at once.
 * @param {object} h the held row
 * @param {object} on the piece of the list
 */
function join(h, on) {
  h.joins = true;                                                    // the whole list glides, once it is drawn
  open(h);                                                           // out of the hand
  if (on.kind !== "fold") { h.slid = true; return; }                 // where it is
  hold.end();                                                        // the line at rest again
  slide.sink(h.picture, on);                                         // into it
  slid(h, TIMES.join);                                               // then the list is drawn
}

/**
 * Put the held row back where it was, nothing sent; a press not lifted yet is forgotten.
 */
function back() {
  s.press = null;                                                    // a press taken away lifts nothing
  if (carried()) home(s.held);                                       // nothing held, or let go already
}

/**
 * The held one goes back to where it was lifted from.
 * @param {object} h the held row
 */
function home(h) {
  h.joins = false;                                                   // into no group
  h.late = true;                                                     // no push to wait for
  hold.end();                                                        // over nobody
  slide.give(h.picture, h.picture.own);                              // the others where they were
  dress(h);                                                          // its pin and its group as they were
  land(h);                                                           // slid home
}

/**
 * An event that puts the row back and is nobody else's: Esc, a second button.
 * @param {Event} ev the event
 */
function taken(ev) {
  ev.preventDefault();                                               // no menu of the browser's
  ev.stopImmediatePropagation();                                     // no panel closed, no byte to the terminal
  back();                                                            // nothing sent
}

/**
 * The pointer holds it no more: the hand open, nothing said.
 * @param {object} h the held row
 */
function open(h) {
  h.over = true;                                                     // let go
  unsay(HINT);                                                       // unless something else spoke
  document.documentElement.classList.remove("row-held");             // the hand open
}

/**
 * Let the row slide onto the place it has; the hold ends after it (at once for a person who asked for less motion).
 * @param {object} h the held row
 */
function land(h) {
  open(h);                                                           // out of the hand
  hold.end();                                                        // over nobody
  h.slid = false;                                                    // sliding
  slide.settle(h.picture);                                           // onto its place
  slid(h, TIMES.home);                                               // then it stands there
}

/**
 * The hold ends once the row's slide is over.
 * @param {object} h the held row
 * @param {number} ms how long that takes
 */
function slid(h, ms) {
  setTimeout(() => { h.slid = true; finish(h); }, calm() ? 0 : ms + FRAME_MS);  // it stands there
}

/**
 * End the hold once it may, and draw the list.
 * @param {object} h the held row
 */
function finish(h) {
  if (s.held !== h || !arrived(h)) return;                           // ended already, or not yet
  release(h);                                                        // the picture gone
  s.hooks.draw();                                                    // the real order, in the same frame
}

/**
 * End the picture; the row dropped is kept under the eye by the draw that follows.
 * @param {object} h the held row
 */
function release(h) {
  const p = h.picture;                                               // as shown
  s.stood = arrived(h) ? landing.stood(s.body, p.opens) : null;      // from where the rows glide to their places
  s.all = h.joins;                                                   // all of them, or the ground alone
  if (h.place !== null && !h.joins) s.anchor = { row: p.el, name: h.key, at: p.tops[p.now] - s.body.scrollTop };  // it
  s.held = null;                                                     // first: a capture let go says so
  hold.end();                                                        // ended by a push: over nobody
  unsay(HINT);                                                       // nor said any more
  s.turn += 1;                                                       // the list is drawn again
  cancelAnimationFrame(h.frame);                                     // no scroll under way
  document.documentElement.classList.remove("row-held");             // the hand open
  slide.drop(p);                                                     // the rows as the page has them
  setTimeout(() => { if (!s.held) document.getElementById("bar").classList.remove("rows-open"); }, TIMES.join);  // landed
  if (s.el.hasPointerCapture(h.id)) s.el.releasePointerCapture(h.id);  // the pointer free
}

