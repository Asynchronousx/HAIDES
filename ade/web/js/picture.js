// A picture of the checkout in the file pane: a PNG, a JPEG, a GIF or a WebP file as the backend read it (`file-picture`,
// `usecases/pictures`): told by its first bytes, its sides read from its header, within the bounds. Its bytes come in
// the command's answer and the image is made of them, of the kind the backend found: no address is asked for. It goes
// on the page only once the browser has read it and found the sides the backend read: a picture that says one size and
// holds another is not drawn. In the pane it is scaled down to fit, never enlarged, its size in words under it
// (`pictureOf`); in a Markdown file (`js/markdown`) each picture that lies in the folder takes the place of its words,
// one after the other (`fillPictures`).
import { sendCommand } from "./api.js";                              // the one way out
import { div } from "./diff.js";                                     // the small builder

/**
 * What the pane shows for a file that is not text, when it is a picture.
 * @param {string} session the row's key
 * @param {string} path the file, relative to the checkout
 * @returns {Promise<HTMLElement|null>} the picture and its size in words, or the note of one that is not shown; null
 *   for any other file, and for one that cannot be read: what was said of it stands
 */
export async function pictureOf(session, path) {
  const answer = await sendCommand("file-picture", { session, path });  // `model/state.PictureState`
  if (!answer.ok || !(answer.result.kind || answer.result.note)) return null;  // gone, or no picture
  const image = answer.result.kind ? await imageOf(answer.result, path) : null;  // drawn by the browser, or not
  const el = div(image ? "file-picture" : "file-lines");             // the pane's whole height, or a line of words
  if (image) el.append(image, div("file-size", answer.result.words));  // the picture, then `1280 × 800, 245 KB`
  else el.append(div("diff-note", answer.result.note || `${path}: a picture that cannot be drawn`));  // why not
  return el;                                                         // placed by the caller
}

/**
 * A picture of the folder as an address that holds its bytes, for a page drawn in a frame of its own
 * (`js/view_webpage`), once the browser has read it and found it to be what its header says.
 * @param {string} session the row's key
 * @param {string} path the picture, relative to the checkout
 * @returns {Promise<string>} the address, "" for one that is not drawn
 */
export async function pictureSource(session, path) {
  const answer = await sendCommand("file-picture", { session, path });  // confined, bounded
  const image = answer.ok && answer.result.kind ? await imageOf(answer.result, path) : null;  // as in the pane
  return image ? image.src : "";                                     // its bytes, of the backend's kind
}

/**
 * A Markdown file about to be drawn again: the pictures that stand in the pane go to the same places of the new drawing,
 * so that nothing blinks and nothing moves; `fillPictures` then asks for each again.
 * @param {HTMLElement} page the file, drawn anew, not yet in the pane
 * @param {HTMLElement} body the pane, with the last drawing in it
 */
export function keepPictures(page, body) {
  const before = [...body.querySelectorAll("[data-picture] > img")];  // in the last drawing's order
  for (const place of page.querySelectorAll("[data-picture]")) {     // in this one's
    const at = before.findIndex((img) => img.parentNode.dataset.picture === place.dataset.picture);  // the same file
    if (at >= 0) place.replaceChildren(...before.splice(at, 1));     // an image stands in one place
  }
}

/**
 * Put each picture of a Markdown file in the place of its words, in order, one asked at a time. A picture that cannot be
 * drawn stays words: they are a link to its file.
 * @param {HTMLElement} page the file, drawn (`js/markdown`: `data-picture` holds a picture's path)
 * @param {string} session the row's key
 * @param {function(): boolean} shown whether the page still stands in the pane
 */
export async function fillPictures(page, session, shown) {
  for (const place of page.querySelectorAll("[data-picture]")) {     // one after the other
    const answer = await sendCommand("file-picture", { session, path: place.dataset.picture });  // read now
    if (!shown()) return;                                            // another file, or drawn again
    if (!answer.ok || !answer.result.kind) continue;                 // no picture: the words, or what was there
    const was = place.querySelector("img");                          // the one shown
    if (was && was.src.endsWith(answer.result.data)) continue;       // the same bytes
    const image = await imageOf(answer.result, was ? was.alt : place.textContent);  // its words are its name
    if (!shown()) return;                                            // the page went meanwhile
    if (image) place.replaceChildren(image);                         // in the place of the words
  }
}

/**
 * The image of an answer, ready to be seen: read by the browser, its sides those of the answer (either way round: a
 * camera's note may turn it), and only then decoded.
 * @param {{kind: string, data: string, width: number, height: number}} picture `model/state.PictureState`
 * @param {string} name what it is, read in its place
 * @returns {Promise<HTMLImageElement|null>} null when it cannot be drawn, or is not what its header says
 */
async function imageOf({ kind, data, width, height }, name) {
  const image = new Image();                                         // not on the page yet
  const read = new Promise((done) => { image.onload = () => done(true); image.onerror = () => done(false); });  // or not
  image.alt = name;                                                  // read aloud
  image.src = `data:${kind};base64,${data}`;                         // the bytes themselves, of the backend's kind
  if (!(await read)) return null;                                    // the browser knows no such picture
  const [wide, high] = [image.naturalWidth, image.naturalHeight];    // as the browser would draw it
  const same = (wide === width && high === height) || (wide === height && high === width);  // as its header said
  return same ? image.decode().then(() => image, () => null) : null;  // whole when it reaches the page: no blank
}
