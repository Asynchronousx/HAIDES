// The Files section in `#files`: the tree of `state.panels.files`, one level at a time (`ls`), changed
// files marked, the folder's path and the branch beside the label. A click on a file sends `open-file` with the
// node's path in the checkout (the tree is the session's own folder, which may lie below the checkout's top).
// The backend lists, confines and marks; the page draws the listings it was pushed, asks `ls` for a folder the
// person opens and folds a folder away on its own (a fold is the page's, like a scroll: no command, no rule). A
// click on the label collapses the section (`collapse`); one on the branch's name hides it (`toggle-branch`). The
// head is quiet (the person: «too noisy … need to go on the git icon click»): the folder's path is words, and a LEFT
// press on the branch's icon (`git-branch`) is the one opener of the list under the head
// (`js/worktrees`), whose pick sends `worktree`; while the session's repository has more than one worktree, or the
// session worked in another checkout (`files.worktrees`), a dot on the icon says so, and a folder that is no repository
// shows `folders` in the branch's place (a left press only). Which folder Files shows is never changed on its
// own: only a pick changes it. A RIGHT press on the branch (its icon; its name too while shown) shows or hides the
// branch's name (`toggle-branch`, the person: «One of the two should open the menu, while the other should expand the
// name»), and the browser's own menu does not open; while the list is open that press only closes it (the list
// swallows every press outside it). While the name is hidden the list ends with «show the branch's name» too. The row
// of the file the file pane shows (`state.view.file`) draws as a selected session's row does (`open-row`, files.css),
// while that file is shown; a folder's row never does. While the selected session's tree is being read (`files` in
// `panels.pending`), the section is drawn with its title alone in the head and the sign where the rows go (`js/loading`),
// nothing of the session before. A right press on a row opens its menu of read acts, Ctrl+click (or Meta+click) on a
// row shows it in the file manager, and the Menu key opens the menu of the row under the pointer (`js/files_menu`).
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import * as loading from "./loading.js";                             // the sign while the tree is read
import * as panels from "./panels.js";                              // `open-file`, closing an open panel first
import { icon, kindIcon, span } from "./look.js";                    // the look's small builders
import * as filesMenu from "./files_menu.js";                       // a row's menu; Ctrl+click; the Menu key
import { hold } from "./pointed.js";                                 // the highlighted file (`o`)
import { changed } from "./same.js";                                 // what was drawn last
import { fitBranch, fitMiddle } from "./middle_cut.js";              // a long branch, a worktree's folder: cut inside
import { makeNativeList } from "./scroll_native.js";               // scrolled by the browser, no thumb drawn
import * as worktrees from "./worktrees.js";                         // the list under the head

const SVG = "http://www.w3.org/2000/svg";                            // the opener's hint and dot, in its drawing
const LIST_TITLE = "Worktrees, and folders this session worked in: the list";  // `folders`' hint: a left press only
const ICON_TITLE = `${LIST_TITLE}; right-click shows or hides the branch's name`;  // the branch's icon's hint
const NAME_TITLE = "click or right-click to hide it";                // the branch's name's hint, after the whole name
const OTHERS = "others exist";                                       // the dot, in words
const LEADS_OUT = "a link that leads out of the checkout: listed, not followed";  // why such a row opens nothing
const DOT = { cx: 18, cy: -2, r: 2 };                                // 4 px across, 1 px after a 15 px icon, 4 px above
                                                                     // it, in units of a pixel of such an icon
const MARKS = { added: "A", deleted: "D", modified: "M" };           // the mark's letter (look: `A` `D` `M`)
const closed = new Set();                                            // folders the person folded away, on this page
const parts = { region: null, head: null, label: null, problem: null, tree: null, list: null, rows: null, where: null,
  branch: null, branchName: null, whereText: null, other: null, folders: null, dots: [], sign: null,
  fitted: { name: "", ahead: "", folder: null } };                   // built once; updated in place; the head's words, whole
let current = null;                                                  // the last state drawn (a fold redraws it)
let said = "";                                                       // the last command's refusal, until the next

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  parts.region = el;                                                 // `#files`
  parts.head = document.createElement("div");                        // the label, the path, the branch
  parts.head.className = "section-head";                             // the shared head line
  buildHead();                                                       // once: a push never replaces what is clicked
  parts.problem = span("problem");                                   // notes and refusals, yellow
  parts.tree = document.createElement("div");                        // the tree's place
  parts.tree.className = "tree";                                     // 8 px under the head
  el.append(parts.head, parts.problem, parts.tree);                  // in the region
  parts.list = makeNativeList(parts.tree);                           // scrolled by the browser, says `… n more`
  parts.rows = parts.tree.querySelector(".list-body");               // a tree to a reader, once there is one
  parts.sign = loading.sign();                                       // one sign, put back while the tree is read
  new ResizeObserver(() => fitHead()).observe(parts.head);           // another width of the bar, another zoom
  worktrees.mount(parts.head, (item) => (item.showName ? send("toggle-branch")   // the name's row: shown again
    : send("worktree", item.own ? {} : { path: item.folder })));     // a folder picked, under the head
  filesMenu.mount((path) => send("open-file", { path }));            // «Open» is a plain click's act
  el.hidden = true;                                                  // nothing until a tree is pushed
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // kept for a fold
  const files = state.panels.files;                                  // the selected session's tree, or null
  const signed = !files && loading.waiting(state, "files");          // not read yet, its read under way: the sign
  const row = state.rows.find((r) => r.key === state.view.selected); // its folder as the person reads it
  if (!changed("files", { files, signed, collapsed: state.view.collapsed, selected: state.view.selected, said, file: state.view.file,
    branch: state.view.branch_shown, cwd: row ? [row.cwd, row.cwd_shown] : null, closed: [...closed],  // draws, and
    room: files && files.worktrees ? [state.view.wings, state.view.widths] : null })) return;  // a fitted folder's room
  const named = files && (files.branch || (files.worktrees && files.worktrees.commit));  // a branch or a commit
  worktrees.nameHidden(!!named && !state.view.branch_shown);         // its name hidden: the list's last row
  worktrees.render(files ? files.worktrees : null, state.view.selected);  // the list, drawn while open
  parts.region.hidden = !files && !signed;                          // an empty section takes no room
  if (!files && !signed) return;                                     // nothing selected, or no read under way
  const collapsed = state.view.collapsed.includes("files");          // the label folded it
  parts.region.classList.toggle("collapsed", collapsed);             // gives its room to the others
  write(parts.label, { "aria-expanded": !collapsed });               // folded, or not
  write(parts.rows, { role: files ? "tree" : null, "aria-label": files ? "Files" : null });  // not while it is read
  if (!files) return drawSign(collapsed);                            // its read under way: the title and the sign
  drawHead(state, files);                                            // path, branch
  parts.problem.textContent = [...files.notes.map((n) => n.message), said].filter(Boolean).join("\n");  // said
  parts.problem.title = files.notes.map((n) => n.raw).filter(Boolean).join("\n");  // the system's words, on hover
  parts.tree.hidden = collapsed;                                     // the head stays
  if (!collapsed) parts.list.setRows(lines(files, state.view.selected, state.view.file));  // the tree, depth first
}

/**
 * The section while the selected session's tree is read: the head's title alone (nothing that the last head and the
 * last tree wrote: the path, the branch, the folders' opener, the dots, the notes), the sign where the rows go, so that
 * the bar's split counts it as a one-line tree (`js/bar_split`) and the head does not move when the rows come.
 * @param {boolean} collapsed the label folded the section: its head alone
 */
function drawSign(collapsed) {
  parts.whereText.textContent = parts.other.textContent = parts.branchName.textContent = "";  // no words of before
  parts.fitted = { name: "", ahead: "", folder: null };              // nothing to cut
  parts.where.title = "";                                            // no path on hover
  parts.branch.hidden = parts.folders.hidden = true;                 // no branch, no folders' opener
  parts.dots.forEach((dot) => dot.toggleAttribute("hidden", true));  // no dot
  parts.problem.textContent = parts.problem.title = "";              // no note, no refusal
  parts.tree.hidden = collapsed;                                     // the head stays
  parts.list.setRows([parts.sign]);                                  // the sign alone, kept in place across pushes
}

/**
 * Build the head line's parts once (a push that replaced the label between a press and its release would lose
 * the click): the label (a click collapses or expands, as the state says then), the folder's words, `folders` (in the
 * branch's place where there is no branch), the branch (a left press on its icon opens the list; a click on its name
 * hides it; a right press on either shows or hides the name).
 */
function buildHead() {
  parts.label = span("label label-files", "Files");                  // the blue box
  parts.label.addEventListener("click", () => send("collapse", { section: "files",
    collapsed: !(current && current.view.collapsed.includes("files")) }));  // the other way from now
  write(parts.label, { role: "button", "aria-label": "Files" });     // a press folds the section
  parts.where = span("root");                                        // the folder: words, dim, cut with …
  parts.whereText = span("root-text");                               // (in their middle with a list),
  parts.other = span("root-other");                                   // «other worktree» while another is shown
  parts.where.append(parts.whereText, parts.other);                  // in that order
  parts.folders = span("wt-folders");                                // a folder that is no repository: `folders`
  parts.folders.append(opener("folders", "folder-icon", LIST_TITLE));  // the list's opener in the branch's place
  parts.branch = span("branch");                                     // dim, at the right of the path
  parts.branchName = span("");                                       // its name and `↑n`
  write(parts.branchName, { role: "button" });                       // named in `drawHead`
  parts.branchName.addEventListener("click", () => send("toggle-branch"));  // hidden by a click on it
  parts.branch.append(opener("git-branch", "branch-icon", ICON_TITLE), parts.branchName);  // the icon, the words
  parts.branch.addEventListener("contextmenu", (ev) => { ev.preventDefault(); send("toggle-branch"); });  // a right
                                                                     // press: the name shown or hidden, never the menu
  parts.head.append(parts.label, parts.where, parts.folders, parts.branch);  // left to right, for good
  parts.head.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
}

/**
 * The list's opener: a sign with its hint and the dot that says other worktrees or folders exist; a left
 * press opens or closes the list (`worktrees.fromIcon`).
 * @param {string} name `git-branch` or `folders`
 * @param {string} cls its class (files.css)
 * @param {string} hint its hint: what its presses do
 * @returns {SVGElement} the opener
 */
function opener(name, cls, hint) {
  const svg = icon(name, cls), over = document.createElementNS(SVG, "svg");  // a bar's sign; the dot's own grid over it
  const title = document.createElementNS(SVG, "title");              // its hint (an SVG's own)
  title.textContent = hint;                                          // what its presses do
  const dot = document.createElementNS(SVG, "circle");               // the dot, in the drawing's units
  dot.setAttribute("class", "opener-dot");                           // filled in the text's colour (files.css)
  for (const [key, value] of Object.entries(DOT)) dot.setAttribute(key, String(value));  // its place and size
  svg.prepend(title);                                                // the hint first
  over.setAttribute("class", "opener-over");                         // as large as the icon (files.css)
  over.setAttribute("viewBox", "0 0 15 15");                         // its units, whatever cells the sign is drawn on
  over.append(dot);                                                  // past its box
  svg.append(over);                                                  // over the drawing
  parts.dots.push(dot);                                              // shown while others exist
  write(svg, { "aria-hidden": null, role: "button", "aria-label": LIST_TITLE, "aria-haspopup": "listbox" });  // named
  svg.addEventListener("click", () => worktrees.fromIcon());         // the one opener
  return svg;                                                        // placed by `buildHead`
}

/**
 * The head line as pushed: the folder as the person reads it, the branch while the backend knows it.
 * @param {object} state `model/state.State`
 * @param {object} files `state.panels.files`
 */
function drawHead(state, files) {
  const row = state.rows.find((r) => r.key === state.view.selected);  // the selected row, as pushed
  const wt = files.worktrees;                                        // more than one worktree, or null
  parts.whereText.textContent = wt ? wt.head : row && row.cwd === files.root ? row.cwd_shown : files.root;  // `~/…`
  parts.where.title = files.root;                                    // the whole path on hover
  parts.other.textContent = (wt && wt.other_word) || "";             // said in words, never a colour
  const name = files.branch || (wt && wt.commit) || "";              // a detached worktree shown: its short commit
  parts.branch.hidden = !name;                                       // only when the backend knows it
  parts.folders.hidden = !!name || !wt;                              // no branch, and a list to open: `folders`
  parts.dots.forEach((dot) => dot.toggleAttribute("hidden", !wt));   // other worktrees or folders exist
  parts.dots.forEach((dot) => write(dot.closest(".icon"), { "aria-description": wt ? OTHERS : "" }));  // and so said
  parts.fitted = { name, ahead: files.ahead ? ` ↑${files.ahead}` : "", folder: wt ? wt.head : null };  // as pushed
  parts.branchName.title = name ? `Branch ${name}: ${NAME_TITLE}` : "";  // whole, at a rest of the pointer
  write(parts.branchName, { "aria-label": `branch ${name}${files.ahead ? `, ${files.ahead} ahead` : ""}` });  // said
  parts.branchName.hidden = !state.view.branch_shown;                // hidden: only the icon stays
  fitHead();                                                         // last: the room is known
}

/**
 * The branch's name, then the folder's path, each cut in its middle to the room it has: at a draw, and when the head's
 * room is another one (the bar's width, the zoom).
 */
function fitHead() {
  const { name, ahead, folder } = parts.fitted;                      // as last pushed
  fitBranch(parts.branchName, name, ahead);                          // the path gives its room first (files.css)
  if (folder && parts.where.offsetParent) fitMiddle(parts.whereText, "", folder, "");  // in what is left
}

/**
 * Every line of the tree, depth first: a folder's children under it while it is listed and not folded away,
 * and a listing the backend cut says how many it left out.
 * @param {object} files `state.panels.files`
 * @param {string|null} session the selected row's key, for `ls`
 * @param {string|null} shown the file the file pane shows (its path in the checkout), or null
 * @returns {HTMLElement[]} the lines
 */
function lines(files, session, shown) {
  const out = [];                                                    // in drawing order
  const walk = (directory, depth) => {                               // one listing, then its open folders
    const listing = files.listings[directory];                       // pushed, or not listed
    if (!listing) return;                                            // nothing to draw
    for (const node of listing.nodes) {                              // in the backend's order
      const open = node.path in files.listings && !closed.has(node.path);  // listed, not folded away
      out.push(line(node, depth, open, session, shown));             // the node
      if (open) walk(node.path, depth + 1);                          // its children, one level deeper
    }
    if (listing.more) out.push(cut(listing.more, depth));            // the cap's count
  };
  walk("", 0);                                                       // from the checkout's top
  return out;                                                        // to the list
}

/**
 * One line of the tree: the chevron column (`chevron-right` or `chevron-down` for a folder, empty for a file),
 * the icon (`folder` or `folder-open`, or the file kind's glyph, `look.kindIcon`), the name, the mark.
 * @param {object} node `model/state.NodeState`
 * @param {number} depth its level, 0 at the top
 * @param {boolean} open a folder whose children are drawn
 * @param {string|null} session the selected row's key
 * @param {string|null} shown the file the file pane shows, or null
 * @returns {HTMLElement} the line
 */
function line(node, depth, open, session, shown) {
  const folder = node.kind === "dir";                                // a folder opens; anything else is shown
  const el = document.createElement("div");                          // one line
  el.className = `tree-line${folder ? " dir" : ""}${node.mark ? ` ${node.mark}` : ""}${node.outside ? " outside" : ""}`;
  el.dataset.path = node.path;                                       // read by the browser harness
  if (!folder && node.checkout_path === shown) el.classList.add("open-row");  // the file the pane shows
  el.style.paddingLeft = `calc(var(--s16) * ${depth})`;              // 16 px per level
  const chev = span("chev");                                         // the chevron's column
  if (folder) chev.append(icon(open ? "chevron-down" : "chevron-right"));  // open or folded
  const glyph = folder ? icon(open ? "folder-open" : "folder") : kindIcon(node.file_kind);  // its kind's glyph
  el.append(chev, glyph, span("name", node.name), span("mark", MARKS[node.mark] || ""));
  if (node.outside) el.title = LEADS_OUT;                            // why it is inert
  write(el, { role: "treeitem", "aria-level": depth + 1,             // at its level, its mark in a word
    "aria-label": node.mark ? `${node.name}, ${node.mark}` : node.name,
    "aria-expanded": folder && !node.outside ? open : null,          // a folder's state
    "aria-selected": folder ? null : node.checkout_path === shown });  // the file the pane shows
  filesMenu.row(el, node);                                           // its values for the Menu key; its band kept
  el.addEventListener("contextmenu", (ev) => filesMenu.press(ev, node));  // a right press: the row's menu
  el.addEventListener("click", (ev) => {                             // Ctrl or Meta: shown in the file manager
    if (filesMenu.click(ev, node)) return;                           // taken
    if (node.outside) { said = `${node.name}: ${LEADS_OUT}`; render(current); return; }  // it opens nothing: said
    if (folder) toggle(node.path, open, session); else send("open-file", { path: node.checkout_path });  // the path
  });                                                                // the commands take
  if (!node.outside && !folder) hold(el, node.checkout_path);        // `o` opens it while the pointer rests here
  return el;                                                         // placed by the list
}

/**
 * A folder clicked: an open one is folded away here; a folded or unlisted one asks `ls` (its listing is pushed).
 * @param {string} path the folder, relative to the checkout
 * @param {boolean} open whether its children are drawn now
 * @param {string|null} session the selected row's key
 */
function toggle(path, open, session) {
  if (open) { closed.add(path); render(current); return; }           // folded away on this page
  closed.delete(path);                                               // drawn again once listed
  if (session) send("ls", { session, path });                        // the backend lists it, live from then on
}

/**
 * The line that says how many names the backend's cap left out of a listing.
 * @param {number} more the count
 * @param {number} depth the listing's level
 * @returns {HTMLElement} the line
 */
function cut(more, depth) {
  const el = document.createElement("div");                          // not clickable
  el.className = "tree-line cut";                                    // dim
  el.style.paddingLeft = `calc(var(--s16) * ${depth} + var(--icon) + var(--s8))`;  // under the names
  el.textContent = `… ${more} more not listed`;                      // the backend's count
  return write(el, { role: "treeitem", "aria-level": depth + 1 });   // placed by the list; read with its listing
}

/**
 * Send one command; a refusal is said in the section until the next command.
 * @param {string} name `collapse`, `toggle-branch`, `ls`, `worktree` or `open-file`
 * @param {object} [args] its arguments
 */
async function send(name, args = {}) {
  let answer;                                                        // the table's answer
  if (name === "collapse") answer = await sendCommand("collapse", args);  // each name written out (guard)
  else if (name === "toggle-branch") answer = await sendCommand("toggle-branch");
  else if (name === "ls") answer = await sendCommand("ls", args);
  else if (name === "worktree") answer = await sendCommand("worktree", args);  // a pick of the list
  else answer = await panels.openFile(args);                         // a panel open closes first
  said = answer.ok ? "" : answer.error;                              // the backend's words
  if (current) render(current);                                      // drawn now
}
