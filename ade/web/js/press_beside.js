// A press that means nothing takes the keys from nobody. The browser takes them from whatever has them when something
// is pressed that cannot have them: what is typed next is lost then or, in the main window, acts on the list, where
// one letter stops a session.
// Beside a terminal's text (the margin round it, the rest of a row under its last line) a press is one on the terminal,
// and on the frame of New session's prompt one on the prompt.
// Anywhere else the keys stay where they are when the place itself says that a press does nothing there: the pointer
// over it is the plain one, or the one of an edge that is dragged (`IDLE`), and nothing there can have the keys, be
// selected or be carried away. A place made later needs no word here. A field that ends at a press elsewhere does.
const ENDS = ".rename-field, .group-field, .name-field";             // a name typed over a row, a group, the session
const TAKES = "a[href], button, input, textarea, select, summary, iframe, [tabindex], [draggable=true]";
const IDLE = new Set(["auto", "default", "col-resize", "row-resize"]);  // pointers over what cannot be pressed

/**
 * Hold the rule for every place of the window, once.
 */
export function mount() {
  document.addEventListener("mousedown", (event) => {                // after what is pressed has had it
    if (document.activeElement?.matches(ENDS) || !idle(event.target)) return;
    event.preventDefault();                                          // the keys stay where they are
  });
}

/**
 * Whether a press on a place does nothing.
 * @param {EventTarget} at the lowest element there
 * @returns {boolean} true: nothing is pressed, selected or carried there, and it cannot have the keys
 */
function idle(at) {
  if (!(at instanceof Element) || at.closest(TAKES)) return false;
  const look = getComputedStyle(at);                                 // as the sheets say it, of the place or round it
  return look.userSelect === "none" && IDLE.has(look.cursor);
}

/**
 * A press on the box itself, beside what takes the keys in it, gives that the keys as one on a letter does.
 * @param {HTMLElement} box what holds a terminal's widget, or a field, with a margin of its own
 * @param {function(): void} focus gives them the keys
 */
export function beside(box, focus) {
  box.addEventListener("mousedown", (event) => {
    if (event.target !== box) return;                                // on what takes them: it does that by itself
    event.preventDefault();                                          // the browser would give them to nobody
    focus();
  });
}
