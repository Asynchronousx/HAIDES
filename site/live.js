// The first screen: beside the window a session of each CLI, with the app's own dot and word, and a press on one opens it in the window. Every picture
// is the real window, taken for every «this one is open, that one asks».
// Until somebody presses, it plays by itself: chance says whose session is open and who asks next and turns orange, so no CLI comes first; the word to
// click appears beside that one, and it waits for the visitor (`CALL_MS`, `PATIENT_MS`). Only then a drawn pointer shows it: the session opens, and one
// thing more is done in the window (`plays.js`). It holds while a mouse moves over it, stops at the small button, and rests out
// of view. The first press makes it the visitor's: from then on nothing is opened or moved for them; now and then one asks, and waits for as long as
// it takes. The small button plays it again. A phone shows the window's near part, the list and where the terminal begins, and of the plays those that happen in the list.
// Without this script nothing moves and nothing is orange. No request but the pictures, no storage.
"use strict";
{
  const play = document.getElementById("play"), bar = document.getElementById("live"), box = document.getElementById("window");  // all of it; the six; the window
  const rows = Object.fromEntries([...bar.querySelectorAll("[data-cli]")].map((row) => [row.dataset.cli, row]));  // one of each CLI
  const said = document.getElementById("answered"), doing = document.getElementById("doing"), stop = document.getElementById("quiet");  // told; the word under the window; the small button
  const still = matchMedia("(prefers-reduced-motion: reduce)"), small = matchMedia("(max-width: 760px)");  // the system asks for less motion; a phone
  const names = Object.keys(rows), WORDS = { working: "working", ready: "ready", needs: "needs you", rest: "idle" };  // the app's own words
  // As the pictures were taken: who has finished unseen while that one is open, who is at rest (the others work), and whose own screen shows it at work
  const READY = { claude: ["opencode"], codex: ["claude", "pi"], opencode: ["agy"], agy: ["codex"], pi: ["claude"], dcode: ["opencode", "agy"] };
  const REST = { agy: ["pi", "dcode"], claude: ["codex"] }, RUNS = ["codex"], BUSY_MS = 1800;    // a hand counts as here so long after its last move
  const FIRST = 12.47, ROW = 7.596;                                          // where the window's list begins and how high a row is, in hundredths of it
  const CALL_MS = 1300, PATIENT_MS = 7000, CLICK = matchMedia("(hover: none)").matches ? "Tap" : "Click";  // until the word to click stands there; how long it waits then; that word
  const needs = (name) => matchMedia("(min-width: 1101px) and (min-aspect-ratio: 13/10)").matches ? "" : `${label(name)} needs you. ${CLICK} it.`;  // the caption while one asks; on a wide screen that word stands beside the CLI
  const whole = box.appendChild(document.createElement("i")), NEAR = ["pi", "dcode"]; whole.className = "whole";  // the whole window, of which a phone shows the near part; whose play happens there
  const pointer = hand(play), wait = (ms) => new Promise((done) => setTimeout(done, ms));  // the drawn one; a moment
  let open = "claude", asks = null, called = false, bag = [], last = null, turn = 0;  // open, asking, with the word to click, still to come, the last, which turn is the present one
  let moved = -BUSY_MS, seen = true, halted = false, theirs = still.matches;  // the last move of a hand here, in view, stopped, the visitor's
  const answered = new Set();                                                // those that the visitor has answered

  /** What the list says of a session now. */
  const state = (name) => (name === asks ? "needs" : name === open ? (RUNS.includes(name) ? "working" : "rest")
    : READY[open].includes(name) ? "ready" : REST[open]?.includes(name) ? "rest" : "working");
  const label = (name) => rows[name].querySelector("b").textContent;         // its CLI's name

  /** The six as the list is: the one that asks and the one that is open at once, the others each in its own moment. */
  function tell() {
    names.forEach((name) => {
      const row = rows[name], now = state(name);
      row.classList.toggle("on", name === open);                             // selected, as in the app
      row.classList.toggle("call", called && name === asks);                 // the word to click beside it
      row.querySelector("button").setAttribute("aria-pressed", name === open);
      const set = () => { row.dataset.state = state(name); row.querySelector("span").textContent = WORDS[state(name)]; };
      if (now === "needs" || row.dataset.state === "needs" || name === open || still.matches) set(); else setTimeout(set, 120 + Math.random() * 700);
    });
  }

  /** A picture of the window over the one before, which goes when it is covered; `slow` like a dawn. */
  async function put(name, alt, slow = false) {
    const next = new Image();
    next.src = `media3/${name}.webp`; next.alt = alt; next.className = "come";
    put.wanted = name;                                                       // the newest one counts
    try { await next.decode(); } catch { return; }                           // not there: the old one stays
    if (put.wanted !== name) return;
    const old = [...box.querySelectorAll(":scope > picture, :scope > img:not(.own)")];
    next.classList.toggle("slow", slow);
    box.prepend(...old, next); next.offsetWidth; next.classList.remove("come");  // from here on it is a change
    setTimeout(() => old.forEach((one) => one.remove()), still.matches ? 0 : slow ? 1300 : 480);
  }
  /** The window as it is now. */
  const show = () => put(`live-${open}${asks ? `-${asks}` : ""}`,
    `The HAIDES window: the list with a session of each CLI, and the one of ${label(open)} open${asks ? `; the one of ${label(asks)} in orange` : ""}.`);

  /** A second window beside it, or none. */
  function second(picture) {
    box.querySelectorAll(".own").forEach((one) => { one.classList.add("come"); setTimeout(() => one.remove(), 480); });
    if (!picture) return;
    picture.alt = "A session in a window of its own"; picture.className = "own come";
    box.append(picture); picture.offsetWidth; picture.classList.remove("come");
  }

  /** Nothing under way any more: the window is there, alone, and its rows can be pressed. */
  function tidy() { second(null); box.classList.remove("gone", "busy"); pointer.away(); doing.textContent = ""; }

  /** A session opened; the one that asks has its answer then. */
  function opened(name) { if (name === asks) { asks = null; called = false; } open = name; tell(); show(); }

  /** The small button: it stops what plays; stopped, or once the visitor has pressed, it plays it. */
  function button() { const off = halted || theirs; stop.classList.toggle("pressed", off); stop.setAttribute("aria-label", off ? "Play it by itself" : "Stop the changes"); }

  /** The visitor's own press: from here on it is theirs. */
  function press(name) {
    const was = name === asks;
    theirs = true; halted = false; tidy(); opened(name); button(); go();     // what was under way is over
    if (!was) { doing.textContent = asks ? needs(asks) : "Yours now. One will need you soon."; return; }  // one may ask already
    answered.add(name); doing.textContent = `${label(name)} has its answer.`;
    const all = answered.size === names.length;                              // each of them once: nobody is left
    said.textContent = all ? "All six answered. Nobody needs you." : `${label(name)} answered.`;
    said.classList.toggle("sr", !all);                                       // seen that one time, else for a screen reader alone
    if (all) { answered.clear(); setTimeout(() => said.classList.add("sr"), 5200); }
  }

  /** The next one that asks: every one once before any comes again, never the one that is open. */
  function next() {
    if (!bag.length) { bag = [...names]; for (let i = bag.length - 1; i > 0; i -= 1) { const j = Math.floor(Math.random() * (i + 1)); [bag[i], bag[j]] = [bag[j], bag[i]]; } }
    const at = bag.findLastIndex((name) => name !== open && name !== last);  // the first that can
    last = at < 0 ? names.find((name) => name !== open && name !== last) : bag.splice(at, 1)[0];
    return last;
  }

  /** A pause that counts only while it is in view and not stopped, and, while it plays by itself, no mouse moves over it; false when the turn is over. */
  async function rest(ms, mine) {
    for (let left = ms; left > 0; left -= 100) {
      do { await wait(100); if (mine !== turn) return false; } while (!seen || halted || document.hidden || (!theirs && performance.now() - moved < BUSY_MS));
    }
    return true;
  }

  /** What is done in the window while this one is open, step by step; every picture is there before it begins, or it is left out. */
  async function act(steps, mine) {
    const fetched = new Map(), need = new Set(steps.flatMap((one) => [one.show, one.held, one.carries, one.own]).filter(Boolean));
    try { await Promise.all([...need].map(async (name) => { const one = new Image(); one.src = `media3/${name}.webp`; await one.decode(); fetched.set(name, one); })); } catch { return; }
    if (mine !== turn) return;
    box.classList.add("busy");                                               // the rows stand elsewhere in these pictures
    for (const { say, at, of, to, held, carries, show: then, own, gone, slow, wait: ms = 1700 } of steps) {
      if (say) doing.textContent = say;
      if (at) {
        await pointer.go(...at, of === "own" ? box.querySelector(".own") ?? whole : whole); if (!await rest(100, mine)) return;  // stopped meanwhile: it waits here
        if (to) {
          pointer.take(fetched.get(carries));                                // held: a frame under it, or the row itself
          if (carries) { await put(held, ""); await pointer.go(...to, whole); }
          else { const there = pointer.go(...to, whole); await wait(420); await put(held, ""); await there; await wait(600); }
          if (mine !== turn) return;
          pointer.drop();
        } else await pointer.press();
        if (mine !== turn) return;
      } else pointer.away();
      box.classList.toggle("gone", Boolean(gone));                           // closed, or there
      if (then) await put(then, "", slow);
      if (own !== undefined) second(fetched.get(own));
      if (!await rest(ms, mine)) return;
    }
    tidy();                                                                  // as it began
  }

  /** Somebody asks now: the one orange thing on the page, a moment later with the word to click beside it. False when the turn is over. */
  async function ask(mine) {
    asks = next(); called = false; tell(); show(); doing.textContent = needs(asks);
    if (!await rest(CALL_MS, mine)) return false;
    called = true; tell(); return true;
  }

  /** One turn by itself: something is done in the window, then somebody asks, waits for the visitor, is pressed by the drawn pointer, and answered. */
  async function round(mine, first) {
    if (!first && (!small.matches || NEAR.includes(open))) { if (!await rest(1300, mine)) return; await act(PLAYS[open], mine); if (mine !== turn) return; }
    if (first) doing.textContent = "Pick a CLI to open its session.";                      // what can be done here, before anything happens
    if (!await rest(first ? 2600 : 1500, mine)) return;
    if (!await ask(mine) || !await rest(PATIENT_MS, mine)) return;           // time to look, and to press it oneself
    await pointer.go(50, 70, rows[asks]); if (!await rest(100, mine)) return;
    await pointer.press(); if (mine !== turn) return;
    opened(asks); doing.textContent = "";
    await rest(700, mine); pointer.away();
  }

  /** One turn of the visitor's: after a while one asks, and stays orange until it is pressed. */
  async function waits(mine) {
    if (!await rest(5200, mine)) return;
    await ask(mine);
    while (mine === turn) await wait(200);
  }

  /** On from here, one turn after the other; what was on its way is over. */
  async function go(first = false) {
    turn += 1; const mine = turn;
    if (theirs) { if (!asks) await waits(mine); return; }                    // one that asks already goes on asking
    for (let begin = first; mine === turn; begin = false) await round(mine, begin);
  }

  names.forEach((name, i) => {                                               // each of the six becomes a button, and its row in the picture answers too
    const row = rows[name], one = document.createElement("button"), spot = document.createElement("i"), word = document.createElement("em");
    word.textContent = `${CLICK} to answer`; one.type = "button"; one.append(...row.childNodes, word); row.append(one); one.addEventListener("click", () => press(name));
    spot.className = "spot"; spot.style.top = `${FIRST + ROW * i}%`; whole.append(spot); spot.addEventListener("click", () => press(name));
  });
  const notice = document.createElement("i"); notice.className = "spot notice"; whole.append(notice);  // the app's own line about it, in the window's bar, opens it as well
  notice.addEventListener("click", () => { if (asks) press(asks); });
  [bar, box].forEach((one) => one.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse" && (e.movementX || e.movementY)) moved = performance.now(); }));  // not when the page moves under it
  new IntersectionObserver(([one]) => { seen = one.isIntersecting; }).observe(bar);  // out of view: at rest
  stop.hidden = false;                                                       // the small button
  stop.addEventListener("click", () => { if (theirs) { theirs = false; tidy(); if (asks) { asks = null; called = false; tell(); show(); } go(); } else halted = !halted; button(); });

  open = names[Math.floor(Math.random() * names.length)]; tell(); show(); button();  // chance opens the first one too
  if (theirs) doing.textContent = "Pick a CLI to open its session.";
  go(true);
}
