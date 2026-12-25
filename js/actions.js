// The only things the AI may ask for, and the plain code that checks them.
//
// The same checks run twice: on the server before an answer is sent, and in the
// browser before anything is done. Nothing here trusts the AI or the visitor.

import { cellName, findAisles, parseCell } from "./labels.js";
import { ORDERS } from "./planner.js";
import { ALGORITHMS, HEURISTICS } from "./search.js";
import { FLOOR, PACKAGE, SHELF, SLOW, Warehouse, sameCell } from "./warehouse.js";

export const ACTION_TYPES = ["run_mission", "block", "unblock", "add_slow_zone",
  "select_algorithm"];
export const MAX_ACTIONS = 3;
export const MAX_SIDE = 40;    // the largest map, in rows or columns
const MAX_AREA = 60;           // the most cells one action may change
export const STATUSES = ["ready", "running", "trapped", "done"];

// ---- checking the actions ----

/**
 * Returns { actions, problems }. The actions are rebuilt from checked values only.
 * One bad action stops them all, so that half an order is never carried out.
 */
export function checkActions(raw, situation) {
  if (!Array.isArray(raw)) return { actions: [], problems: ["The answer had no list of actions."] };
  if (raw.length > MAX_ACTIONS) {
    return { actions: [], problems: [`That is more than ${MAX_ACTIONS} actions at once.`] };
  }
  const actions = [];
  const problems = [];
  for (const item of raw) {
    try {
      actions.push(checkAction(item, situation));
    } catch (problem) {
      problems.push(problem.message);
    }
  }
  return problems.length ? { actions: [], problems } : { actions, problems };
}

function checkAction(item, situation) {
  const type = item?.type;
  if (type === "run_mission") return checkMission(item, situation);
  if (type === "select_algorithm") {
    return { type, algorithm: checkAlgorithm(item.algorithm) };
  }
  if (["block", "unblock", "add_slow_zone"].includes(type)) return checkPlace(item, situation);
  throw new Error("The AI asked for something this app does not allow.");
}

function checkMission(item, situation) {
  const { packages = [], nearest = null, order = null, avoid_slow = false } = item;
  const waiting = situation.packages.filter((one) => !one.collected);
  if (!waiting.length) throw new Error("There are no packages left to collect.");

  if (!Array.isArray(packages)) throw new Error("The package numbers are not a list.");
  for (const number of packages) {
    const found = situation.packages.find((one) => one.number === number);
    if (!found) throw new Error(`There is no package ${shorten(number)} on the map.`);
    if (found.collected) throw new Error(`Package ${number} has already been collected.`);
  }
  if (new Set(packages).size !== packages.length) {
    throw new Error("The same package was ordered twice.");
  }

  if (nearest !== null) {
    if (packages.length) throw new Error("Choose package numbers or the nearest ones, not both.");
    if (!Number.isInteger(nearest) || nearest < 1) {
      throw new Error("The number of nearest packages must be 1 or more.");
    }
    if (nearest > waiting.length) {
      throw new Error(`There ${waiting.length === 1 ? "is" : "are"} only ${waiting.length} `
        + `package${waiting.length === 1 ? "" : "s"} left to collect, not ${nearest}.`);
    }
  }
  if (order !== null && !ORDERS.includes(order)) throw new Error("That pickup order does not exist.");
  if (typeof avoid_slow !== "boolean") throw new Error("Avoiding slow zones must be yes or no.");
  const algorithm = item.algorithm == null ? null : checkAlgorithm(item.algorithm);
  return { type: "run_mission", packages: [...packages], nearest, order, avoid_slow, algorithm };
}

function checkAlgorithm(name) {
  if (typeof name !== "string" || !Object.hasOwn(ALGORITHMS, name)) {
    throw new Error(`Choose one of these algorithms: ${Object.keys(ALGORITHMS).join(", ")}.`);
  }
  return name;
}

/** A place is an aisle, or one cell, or a rectangle between two cells. */
function checkPlace(item, situation) {
  const { type, aisle = null, from = null, to = null } = item;
  if ((aisle === null) === (from === null) || (aisle !== null && to !== null)) {
    throw new Error("The place must be one aisle, or cells such as K4.");
  }
  if (aisle !== null && !situation.aisles.some((one) => one.number === aisle)) {
    const count = situation.aisles.length;
    throw new Error(`There is no aisle ${shorten(aisle)}. `
      + (count ? `This map has aisles 1 to ${count}.` : "This map has no aisles."));
  }
  for (const name of [from, to].filter((one) => one !== null)) {
    const cell = parseCell(name);
    if (!cell || !situation.map.contains(cell)) {
      throw new Error(`${shorten(name)} is not a cell on this map.`);
    }
  }

  const tidy = (name) => (name === null ? null : cellName(parseCell(name)));
  const place = { type, aisle, from: tidy(from), to: tidy(to ?? from) };
  const cells = cellsOf(place, situation);
  if (aisle === null && cells.length > MAX_AREA) {
    throw new Error(`That area is too large. The limit is ${MAX_AREA} cells.`);
  }
  if (type !== "unblock" && cells.some((cell) => sameCell(cell, situation.map.base))) {
    throw new Error(`${cellName(situation.map.base)} is the base, which cannot be changed.`);
  }
  if (!cellsToChange(place, situation).length) {
    throw new Error({
      block: "There is nothing to block there: it is a shelf, a package, or under the robot.",
      unblock: "No blockage was reported there. Real shelves are never removed.",
      add_slow_zone: "There is no normal floor there to turn into a slow zone.",
    }[type]);
  }
  return place;
}

/** What the AI wrote may be long or strange, so only a short piece is repeated. */
function shorten(value) {
  return String(value).slice(0, 12);
}

// ---- which cells a place means ----

function cellsOf({ aisle, from, to }, situation) {
  if (aisle !== null) return situation.aisles.find((one) => one.number === aisle).cells;
  const [a, b] = [parseCell(from), parseCell(to)];
  const cells = [];
  for (let row = Math.min(a[0], b[0]); row <= Math.max(a[0], b[0]); row += 1) {
    for (let col = Math.min(a[1], b[1]); col <= Math.max(a[1], b[1]); col += 1) {
      cells.push([row, col]);
    }
  }
  return cells;
}

/** The cells that really change: never packages, real shelves or the robot's cell. */
export function cellsToChange(place, situation) {
  const { map, blocked, robot } = situation;
  const isBlocked = (cell) => blocked.some((other) => sameCell(other, cell));
  return cellsOf(place, situation).filter((cell) => {
    const symbol = map.symbol(cell);
    if (place.type === "unblock") return isBlocked(cell);
    if (isBlocked(cell) || sameCell(cell, robot)) return false;
    if (place.type === "block") return symbol === FLOOR || symbol === SLOW;
    return symbol === FLOOR;
  });
}

// ---- reading the situation ----

/**
 * Check the facts that the browser sends, and rebuild them from checked values.
 * Any text that does not belong is dropped, so a visitor cannot use the facts to
 * smuggle in instructions for the AI. Throws an Error if something is wrong.
 *
 * map is the warehouse WITHOUT the reported blockages, which are listed in blocked.
 * That way an aisle keeps its number while it is blocked.
 */
export function readSituation(facts) {
  must(facts && typeof facts === "object" && typeof facts.map === "string");
  must(facts.map.length <= MAX_SIDE * (MAX_SIDE + 2));
  const map = Warehouse.fromText(facts.map);
  must(map.rows <= MAX_SIDE && map.cols <= MAX_SIDE);

  const readCell = (name) => {
    const cell = parseCell(name);
    must(cell && map.contains(cell));
    return cell;
  };
  const list = (value, longest) => {
    must(Array.isArray(value) && value.length <= longest);
    return value;
  };

  const packages = list(facts.packages, 7).map((one) => {
    const cell = readCell(one?.cell);
    must(map.symbol(cell) === PACKAGE);
    must(Number.isInteger(one.number) && one.number >= 1 && one.number <= 7);
    return { number: one.number, cell, collected: one.collected === true };
  });
  must(packages.length === map.packages.length);
  must(new Set(packages.map((one) => one.number)).size === packages.length);
  must(new Set(packages.map((one) => String(one.cell))).size === packages.length);
  const readNumbers = (value) => list(value, 7).map((number) => {
    must(packages.some((one) => one.number === number));
    return number;
  });

  const blocked = list(facts.blocked, MAX_SIDE * MAX_SIDE).map(readCell);
  must(blocked.every((cell) => [FLOOR, SLOW].includes(map.symbol(cell))));
  const robot = readCell(facts.robot);
  must(map.symbol(robot) !== SHELF);
  must(STATUSES.includes(facts.status));
  must(Object.hasOwn(ALGORITHMS, facts.algorithm));
  must(Object.hasOwn(HEURISTICS, facts.heuristic));
  must(ORDERS.includes(facts.order));

  const readPlan = (plan) => ({
    canReturn: plan?.canReturn === true,
    ...readFigures(plan, ["cost", "steps", "slowCells", "checks"]),
  });

  return {
    map, aisles: findAisles(map), packages, blocked, robot,
    status: facts.status,
    algorithm: facts.algorithm, heuristic: facts.heuristic, order: facts.order,
    wanted: facts.wanted === null ? null : readNumbers(facts.wanted),
    avoidSlow: facts.avoidSlow === true,
    ...readFigures(facts, ["travelled", "replans"]),
    plan: facts.plan === null ? null : {
      ...readPlan(facts.plan),
      ...readFigures(facts.plan, ["explored", "openCells"]),
      avoidedSlow: facts.plan.avoidedSlow === true,
      pickupOrder: readNumbers(facts.plan.pickupOrder),
      unreachable: readNumbers(facts.plan.unreachable),
    },
    compare: list(facts.compare, 4).map((one) => {
      must(Object.hasOwn(ALGORITHMS, one?.name));
      return { name: one.name, ...readPlan(one) };
    }),
  };
}

function readFigures(source, names) {
  return Object.fromEntries(names.map((name) => {
    const value = source?.[name];
    must(Number.isInteger(value) && value >= 0 && value < 1e6);
    return [name, value];
  }));
}

function must(isTrue) {
  if (!isTrue) throw new Error("The map information is not valid.");
}
