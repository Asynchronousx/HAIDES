// A Markdown file drawn formatted in the file pane: the pieces the backend parsed it into (`file-formatted`,
// `model/markdown`), each one an element, its words in `textContent`. The file is someone's text, never the page's own:
// nothing in it becomes HTML, a style, an id or an address the page loads. What the backend did not know, HTML
// included, stays as it was written. A link is pressed as one on the session's screen is: an address goes through
// `open-link` (checked there, then the browser's), a file of the checkout opens in the pane (`open-file`; Ctrl+click
// shows it in its folder, `reveal-file`), a heading of the same file is scrolled to; on hover it says where it leads,
// which its words may not. Each block that stands in no other carries the line of the file it starts on (`data-line`),
// so that the switch in the pane's head keeps the place (`js/file_place`); the lines' numbers are in the text view.
import { sendCommand } from "./api.js";                              // the one way out
import { div } from "./diff.js";                                     // the small builder
import { toElement } from "./file_place.js";                         // the pane scrolled to a heading
import { say } from "./keymenu.js";                                  // the page's message line
import { coloured, icon, span } from "./look.js";                    // the look's small builders
import { fillPictures, keepPictures } from "./picture.js";          // the pictures of the folder
import { reveal } from "./reveal.js";                                // the one way to the file manager
import { openFile } from "./panels.js";                              // a file opened, an open panel closed first

const LOOKS = { b: "md-strong", i: "md-emphasis", s: "md-struck", c: "md-code" };  // a run's letters → their classes
const SIDES = { left: "", center: "md-centre", right: "md-right" };  // a column's side → its class
const WIDE_FROM = 100;                                               // a list's number that needs more room

/** How each kind of block is drawn: its kind → what makes the element from it. */
const BLOCKS = {
  heading: (block) => {                                              // told by its weight, its rule, the room over it
    const el = words(div("md-heading"), block.runs);                 // its words
    el.dataset.level = block.level;                                  // 1 to 6 (markdown.css)
    el.dataset.anchor = block.anchor;                                // where a link of the file may lead; never an id
    el.setAttribute("role", "heading");                              // read as one
    el.setAttribute("aria-level", block.level);                      // with its level
    return el;                                                       // placed by the caller
  },
  text: (block) => words(div("md-text"), block.runs),                // a paragraph
  code: (block) => {                                                 // as written, in the syntax colours
    const el = sideways(div("md-block"), "Code");                    // its ground tells it to the eye
    el.append(...block.lines.map((pieces) => coloured(div("md-line"), pieces)));  // one line each
    return el;                                                       // placed by the caller
  },
  raw: (block) => div("md-raw", block.text),                         // HTML, a reference: as written
  rule: () => div("md-rule"),                                        // a line across
  quote: (block) => holding(div("md-quote"), block.blocks),          // what it holds, a line at its left
  list, table,                                                       // below
};

/**
 * This view as the pane asks for it (`js/drawers`): the file's blocks, then its pictures, one after the other, once it
 * stands in the pane; those already drawn go from the last drawing to this one.
 * @param {HTMLElement} el where the file goes
 * @param {{ok: boolean, result: object}} answer the table's answer (`model/state.FormattedState`)
 * @param {{session: string, toText: function(): void, shown: function(): boolean}} pane whose pictures; the file's text
 * @returns {{keep: function(HTMLElement): void, placed: function(): void}} what the pane calls as it places it
 */
export function draw(el, answer, { session, toText, shown }) {
  fillFormatted(el, answer, toText);                                 // its pieces
  return { keep: (body) => keepPictures(el, body), placed: () => { fillPictures(el, session, shown); } };  // no blank
}

/**
 * Draw a `file-formatted` answer into `el`: the file's blocks, then the way to what was left out. One without pieces
 * never comes here: the pane shows its text (`js/filepane`).
 * @param {HTMLElement} el where the file goes
 * @param {{ok: boolean, result: object}} answer the table's answer (`model/state.FormattedState`)
 * @param {function(): void} toText shows the file's text instead: what the line of a file not drawn whole does
 */
export function fillFormatted(el, answer, toText) {
  const { blocks, lines, more } = answer.result;                     // `FormattedState`
  const page = holding(div("md"), blocks), end = div("md-end");      // the file; where it ends
  if (lines) end.dataset.line = lines + 1;                           // after its last line (`js/file_place`)
  const rest = more ? [div("diff-page", "… more: show the text")] : [];  // the text has them all
  if (more) rest[0].addEventListener("click", toText);               // pressed: the other view
  el.replaceChildren(page, ...rest, end);                            // replaced whole
}

/**
 * Append each block drawn to `el`, with the line it starts on when it has one.
 * @param {HTMLElement} el the file, a quote or an item
 * @param {Array<object>} blocks `model/markdown.Block`
 * @returns {HTMLElement} `el`
 */
function holding(el, blocks) {
  for (const block of blocks) {                                      // from the top
    const made = BLOCKS[block.kind](block);                          // its element
    if (block.line) made.dataset.line = block.line;                  // the file's line
    el.append(made);                                                 // in order
  }
  return el;                                                         // placed by the caller
}

/**
 * What is scrolled sideways inside itself when it is wider than the pane: the browser makes it a stop of Tab then, and
 * a reader is told its name there.
 * @param {HTMLElement} el its box
 * @param {string} name what it holds
 * @returns {HTMLElement} `el`
 */
function sideways(el, name) {
  el.setAttribute("role", "group");                                  // one thing
  el.setAttribute("aria-label", name);                               // which
  return el;                                                         // filled by the caller
}

/**
 * A list: the browser's own numbers and marks, from its first number; a task's box in the mark's place.
 * @param {object} block a `list`
 * @returns {HTMLElement} the list
 */
function list(block) {
  const el = document.createElement(block.first === null ? "ul" : "ol");  // marks, or numbers
  if (block.first !== null) el.start = block.first;                  // its first number
  el.classList.toggle("md-loose", block.loose);                      // its items stand apart
  el.classList.toggle("md-wide", block.first !== null && block.first + block.items.length > WIDE_FROM);  // three digits
  for (const item of block.items) {                                  // one each
    const li = document.createElement("li");                         // its mark is the browser's
    if (item.done !== null) {                                        // a task
      const box = span("md-box");                                    // empty, or checked
      box.setAttribute("role", "img");                               // read as one word
      box.setAttribute("aria-label", item.done ? "done" : "to do");  // which
      if (item.done) box.append(icon("check"));                      // the family's
      li.classList.add("md-task");                                   // no mark beside the box
      li.append(box);                                                // before its words
    }
    el.append(li);                                                   // in order
    li.append(holding(div("md-item"), item.blocks));                 // what it holds
  }
  return el;                                                         // placed by the caller
}

/**
 * A table, scrolled sideways inside itself when it is wider than the pane.
 * @param {object} block a `table`
 * @returns {HTMLElement} its box
 */
function table(block) {
  const { aligns, head, rows } = block.table;                        // `model/markdown.Table`
  const el = document.createElement("table"), box = sideways(div("md-table"), "Table");  // the table; what scrolls
  const row = (tag, cells) => {                                      // one row: its cells, each on its column's side
    const line = document.createElement("tr");                       // a line
    cells.forEach((runs, i) => {                                     // left to right
      const cell = words(document.createElement(tag), runs);         // its words
      if (SIDES[aligns[i]]) cell.className = SIDES[aligns[i]];       // left when none is asked
      line.append(cell);                                             // in order
    });
    return line;                                                     // placed below
  };
  el.append(row("th", head), ...rows.map((cells) => row("td", cells)));  // the head first
  box.append(el);                                                    // the table inside its box
  return box;                                                        // placed by the caller
}

/**
 * Append a text's runs to `el`: plain text, or a span with the run's looks; the runs of one link in one pressed span.
 * @param {HTMLElement} el what holds the words
 * @param {Array<object>} runs `model/markdown.Run`
 * @returns {HTMLElement} `el`
 */
function words(el, runs) {
  let to = el, link = null;                                          // where the words go; the link they are in
  for (const run of runs) {                                          // in order
    if (JSON.stringify(run.link) !== JSON.stringify(link)) {         // another link, or none
      link = run.link;                                               // from this run on
      to = link ? linked(link) : el;                                 // its span, or the text again
      if (link) el.append(to);                                       // in its place
    }
    const looks = [...run.look].map((letter) => LOOKS[letter]);      // their classes
    const piece = looks.length || run.picture ? span(looks.join(" "), run.text) : run.text;  // never HTML
    if (run.picture) piece.dataset.picture = run.picture;            // a file of the folder, drawn there (`js/picture`)
    to.append(piece);                                                // in order
  }
  return el;                                                         // placed by the caller
}

/**
 * A link's span: where it leads on hover, followed at a click that selects no text.
 * @param {{kind: string, target: string, hint: string}} link `model/markdown.Link`
 * @returns {HTMLElement} the span, empty
 */
function linked(link) {
  const el = span("md-link");                                        // blue; a line under it on hover
  el.setAttribute("role", "link");                                   // read as one
  el.title = link.hint;                                              // the target, never the words
  el.addEventListener("click", (event) => {                          // pressed
    if (getSelection().isCollapsed) follow(link, el, event.ctrlKey || event.metaKey);  // not the end of a selection
  });
  return el;                                                         // filled by the caller
}

/**
 * Follow a link; what could not be done is said on the message line.
 * @param {{kind: string, target: string}} link where it leads
 * @param {HTMLElement} from its span
 * @param {boolean} folder Ctrl (Cmd on macOS) held: a file is shown in its folder
 */
function follow(link, from, folder) {
  if (link.kind === "heading") {                                     // of this file
    const all = [...from.closest(".md").querySelectorAll("[data-anchor]")];  // its headings
    const to = all.find((heading) => heading.dataset.anchor === link.target);  // compared, never looked up
    say(to ? "" : `no heading of this file is ${link.hint}`);        // said, or the line cleared
    if (to) toElement(from.closest(".file-body"), to);               // at the pane's top
    return;                                                          // nothing asked of the backend
  }
  const sent = link.kind === "web" ? sendCommand("open-link", { text: link.target })  // checked, then the browser's
    : folder ? reveal((more) => sendCommand("reveal-file", { path: link.target, ...more }))  // the file manager's
      : openFile({ path: link.target });                             // the pane's
  sent.then((answer) => {                                            // what came back
    const problem = answer.ok && answer.result ? answer.result.problem : null;  // a browser that could not start
    if (answer.ok && answer.result && answer.result.said) return;    // opened outside: said already
    say(answer.ok ? (problem ? problem.message : "") : answer.error);  // said, or the line cleared
  });
}
