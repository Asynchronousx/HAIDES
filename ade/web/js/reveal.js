// «Show in the file manager», one way for all who ask: the Files rows' menu and a Ctrl+click on a row (`js/files_menu`),
// a path in the terminal's text (`js/link_hover`), a link in a file (`js/markdown`). The backend chooses and checks the
// path, and shows it. Where a file manager comes forward only for the program in front, it leaves that to the app's own
// window: it answers with the path (`shown: "window"`), and the window's process shows it (`js/shell_bridge.showItem`).
// A page in a browser has no such window: the backend shows the path, as everywhere else. No region, no `render`.
import { showItem, showsItems } from "./shell_bridge.js";            // the app's own window, or none

/**
 * One path shown in its folder.
 * @param {function(object): Promise<{ok: boolean, result: object, error: string}>} ask sends the caller's own command
 *   (`reveal-link`, `reveal-file`), with these arguments beside its own
 * @returns {Promise<{ok: boolean, result: object, error: string}>} the backend's answer, for the message line
 */
export async function reveal(ask) {
  const answer = await ask(showsItems() ? { window: true } : {});    // checked there
  if (!answer.ok || !answer.result || answer.result.shown !== "window") return answer;  // shown, or refused
  return await showItem(answer.result.path) ? answer : ask({});      // a window that cannot: as without one
}
