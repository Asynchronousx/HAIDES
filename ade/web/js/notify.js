// Desktop notifications while the window is hidden («Yes, when the window is hidden»).
// Which events exist and what they say are the backend's (`model/notify`, pushed as `state.events`); this module owns
// only what is local to the page: which events it has shown or passed, and what the browser lets it do.
// A page that loads takes the events already there as shown. For an event it has not shown, while the page is hidden
// or not in front (`document.hidden || !document.hasFocus()`, decided page by page) and the browser's permission is
// `granted`: one `Notification` whose `tag` is the event's number (two open pages show one), whose click brings the
// window forward and selects the row (a select through `js/panels`: an open panel closes first; it wakes and opens
// nothing). A page in front marks the event shown, with no bubble, and hands the events not shown yet to `js/notice`
// at every push (the line at the top of the window; nothing at load). An event is shown or passed once: one that could
// not be shown for lack of permission is not shown later. While the permission is not granted, the key menu's message
// line says so once per page, at the first event that would have been shown: never at load, never with no event.
// The browser's calls are caught: a browser with no `Notification`, or one that throws, never stops the page drawing.
// The tap: with the setting `sound` on, a push that brought events to a page hidden or behind plays ONE tap
// (`js/notice_sound`), as the line in front does, whether or not the
// permission let a bubble be made; each bubble is made `silent`, so that the system adds no sound of its own. A page
// with no key or press yet stays silent (`notice_sound.play` asks nothing of the audio before one). Two pages behind
// tap once each. An event of a session whose own window has the keyboard (`js/own_window`) is passed: its person sees
// it; the click on a bubble of one that is in a window of its own brings that window to the front.
import { show as showWindow } from "./apart_out.js";                // a session's own window, to the front
import { refused, say } from "./keymenu.js";                        // the message line; a refusal's words
import * as notice from "./notice.js";                              // the line at the top, in front
import { play } from "./notice_sound.js";                           // the soft tap, behind too
import { inFront, isOut } from "./own_window.js";                   // which sessions are out
import { select } from "./panels.js";                               // `select`, an open panel closed first
import { getState } from "./store.js";                              // whether a clicked one is out

const MISSING = "a notification could not be shown: the browser has not allowed them (settings › Notifications)";
const NONE = "a notification could not be shown: this browser has no desktop notifications";  // no `Notification`
const handled = new Set();                                           // the numbers shown or passed on this page
let loaded = false;                                                  // the first state has come
let told = false;                                                    // the missing permission was said on this page

/**
 * Draw the pushed state: show each event not shown yet, or pass it. Nothing is decided here but what the browser
 * lets this page do.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const all = state.events.filter((event) => !handled.has(event.number));  // not shown nor passed on this page
  for (const event of all) handled.add(event.number);               // shown or passed once
  const fresh = all.filter((event) => !inFront(state, event.key));  // its person sees it in its own window
  forget(state.events);                                              // numbers gone from the state never come back
  if (!loaded) { loaded = true; return; }                            // a page that loads: what is there was shown
  if (!document.hidden && document.hasFocus()) return notice.render(state, fresh);  // in front: the line at the top
  for (const event of fresh) show(event);                            // hidden or behind: a bubble each
  tap(state, fresh);                                                 // and one tap for them all
}

/**
 * The tap of a push that brought events to a page hidden or behind: one, whatever they say; none
 * with the setting `sound` off, or with no event of a kind the notice names.
 * @param {object} state `model/state.State`
 * @param {object[]} fresh the events not shown yet on this page
 */
function tap(state, fresh) {
  const known = fresh.some((event) => ["needs", "finished", "failed"].includes(event.kind));  // what a notice names
  if (known && state.settings.values.sound === "on") play();  // one tap; silent before a press
}

/**
 * One event while the page is hidden or behind: a bubble when the browser allows it, else the line says why, once.
 * @param {object} event `model/state.EventState`
 */
function show(event) {
  const allowed = permission();                                      // what the browser lets this page do
  if (allowed !== "granted") return tell(allowed === "none" ? NONE : MISSING);  // passed, said once
  try {
    const bubble = new Notification(event.title, { body: event.body, tag: event.number, silent: true });  // one per event; the tap is ours
    bubble.onclick = () => open(bubble, event.key);                  // the person clicks it
  } catch (error) {                                                  // a browser that refuses the call
    tell(`a notification could not be shown: ${error.message || error}`);  // said once, the page goes on
  }
}

/**
 * A click on a bubble: the bubble goes, the window comes forward, the row is selected (never opened); a refusal (the
 * row gone) is said in the message line as other refusals are.
 * @param {Notification} bubble the bubble clicked
 * @param {string} key the row's key
 */
function open(bubble, key) {
  try { bubble.close(); window.focus(); } catch (error) { /* the window stays where it is */ }  // forward
  if (isOut(getState(), key)) return showWindow(key);               // its own window comes forward instead
  select({ session: key }).then((answer) => { if (!answer.ok) say(refused("select", answer.error)); });  // selected
}

/**
 * The browser's permission: `granted`, `default`, `denied`, or `none` when it has no `Notification` (or reading it
 * throws).
 * @returns {string} the permission
 */
function permission() {
  try { return typeof Notification === "undefined" ? "none" : Notification.permission; } catch (error) { return "none"; }
}

/**
 * Say once on this page why a notification was not shown.
 * @param {string} text the words
 */
function tell(text) {
  if (told) return;                                                  // once per page
  told = true;                                                       // from now on, silent
  say(text);                                                         // the key menu's message line
}

/**
 * Drop the numbers the state no longer carries: an event's number is never reused, so it cannot come back.
 * @param {object[]} events `state.events`
 */
function forget(events) {
  const carried = new Set(events.map((event) => event.number));      // the numbers pushed now
  for (const number of handled) if (!carried.has(number)) handled.delete(number);  // gone for good
}
