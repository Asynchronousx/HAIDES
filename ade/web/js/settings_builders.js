// The settings panel's small builders (a part of `js/panel_settings`, apart so that the panel stays
// under its budget with room to grow): a group's head, one of the boxes, a 40 px line, a folding line and its end, a
// field box, a button, a refusal's line and a div. Each builds one element styled by settings.css or panel.css and
// decides nothing; the panel and its group modules place them. What a screen reader is told is written here for all of
// them: a head is a heading, a row's controls a group named by its word, a choice one of a set.
import { write } from "./aria.js";                                   // what a reader is told
import { icon, span } from "./look.js";                              // the look's small builders

/**
 * A group's head: its name, dim, 24 px (`.field-head`).
 * @param {string} text the name
 * @returns {HTMLElement} the head
 */
export function head(text) {
  const el = div("field-head");                                      // panel.css
  el.append(span("", text));                                         // as worded
  return write(el, { role: "heading", "aria-level": 2 });            // under the panel's title; placed by the caller
}

/**
 * One of the panel's boxes: its parts in a column framed by a 1 px line.
 * @param {string} name `look`, `alerts`, `start`, `more-row` or `more`
 * @param {...HTMLElement} parts top to bottom
 * @returns {HTMLElement} the box
 */
export function box(name, ...parts) {
  const el = div(`settings-box settings-box-${name}`);              // settings.css
  el.append(...parts);                                              // in order
  return el;                                                         // placed by the panel
}

/**
 * A 40 px row: the word at the left (dim), the controls at the right.
 * @param {string} word what it sets
 * @returns {{box: HTMLElement, end: HTMLElement}} its parts
 */
export function row(word) {
  const box = div("settings-line");                                  // 40 px, padding 0 12, gap 12
  const end = write(span("settings-end"), { role: "group", "aria-label": word });  // the controls, named by the word
  box.append(span("settings-word", word), end);                      // left to right
  return { box, end };                                               // by name
}

/**
 * Draw a row's choice: one button a value, the chosen one inverse; built once, so that a push moves nothing under a
 * pointer or a reader.
 * @param {{box: HTMLElement, end: HTMLElement}} r the row
 * @param {(string|Array)[]} offered each value, or a value, its word and a function that makes what stands before the
 *   word, in order
 * @param {string} chosen the value now
 * @param {function(string): void} onChoose called with the value pressed, the chosen one too
 */
export function choices(r, offered, chosen, onChoose) {
  const values = offered.map((one) => [one].flat());                 // each value, its word when it has another
  if (!r.end.firstChild) r.end.append(...values.map(([value, word = value, before]) => {  // built once
    const el = button("settings-btn", word, () => onChoose(value));  // a press sends it
    if (before) el.prepend(...before());                             // its signs
    return el;
  }));
  write(r.end, { role: "radiogroup" });                              // one of a set
  values.forEach(([value], i) => {                                   // each button
    const el = r.end.children[i], on = value === chosen;             // in the order built; the chosen one
    if (el.classList.contains("chosen") !== on) el.classList.toggle("chosen");  // inverse
    write(el, { role: "radio", "aria-checked": on });                // and told so
  });
}

/**
 * A folding 40 px row: a press on it opens or closes what it holds (the caller's elements, built and hidden while
 * closed); its end is drawn by `foldEnd`.
 * @param {string} word what it sets, or holds
 * @param {function(): void} onPress called at each press
 * @returns {{box: HTMLElement, end: HTMLElement}} its parts
 */
export function fold(word, onPress) {
  const r = row(word);                                               // one shape for every row
  r.box.classList.add("settings-fold");                              // pressed as a whole (settings.css)
  write(r.box, { role: "button" });                                  // read as a button, its value in its name
  write(r.end, { role: null, "aria-label": null });                  // the value, no controls
  r.box.addEventListener("click", onPress);                          // opens or closes
  return r;                                                          // by name
}

/**
 * Draw a folding row's end: its value, then the product's chevron, dim (right closed, down open).
 * @param {{box: HTMLElement, end: HTMLElement}} r the row
 * @param {boolean} open what it holds is shown
 * @param {...HTMLElement} value the row's value, left to right (none: the chevron alone)
 */
export function foldEnd(r, open, ...value) {
  r.end.replaceChildren(...value, icon(open ? "chevron-down" : "chevron-right"));  // the value, the chevron
  write(r.box, { "aria-expanded": open });                           // opened or closed
}

/**
 * A field box (`>` then the field, as the new-session prompt) whose Enter sends its value.
 * @param {string} cls its class
 * @param {string} placeholder what it takes
 * @param {function(string): void} onEnter called with the trimmed value
 * @returns {{box: HTMLElement, input: HTMLInputElement}} its parts
 */
export function field(cls, placeholder, onEnter) {
  const box = div(`prompt-box ${cls}`);                              // panel.css: 40 px, 1 px dim
  const input = document.createElement("input");                     // one line
  input.className = "settings-input";                                // the field's text
  input.placeholder = placeholder;                                   // what it takes
  input.setAttribute("aria-label", placeholder);                     // its name
  input.addEventListener("keydown", (event) => {                     // Enter sends
    if (event.key === "Enter" && input.value.trim()) { event.preventDefault(); onEnter(input.value.trim()); }
  });
  box.append(span("prompt-mark", ">"), input);                       // Claude Code's prompt sign, then the field
  return { box, input };                                             // by name
}

/**
 * A button of the panel (not focusable: the keys stay with the panel).
 * @param {string} cls its classes
 * @param {string} text its words
 * @param {function(): void} onClick what it does
 * @param {string} [title] its name, when the words are a sign
 * @returns {HTMLElement} the button
 */
export function button(cls, text, onClick, title) {
  const el = span(cls, text);                                        // styled by settings.css / panel.css
  el.setAttribute("role", "button");                                 // read as a button
  if (title) { el.title = title; el.setAttribute("aria-label", title); }  // a step's sign says what it does
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a field keeps its focus
  el.addEventListener("click", onClick);                             // what it does
  return el;                                                         // placed by the caller
}

/**
 * A line that says a refusal as written.
 * @param {string} cls its other classes
 * @param {string} text the backend's words
 * @returns {HTMLElement} the line
 */
export function said(cls, text) {
  const el = div(`problem ${cls}`.trim());                           // yellow (style.css)
  el.textContent = text;                                             // as written
  return el;                                                         // placed by the caller
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
export function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by the sheets
  return el;                                                         // placed by the caller
}
