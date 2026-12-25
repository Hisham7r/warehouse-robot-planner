// Plays a mission as an animation: first show what the search explored on a leg,
// then drive that leg. It works with timer ticks, and draws nothing itself.

import { DONE, TRAPPED } from "./simulation.js";
import { SHELF, sameCell } from "./warehouse.js";

const SEARCHING = "searching";
const DRIVING = "driving";
const shelvesBlock = (count) => (count ? ` ${count} package${count === 1 ? "" : "s"} cannot be reached.` : "");

export class Player {
  /** onChange() is called after every tick, so that the page can draw it. */
  constructor(world, { speed, animateSearch, onChange }) {
    Object.assign(this, { world, speed, animateSearch, onChange });
    this.timer = null;
    this.showPreview();
  }

  clear() {
    this.phase = SEARCHING;
    this.revealed = 0;            // how much of this leg's search is on screen
    this.explored = new Map();    // the cells on screen: cell key to cell
    this.newest = new Set();
    this.note = "";               // why the robot replanned
  }

  say(word, text) {
    this.status = { word, text };
  }

  addExplored(cells) {
    for (const cell of cells) {
      // A shelf may have been drawn on it since: do not paint the search over it.
      if (this.world.map.symbol(cell) !== SHELF) this.explored.set(this.world.map.key(cell), cell);
    }
  }

  /** At base, with the whole plan on the map. */
  showPreview() {
    this.stopTimer();
    this.playing = false;
    this.clear();
    const { preview, map, algorithm } = this.world;
    preview.legs.forEach((leg) => this.addExplored(leg.explored));
    if (!map.packages.length) {
      this.say("Ready", "There are no packages yet. Draw one on the map.");
    } else {
      const count = preview.pickupOrder.length;
      this.say("Ready", `${algorithm} planned ${count} pickup${count === 1 ? "" : "s"}.`
        + shelvesBlock(preview.unreachable.length));
    }
  }

  // ---- run, pause and step ----

  /** Start a run if none is under way. Returns false if there is nothing to do. */
  begin() {
    const { world } = this;
    if (world.isRunning) return true;
    if (!world.map.packages.length) return false;
    // An order for packages that were erased since would be an empty mission.
    const wanted = (cell) => world.map.packages.some((other) => sameCell(other, cell));
    if (world.targets && !world.targets.some(wanted)) world.targets = null;
    world.start();
    this.clear();
    return true;
  }

  runOrPause() {
    if (this.playing) this.pause();
    else this.play();
  }

  play() {
    if (!this.begin()) return;
    this.playing = true;
    this.tick();
  }

  pause() {
    this.playing = false;
    this.stopTimer();
    this.sayNextStop("Paused");
    this.onChange();
  }

  stopTimer() {
    clearTimeout(this.timer);
  }

  /** Move one cell, then wait. */
  stepOnce() {
    this.stopTimer();
    this.playing = false;
    if (!this.begin()) return;
    const { world } = this;
    if (world.needsReplan) this.replan();
    if (world.sim.status === "moving") {
      this.showWholeSearch();
      this.drive();
    }
    if (world.sim.status === DONE) this.finish();
    else this.sayNextStop("Paused");
    this.onChange();
  }

  /** One small piece of animation, and then ask for the next one. */
  tick() {
    this.stopTimer();             // there must never be two timers at once
    const { world } = this;
    if (world.needsReplan) this.replan();
    if (world.sim.status === DONE) {
      this.finish();
      this.onChange();
      return;
    }
    if (world.sim.status === TRAPPED) {
      this.sayNextStop("Trapped");
    } else {
      if (this.phase === SEARCHING && !this.animateSearch()) this.showWholeSearch();
      if (this.phase === SEARCHING) this.revealSearch();
      else this.drive();
    }
    this.onChange();
    this.timer = setTimeout(() => this.tick(), 1000 / this.speed());
  }

  // ---- when the plan changes during a run ----

  /** The user drew on the map. */
  replan() {
    this.world.replan();
    this.planChanged("Map changed, replanned. ");
  }

  /** The world has a new plan already; show its search from the beginning. */
  planChanged(note) {
    this.clear();
    this.note = note;
    this.sayNextStop(this.playing ? "Searching" : "Paused");
  }

  // ---- one leg ----

  revealSearch() {
    const { explored } = this.world.sim.leg;
    const group = Math.max(1, Math.floor(explored.length / 12));   // any leg takes about 12 ticks
    const cells = explored.slice(this.revealed, this.revealed + group);
    this.revealed += group;
    this.addExplored(cells);
    this.newest = new Set(cells.map((cell) => this.world.map.key(cell)));
    this.sayNextStop("Searching");
    if (this.revealed >= explored.length) this.startDriving();
  }

  showWholeSearch() {
    this.addExplored(this.world.sim.leg.explored);
    this.startDriving();
  }

  startDriving() {
    this.phase = DRIVING;
    this.newest = new Set();
  }

  drive() {
    const { sim } = this.world;
    const legBefore = sim.legIndex;
    this.sayNextStop("Driving");
    sim.step();
    if (sim.status !== DONE && sim.legIndex !== legBefore) {
      this.phase = SEARCHING;
      this.revealed = 0;
      this.note = "";
    }
  }

  finish() {
    this.playing = false;
    this.startDriving();
    const { collected, remaining, travelledCost } = this.world.sim;
    this.say("Done", collected.length
      ? `Mission complete. Total cost ${travelledCost}.${shelvesBlock(remaining.length)}`
      : "Nothing collected. No package can be reached.");
  }

  // ---- the status line ----

  sayNextStop(word) {
    const { sim } = this.world;
    if (sim.status === TRAPPED) {
      this.say("Trapped", "No way back to base. Open a way to free the robot.");
    } else if (sim.status !== DONE) {
      this.say(word, `${this.note}Next stop: ${this.nextStop()}.`);
    }
  }

  nextStop() {
    const target = this.world.sim.leg.path.at(-1);
    const isPackage = this.world.sim.remaining.some((cell) => sameCell(cell, target));
    return isPackage ? `package ${this.world.packageNumber(target)}` : "the base";
  }
}
