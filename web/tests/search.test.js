// The JavaScript version must give exactly the same answers as the tested Python version.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { SAMPLE_MAPS } from "../js/maps.js";
import { measure, percentText } from "../js/performance.js";
import { planMission } from "../js/planner.js";
import { ALGORITHMS, astar, bfs, greedy, ucs } from "../js/search.js";
import { Warehouse, randomWarehouse } from "../js/warehouse.js";

const file = new URL("./fixtures/python_cases.json", import.meta.url);
const cases = JSON.parse(readFileSync(file, "utf8"));
const text = (cells) => cells.map((cell) => cell.join(",")).join(" ");

test("every mission matches Python: cost, route, pickup order and cells explored", () => {
  let missions = 0;
  for (const { name, map, results } of cases) {
    const warehouse = Warehouse.fromText(map);
    for (const wanted of results) {
      const plan = planMission(warehouse, warehouse.base, warehouse.packages,
        wanted.algorithm, wanted.heuristic, wanted.order);
      const numbers = measure(warehouse, plan);
      const label = `${name} ${wanted.algorithm} ${wanted.heuristic} ${wanted.order}`;
      assert.deepEqual({
        algorithm: wanted.algorithm, heuristic: wanted.heuristic, order: wanted.order,
        cost: plan.cost, route: text(plan.route), pickupOrder: text(plan.pickupOrder),
        unreachable: text(plan.unreachable),
        exploredPerLeg: plan.legs.map((leg) => leg.explored.length),
        lastExplored: plan.legs.length ? text(plan.legs.at(-1).explored) : "",
        differentCells: numbers.explored, openCells: numbers.openCells,
        floorCost: numbers.floorCost, slowCost: numbers.slowCost,
      }, wanted, label);
      missions += 1;
    }
  }
  assert.ok(missions >= 500, `only ${missions} missions were compared`);
});

test("the sample maps are the same as in the Python project", () => {
  const files = { small_shop: "1_small_shop", supermarket: "2_supermarket",
    big_warehouse: "3_big_warehouse" };
  for (const [name, fileName] of Object.entries(files)) {
    const path = new URL(`../../maps/${fileName}.txt`, import.meta.url);
    const wanted = readFileSync(path, "utf8").trim().replaceAll("\r", "");
    assert.equal(Warehouse.fromText(SAMPLE_MAPS[name].text).toText(), wanted);
  }
});

test("no route gives null, and start equal to goal costs nothing", () => {
  const blocked = Warehouse.fromText("R.#P");
  for (const search of [bfs, ucs, greedy, astar]) {
    assert.equal(search(blocked, [0, 0], [0, 3]).path, null);
    const here = search(blocked, [0, 0], [0, 0]);
    assert.deepEqual([here.path, here.cost], [[[0, 0]], 0]);
  }
});

test("no legs when the base is cut off", () => {
  const warehouse = Warehouse.fromText("R#.P");
  const plan = planMission(warehouse, [0, 2], warehouse.packages, "A*", "Manhattan", "best");
  assert.equal(plan.canReturn, false);
  assert.deepEqual([plan.legs, plan.route, plan.cost], [[], [], 0]);
});

test("bad maps and bad edits are refused", () => {
  for (const bad of ["", "R..\n..", "R.X", "..P", "R.R", "RPPPPPPPP"]) {
    assert.throws(() => Warehouse.fromText(bad), Error, bad);
  }
  const warehouse = Warehouse.fromText("RPPPPPPP.");
  assert.throws(() => warehouse.setCell([0, 0], "#"));
  assert.throws(() => warehouse.setCell([0, 8], "P"));
  assert.throws(() => warehouse.setCell([0, 9], "#"));
  assert.throws(() => warehouse.setCell([0, 8], "X"));
});

test("placing the base moves it", () => {
  const warehouse = Warehouse.fromText("R.P");
  warehouse.setCell([0, 1], "R");
  assert.equal(warehouse.toText(), ".RP");
});

test("every package on a random map can be reached", () => {
  for (let i = 0; i < 40; i += 1) {
    const warehouse = randomWarehouse(16, 22, 5);
    assert.equal(warehouse.packages.length, 5);
    for (const cell of warehouse.packages) assert.ok(astar(warehouse, warehouse.base, cell).path);
  }
});

test("percentages only say 0 or 100 when that is exact", () => {
  assert.deepEqual([percentText(0, 380), percentText(1, 380), percentText(379, 380),
    percentText(380, 380), percentText(0, 0)], ["0%", "1%", "99%", "100%", "0%"]);
});

test("there are four algorithms", () => {
  assert.deepEqual(Object.keys(ALGORITHMS), ["BFS", "UCS", "Greedy", "A*"]);
});
