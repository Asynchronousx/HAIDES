// An HTML file as a page without its programs. The backend wrote it anew without what runs, sends or leads outside
// (`model/views/webpage`); here it stands in two frames, one in the other, both with an empty `sandbox`: no script, no
// form, no window, no origin. The outer one is ours and holds the policy: nothing is loaded but the page's own styles and
// the pictures whose bytes stand in it, and no frame in it may go anywhere (`frame-src 'none'`), so that a link that got
// through leads nowhere. The inner one, the file, takes that policy over and cannot loosen it. Over it, the way to the
// page as it really is: the computer's own browser.
import { div } from "./diff.js";                                     // the small builder
import { openOutside } from "./outside.js";                          // the one way out of the app
import { pictureSource } from "./picture.js";                        // a picture of the folder, as its bytes

const POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; frame-src 'none'; "
  + "form-action 'none'; base-uri 'none'";                           // whatever the file says
// A frame of a text takes over the address of the page around it: without the `base`, a place in the file (`#end`) would be
// looked for in HAIDES' own page, which the policy refuses, and the file would go. It stands before the policy.
const HEAD = `<!doctype html><meta charset="utf-8"><base href="about:srcdoc"><meta http-equiv="Content-Security-Policy" content="${POLICY}">`
  + "<style>html,body,iframe{margin:0;border:0;padding:0;width:100%;height:100%;display:block;overflow:hidden}"
  + ":root{color-scheme:light;background:Canvas}</style>";           // a page's own ground, whatever the palette

/**
 * A text as an attribute's value between two `"`.
 * @param {string} text any text
 * @returns {string} it, with nothing that ends the value
 */
function quoted(text) {
  return text.replaceAll("&", "&amp;").replaceAll('"', "&quot;");    // the two that count there
}

/**
 * Draw the page into `el`.
 * @param {HTMLElement} el where it goes
 * @param {{result: {data: {pieces: Array<[string, string]>}}}} answer text, and between two texts a picture's path
 * @param {{path: string, session: string, body: HTMLElement, shown: function(): boolean}} pane the file, whose it is,
 *   what has the keys, whether it is still wanted
 */
export async function draw(el, answer, { path, session, body, shown }) {
  const parts = [];                                                  // the page, piece by piece
  for (const [kind, text] of answer.result.data.pieces) {            // in order
    if (!shown()) return;                                            // another file: no more is read
    parts.push(kind === "picture" ? await pictureSource(session, text) : text);  // its bytes, or nothing
  }
  const out = div("page-out", "Open in the browser"), frame = document.createElement("iframe");  // the page as it is
  out.setAttribute("role", "button");                                // read as one
  out.tabIndex = 0;                                                  // reached by Tab
  out.addEventListener("click", () => openOutside(path));            // asked of the backend, by its list
  out.addEventListener("keydown", (event) => {                       // ↵ and Space press it
    if (event.key !== "Enter" && event.key !== " ") return;          // the page's own key
    event.preventDefault();                                          // taken here
    if (!event.repeat) openOutside(path);                            // once
  });
  frame.setAttribute("sandbox", "");                                 // nothing allowed: before anything is in it
  frame.className = "page-frame";                                    // its box's size (views.css)
  frame.style.zoom = "var(--zoom)";                                  // its content alone, never a measure of ours: it fills its box
  frame.title = `${path}, as a page`;                                // what a reader is told
  frame.srcdoc = `${HEAD}<iframe sandbox="" srcdoc="${quoted(parts.join(""))}"></iframe>`;  // the file in the inner one
  el.classList.add("file-webpage");                                  // the whole pane
  const box = div("page-box", ""); box.append(frame);                // the line round it, at any zoom one pixel
  el.append(out, box);                                             // the way out over it
  const back = () => {                                               // the window's keys went to a frame
    if (!frame.isConnected) return window.removeEventListener("blur", back);  // another drawing since: done
    if (document.activeElement === frame && frame.matches(":hover")) body.focus({ preventScroll: true });  // by a press:
  };                                                                 // they stay the pane's, whose own keys go on; by
  window.addEventListener("blur", back);                             // Tab they stay there, and scroll the page
  return { alone: answer.result.data.pieces.every(([kind]) => kind !== "picture") };  // else a picture may be another
}
