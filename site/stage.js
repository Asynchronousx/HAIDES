// The stage: how many sessions somebody has, five answers on the left, and on the right the real window doing what each needs, step by step (`steps.js`).
// An answer opened shows its lines, a line what it says; one answer and one line are open at a time.
// It has two ways, never mixed. By itself: a drawn pointer presses and drags, through all lines once while it is in view; a press on an answer shows
// that one's lines, a press on a line that one. «Try it yourself», or a click into the window: from there on it is the visitor's. A ring says what to do and waits for as long as it takes;
// what is dragged is really dragged, or by a plain click; what the app does by itself goes on by itself. At the end: again, or the next line.
// Where the system asks for less motion it begins with the visitor's turn. Without this script the lines stand open beside the first picture.
"use strict";
{
  const byId = (id) => document.getElementById(id), stage = byId("stage"), ways = [...stage.querySelectorAll(".answer")], lines = [...stage.querySelectorAll(".lines > li")];  // the answers; all their lines
  const box = byId("shown"), say = byId("say"), dots = byId("dots");         // the window; the word under it; which step
  const stop = byId("stop"), way = byId("try"), again = byId("anew"), next = byId("next");  // the buttons under it
  const still = matchMedia("(prefers-reduced-motion: reduce)"), small = matchMedia("(max-width: 760px)"), touch = matchMedia("(pointer: coarse)");  // less motion; a phone: a part, near enough to be read; a finger
  const pointer = hand(box), ring = document.createElement("button"), asked = document.createElement("span");  // the drawn one; the place to press, and what to do there
  let run = 0, line = 0, at = 0, trying = still.matches;                     // which run is the present one; its line and step; whose turn
  let seen = false, halted = false, go = null, dragged = false;              // in view; stopped; what a visitor's press answers; it was a drag
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));          // a moment
  const steps = (n) => STEPS[lines[n].dataset.show], step = () => steps(line)[at];  // a line's steps; the present one
  const finger = (words) => (touch.matches ? words.replace(/Click|Press Enter/, "Tap") : words);  // the same word for a finger
  const plain = (words) => words[0].toLowerCase() + words.slice(1);         // as the app writes on what can be pressed

  ring.type = "button"; ring.className = "try"; ring.append(asked); box.append(ring);

  /** A pause that counts only while the stage is in view and not stopped; false when something else was chosen meanwhile. */
  async function rest(ms, mine) {
    for (let left = ms; left > 0; left -= 100) {
      do { await wait(100); if (mine !== run) return false; } while (!seen || halted || document.hidden);
    }
    return true;
  }

  /** A place of the window as it is drawn now: a phone shows a part of it. */
  function there([x, y], near = step().near) {
    const [ox, oy, by = 2] = near; return small.matches ? [ox + (x - ox) * by, oy + (y - oy) * by] : [x, y];
  }

  /** A picture over the one before, which goes when it is covered. */
  async function put(name, near) {
    const picture = new Image(), [x, y, by = 2] = near;
    picture.src = `media3/${name}.webp`; picture.alt = lines[line].dataset.alt; picture.className = "come"; put.wanted = name;
    if (small.matches) { picture.style.transformOrigin = `${x}% ${y}%`; picture.style.scale = by; }
    try { await picture.decode(); } catch { return; }                        // not there: the old one stays
    if (put.wanted !== name) return;                                         // a newer one is on its way
    const old = [...box.querySelectorAll("img:not(.own)")];
    box.prepend(...old, picture); picture.offsetWidth; picture.classList.remove("come");  // from here on it is a change
    setTimeout(() => old.forEach((one) => one.remove()), still.matches ? 0 : 480);
  }

  /** A second window over it, or none. */
  async function second(name) {
    box.querySelectorAll(".own").forEach((one) => { one.classList.add("come"); setTimeout(() => one.remove(), 480); });
    if (!name) return;
    const one = new Image(); one.src = `media3/${name}.webp`; one.alt = "A session in a window of its own"; one.className = "own come";
    try { await one.decode(); } catch { return; }
    box.append(one); one.offsetWidth; one.classList.remove("come");
  }

  /** A line opened, in its answer: both names lit, a dot a step, and nothing left of the one before. */
  function opened(n) {
    line = n; at = 0; pointer.away(); mark(null); second(null); box.querySelectorAll(".free").forEach((one) => one.remove());
    ways.forEach((one) => { const on = one.contains(lines[n]); one.classList.toggle("on", on); one.querySelector("h3 button").setAttribute("aria-expanded", on); if (on) stage.dataset.way = one.dataset.way; });
    lines.forEach((one, k) => { one.classList.toggle("on", k === n); one.querySelector("button").setAttribute("aria-expanded", k === n); });
    dots.replaceChildren(...steps(n).map(() => document.createElement("i"))); again.hidden = next.hidden = true;
  }

  /** Step `i`: its picture, its word, its dot; false when something else was chosen meanwhile. */
  async function shows(i, mine) {
    at = i; const one = step();
    await put(one.show, one.near); if (mine !== run) return false;
    if (one.own !== undefined) second(small.matches ? null : one.own);
    say.textContent = one.say; stage.dataset.shows = one.show; [...dots.children].forEach((dot, k) => dot.classList.toggle("on", k <= i));
    if (steps(line)[i + 1]) new Image().src = `media3/${steps(line)[i + 1].show}.webp`;  // ready in time
    if (one.held) new Image().src = `media3/${one.held}.webp`;
    return true;
  }

  /** What is lifted: that piece of the picture itself, under the pointer. */
  function lifted(one) {
    const [x, y, w, h] = one.row, by = small.matches ? one.near[2] ?? 2 : 1, piece = document.createElement("div"), { width, height } = box.getBoundingClientRect();
    piece.className = "lifted"; piece.style.width = `${w * by}%`; piece.style.height = `${h * by}%`;
    piece.style.background = `url(media3/${one.show}.webp) ${-x * by * width / 100}px ${-y * by * height / 100}px / ${width * by}px ${height * by}px`;
    return piece;
  }

  /** The drawn pointer does what a person does there: a press, or a drag. */
  async function shown(one, mine) {
    await pointer.go(...there(one.at)); if (mine !== run) return false;
    if (!one.to) { await pointer.press(); return mine === run; }
    const piece = lifted(one); pointer.take(piece); await wait(260); if (mine !== run) return false;
    const gone = pointer.go(...there(one.to)); await wait(520); if (mine !== run) return false;
    await put(one.held, one.near); await gone; await wait(700); if (mine !== run) return false;
    pointer.drop(); return true;
  }

  /** By itself: all steps of a line, one after the other. */
  async function plays(n, mine) {
    opened(n);
    for (let i = 0; i < steps(n).length; i += 1) {
      if (!await shows(i, mine)) return false;
      const one = step(), hands = one.at && !one.key; if (!hands) pointer.away();
      if (!await rest(hands ? 1500 : 2200, mine)) return false;
      if (hands && !await shown(one, mine)) return false;
    }
    return rest(1500, mine);                                                 // the last one stands a while
  }

  /** The ring at the step's place with what to do there; away with nothing. */
  function mark(one) {
    ring.classList.toggle("on", Boolean(one)); say.classList.toggle("todo", Boolean(one)); if (!one) return;
    const [x, y] = there(one.at); ring.style.left = `${x}%`; ring.style.top = `${y}%`; ring.classList.toggle("drag", Boolean(one.to));
    ring.dataset.side = one.side ?? "right"; ring.classList.toggle("edge", x > 85);  // the words stay inside the window
    asked.textContent = plain(finger(one.ask)); if (small.matches) say.textContent = plain(finger(one.ask));  // no room beside it on a phone
  }

  /** The visitor's turn, from a step on: each waits for its press. */
  async function guides(n, from, mine) {
    if (FREE[lines[n].dataset.show]) return free(n);
    opened(n);
    for (let i = from; i < steps(n).length; i += 1) {
      if (!await shows(i, mine)) return;
      if (!step().at) { if (i < steps(n).length - 1 && !await rest(2300, mine)) return; continue; }  // the app does this by itself
      mark(step()); if (document.activeElement === document.body || document.activeElement === way) ring.focus({ preventScroll: true });
      const how = await new Promise((done) => { go = done; }); if (mine !== run) return;  // for as long as it takes
      mark(null); if (how === "show" && !await shown(step(), mine)) return;  // a plain click: the drawn pointer drags it for them
    }
    pointer.away(); again.hidden = false; onward(n);
  }

  /** The button to the next line, with its name; none after the last. */
  function onward(n) { next.hidden = n + 1 >= lines.length; next.querySelector("span").textContent = lines[n + 1]?.querySelector("button").textContent ?? ""; }

  /** The line that is free to press: a button over each choice, and the window follows. */
  async function free(n) {
    opened(n); const { rows, begin, near, low, said, ask } = FREE[lines[n].dataset.show], chosen = [...begin]; onward(n);
    const set = async (first) => {
      box.querySelectorAll(".free").forEach((one) => { const [x, y, w, h] = rows[one.dataset.row][one.dataset.name], [left, top] = there([x, y + (one.dataset.row > 0 ? low(chosen[0]) : 0)], near), by = small.matches ? near[2] : 1;
        Object.assign(one.style, { left: `${left}%`, top: `${top}%`, width: `${w * by}%`, height: `${h * by}%` }); one.setAttribute("aria-pressed", chosen[one.dataset.row] === one.dataset.name); });
      say.textContent = first ? finger(ask) : said(chosen); await put(`yours-${chosen.join("-")}`, near);
    };
    rows.forEach((row, r) => Object.keys(row).forEach((name) => {
      const one = document.createElement("button"); one.type = "button"; one.className = "free"; one.dataset.row = r; one.dataset.name = name; one.setAttribute("aria-label", name);
      one.addEventListener("click", () => { chosen[r] = name; set(false); }); box.append(one);
    }));
    dots.replaceChildren(); await set(true);
  }

  /** From a line on: by itself all of them once, or, chosen by a person, that one or that answer's twice; or the visitor's turn, from a step on. */
  async function start(n, { chosen = null, from = 0 } = {}) {
    run += 1; const mine = run; go?.(null); go = null; halted = false; face();  // the one before ends
    if (trying) return guides(n, from, mine);
    if (chosen) { for (const k of [...chosen, ...chosen]) if (!await plays(k, mine)) return undefined; return undefined; }
    for (let k = n; k < lines.length; k += 1) if (!await plays(k, mine)) return undefined;
    return plays(0, mine);                                                   // back to the first, and rest
  }

  /** The buttons as things are now. */
  function face() {
    stop.hidden = trying; stop.classList.toggle("pressed", halted); stop.setAttribute("aria-label", halted ? "Play the steps" : "Stop the steps");
    way.hidden = false; way.classList.toggle("back", trying); way.querySelector("span").textContent = trying ? "Just watch" : "Try it yourself"; box.classList.toggle("theirs", trying);
  }

  /** A press beside the place: the ring says «here». */
  function nudge() { ring.classList.remove("here"); ring.offsetWidth; ring.classList.add("here"); }

  /** Whether a point of the screen is what the step asks for: the row to drag, or near enough to the ring. */
  function meant(e) {
    const one = step(), r = box.getBoundingClientRect(), [x, y] = there(one.at), dx = e.clientX - r.left - r.width * x / 100, dy = e.clientY - r.top - r.height * y / 100;
    if (!one.row) return Math.hypot(dx, dy) < 46;
    const [left, top] = there(one.row), by = small.matches ? one.near[2] ?? 2 : 1, px = (e.clientX - r.left) / r.width * 100, py = (e.clientY - r.top) / r.height * 100;
    return px > left && px < left + one.row[2] * by && py > top && py < top + one.row[3] * by;
  }

  /** The visitor's own drag: the row follows the hand, the window shows it over its place, and there it is let go. */
  function drags(e) {
    const one = step(); dragged = false; if (!trying || !go || !one?.to || e.button || !meant(e)) return;
    const r = box.getBoundingClientRect(), [ax, ay] = [e.clientX, e.clientY], [left, top] = there(one.row), mine = run; let piece = null, inside = false;
    const place = (m) => { const [ox, oy, by = 2] = small.matches ? one.near : [0, 0, 1], x = ox + ((m.clientX - r.left) / r.width * 100 - ox) / by, y = oy + ((m.clientY - r.top) / r.height * 100 - oy) / by; return x > one.zone[0] && x < one.zone[2] && y > one.zone[1] && y < one.zone[3]; };
    const move = (m) => {
      if (!piece && Math.hypot(m.clientX - ax, m.clientY - ay) < 6) return;
      if (!piece) { piece = lifted(one); box.append(piece); dragged = true; ring.classList.remove("on"); }
      piece.style.left = `calc(${left}% + ${m.clientX - ax}px)`; piece.style.top = `calc(${top}% + ${m.clientY - ay}px)`;
      const over = place(m); if (over !== inside) { inside = over; piece.classList.toggle("over", over); put(over ? one.held : one.show, one.near); }
    };
    const end = (u) => {
      removeEventListener("pointermove", move); removeEventListener("pointerup", end); removeEventListener("pointercancel", end); piece?.remove();
      if (!piece || mine !== run) return;
      if (inside && u.type === "pointerup") go?.("done"); else { put(one.show, one.near); mark(one); nudge(); }
    };
    addEventListener("pointermove", move); addEventListener("pointerup", end); addEventListener("pointercancel", end); e.preventDefault();
  }

  ring.addEventListener("click", (e) => { e.stopPropagation(); if (dragged) { dragged = false; return; } go?.(step().to ? "show" : "done"); });
  box.addEventListener("pointerdown", drags);
  box.addEventListener("click", (e) => {
    if (dragged) { dragged = false; return; }
    if (e.target.closest(".free")) return;                                   // the free line has buttons of its own
    if (!trying) { trying = true; const hit = step().at && meant(e); start(line, { from: hit && !step().to && steps(line)[at + 1] ? at + 1 : at }); return; }  // a click into it: from here on it is theirs
    if (go && step().at) { if (meant(e)) go(step().to ? "show" : "done"); else nudge(); }
  });
  addEventListener("keydown", (e) => { if (e.key === "Enter" && trying && go && step()?.key && seen && document.activeElement === document.body) go("done"); });  // where the app takes the return key, it is taken here

  /** A name becomes a button: a heading still, and a button in it. */
  function pressed(one, does) {
    const name = one.firstElementChild, press = document.createElement("button");
    press.type = "button"; press.append(...name.childNodes); name.append(press); press.addEventListener("click", does); return press;
  }

  lines.forEach((one, n) => pressed(one, () => start(n, { chosen: [n] })));   // each line's name
  ways.forEach((one) => {                                                    // each answer's, with as many sessions as it says before it, each in its state
    const own = lines.flatMap((each, k) => (one.contains(each) ? [k] : [])), herd = document.createElement("span");
    herd.className = "herd"; herd.setAttribute("aria-hidden", "true"); herd.append(...[...one.dataset.herd].map((state) => { const dot = document.createElement("i"); dot.className = state; return dot; }));
    pressed(one, () => start(own[0], { chosen: own })).prepend(herd);
  });
  stop.addEventListener("click", () => { halted = !halted; face(); });
  way.addEventListener("click", () => { trying = !trying; start(line, { chosen: trying ? null : [line] }); });
  again.addEventListener("click", () => start(line)); next.addEventListener("click", () => start(line + 1));

  stage.classList.add("ready");                                              // from here on one line is open at a time
  new IntersectionObserver(([one]) => { seen = one.intersectionRatio > 0.35; }, { threshold: [0, 0.35, 0.7] }).observe(box);  // in view or not
  start(0);
}
