// The pointer's way to the quick commands while the person's setting keeps them closed: an arrow in the window's lower
// right corner, as large as those of the Files tree, level with the last line of what stands there, where no text reaches. It
// points up while they are closed and down while they are open, in one place for both (in their line's own margin
// then), and a press does what the reserved chord does (`js/keys` `run`): it opens them with the keys in the
// list, or closes them and gives the keys back. It is not at the window's very edge, where a desktop has its dock or its
// own hold on the window's size, and it needs no rest of the pointer, as the edge's peek does (`js/peek`).
// `js/layout` says when it is drawn: with the setting `asked`, not in the session alone (there the fold brings the
// manager back) and not under a panel (its Esc brings the window back). No setting of its own.
import { write } from "./aria.js";                                   // what a reader is told
import { control, icon } from "./look.js";                           // the small control and its icon
import { chordOf } from "./menu_entries.js";                         // a chord as the key menu draws it
import { getState, subscribe } from "./store.js";                    // the key map, as pushed

const SHOW = ["Show the quick commands", "chevron-up"], HIDE = ["Hide the quick commands", "chevron-down"];  // its name, its sign
const s = { arrow: null, open: false };                              // the control, built once; whether they are open

/**
 * Build the arrow once, hidden, in `#app`.
 * @param {HTMLElement} root the `#app` element
 * @param {function(): void} press what the reserved chord does
 */
export function mount(root, press) {
  s.arrow = control(icon(SHOW[1]), SHOW[0], press);                  // a 24 px box, the sign drawn in it
  s.arrow.classList.add("quick-arrow");                              // centre.css
  s.arrow.hidden = true;                                             // until the setting keeps them closed
  write(s.arrow, { "aria-controls": "keymenu", "aria-expanded": "false" });  // what it opens
  s.arrow.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  root.append(s.arrow);                                              // out of the flow
  subscribe(named); named();                                         // a changed key is said as changed
}

/**
 * Show or hide the arrow and turn it, as `js/layout` decides at each draw.
 * @param {boolean} shown the setting keeps the quick commands closed, in the manager, with no panel open
 * @param {boolean} open they stand in the window now
 */
export function draw(shown, open) {
  if (!s.arrow) return;                                              // before the page is built
  if (s.arrow.hidden === shown) s.arrow.hidden = !shown;             // only when it changed
  if (s.open === open) return;                                       // it points the right way
  s.open = open;
  s.arrow.replaceChildren(icon((open ? HIDE : SHOW)[1]));            // down, or up
  write(s.arrow, { "aria-expanded": String(open) });
  named();
}

/** Its name, and its hint with the chord that does the same. */
function named() {
  const words = (s.open ? HIDE : SHOW)[0], state = getState(), chord = state ? chordOf(state.keys, "unfold") : "";
  write(s.arrow, { "aria-label": words });
  s.arrow.title = chord ? `${words} · ${chord}` : words;             // `ctrl+q`
}
