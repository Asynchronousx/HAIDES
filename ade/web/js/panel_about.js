// The About panel: the app's name, version, creator, repository and licence, from the product's own files (the
// person: «a about with creator/github/version»). It takes the centre pane like the other panels, in help's look: on
// top the mark and the wordmark, then help's rows (a name, then its words), then the notice, then `esc close`. At each
// opening it sends ONE `about`; until the answer arrives only the mark is drawn (no row from nothing), and a refusal is
// said as help says one (`about: <error>`). The backend decides every word: a value not chosen yet comes as a
// placeholder, drawn dim and dashed, and a press on it does nothing; a real repository's address is underlined and a
// press opens it (`open-link`). It has no key of its own: the mark opens it, and help's first line.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { giveBack, lend } from "./keys_here.js";                    // who had the keys gets them back
import { span } from "./look.js";                                    // the look's small builders
import { aboutMark, wordmark } from "./mark.js";                     // the 36-unit mark; the wordmark

const ROWS = ["version", "creator", "repository", "licence"];         // the answer's fields, in the panel's order
let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (region && event.detail !== null && event.detail !== "about") region = parts = null;  // this one is gone
});

/**
 * Show the panel over the centre pane and ask the backend once (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  lend();                                                            // who has the keys gets them back (opened again
                                                                     // while open: who had them before it)
  region = el;                                                       // the panel's place
  const built = build();                                             // its elements
  parts = built;                                                     // open from now on
  region.replaceChildren(built.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("about", "About");                                       // it takes the centre and names it
  built.box.focus({ preventScroll: true }); region.scrollTop = 0;    // Esc closes it; from its top
  sendCommand("about").then((answer) => { if (parts === built) draw(answer); });  // drawn while still this opening
}

/**
 * Hide the panel and give the centre pane back. Its own Esc gives the keys back to where they were when About was asked
 * for; an action that leaves for something else (`js/panels`) closes it without moving them.
 * @param {boolean} [focus] give the focus back (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  if (focus) giveBack();                                             // where they were
  return true;                                                       // it was open
}

/**
 * The panel's elements: the top (the mark, the wordmark once named), the rows, then `esc close`.
 * @returns {object} the elements by name
 */
function build() {
  const box = div("panel-help panel-about");                         // help's column (settings.css)
  box.tabIndex = -1;                                                 // takes the keys (Esc)
  write(box, { role: "document", "aria-labelledby": "pane-title" });  // words to read, named as the panel is
  box.addEventListener("keydown", (event) => {                       // the panel's keys
    event.stopPropagation();                                         // the key map is not asked
    if (event.key === "Escape") { event.preventDefault(); close(); } // `esc close`
  });
  const top = div("about-top");                                      // the mark, then the wordmark
  top.append(aboutMark());                                           // drawn at once
  const rows = div("about-rows");                                    // filled by the answer
  const foot = div("settings-foot");                                 // `esc close`
  const closer = span("act cancel", "esc close");                    // dim
  closer.setAttribute("role", "button");                             // read as a button
  closer.addEventListener("click", () => close());                   // as Esc
  foot.append(closer);                                               // alone
  box.append(top, rows, foot);                                       // reading order
  return { box, top, rows };                                         // by name
}

/**
 * Draw the answer: the wordmark named, one row per field, the notice; or the refusal, as written.
 * @param {object} answer the table's answer to `about`
 */
function draw(answer) {
  if (!answer.ok) return parts.rows.replaceChildren(said(`about: ${answer.error}`));  // said, nothing made up
  const about = answer.result;                                       // `model/about.AboutState`
  parts.top.append(wordmark(about.name));                            // the product's name, as outlines
  const lines = ROWS.map((field) => line(field, about[field], about.placeholders.includes(field),
    field === "repository" ? about.repository_url : null));          // each field as answered
  parts.rows.replaceChildren(...lines, line("", about.notice, false, null, "about-notice"));  // the notice, whole
}

/**
 * One row: the name in help's name column, the words dim; a placeholder dashed, a real address a link.
 * @param {string} name the field's name ("" for the notice)
 * @param {string} words its words, as answered
 * @param {boolean} placeholder drawn as a placeholder
 * @param {string|null} url an `https://` address a press opens, or null
 * @param {string} [cls] another class of the row (`about-notice`: its words wrap, settings.css)
 * @returns {HTMLElement} the row
 */
function line(name, words, placeholder, url, cls = "") {
  const el = div(`help-row ${cls}`.trim());                          // 24 px, as help's
  const what = span("help-what", words);                             // its words
  if (placeholder) what.classList.add("about-placeholder");         // given later: dim, dashed, inert
  if (url) {                                                         // a real repository
    what.classList.add("about-link");                                // underlined, in the text's colour
    what.setAttribute("role", "link");                               // read as a link
    what.addEventListener("click", () => sendCommand("open-link", { text: url }));  // the backend opens it
  }
  el.append(span("help-name", name), what);                          // name | words
  return el;                                                         // in the rows
}

/**
 * Say which panel takes the centre: the pane hides its tabs and shows the title, and the top line is told.
 * @param {string|null} name the panel, or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the top line redraws
}

/**
 * A line that says a refusal as written.
 * @param {string} text the backend's words
 * @returns {HTMLElement} the line
 */
function said(text) {
  const el = div("problem help-row");                                // yellow (style.css)
  el.textContent = text;                                             // as written
  return el;                                                         // in the rows
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by the sheets
  return el;                                                         // placed by the caller
}
