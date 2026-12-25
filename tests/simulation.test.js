import assert from "node:assert/strict";
import { test } from "node:test";

import { DONE, MOVING, Simulation, TRAPPED } from "../js/simulation.js";
import { Warehouse } from "../js/warehouse.js";

const simulate = (map, options = {}) => new Simulation(Warehouse.fromText(map), {
  algorithm: "A*", heuristic: "Manhattan", order: "best", ...options });

function finish(sim) {
  for (let i = 0; i < 1000; i += 1) if (!sim.step()) return;
  assert.fail("the robot never stopped");
}

test("a full run costs what the plan said and ends at base", () => {
  const sim = simulate("P......P.R..P");
  const planned = sim.plan.cost;
  finish(sim);
  assert.deepEqual([sim.status, sim.travelledCost, planned, sim.replans], [DONE, 24, 24, 0]);
  assert.deepEqual(sim.position, [0, 9]);
});

test("the robot replans around a new shelf from where it is", () => {
  const sim = simulate("R...P\n.....");
  sim.step();
  sim.warehouse.setCell([0, 2], "#");
  sim.replan();
  assert.deepEqual(sim.position, [0, 1]);
  finish(sim);
  assert.deepEqual([sim.status, sim.replans, sim.travelledCost], [DONE, 1, 12]);
});

test("a trapped robot waits, then continues when it is freed", () => {
  const sim = simulate("R...P");
  sim.step();
  sim.step();
  sim.warehouse.setCell([0, 1], "#");
  sim.replan();
  assert.equal(sim.status, TRAPPED);
  assert.equal(sim.step(), false);
  sim.warehouse.setCell([0, 1], ".");
  sim.replan();
  assert.equal(sim.status, MOVING);
  finish(sim);
  assert.equal(sim.travelledCost, 8);
});

test("the robot never drives into a shelf, even without a replan call", () => {
  const sim = simulate("R...P\n.....");
  sim.warehouse.setCell([0, 1], "#");
  sim.step();
  assert.deepEqual(sim.position, [1, 0]);
});

test("the user's own map keeps its packages", () => {
  const warehouse = Warehouse.fromText("R.P");
  finish(new Simulation(warehouse, { algorithm: "BFS", heuristic: "Manhattan", order: "best" }));
  assert.equal(warehouse.toText(), "R.P");
});

test("with chosen packages, the robot leaves the others alone", () => {
  const sim = simulate("R.P.P", { targets: [[0, 4]] });
  assert.deepEqual(sim.remaining, [[0, 4]]);
  finish(sim);
  assert.deepEqual(sim.collected, [[0, 4]]);
  assert.equal(sim.warehouse.symbol([0, 2]), "P");
});

test("avoiding slow zones takes the way round", () => {
  const map = "R~P\n#.#\n...";          // the only way is through the slow cell
  const wide = "R~P\n...";
  assert.equal(simulate(wide, { avoidSlow: true }).plan.avoidedSlow, true);
  assert.ok(simulate(wide, { avoidSlow: true, algorithm: "BFS" }).route
    .every((cell) => cell.join() !== "0,1"));
  // If avoiding them would leave a package behind, the normal route is used.
  const forced = simulate(map, { avoidSlow: true });
  assert.equal(forced.plan.avoidedSlow, false);
  finish(forced);
  assert.equal(forced.collected.length, 1);
});

test("new orders during a run continue from the current cell", () => {
  const sim = simulate("P..R..P");
  sim.step();
  const here = sim.position;
  sim.changeOrders({ algorithm: "UCS", targets: [[0, 0]] });
  assert.deepEqual([sim.position, sim.algorithm, sim.replans], [here, "UCS", 1]);
  finish(sim);
  assert.deepEqual(sim.collected, [[0, 0]]);
});
