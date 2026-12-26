// The last line of New session, `or resume one`, and what it folds: the chosen folder's past conversations
// (`js/panel_resume`), the sessions that run elsewhere (`js/panel_elsewhere`), then the row that opens the CLI's own
// agent view (`js/panel_agents`), there only while the account it opens on is the chosen one: the first that offers a
// view, as the backend opens it. The line says how many there are, and is there only when there is something; with the
// agent view alone it names that. A press, ↵ or space opens it in place, below; nothing over it moves. ↓ from it enters
// the first section drawn, ↓ from a section's last row the next one, ↑ the one above it, else the line. Each section
// draws what the backend answered; nothing is decided here.
import { write } from "./aria.js";                                   // what a reader is told
import { icon, span } from "./look.js";                              // the small builders
import * as agents from "./panel_agents.js";                         // the CLI's agent view, the last stop
import * as elsewhere from "./panel_elsewhere.js";                 // sessions outside the app
import * as resume from "./panel_resume.js";                         // the chosen folder's past conversations
import { nameOf } from "./sources.js";                               // what a CLI is called
import { getState } from "./store.js";                               // the last push

const CAP = 50;                                                      // as many as are answered (`usecases/resumable`)
let t = null;                                                        // for the panel that is open

/**
 * Mount the tail for a panel just opened, folded.
 * @param {{prompt: function(): void, close: function(): void, opened: function(string): void, toPane: function(): void,
 *   said: function(string): void, send: function(function(string): void): void}} hooks give the prompt the keys; close
 *   the panel; a session opened, by its row's key, or a launch shown in the pane: closed, the keys there; say a line in
 *   the panel's words; send the agent view's press (its words said through the function given)
 * @returns {HTMLElement[]} the line, and what it folds under it
 */
export function mount(hooks) {
  const line = document.createElement("div"), fold = document.createElement("div");
  line.className = "resume-line"; fold.className = "resume-fold";    // panel_new.css
  line.tabIndex = 0;
  line.hidden = fold.hidden = true;                                  // until there is something
  line.append(span("resume-word"), span("resume-count"), icon("chevron-right"), icon("chevron-down"));
  write(line, { role: "button", "aria-expanded": false });
  t = { line, fold, hooks, open: false, waits: true, view: false };
  const back = () => line.focus(), { close, opened, toPane, said } = hooks;
  fold.append(resume.mount({ back, next: () => elsewhere.enter() || agents.enter(), close, opened, toPane, said, changed: draw }),
    elsewhere.mount({ back: () => resume.enter(true) || back(), next: () => agents.enter(), close, opened, changed: draw }));
  if (viewed() !== null) fold.append(agents.mount({ send: hooks.send, close, cli: nameOf(getState(), viewed()),
    back: () => elsewhere.enterLast() || resume.enter(true) || back() }));  // the last stop
  line.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  line.addEventListener("click", toggle);
  line.addEventListener("keydown", onKey);
  return [line, fold];
}

/** @returns {HTMLElement[]} the line, where it is there: a stop for the keys */
export function stops() {
  return t.line.hidden ? [] : [t.line];
}

/**
 * The folder and the account chosen now, handed to the past conversations and to the agent view's row.
 * @param {string|null} folder the folder, absolute; null: none
 * @param {string} source the account's id
 * @param {boolean} waits the account is not known yet: the line keeps what it says
 */
export function show(folder, source, waits) {
  t.waits = waits;
  t.view = viewed() !== null && source === viewed();                 // the view of another account is not drawn
  resume.show(folder, source);                                       // its conversations, asked once settled
  agents.show(t.view);
  draw();
}

/** The line as the sections are now: gone with nothing in them, as it was while an answer is on its way. */
function draw() {
  const here = resume.counted(), there = elsewhere.counted(), { line, fold } = t;
  if (t.waits || here === null) return;                              // the last words stay
  const said = [here.rows && (here.rows >= CAP ? `the last ${here.rows} here` : `${here.rows} here`),
    there && `${there} elsewhere`].filter(Boolean).join(", ");       // how many, and where
  const some = Boolean(said || here.note);                           // else the view alone
  const word = some || !t.view ? "or resume one" : `or open ${nameOf(getState(), viewed())}'s agent view`;
  const [first, count] = line.children, had = line.contains(document.activeElement) || fold.contains(document.activeElement);
  if (first.textContent !== word) first.textContent = word;
  if (count.textContent !== said) count.textContent = said;
  line.hidden = !some && !t.view;
  fold.hidden = line.hidden || !t.open;
  if (line.hidden && had) t.hooks.prompt();                          // never left on what is not there
  write(line, { "aria-expanded": t.open, "aria-label": [word, said].filter(Boolean).join(", ") });
  line.classList.toggle("open", t.open);
}

/** A press: open, or folded again. */
function toggle() {
  t.open = !t.open;
  if (!t.open && t.fold.contains(document.activeElement)) t.line.focus();  // its rows go
  draw();
}

/**
 * The line's keys: ↵ and space as a press, ↓ into what is open under it; the rest is the panel's.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (event.ctrlKey || event.altKey || event.metaKey) return;        // a chord: the window's
  if (event.key === "Enter" || event.key === " ") toggle();
  else if (event.key !== "ArrowDown" || !t.open || !enter()) return;
  event.preventDefault();
  event.stopPropagation();
}

/**
 * The account whose agent view the row opens.
 * @returns {string|null} the first that offers one; null: none does, or its CLI is not on this computer
 */
function viewed() {
  const one = getState().sources.find((source) => source.can.includes("agent_view"));  // in their order,
  return one && one.lacks !== "program" ? one.id : null;             // as `agent-view` opens it; its CLI is not here: none
}

/**
 * The keys into the first section drawn, from the top.
 * @returns {boolean} whether one is drawn
 */
function enter() {
  return resume.enter() || elsewhere.enter() || agents.enter();      // in their order
}
