// The robot carrying out a mission, one cell at a time. Nothing here draws anything.
// This is the JavaScript version of simulation.py, with two additions for the
// assistant: collecting only some packages (targets), and avoiding slow zones.

import { planAvoidingSlow, planMission } from "./planner.js";
import { FLOOR, PACKAGE, SHELF, sameCell } from "./warehouse.js";

export const MOVING = "moving";
export const TRAPPED = "trapped";   // no way back to base: wait until the map changes
export const DONE = "done";

export class Simulation {
  /** orders: { algorithm, heuristic, order, targets, avoidSlow } */
  constructor(warehouse, orders) {
    // The robot works on its own copy, so that picking up a package does not
    // remove it from the map the user drew. To change the map during a run,
    // change sim.warehouse and then call replan().
    this.warehouse = warehouse.copy();
    this.targets = null;       // the packages to collect; null means all of them
    this.avoidSlow = false;
    Object.assign(this, orders);

    this.position = this.warehouse.base;
    this.trail = [this.position];   // every cell driven so far, for drawing
    this.collected = [];       // in the order they were picked up
    this.travelledCost = 0;
    this.replans = 0;
    this.exploredCount = 0;    // adds up over every plan made
    this.timeMs = 0;
    this.makePlan();
  }

  /** Wanted packages still on the floor. A collected one is taken off the map. */
  get remaining() {
    return this.warehouse.packages.filter((cell) => this.wants(cell));
  }

  wants(cell) {
    return !this.targets || this.targets.some((target) => sameCell(target, cell));
  }

  get leg() {
    return this.plan.legs[this.legIndex];
  }

  /** The cells still ahead of the robot. */
  get route() {
    return this.status === MOVING ? this.plan.route.slice(this.stepsTaken + 1) : [];
  }

  /** Plan from where the robot is now, for the packages that are left. */
  makePlan() {
    this.pickUpPackage();
    const makeIt = this.avoidSlow ? planAvoidingSlow : planMission;
    this.plan = makeIt(this.warehouse, this.position, this.remaining,
      this.algorithm, this.heuristic, this.order);
    this.exploredCount += this.plan.exploredCount;
    this.timeMs += this.plan.timeMs;
    this.stepsTaken = 0;       // steps along the current plan
    this.legIndex = 0;
    this.stepsIntoLeg = 0;

    if (!this.plan.canReturn) this.status = TRAPPED;
    else if (!this.plan.legs.length) this.status = DONE;
    else this.status = MOVING;
  }

  /** Call this after changing the map. It also frees a trapped robot if it can. */
  replan() {
    if (this.status === DONE) return;
    this.replans += 1;
    this.makePlan();
  }

  /** Finish the mission under new orders, starting from where the robot is. */
  changeOrders(orders) {
    Object.assign(this, orders);
    this.replan();
  }

  /** Move one cell. Returns false if the robot is trapped or done. */
  step() {
    if (this.status === MOVING && this.warehouse.symbol(this.route[0]) === SHELF) {
      this.replan();   // a safety net: never drive into a shelf
    }
    if (this.status !== MOVING) return false;

    this.position = this.route[0];
    this.trail.push(this.position);
    this.travelledCost += this.warehouse.cost(this.position);
    this.pickUpPackage();

    this.stepsTaken += 1;
    this.stepsIntoLeg += 1;
    if (this.stepsIntoLeg === this.leg.path.length - 1) {
      this.legIndex += 1;
      this.stepsIntoLeg = 0;
    }
    if (this.legIndex === this.plan.legs.length) this.status = DONE;
    return true;
  }

  pickUpPackage() {
    if (this.warehouse.symbol(this.position) === PACKAGE && this.wants(this.position)) {
      this.collected.push(this.position);
      this.warehouse.setCell(this.position, FLOOR);
    }
  }
}
