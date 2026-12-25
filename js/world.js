// Everything the app knows: the map, the settings, the plan and the running robot.
// It draws nothing, so the rules can be tested without a browser.

import { cellsToChange, readSituation } from "./actions.js";
import { cellName, numberPackages } from "./labels.js";
import { measure } from "./performance.js";
import { planAvoidingSlow, planMission } from "./planner.js";
import { ALGORITHMS, astar } from "./search.js";
import { DONE, Simulation, TRAPPED } from "./simulation.js";
import { SHELF, SLOW, sameCell } from "./warehouse.js";

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

export class World {
  constructor(map) {
    this.algorithm = "A*";
    this.heuristic = "Manhattan";
    this.order = "best";
    this.useMap(map);
  }

  /** Start again with another map. */
  useMap(map) {
    this.map = map;                  // the user's map. The robot drives on its own copy
    this.blocked = new Map();        // reported blockages: cell key to what was there
    this.packageNumbers = numberPackages(map);
    this.reset();
  }

  // ---- the plan and the run ----

  /** Forget the run and the special orders, and plan the whole mission. */
  reset() {
    this.targets = null;             // the packages to collect; null means all of them
    this.avoidSlow = false;
    this.backToBase();
  }

  /** Forget the run, put the robot back at base and plan again. */
  backToBase() {
    this.sim = null;                 // a Simulation once a run has started
    this.needsReplan = false;        // the map was drawn on during a run
    this.preview = this.planFromBase(this.algorithm, this.heuristic);
  }

  planFromBase(algorithm, heuristic) {
    const makeIt = this.avoidSlow ? planAvoidingSlow : planMission;
    const wanted = this.map.packages.filter((cell) =>
      !this.targets || this.targets.some((target) => sameCell(target, cell)));
    return makeIt(this.map, this.map.base, wanted, algorithm, heuristic, this.order);
  }

  get isRunning() {
    return this.sim !== null && this.sim.status !== DONE;
  }

  /** The map as the robot sees it: without the packages it has collected. */
  get current() {
    return this.sim ? this.sim.warehouse : this.map;
  }

  get plan() {
    return this.sim ? this.sim.plan : this.preview;
  }

  get robot() {
    return this.sim ? this.sim.position : this.map.base;
  }

  start() {
    this.sim = new Simulation(this.map, { algorithm: this.algorithm, heuristic: this.heuristic,
      order: this.order, targets: this.targets, avoidSlow: this.avoidSlow });
    this.needsReplan = false;
  }

  replan() {
    this.needsReplan = false;
    this.sim.replan();
  }

  selectAlgorithm(name) {
    this.algorithm = name;
    if (this.isRunning) {
      this.needsReplan = false;      // this replan takes any map change into account too
      this.sim.changeOrders({ algorithm: name });
    } else {
      this.backToBase();
    }
  }

  /** The numbers for the rings, or null while they would be out of date. */
  numbers() {
    return this.needsReplan ? null : measure(this.current, this.plan);
  }

  /** The same mission from base, planned by several algorithms. */
  compare(settings) {
    return settings.map(({ name, algorithm, heuristic }) => {
      const plan = this.planFromBase(algorithm, heuristic);
      return { name, timeMs: plan.timeMs, canReturn: plan.canReturn, ...measure(this.map, plan) };
    });
  }

  // ---- changing the map ----

  packageNumber(cell) {
    return this.packageNumbers.get(this.map.key(cell));
  }

  isBlocked(cell) {
    return this.blocked.has(this.map.key(cell));
  }

  /** The user draws one cell. Throws an Error if that is not possible. */
  draw(cell, symbol) {
    // After a finished run, drawing starts a fresh mission.
    if (this.sim?.status === DONE) this.backToBase();
    if (this.sim && sameCell(cell, this.robot)) {
      throw new Error("The robot is standing on that cell.");
    }
    if (!this.map.contains(cell)) return;
    if (this.map.symbol(cell) === symbol && this.current.symbol(cell) === symbol) return;
    this.setCell(cell, symbol);
    this.blocked.delete(this.map.key(cell));
    this.packageNumbers = numberPackages(this.map, this.packageNumbers);
    this.afterChange();
  }

  /** During a run there are two maps: the user's, and the robot's own copy. */
  setCell(cell, symbol) {
    this.map.setCell(cell, symbol);
    if (this.sim) this.sim.warehouse.setCell(cell, symbol);
  }

  /** During a run the robot replans at its next step. Otherwise plan at once. */
  afterChange() {
    if (this.sim) this.needsReplan = true;
    else this.backToBase();
  }

  // ---- carrying out the assistant's actions ----

  /**
   * Do actions that checkActions has approved. Returns { done, changes }: what was
   * done in plain sentences, and the changed cells, which undo() can put back.
   */
  apply(actions) {
    const done = [];
    const changes = [];
    let newPlan = false;
    for (const action of actions) {
      if (action.type === "run_mission") {
        newPlan = this.orderMission(action, done);
      } else if (action.type === "select_algorithm") {
        this.selectAlgorithm(action.algorithm);
        done.push(`Algorithm: ${action.algorithm}.`);
        newPlan = true;
      } else {
        this.changePlace(action, done, changes);
        newPlan = true;
      }
    }
    if (this.needsReplan) this.replan();
    if (newPlan) done.push(...this.resultLines());
    return { done, changes };
  }

  orderMission({ packages, nearest, order, avoid_slow, algorithm }, done) {
    let targets = null;
    if (packages.length) {
      targets = this.map.packages.filter((cell) => packages.includes(this.packageNumber(cell)));
    } else if (nearest !== null) {
      targets = this.nearestPackages(nearest);
      if (!targets.length) {
        done.push("No package can be reached, so the robot stays where it is.");
        return false;
      }
    }
    this.targets = targets;
    this.avoidSlow = avoid_slow;
    if (order) this.order = order;
    if (algorithm) this.algorithm = algorithm;

    if (this.isRunning) {
      this.needsReplan = false;
      this.sim.changeOrders({ targets, avoidSlow: avoid_slow, order: this.order,
        algorithm: this.algorithm });
    } else {
      this.start();
    }

    const names = targets ? this.nameOf(targets) : "all packages";
    done.push(`Collect ${nearest === null ? "" : `the nearest ${nearest === 1 ? "one" : nearest}: `}`
      + `${names}. ${this.order === "best" ? "Best order" : "Nearest first"}, ${this.algorithm}.`);
    if (avoid_slow) {
      done.push(this.plan.avoidedSlow ? "The route goes without entering a slow zone."
        : "The slow zones cannot be avoided without leaving something behind, "
          + "so this is the normal route.");
    }
    return true;
  }

  /** "Nearest" means the lowest A* cost from where the robot is now. */
  nearestPackages(count) {
    const left = this.sim?.status === DONE ? this.map : this.current;
    const from = this.isRunning ? this.robot : this.map.base;
    return left.packages
      .map((cell) => ({ cell, cost: astar(left, from, cell).cost }))
      .filter((one) => one.cost !== null)
      .sort((a, b) => a.cost - b.cost)
      .slice(0, count)
      .map((one) => one.cell);
  }

  changePlace(place, done, changes) {
    if (this.sim?.status === DONE) this.backToBase();
    const cells = cellsToChange(place, readSituation(this.facts()));
    for (const cell of cells) {
      const key = this.map.key(cell);
      const change = { cell, before: this.map.symbol(cell), blocked: this.blocked.get(key) };
      if (place.type === "block") {
        this.blocked.set(key, change.before);
        this.setCell(cell, SHELF);
      } else if (place.type === "unblock") {
        this.setCell(cell, this.blocked.get(key));
        this.blocked.delete(key);
      } else {
        this.setCell(cell, SLOW);
      }
      change.after = this.map.symbol(cell);
      changes.push(change);
    }
    this.afterChange();

    let where = `aisle ${place.aisle}`;
    if (place.aisle === null) where = place.from === place.to ? place.from : `${place.from} to ${place.to}`;
    const verb = { block: "Blocked", unblock: "Opened", add_slow_zone: "Slow zone added in" };
    done.push(`${verb[place.type]} ${where}`
      + ` (${plural(cells.length, "cell")}).`);
  }

  /** Put the cells back, except where something else has happened since. */
  undo(changes) {
    if (this.sim?.status === DONE) this.backToBase();
    for (const { cell, before, after, blocked } of [...changes].reverse()) {
      const robotIsThere = this.sim && sameCell(cell, this.robot);
      if (this.map.symbol(cell) !== after || (before === SHELF && robotIsThere)) continue;
      this.setCell(cell, before);
      if (blocked === undefined) this.blocked.delete(this.map.key(cell));
      else this.blocked.set(this.map.key(cell), blocked);
    }
    this.afterChange();
    if (this.needsReplan) this.replan();
  }

  /** The calculated result, in sentences. These numbers never come from the AI. */
  resultLines() {
    if (!this.plan.canReturn) return ["The robot has no way back to base now."];
    const lines = [];
    if (this.plan.legs.length) {
      lines.push(`${this.isRunning && this.sim.replans ? "New route from here" : "Route"}: `
        + `cost ${this.plan.cost}, ${plural(this.plan.exploredCount, "cell check")}.`);
    }
    if (this.plan.unreachable.length) {
      lines.push(`Out of reach: ${this.nameOf(this.plan.unreachable)}.`);
    }
    return lines;
  }

  nameOf(cells) {
    const numbers = cells.map((cell) => this.packageNumber(cell)).sort((a, b) => a - b);
    return `package${numbers.length === 1 ? "" : "s"} ${numbers.join(", ")}`;
  }

  // ---- the facts for the AI ----

  /** The map without the reported blockages. Aisles are numbered on this one. */
  openMap() {
    const open = this.map.copy();
    for (const [key, symbol] of this.blocked) {
      open.setCell([Math.floor(key / open.cols), key % open.cols], symbol);
    }
    return open;
  }

  facts() {
    const { sim, plan } = this;
    const figures = this.numbers();
    const toNumbers = (cells) => cells.map((cell) => this.packageNumber(cell)).filter(Boolean);
    let status = "ready";
    if (sim) status = { [DONE]: "done", [TRAPPED]: "trapped" }[sim.status] ?? "running";
    const running = this.isRunning;
    const fourWays = Object.keys(ALGORITHMS).map((name) =>
      ({ name, algorithm: name, heuristic: this.heuristic }));

    return {
      map: this.openMap().toText(),
      blocked: [...this.blocked.keys()].map((key) =>
        cellName([Math.floor(key / this.map.cols), key % this.map.cols])),
      packages: this.map.packages.map((cell) => ({
        number: this.packageNumber(cell), cell: cellName(cell),
        collected: running && sim.collected.some((other) => sameCell(other, cell)) })),
      robot: cellName(this.robot),
      status,
      algorithm: this.algorithm, heuristic: this.heuristic, order: this.order,
      wanted: this.targets && toNumbers(this.targets.filter((cell) => this.packageNumber(cell))),
      avoidSlow: this.avoidSlow,
      travelled: sim ? sim.travelledCost : 0,
      replans: sim ? sim.replans : 0,
      plan: figures && { canReturn: plan.canReturn, cost: plan.cost, steps: figures.steps,
        slowCells: figures.slowCells, checks: figures.checks, explored: figures.explored,
        openCells: figures.openCells, avoidedSlow: plan.avoidedSlow,
        pickupOrder: toNumbers(plan.pickupOrder), unreachable: toNumbers(plan.unreachable) },
      compare: this.compare(fourWays).map(({ name, canReturn, routeCost, steps, slowCells, checks }) =>
        ({ name, canReturn, cost: routeCost, steps, slowCells, checks })),
    };
  }
}
