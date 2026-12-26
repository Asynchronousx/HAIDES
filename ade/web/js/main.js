// Boot: open the state socket, hand each pushed state to the store, and load each extension the state
// lists. The page's modules are mounted here, each in its region of index.html.
// `js/layout` shows what `state.view` says of the wings and the tab, and `js/theme` sets the palette's variables;
// this module routes where the focus goes (`ade:focus`); which panel opens is `js/panel_route`'s.
import { onPageLink, openState } from "./api.js";                    // the sockets; what the page says of them
import * as apartName from "./apart_name.js";                       // a session brought back by its name
import * as apart from "./apart.js";                                // the page of a session's own window
import * as appMenu from "./app_menu.js";                           // the application's own menu
import * as barSplit from "./bar_split.js";                          // the bar's two sections balanced, resizable
import * as card from "./card.js";                                   // the pane's card where it shows no terminal
import * as cliRow from "./cli_row.js";                              // the row of the CLIs' signs, the robot's
import * as editAll from "./edit_all.js";                            // what a hide of every session does, under the head
import * as account from "./account_menu.js";                        // the box of the CLIs and the accounts
import * as closing from "./closing.js";                             // the question of a closing window
import * as contextMenu from "./context_menu.js";                    // no browser menu but over a field
import * as diff from "./diff.js";                                   // the Diff tab (it draws each pushed state)
import * as dropFile from "./drop_file.js";                          // a file dropped on the terminal
import * as edit from "./edit.js";                                   // the list's edit mode
import * as filter from "./filter.js";                               // the filter's line
import * as filepane from "./filepane.js";                           // the file pane (it draws each pushed state)
import * as files from "./files.js";                                 // the Files tree
import * as hiddenSaid from "./hidden_said.js";                      // the way back of a session just hidden
import * as inputText from "./input_text.js";                        // a text put in the session's input
import * as keyLands from "./key_lands.js";                          // where a key acts
import * as keymenu from "./keymenu.js";                             // the key menu
import * as keysHere from "./keys_here.js";                          // where the keys go
import * as keys from "./keys.js";                                   // the key map
import * as launchLayer from "./launch_layer.js";                    // the launch layer's one step at its going
import * as layout from "./layout.js";                               // the wings and their controls
import * as lead from "./lead.js";                                    // the session that leads the others
import * as links from "./links.js";                                 // a Shift+click on the screen
import * as linkHover from "./link_hover.js";                        // a plain click on a confirmed link
import * as marks from "./marks.js";                                 // the notice of an outside command
import * as paneKeys from "./pane_keys.js";                         // the pane's keys under a loader
import * as noticeSound from "./notice_sound.js";                   // the notice's soft tap, for the harness
import * as nameAbove from "./name_above.js";                        // the name of a session shown alone
import * as notify from "./notify.js";                               // desktop notifications while hidden
import * as added from "./new_added.js";                             // one more account, asked for in New session
import * as panelNew from "./panel_new.js";                          // the new-session panel
import * as panelHelp from "./panel_help.js";                        // the help panel
import * as panelSettings from "./panel_settings.js";                // the settings panel
import * as panelRoute from "./panel_route.js";                      // which panel opens, and what a second press does
import * as panelTab from "./panel_tab.js";                          // Tab while a panel is open
import { id as ownWindow } from "./own_window.js";                  // whose page this is
import * as peek from "./peek.js";                                  // a hidden region shown at its edge
import * as popupMenu from "./popup_menu.js";                       // the menu at a point (the Files rows')
import * as pressBeside from "./press_beside.js";                   // a press that means nothing
import * as quickArrow from "./quick_arrow.js";                      // the quick commands' arrow at the window's corner
import * as scrollBars from "./scroll_bars.js";                      // thin thumbs over the scrolled regions
import * as sessions from "./sessions.js";                           // the session list
import * as rowBox from "./row_box.js";                              // a row's facts, at a rest of the pointer
import * as groupMenu from "./group_menu.js";                        // the menu of a group's line
import * as sessionsMenu from "./sessions_menu.js";                  // the session rows' menu
import * as shell from "./shell.js";                                 // the shell's drawer
import * as shellTab from "./shell_tab.js";                          // the Shell tab
import * as loginLeave from "./login_leave.js";                      // Esc over a CLI's sign-in
import * as startLater from "./start_later.js";                      // a start that waits for its login
import { getState, setState, subscribe } from "./store.js";          // the pushed state
import * as strip from "./strip.js";                                 // the subagent strip
import * as switcher from "./switcher.js";                           // the box to choose a session
import * as theme from "./theme.js";                                 // the palette's variables, the widget's theme
import * as terminal from "./terminal.js";                           // the widget
import * as title from "./title.js";                                 // the window's title
import { tell } from "./told.js";                                    // the line a screen reader hears
import * as toldPushes from "./told_pushes.js";                      // what a push changes by itself, told there
import * as topbar from "./topbar.js";                               // the window's top bar
import * as topline from "./topline.js";                             // the one line over the session
import * as typeAhead from "./type_ahead.js";                        // what is typed before a session is there
import * as updateLine from "./update_line.js";                      // the update line, the key menu's left

const loaded = new Set();                                            // extensions already asked for
const $ = (id) => document.getElementById(id);                       // a region by its id

/**
 * An extension's address when it has the one form the backend also tests (`usecases/layer_seam.ADDRESS`): a module
 * directly under `layer/`, the installed layer's own files. Anything else throws, so it is never imported.
 * @param {string} module the address the state lists
 * @returns {string} the same address
 */
function extensionAddress(module) {
  if (typeof module !== "string" || !/^\.\.\/layer\/[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.m?js$/.test(module)) {
    throw new TypeError("not an extension's address");               // another form: refused here too
  }
  return module;                                                     // relative to js/: `../layer/<file>`
}

/**
 * Load every extension the state lists, once each: a module of the installed layer that exports `mount()` (the
 * backend decides which, the page only loads what it is told, and only in the one form).
 * @param {object} state `model/state.State`
 */
function loadExtensions(state) {
  for (const extension of state.extensions) {                        // {name, module}
    if (loaded.has(extension.module)) continue;                      // already loading, loaded or refused
    loaded.add(extension.module);                                    // once
    try {
      import(extensionAddress(extension.module)).then((module) => module.mount());  // the one dynamic import
    } catch (error) {                                                // not of the one form: never requested
      continue;                                                      // the next one
    }
  }
}

/**
 * Draw one pushed state with every module of the page.
 * @param {object} state `model/state.State`
 */
function render(state) {
  const had = document.activeElement;                                // who has the keys, before anything is hidden
  layout.render(state);                                              // first: the modules measure what is shown
  theme.render(state);                                               // the palette's variables, before any drawing
  topbar.render(state);                                              // the bar's name at the zoom
  title.render(state);                                               // the window's title
  cliRow.render(state);                                              // which CLIs it shows: its room first
  hiddenSaid.render(state);                                          // the rows by name, for the line of a hide
  sessions.render(state);                                            // the list
  topline.render(state);                                             // the name, the tabs
  nameAbove.render(state);                                           // the same name, where the line is not there
  lead.render(state);                                                // the sign that lets it lead, its menu
  keymenu.render(state);                                             // the keys that apply
  updateLine.render(state);                                          // the update line
  keys.render(state);                                                // the key map
  panelNew.render(state);                                            // the folders, when open
  added.render(state);                                               // an account added from New session
  startLater.render(state);                                          // a start that waits for a login
  panelSettings.render(state);                                       // the settings, when open
  panelHelp.render(state);                                           // the key map, when open
  terminal.render(state);                                            // the pane's note, what is on screen
  shell.render(state);                                               // the shell's drawer
  shellTab.render(state);                                            // the Shell tab
  card.render(state);                                                // the card where no pty is shown
  paneKeys.render(state, had);                                       // whose the pane's keys are, once it is drawn
  marks.render(state);                                               // the notice of an outside command
  files.render(state);                                               // the Files tree
  strip.render(state);                                               // the subagent strip
  switcher.render(state);                                            // its entries, while open
  rowBox.render();                                                   // a row's facts, once both lists are drawn
  closing.render(state);                                             // a closing window's question, while it stands
  notify.render(state);                                              // the events not shown yet
  peek.render(state);                                                // the edge peek's setting
}

/**
 * Route the modules' two requests: the focus (`terminal`, `shell`, the drawer's, or `list`), here, and a panel to open.
 */
function route() {
  document.addEventListener("ade:focus", (event) => {                // where the keys go next
    const onShell = (getState() || { view: {} }).view.tab === "shell";  // the Shell tab takes the terminal's place
    if (event.detail === "terminal") return void (onShell ? shellTab.focus() : paneKeys.focus() || terminal.focus());
    if (event.detail === "shell") shell.focus(); else sessions.focus();  // the drawer's shell; or the bar
  });
  panelRoute.mount($("panel"));                                      // a panel asked for, by whatever asks
}

/**
 * What the browser harness reads of the page, under one name; nothing of the page reads it.
 */
function hooks() {
  window.__ade = { state: getState, screen: terminal.screenText, size: terminal.size,  // the browser harness's
                   cell: terminal.cell, focus: terminal.focus, selection: terminal.selection,  // one reading hook
                   shellScreen: shell.screenText };                  // the drawer's screen
  window.__ade.widget = terminal.widget;                             // the pane's widget, for the stream's counts
  window.__ade.shellSlotScreen = shell.slotScreen;                   // a place of the drawer's screen, by its number
  window.__ade.shellTabScreen = shellTab.screenText;                 // the Shell tab's screen
  window.__ade.noticeSounds = noticeSound.plays;                     // the notice's taps, as recorded
}

/**
 * Esc with nothing open over the page: a mode of the list ends, else a CLI's sign-in in the pane.
 * @returns {boolean} it was one of them
 */
const leave = () => edit.leave() || loginLeave.key();                // the list's first

/**
 * Start the page: the store follows the state socket, and the document says when the first state has arrived.
 */
export function boot() {
  const root = document.documentElement;                            // carries the page's own status
  layout.mount($("app"));                                            // the one control of the line, the handles
  keyLands.mount(); closing.mount($("app")); pressBeside.mount(); typeAhead.mount();  // before all that listen to keys: they hold them
  topbar.mount($("topbar"), $("app"));                               // the mark, the name, the session alone's group
  for (const part of [sessions, cliRow, editAll]) part.mount($("sessions"));  // the list; under its head, last first
  topline.mount($("tabs")); nameAbove.mount();                      // the line over the session; a session alone's name
  keymenu.mount($("keymenu"), keys.run); hiddenSaid.mount($("app"));  // its entries run as keys do; a hide's line
  quickArrow.mount($("app"), () => keys.run("unfold"));              // the pointer's way to it, as the reserved chord
  keysHere.mount($("app"));                                          // where the keys go, on the app's root
  updateLine.mount($("keymenu").querySelector(".menu-left"));        // the update line in its left cell
  keys.useModes({ takes: (v) => filter.takes(v) || edit.takes(v), closeLine: filter.close, leaveMode: leave,
                  enter: card.enter, edit: edit.toggle, filter: filter.open, clis: account.open, cliRow: cliRow.key });  // the filter first
  terminal.mount($("term"));
  shell.mount($("shell")); shellTab.mount($("shell-tab"));            // the shell's drawer, and its tab
  card.mount($("session-tab"));                                      // the card, before the terminal
  paneKeys.mount($("session-tab"), terminal.focus, terminal.typeAhead);  // the keys while the card stands over it
  marks.mount($("marks"));                                           // the notice of an outside command
  popupMenu.mount();                                                 // its box; the press that opens it, read first
  groupMenu.mount(); sessionsMenu.mount(); apartName.takes($("sessions"));  // a group's line, a row; a name let go on them
  files.mount($("files"));                                           // the Files tree
  barSplit.mount($("bar"));                                          // after its two sections: their split
  strip.mount($("strip"));                                           // the subagent strip
  switcher.mount($("app"), keys.openRow, keys.chordOf);              // after the strip's list; a press, a name
  lead.mount(keys.openRow);                                          // a press in its menu, as on a row
  rowBox.mount();                                                    // the box at a rest of the pointer on a row
  links.mount($("term"));                                            // a Shift+click on the screen
  linkHover.mount($("term"));                                        // a plain click on a confirmed link
  inputText.mount();                                                 // the keys it owes the terminal
  dropFile.mount($("term"));                                         // a file dropped on the screen
  diff.mount($("diff-tab"));                                         // it subscribes to the store itself
  filepane.mount($("filepane"));                                     // it subscribes to the store itself
  peek.mount(); scrollBars.mount();                                  // the window's edges; the thumbs' layer, under `body`
  contextMenu.mount();                                               // the browser's menu kept from the page
  keys.mount();                                                      // listens on the document
  appMenu.mount();                                                   // the application's own menu, where there is one
  panelTab.mount();                                                  // Tab never leaves an open panel
  route();                                                           // focus and panels
  hooks();                                                           // what the browser harness reads
  subscribe(loadExtensions);                                         // the extensions follow the state
  subscribe(render);                                                 // every module draws each state
  toldPushes.mount();                                                // after them: what it changed by itself
  subscribe(() => {                                                  // a state has been drawn from
    if (root.dataset.state !== "ready") launchLayer.handOver();      // once: the launch layer's breath to the card
    root.dataset.state = "ready";                                    // the layer goes (launch.css)
  });
  onPageLink((said) => link(root, said));                            // sockets that cannot reach the backend: said
  openState(setState);                                               // it opens again by itself after a close
  terminal.focus();                                                  // the home state is the session alone
}

/**
 * What the page says while its sockets cannot reach the backend (they open again by themselves, `js/reconnect`):
 * nothing for 2 s, then a quiet line, and from 30 s that the backend stopped, in the product's name (the page's own
 * name, `js/title`'s: never the title as it stands, which may count the sessions that need you); all of it gone at
 * the next open. The words are drawn by centre.css from the body's `data-link-words`; a screen reader is told them, and
 * that the link is back.
 * @param {HTMLElement} root the document's root, which carries the state as `data-link`
 * @param {string} said "", "reconnecting" or "stopped"
 */
function link(root, said) {
  const name = title.NAME;                                           // HAIDES, as index.html names the page
  const words = { reconnecting: "reconnecting…", stopped: `the ${name} backend stopped: restart ${name}` };  // by state
  if (words[said] || root.dataset.link) tell(words[said] || "connected again");  // told as it changes
  if (said) root.dataset.link = said; else delete root.dataset.link;  // the line, the banner, or nothing
  document.body.dataset.linkWords = words[said] || "";               // what the line or the banner says
}

if (ownWindow === null) boot();                                     // this module is the page's entry
else { hooks(); apart.boot((said) => link(document.documentElement, said)); }  // one session, and nothing else
