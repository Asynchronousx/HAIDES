// The subagent strip in `#strip`: `main | <subagent> ◐ | <subagent> ✓` from `state.panels.strip`; choosing
// one sends `show-subagent` and shows its items (`subagent-items`) in place of the terminal.
// While `state.view.subagent` names one, the Session tab carries the class `agent`: the terminal and its note are
// hidden (never closed: the pty stays attached and `main` brings it back), and the subagent's prompts, text, tool
// calls and results are drawn read-only, read again every two seconds while shown so that a running one grows. With
// no subagent the strip is hidden and has no room; the session's first one brings its room, which stays, empty or not
// (`data-kept`, files.css), until another session is in front: a session's terminal changes its size for its subagents
// once at most. Marks, words and order are the backend's (`◐`, `✓`, `ended`).
// The strip is ONE line (207 entries once filled the pane): `main`, then as
// many entries as the line's width holds, then «… n more» as its last entry when some do not fit, which opens the
// list of the others (`js/strip_more`). The shown subagent is always on the line. The page measures only its own room.
// A push that changes nothing the strip draws changes nothing in it; an entry lives as long as its subagent is
// listed and is patched in place; one listener on the strip takes a press by the entry under the pointer at its
// down and at its up, whatever a push did meanwhile.
// A subagent's items are a text column, as the file pane's lines are: scrolled by the browser
// with no bar and no «… n more», so that an item taller than the view is read to its end. A re-read that brings the
// same items leaves every element as it is (an item is the one at its place: the list is append-only, with no id);
// the view follows the end only when it stood at the end.
// A screen reader is given a group of buttons, each subagent with its mark in a word and the shown one told apart; the
// items as they stand, their signs left to the eye or said in a word.
import { many, marked } from "./aloud.js";                           // a mark in a word; how many
import { sendCommand } from "./api.js";                              // the one way out
import { mute, write } from "./aria.js";                             // what a reader is told
import * as paneKeys from "./pane_keys.js";                         // `main` pressed: the keys are its terminal's
import * as panels from "./panels.js";                              // `show-subagent`, closing an open panel first
import { drawMark, span } from "./look.js";                          // the look's small builders
import { changed, place } from "./same.js";                          // what was drawn; entries kept in the page
import * as more from "./strip_more.js";                             // the list behind «… n more»

const REREAD_MS = 2000;                                              // a shown subagent's transcript, read again
const END_PX = 2;                                                    // within this of the bottom: at the end
const NOTE = "Read-only: a subagent of this session. Its permission prompts appear in main.";  // the view's last line
const ELSEWHERE = " It works in a worktree of its own.";            // its view says so
const MORE = "\u0001more";                                           // the key of «… n more» (no agent has it)
const parts = { strip: null, line: null, more: null, tab: null, view: null, items: null, note: null, problem: null };
const shown = { key: "", count: -1, timer: 0, said: [] };            // which subagent's items are drawn, what each says
const entries = new Map();                                           // agent (`""` for `main`) → its entry, kept
let roomOf = null;                                                   // the session whose room is kept
let listed = [];                                                     // the pushed entries, for the list behind
let pressed = null;                                                  // the entry's agent under the pointer at its down

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  parts.strip = el;                                                  // `#strip`
  parts.tab = el.parentElement;                                      // `#session-tab`: the terminal's place
  parts.line = document.createElement("div");                        // the one line of entries
  parts.line.className = "strip-line";                               // clips what does not fit (files.css)
  write(parts.line, { role: "group", "aria-label": "Subagents" });   // whose they are
  parts.more = span("more", "");                                     // «… n more», the line's last entry
  write(parts.more, { role: "button", "aria-haspopup": "dialog", "aria-expanded": false });  // it opens a list
  parts.more.dataset.agent = MORE;                                   // pressed by key, as an entry
  parts.more.hidden = true;                                          // until some do not fit
  el.append(parts.line);                                             // the strip holds its line
  el.hidden = true;                                                  // no subagent yet: no room
  more.mount(el, (agent) => pick(agent), (open) => write(parts.more, { "aria-expanded": open }));  // above the strip
  mountView(el);                                                     // a subagent's items, in the terminal's place
  el.addEventListener("pointerdown", (ev) => { pressed = ev.button === 0 ? agentAt(ev) : null; });  // by key
  el.addEventListener("pointerup", (ev) => {                         // the same entry under it: a press
    const agent = ev.button === 0 ? agentAt(ev) : null;              // the entry under the pointer now
    if (agent !== null && agent === pressed) (agent === MORE ? more.toggle() : pick(agent || null));  // `""`: main
    pressed = null;                                                  // used
  });
  new ResizeObserver(() => fit()).observe(parts.line);               // a new width holds more or fewer entries
}

/**
 * The view that shows a subagent's items in the terminal's place, built once.
 * @param {HTMLElement} el the strip's region
 */
function mountView(el) {
  parts.view = document.createElement("div");                        // the subagent's items
  parts.view.className = "agent-view";                               // at the terminal's margin
  write(parts.view, { role: "group" });                              // named by the one it shows
  parts.view.hidden = true;                                          // until one is shown
  parts.items = document.createElement("div");                       // the items: a text column
  parts.items.className = "items";                                   // fills the view, the browser scrolls it
  write(parts.items, { role: "document", "aria-label": "Transcript" });  // the browser makes it a stop of Tab then
  parts.problem = span("problem");                                   // a transcript that could not be read
  parts.note = span("agent-note");                                   // read-only, and why
  parts.view.append(parts.items, parts.problem, parts.note);         // top to bottom
  parts.tab.insertBefore(parts.view, el);                            // above the strip, where the terminal is
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const agent = state.view.subagent;                                 // the one shown, or null for `main`
  listed = state.panels.strip;                                       // as pushed, in the backend's order
  if (!changed("strip", { listed, agent, selected: state.view.selected })) return;  // drawn already
  keepRoom(state.view.selected, listed.length > 0 || Boolean(agent));  // from its first subagent on
  const kept = listed.length || agent ? [entry("main", "", !agent, null),  // `main` first
    ...listed.map((e) => entry(label(e), e.mark, e.agent === agent, e.agent))] : [];  // none: no entry
  place(parts.line, kept.length ? [...kept, parts.more] : []);       // «… n more» last
  for (const key of [...entries.keys()]) if (!entries.get(key).isConnected) entries.delete(key);  // gone
  if (parts.strip.hidden !== !kept.length) parts.strip.hidden = !kept.length;  // empty: nothing drawn
  fit();                                                             // as many as the line holds
  parts.tab.classList.toggle("agent", Boolean(agent));               // the terminal hidden, not closed
  parts.view.hidden = !agent;                                        // the items in its place
  const sub = listed.find((e) => e.agent === agent);                 // the shown one's entry
  parts.note.textContent = NOTE + (sub && sub.elsewhere ? ELSEWHERE : "");  // what the view is
  write(parts.view, { "aria-label": sub ? label(sub) : null });      // whose items they are
  const key = agent ? `${state.view.selected}\n${agent}` : "";       // the session and the subagent
  if (key !== shown.key) show(key, state.view.selected, agent);      // another one, or none
}

/**
 * The strip's room: kept from the first subagent of the session in front until another session is.
 * @param {string|null} session the selected row's key
 * @param {boolean} some it has a subagent now
 */
function keepRoom(session, some) {
  const kept = some || (session === roomOf && parts.strip.hasAttribute("data-kept"));  // had one since it is in front
  roomOf = session;                                                  // whose the room is
  if (parts.strip.hasAttribute("data-kept") !== kept) parts.strip.toggleAttribute("data-kept", kept);  // once
}

/**
 * Lay the line out: every entry measured in flow, then `main`, the shown one, and as many of the others in order as
 * fit beside «… n more»; the rest hidden and handed to the list behind it. Nothing is measured off screen (the Diff
 * tab, a panel): the line's own size change lays it out again when it shows.
 */
function fit() {
  const all = [...parts.line.children].filter((el) => el !== parts.more);  // `main`, then the subagents
  if (!all.length || !parts.line.getClientRects().length) return more.render(hiddenOf(all, new Set(all)));
  all.forEach((el) => show1(el, true));                              // every entry in flow, to be measured
  show1(parts.more, true);                                           // and the widest «… n more» there can be
  set(parts.more, `… ${all.length - 1} more`);
  const room = parts.line.clientWidth;                               // the line's own width
  const gap = parseFloat(getComputedStyle(parts.line).columnGap) || 0;  // between two entries
  const widths = all.map((el) => el.getBoundingClientRect().width);  // each entry's
  const whole = widths.reduce((a, b) => a + b, 0) + gap * (all.length - 1);  // every entry on one line
  const kept = whole <= room + 0.5 ? new Set(all) : keptBeside(all, widths, room, gap);  // what the line holds
  all.forEach((el) => show1(el, kept.has(el)));                      // the others hidden
  show1(parts.more, kept.size < all.length);                         // the hint, when some do not fit
  set(parts.more, `… ${all.length - kept.size} more`);               // how many
  write(parts.more, { "aria-label": `${many(all.length - kept.size, "more subagent")}` });  // in words
  more.render(hiddenOf(all, kept));                                  // the list behind it
}

/**
 * The entries the line holds beside «… n more»: `main`, the shown one wherever it is, then the others in order until
 * one does not fit.
 * @param {HTMLElement[]} all the entries, `main` first
 * @param {number[]} widths each entry's width, px
 * @param {number} room the line's width, px
 * @param {number} gap the gap between two entries, px
 * @returns {Set<HTMLElement>} the entries kept on the line
 */
function keptBeside(all, widths, room, gap) {
  const on = Math.max(0, all.findIndex((el) => el.classList.contains("on")));  // the shown one (`main`: 0)
  const kept = new Set([all[0], all[on]]);                           // always on the line
  let used = widths[0] + (on ? gap + widths[on] : 0) + gap + parts.more.getBoundingClientRect().width;  // and the hint
  for (let i = 1; i < all.length; i += 1) {                          // the others, in order
    if (i === on) continue;                                          // counted already
    if (used + gap + widths[i] > room + 0.5) break;                   // the first that does not fit: the rest go too
    kept.add(all[i]);                                                // on the line
    used += gap + widths[i];                                         // its room taken
  }
  return kept;                                                       // in the page's order
}

/**
 * The entries not on the line, as the list behind «… n more» draws them.
 * @param {HTMLElement[]} all the entries, `main` first
 * @param {Set<HTMLElement>} kept those on the line
 * @returns {{agent: string, words: string, mark: string, on: boolean}[]} in the strip's order
 */
function hiddenOf(all, kept) {
  const out = [];                                                    // the others
  for (const el of all) {                                            // in order
    if (kept.has(el) || !el.dataset.agent) continue;                 // on the line (`main` always is)
    const e = listed.find((x) => x.agent === el.dataset.agent);      // its pushed entry
    if (e) out.push({ agent: e.agent, words: label(e), mark: e.mark, on: el.classList.contains("on") });
  }
  return out;                                                        // for `js/strip_more`
}

/**
 * Show or hide one entry, touching it only when that changes.
 * @param {HTMLElement} el an entry
 * @param {boolean} on shown
 */
function show1(el, on) {
  if (el.hidden !== !on) el.hidden = !on;                            // only when it changes
}

/**
 * Write an element's text only when it differs.
 * @param {HTMLElement} el the element
 * @param {string} text its words
 */
function set(el, text) {
  if (el.textContent !== text) el.textContent = text;                // only when it changes
}

/**
 * Start (or stop) reading a subagent's items: at once, then every `REREAD_MS` while it is shown.
 * @param {string} key the session and the subagent, `""` for none
 * @param {string|null} session the selected row's key
 * @param {string|null} agent the subagent's id
 */
function show(key, session, agent) {
  clearInterval(shown.timer);                                        // the previous one's re-reads end
  Object.assign(shown, { key, count: -1, timer: 0, said: [] });      // nothing drawn yet
  parts.items.replaceChildren();                                     // the old items go
  parts.problem.textContent = "";                                    // and their problem
  if (!key || !session) return;                                      // `main`: nothing to read
  read(key, session, agent);                                         // at once
  shown.timer = setInterval(() => { if (!document.hidden) read(key, session, agent); }, REREAD_MS);  // as it grows
}

/**
 * Read a subagent's items and draw what changed; the view follows the end when it stood at the end (or at the first
 * draw), and stays where it is when the person scrolled up.
 * @param {string} key the session and the subagent, as `show` was given it
 * @param {string} session the selected row's key
 * @param {string} agent the subagent's id
 */
async function read(key, session, agent) {
  const answer = await sendCommand("subagent-items", { session, agent });  // read by the backend
  if (key !== shown.key) return;                                     // another one is shown by now
  parts.problem.textContent = answer.ok ? "" : answer.error;         // said, never an empty view
  if (!answer.ok) return;                                            // nothing to draw
  const box = parts.items;                                           // the column
  const atEnd = shown.count < 0 || box.scrollTop + box.clientHeight >= box.scrollHeight - END_PX;  // before drawing
  draw(answer.result);                                               // only the items that changed
  if (atEnd && box.scrollTop + box.clientHeight < box.scrollHeight - END_PX) box.scrollTop = box.scrollHeight;  // followed
  shown.count = answer.result.length;                                // drawn
}

/**
 * Make the column say `items`: an item that says what it said at its place keeps its element; one that changed is
 * filled again in place (a last item whose text grew); new ones are added after the old ones; none is rebuilt.
 * @param {object[]} items `model/state.ItemState`s, in order
 */
function draw(items) {
  const els = parts.items.children;                                  // the elements drawn, by place
  items.forEach((it, i) => {                                         // each item, at its place
    const said = JSON.stringify([it.kind, it.name || "", it.text]);  // what the item says
    if (said === shown.said[i] && i < els.length) return;            // the same at its place: left as it is
    if (i < els.length) fill(els[i], it);                            // changed: filled again in place
    else parts.items.append(fill(document.createElement("div"), it));  // new: after the old ones
    shown.said[i] = said;                                            // drawn
  });
  while (els.length > items.length) els[els.length - 1].remove();    // a shorter list: another file read
  shown.said.length = items.length;                                  // as drawn
}

/**
 * Fill one item's element as the session pane draws it: a prompt `> …` dim, text `● …`, a tool call `● Name(input)`
 * with its name bold, a result `⎿ …` dim and cut to a few lines (how much is drawn is the page's).
 * @param {HTMLElement} el the item's element, new or kept
 * @param {object} it `model/state.ItemState`
 * @returns {HTMLElement} the element
 */
function fill(el, it) {
  el.className = `item ${it.kind}`;                                  // styled by kind (files.css)
  if (it.kind === "prompt") el.replaceChildren(sign("> ", "prompt"), span("text", it.text));
  else if (it.kind === "tool") el.replaceChildren(span("dot", "● "), span("tool", it.name || "tool"), span("text", `(${it.text})`));
  else if (it.kind === "result") el.replaceChildren(sign("  ⎿  ", "result"), span("text", it.text));
  else el.replaceChildren(span("dot", "● "), span("text", it.text)); // the subagent's own words
  for (const dot of el.querySelectorAll(":scope > .dot")) mute(dot);  // the eye's alone
  return el;                                                         // placed in the column
}

/**
 * The dim sign an item starts with, said in a word: what the text after it is.
 * @param {string} drawn the sign
 * @param {string} word its word
 * @returns {HTMLElement} the sign
 */
function sign(drawn, word) {
  return write(span("lead", drawn), { role: "img", "aria-label": word });  // read as the word
}

/**
 * The words of a strip entry: `<type>: <description>`, either alone when the other is empty, else its id.
 * @param {object} e `model/state.StripState`
 * @returns {string} the words
 */
function label(e) {
  return [e.type, e.description].filter(Boolean).join(": ") || e.agent;  // as the meta file gives them
}

/**
 * One entry of the strip, the one kept for that agent patched in place (only its parts that changed); the shown one
 * inverse. A press on it is taken by the strip's own listener (`show-subagent`; no agent: `main`).
 * @param {string} words what it says
 * @param {string} mark `◐`, `✓`, `ended`, or `""` for `main`
 * @param {boolean} on whether it is the one shown
 * @param {string|null} agent the subagent's id, null for `main`
 * @returns {HTMLElement} the entry
 */
function entry(words, mark, on, agent) {
  const key = agent || "";                                           // `main` is `""`
  let el = entries.get(key);                                         // kept since the last push
  if (!el) {                                                         // a new one
    el = document.createElement("span");                             // 26 px, padding 0 10
    write(el, { role: "button" });                                   // read as a button
    el.dataset.agent = key;                                          // read by the listener and the harness
    el.append(span("words"), span("mark"));                          // the label; the mark
    entries.set(key, el);                                            // kept
  }
  const cls = `entry${on ? " on" : ""}`;                             // inverse while shown
  if (el.className !== cls) el.className = cls;                      // when it changed
  write(el, { "aria-label": marked(words, mark), "aria-current": on ? true : null });  // the shown one, told apart
  const [label, sign] = el.children;                                 // its two parts
  const text = mark ? `${words} ` : words;                           // a space before a mark
  if (label.textContent !== text) label.textContent = text;          // the label
  drawMark(sign, mark);                                              // or nothing for `main`
  if (sign.hidden !== !mark) sign.hidden = !mark;                   // `main` has none
  return el;                                                         // placed in the strip
}

/**
 * The agent of the entry under the pointer (`""` for `main`, `MORE` for «… n more»), or null outside every entry.
 * @param {PointerEvent} ev the press or its release
 * @returns {string|null} the entry's key
 */
function agentAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const el = hit && hit.closest("#strip .entry, #strip .more");      // its entry, or the hint
  return el ? el.dataset.agent : null;                               // by key, whatever was redrawn
}

/**
 * Show a subagent, or `main`, whose terminal has the keys then.
 * @param {string|null} agent the subagent's id, null for `main`
 */
async function pick(agent) {
  const answered = panels.showSubagent(agent ? { agent } : {});      // left out: `main`
  if (!agent) paneKeys.toFront(answered);                            // what is typed next is meant for it
  const answer = await answered;
  if (!answer.ok) parts.problem.textContent = answer.error;          // a refusal is said
}
