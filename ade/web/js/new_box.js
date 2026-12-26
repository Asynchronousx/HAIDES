// New session's box, as elements: the line `in … with …`, the prompt, the line `model … edits …` that ends with
// `esc close` and the start, and under each line the place of its open list (`js/new_values`). Under the box one line
// for what has to be said (`js/new_said`). Nothing is decided here; what each control does is `js/panel_new`'s.
// The start is never out of sight: an open list is as high as leaves it there, three lines at least (`room`), and where
// the box is still higher than the pane its last line stays at the pane's lower edge (panel_new.css).
import { write } from "./aria.js";                                   // what a reader is told
import { beside } from "./press_beside.js";                          // a press on a frame is one on what it holds
import { span } from "./look.js";                              // the small builders

const HINT = "what should it do? empty: it opens and waits for you";  // the prompt's words while it is empty

/**
 * Build it, empty.
 * @param {{start: function(): void, anyway: function(): void, cancel: function(): void}} acts what each control does
 * @returns {object} its elements by name: `el` the column, `box`, `lines` and `under` (over the prompt, under it),
 *   `prompt`, `go`, `anyway`, `said` (the line under the box) and its `words`
 */
export function build(acts) {
  const el = div("panel-new"), box = div("new-box");                 // the panel's one column; the frame
  const lines = [div("new-line new-top"), div("new-line new-low")], under = [div("new-under"), div("new-under")];
  const prompt = document.createElement("textarea"), field = div("prompt-box");
  prompt.className = "first-prompt";
  prompt.id = "new-first-prompt";                                    // read by the checks
  prompt.placeholder = HINT;
  prompt.rows = 1;                                                   // as high as its words from there (panel_new.css)
  write(prompt, { "aria-label": "First prompt" });
  field.append(span("prompt-mark", ">"), prompt);                    // a CLI's own prompt sign, then the text
  beside(field, () => prompt.focus());                               // round them too it is one box to write in
  const ends = span("new-acts"), go = button("start", acts.start), anyway = button("anyway", acts.anyway);
  ends.append(button("cancel", acts.cancel, "esc close"), go);       // together at the line's end
  lines[1].append(ends);
  anyway.textContent = "start anyway";
  const said = div("new-said"), words = span("new-words");
  said.append(words, anyway);
  box.append(lines[0], under[0], field, lines[1], under[1]);         // from its top to the start
  el.append(box, said);
  return { el, box, lines, under, prompt, go, anyway, said, words };
}

/**
 * How high the open list may be for the prompt and the start to stay in sight.
 * @param {object} parts as `build` gives it
 * @returns {number} px; may be too little for three lines: the list has them all the same
 */
export function room({ el, box, under }) {
  const panel = el.closest("#panel"), list = under.find((one) => !one.hidden);  // what holds the open one
  if (!panel || !list) return 0;
  const top = box.getBoundingClientRect().top - panel.getBoundingClientRect().top + panel.scrollTop;  // unscrolled
  return panel.clientHeight - top - (box.offsetHeight - list.offsetHeight);  // all of the box but the list
}

/**
 * One of the box's controls. The keys reach it by Tab where they can press nothing else that does the same.
 * @param {string} cls its class
 * @param {function(): void} run what it does
 * @param {string} [text] its words
 * @returns {HTMLElement} the control
 */
function button(cls, run, text = "") {
  const el = span(`act ${cls}`, text);
  if (cls !== "cancel") el.tabIndex = 0;                             // `esc` closes from everywhere
  write(el, { role: "button" });
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  el.addEventListener("click", run);
  el.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;          // the stops' (`js/new_keys`), the panel's
    event.preventDefault(); event.stopPropagation();                 // once
    run();
  });
  return el;
}

/**
 * A block.
 * @param {string} cls its classes
 * @returns {HTMLElement} the element
 */
function div(cls) {
  const el = document.createElement("div");
  el.className = cls;                                                // panel_new.css
  return el;
}
