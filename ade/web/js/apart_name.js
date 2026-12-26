// A session brought back by its name: the name in its own window's bar is dragged onto the list of the main window. Between
// two windows only the browser's own drag is heard, on every system, so this is one, and what it carries is the
// session's key in a kind of this app's alone: no other program, no field and no terminal takes it. Both halves are
// here: the own window's page gives the name away (`gives`), the main window's list takes it (`takes`), says so while
// the name is over it (`takes-back`, apart.css), and brings the session back as `b` does (`js/apart_out`): it goes
// on working, and it stays in the list. Let go anywhere else, nothing happens.
import { bring } from "./apart_out.js";                             // the way back
import { isOut } from "./own_window.js";                            // which sessions are out
import { getState } from "./store.js";                              // the last push

const KIND = "application/x-haides-session";                        // what is carried: a row's key
const OVER = "takes-back";                                          // the list's class under the name

/**
 * The own window's half.
 * @param {HTMLElement} el the session's line in the bar: it lives as long as the page; its name is what the hand takes
 * @param {function(): void} done gives the keys back to the session, which a press on the bar took
 */
export function gives(el, done) {
  el.draggable = true;                                              // the browser's own drag
  el.addEventListener("dragstart", (event) => {
    const state = getState();                                       // as this window has it
    if (!state) return event.preventDefault();                      // whose it is is not known yet
    event.dataTransfer.setData(KIND, state.view.selected);          // its session, and nothing a program could paste
    event.dataTransfer.effectAllowed = "move";                      // from this window to that one
  });
  for (const kind of ["mouseup", "dragend"]) el.addEventListener(kind, done);  // a press alone, or let go somewhere
}

/**
 * The main window's half.
 * @param {HTMLElement} list `#sessions`
 */
export function takes(list) {
  for (const kind of ["dragenter", "dragover"]) list.addEventListener(kind, (event) => {
    if (!carries(event)) return;                                    // a file, a text: not the list's
    event.preventDefault();                                         // it may be let go here
    event.dataTransfer.dropEffect = "move";                         // as the pointer says
    list.classList.add(OVER);                                       // and the list
  });
  list.addEventListener("dragleave", (event) => {
    if (!(event.relatedTarget instanceof Node && list.contains(event.relatedTarget))) list.classList.remove(OVER);  // out
  });
  list.addEventListener("drop", (event) => {
    if (!carries(event)) return;                                    // not the list's
    event.preventDefault();                                         // no page opened by it
    list.classList.remove(OVER);                                    // as at rest
    const key = event.dataTransfer.getData(KIND);                   // whose name
    if (isOut(getState(), key)) bring(key);                         // back meanwhile: nothing to do
  });
}

/** @param {DragEvent} event a drag over the list @returns {boolean} whether it carries a session's name */
function carries({ dataTransfer }) {
  return dataTransfer !== null && dataTransfer.types.includes(KIND);  // all that is told before the drop
}
