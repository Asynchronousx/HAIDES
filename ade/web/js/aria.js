// What a screen reader reads of an element beside its text (ARIA): a role, a name, a state, a place in a list. One way
// to write it, so that nothing is written twice: a push draws every part of the page again, and a name written again is
// read again. The elements, their order and every word come from the caller; nothing here is drawn.
// The keys stay where the page puts them: a list, a menu or a field that holds them names the entry they are on
// (`point`), and the reader follows that name while the focus does not move. A list says each entry's place and how
// many there are (`listed`): one that scrolls by hiding what it has gone past would else be counted short.

const POINTED = "aria-activedescendant";                             // the holder's attribute: its entry's id
let made = 0;                                                        // the ids given here, numbered

/**
 * Write attributes of an element, each only when it differs; one given as null is taken away.
 * @param {Element} el the element
 * @param {Object<string, (string|number|boolean|null)>} values each attribute and its value
 * @returns {Element} the same element
 */
export function write(el, values) {
  for (const [name, value] of Object.entries(values)) {              // each one
    if (value === null) { if (el.hasAttribute(name)) el.removeAttribute(name); }  // taken away, once
    else if (el.getAttribute(name) !== String(value)) el.setAttribute(name, String(value));  // only what changed
  }
  return el;                                                         // for the caller's line
}

/**
 * Keep an element from the reader: a mark whose meaning the words beside it already say.
 * @param {Element} el the mark
 * @returns {Element} the same element
 */
export function mute(el) {
  return write(el, { "aria-hidden": true });                         // seen, never read
}

/**
 * The entry the keys of `holder` are on, named to the reader; the focus stays on `holder`.
 * @param {Element} holder the element that has the focus while its keys move over the entries
 * @param {?Element} entry the entry, inside it or in the list it controls; null: none
 * @returns {Element} the holder
 */
export function point(holder, entry) {
  return write(holder, { [POINTED]: entry ? idOf(entry) : null });   // by its id
}

/**
 * The entries of one list, or of one kind in it, in order: what each is, which is chosen, its place and how many they
 * are. A grid's rows are counted by the browser; what stands in one is its cells.
 * @param {Element[]} els the entries
 * @param {?string} [chosen] the class the chosen one is drawn in; null: nothing is ever chosen here
 * @param {string} [role] what each is
 */
export function listed(els, chosen = null, role = "option") {
  const grid = role === "row", state = role === "radio" ? "aria-checked" : "aria-selected";  // how a chosen one is told
  els.forEach((el, i) => {                                           // in the drawn order
    write(el, { role, [state]: chosen && el.classList.contains(chosen),  // whatever is hidden: its place among them all
      "aria-posinset": grid ? null : i + 1, "aria-setsize": grid ? null : els.length });
    for (const part of el.querySelectorAll(grid ? ":scope > :not(svg)" : ":scope > [role=gridcell]")) {  // its lines
      write(part, { role: grid ? "gridcell" : null });               // a grid's cells, and nothing in any other list
    }
  });
}

/**
 * The element's id, one given now when it has none.
 * @param {Element} el the element
 * @returns {string} its id
 */
export function idOf(el) {
  if (!el.id) el.id = `aria-${made += 1}`;                           // unique on the page, kept with it
  return el.id;                                                      // what another element names it by
}
