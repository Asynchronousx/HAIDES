// The hand over the start screen's picture (`startScene`, js/start_scene.js, begun before the page's first paint): the
// page's end of it. It says where the card has the mark and what is read round it, and hands over the pointer on the
// empty ground and the presses there. The picture belongs to the start card: no key and no press ends it, only what they
// bring. The list, a file or the drawer beside the card take their room and it goes on; a session, another card or a
// panel over it and it steps aside, until the card is there again. The mark and the name stand in the window's middle
// from its first frame on: where the card has them elsewhere (a narrow window beside the list) they slide there with
// the gate. Without a picture (a plain browser, a session's own window, a page loaded again) nothing here does anything;
// for a person who chooses the minimal signs it is aside.
const TAKEN = ".start-act, button, .ctl, .row, input, textarea, [role=button], [role=tab], [role=menuitem], "
  + "#bar, #keymenu, #panel";                                        // what answers for itself
const READ = [".tb-brand", ".tb-right > *", "#tab-row > *", "#marks > *", "#controls > *", "#keymenu .menu-keys > *",
  "#keymenu .menu-right > *", ".card-mark-box .wordmark", ".start-act > *", ".first-offer > *"];  // words and
                                                                     // signs: the mist thins out before each
const WALLS = ["#bar", "#handle-bar", "#filepane", "#shell"];        // and before these it ends
const SOFT = { read: 9, wall: 22 };                                  // over so many cells
const COLOURS = { ground: "--ground", accent: "--accent" };          // as `js/theme` set them
const EASE = "cubic-bezier(0.5, 1, 0.89, 1)";                        // as the picture slides: quick, then slower
const calm = matchMedia("(prefers-reduced-motion: reduce)");         // the person's own setting
const minimal = () => document.documentElement.dataset.style === "minimal";  // the signs' style, as `js/theme` wrote it
let sliding = null;                                                  // the mark on its way to the card's place

/**
 * The card is drawn, moved or gone.
 * @param {?Element} mark the card's mark, round which the gate stands; null: another card, or none
 */
export function follow(mark) {
  const scene = globalThis.startScene;
  if (!scene || !scene.seen.canvas) return;                          // none in this page
  const { left = 0, top = 0, width = 0 } = mark && !minimal() ? mark.getBoundingClientRect() : {};
  if (!width) return scene.aside();                                  // a session or a panel is there, or none is wanted
  if (sliding) return void (sliding.again = mark);                   // measured once it stands
  const root = document.documentElement.style;
  const colours = Object.fromEntries(Object.entries(COLOURS).map(([key, name]) => [key, root.getPropertyValue(name).trim()]));
  if (!Object.values(colours).every((one) => /^#[0-9a-f]{6}$/i.test(one))) return;  // no palette yet
  const { walls, ...free } = room();                                // what is free round it
  const first = !scene.seen.words, x = left + width / 2, y = top + width / 2;
  scene.welcome({ x, y, size: width, ...free, colours,
    boxes: [...walls.map((one) => [one.left < innerWidth / 2 ? 0 : one.left, one.top, one.right, one.bottom, SOFT.wall]),
      ...boxes(READ).map((one) => [one.left, one.top, one.right, one.bottom, SOFT.read])] });
  if (first) slide(mark, innerWidth / 2 - x, innerHeight / 2 - y);
}

/**
 * The mark and the name go from the window's middle, where the first frame had them, to the card's place.
 * @param {Element} mark the card's mark, in the box that both stand in
 * @param {number} x how far to the left of that middle the card has it, px
 * @param {number} y how far above it, px
 */
function slide(mark, x, y) {
  if (calm.matches || Math.hypot(x, y) < 1) return;                  // it stands there, or nothing is to move
  const from = { transform: `translate(${x}px, ${y}px)` };
  const how = { duration: globalThis.startScene.SLIDE_MS, easing: EASE };  // with the gate
  sliding = mark.parentElement.animate([from, { transform: "none" }], how);
  sliding.finished.catch(() => null).then(() => {                    // there, or taken away meanwhile
    const again = sliding.again;
    sliding = null;
    if (again) follow(again);                                        // what was drawn meanwhile
  });
}

/**
 * The free room round the mark, as drawn now.
 * @returns {{bar: number, left: number, right: number, under: number, walls: DOMRect[]}} the top bar's height, the
 *   room's two sides, what the key menu takes under it, px; the parts at which the mist ends
 */
function room() {
  const menu = boxes(["#keymenu"]).at(0), walls = boxes(WALLS), bar = walls.at(0);
  const [pane, upper] = ["pane", "topbar"].map((id) => document.getElementById(id).getBoundingClientRect());
  return { bar: Math.round(upper.height), left: bar && bar.right < innerWidth / 2 ? pane.left : 0,
    right: document.getElementById("filepane").getClientRects().length ? pane.right : innerWidth,
    under: menu ? innerHeight - menu.top : 0, walls };
}

/**
 * Whether the gate would stand round a mark there, whether or not a picture is drawn now.
 * @param {number} x its middle, px
 * @param {number} y its middle, px
 * @param {number} size its box, px
 * @returns {boolean} true too where no picture is ever drawn: nothing is to be made room for
 */
export function gateAt(x, y, size) {
  const scene = globalThis.startScene;
  return !scene || minimal() || scene.planOf({ x, y, size, ...room() }).stands;
}

/** @param {string[]} names selectors @returns {DOMRect[]} the box of each part that is drawn */
function boxes(names) {
  return [...document.querySelectorAll(names.join())].map((one) => one.getBoundingClientRect()).filter((box) => box.width && box.height);
}

/** Listen, once. Everything passes on its way: nothing here takes a key or a press. */
export function mount() {
  const scene = globalThis.startScene;
  if (!scene) return;                                                // a check's page without the scripts
  const how = { capture: true, passive: true };
  const ground = ({ target }) => !scene.seen.away && target instanceof Element && !target.closest(TAKEN);
  document.addEventListener("pointermove", (event) => { if (ground(event)) scene.touch(event); }, how);
  document.addEventListener("pointerdown", (event) => { if (ground(event)) scene.press(event); }, how);
  document.addEventListener("ade:panel-shown", (event) => { if (event.detail) scene.aside(); });  // over the card, at once
}
