// An SVG file as the picture it is (`model/views/drawing`): its text given to an image element, where a browser runs no
// script and loads nothing from outside, whatever the file asks for. Never put in the page itself. As large as it says, or
// smaller to fit; its size in words under it.
import { div } from "./diff.js";                                     // the small builder

const NOT_DRAWN = "a browser cannot draw it";                        // well formed, and yet no picture

/**
 * Draw the picture into `el`.
 * @param {HTMLElement} el where it goes
 * @param {{result: {data: {svg: string}}}} answer the file's text, checked by the backend
 * @param {{path: string}} pane the file
 * @returns {Promise<{why: ?string}>} why it is not drawn, if it is not
 */
export async function draw(el, answer, { path }) {
  const image = new Image();                                         // not in the page yet
  const read = new Promise((done) => { image.onload = () => done(true); image.onerror = () => done(false); });  // or not
  image.alt = path;                                                  // read aloud
  image.className = "drawing";                                       // on a ground that shows light and dark lines
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(answer.result.data.svg)}`;  // no address is asked for
  if (!(await read) || !image.naturalWidth || !image.naturalHeight) return { why: NOT_DRAWN };  // its text, then
  el.classList.add("file-picture");                                  // the pane's height, as any picture
  el.append(image, div("file-size", `${image.naturalWidth} by ${image.naturalHeight} pixels`));  // its sides, in words
  return { alone: true };                                            // the answer holds all of it
}
