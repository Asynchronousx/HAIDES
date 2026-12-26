// The terminal's renderer (the person's choice on a measure):
// xterm's WebGL addon (`vendor/addon-webgl.mjs`, 0.19.0, released with the vendored xterm 6.0.0) draws the widget on
// one canvas with the GPU when the browser gives WebGL2; xterm's own renderer (its rows of the page) draws it
// otherwise, and again after a lost context, refitted then: the two renderers measure a cell their own way, so the
// grid that fitted one does not fit the other. Nothing is set and nothing is said on the page (one line of the
// console). xterm reports a lost context 3 s after the browser's `webglcontextlost`, once its own try to get it back
// has failed; this module adds no listener of its own. The addon is not loaded again in that page (a reload does).
// xterm sizes its scroll area at a resize from the renderer's size of that moment, and the GPU renderer, paused while
// the pane has no box (a subagent's view in its place, a panel over the tab; under a card the widget keeps its box and
// is only not drawn), takes its new size only once shown: the scroll area kept the old one, and a slider was drawn over
// the right columns on hover. It is told again whenever the GPU's canvas changes size (a private call of the vendored
// xterm 6.0.0, as the addon's own are).
// A new grid is drawn in the task that made it, with either renderer: xterm clears the renderer at a new grid (the fit
// addon clears it, a new size empties the GPU's canvas) and draws again only at the next animation frame, so the
// frame painted in between showed the terminal empty, a blank frame at every new grid (a resize of the window, the
// shell drawer, a new zoom). One more private call of the same xterm draws every row at once.
// A cell is a whole number of the screen's pixels: 7 px wide at 100 %, 7.5 at 200 %. When the window comes onto a
// screen of another scale xterm measures its cells again and keeps the number of columns, which then run out of the box
// (or leave a band free): the grid is fitted again there, on the word xterm gives itself (private, as above), with the
// new cells already measured.
import { WebglAddon } from "../vendor/addon-webgl.mjs";              // the GPU renderer, as the tarball ships it

/**
 * Draw the open widget with the GPU when the browser gives WebGL2; otherwise, or once the context is lost, with
 * xterm's own renderer, refitted. With either one the grid is fitted again on a screen of another scale.
 * @param {object} term the open widget (`Terminal`, after `open`)
 * @param {function(): void} refit fits the grid to its box again and tells the pty its size
 */
export function useGpu(term, refit) {
  term.onResize(() => drawNow(term));                                // after xterm's own handlers: the new grid drawn now
  term._core._coreBrowserService.onDprChange(() => refit());         // a screen of another scale: cells of another size
  let addon = null;                                                  // the addon, once made
  try {
    addon = new WebglAddon();                                        // nothing drawn yet
    term.loadAddon(addon);                                           // its renderer: throws without WebGL2
  } catch (error) {
    console.info(`the terminal draws without the GPU: ${error.message}`);  // the one word of it, in the console
    return;                                                          // xterm's own renderer, fitted by its observer
  }
  const canvas = term.element.querySelector(".xterm-screen canvas:not(.xterm-link-layer)");  // the GPU's own canvas
  const sized = new ResizeObserver(() => term._core._viewport?.queueSync());  // the scroll area, at the GPU's size
  if (canvas) sized.observe(canvas);                                 // a new size of the canvas, shown or resized
  addon.onContextLoss(() => {                                        // xterm could not get the context back
    sized.disconnect();                                              // that canvas goes
    addon.dispose();                                                 // xterm's own renderer, the GPU's grid kept
    refit();                                                         // the grid that renderer fits, told to the pty
  });
}

/**
 * Draw every row of the widget at once instead of at the next animation frame, so that no frame is painted between
 * the renderer's clear at a new grid and its next draw. Nothing is drawn while xterm has paused its renderer (the
 * terminal out of sight: it draws everything again when shown).
 * @param {object} term the open widget
 */
function drawNow(term) {
  const service = term._core._renderService;                         // xterm's renderer service (private)
  if (service && !service._isPaused) service._renderRows(0, term.rows - 1);  // every row, in this task
}
