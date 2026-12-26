// The help control, for whoever does not know the window yet: a `?` drawn in a ring, in a 24 px box, that opens the
// help panel as the key `?` does (`ade:panel-press` with `help`, `js/panel_route`; pressed again it closes). Two stand in the window, built here
// alike: at the right end of the line over the session, before the fold control (`js/layout`), and in the top bar's
// right group while the session is alone, before the way back (`js/topbar`), so that help stays one press away while
// the key menu is hidden.
// A press on it never takes the focus, so that the panel's Esc gives the keys back where they were, as after the key
// `?`. It has no key of its own. Its hint also says the chord that opens the quick commands: no upper line shows it.
import { control, icon } from "./look.js";                           // the small control and its icon
import { chordOf } from "./menu_entries.js";                         // a chord as the key menu draws it
import { getState, subscribe } from "./store.js";                    // the key map, as pushed

const WORDS = "Help: what each part does";                           // its title and accessible name

/**
 * A new help control (each place builds its own).
 * @returns {HTMLElement} the control, placed by the caller
 */
export function helpControl() {
  const el = control(icon("circle-question-mark"), WORDS, () => document.dispatchEvent(new CustomEvent("ade:panel-press", {
    detail: "help" })));                                             // the help panel, or it closes, as with `?`
  el.dataset.opens = "help";                                         // lit while it is open
  el.classList.add("help-ctl");                                      // named for the sheets and the checks
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  const follow = (state) => {                                        // a changed key is said as changed
    const chord = state ? chordOf(state.keys, "unfold") : "";       // `ctrl+q`
    el.title = chord ? `${WORDS} · ${chord}: quick commands` : WORDS;  // its hint; its name stays the short one
  };
  subscribe(follow); follow(getState());                             // at every push, and now
  return el;                                                         // placed by the caller
}
