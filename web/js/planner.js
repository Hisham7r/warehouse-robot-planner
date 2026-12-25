// Turns "collect these packages" into a list of single searches, called legs.
// This is the JavaScript version of planner.py.
//
// There are two separate decisions:
//   1. In what ORDER to visit the packages. This always uses A* costs.
//   2. Which PATH to take on each leg. This uses the algorithm the user picked.
// Fixing the first makes comparing algorithms on the second fair.

import { astar, runSearch } from "./search.js";
import { SHELF, SLOW, sameCell } from "./warehouse.js";

export const ORDERS = ["best", "nearest"];

function makePlan({ legs = [], pickupOrder = [], unreachable = [], canReturn = true }) {
  const sum = (value) => legs.reduce((total, leg) => total + value(leg), 0);
  return {
    legs,           // one search result per leg
    pickupOrder,    // packages, as they get collected
    unreachable,    // packages with no route to them
    canReturn,      // false if the base is cut off
    avoidedSlow: false,
    cost: sum((leg) => leg.cost),
    exploredCount: sum((leg) => leg.explored.length),
    timeMs: sum((leg) => leg.timeMs),   // the legs only, not choosing the order
    // Every cell of the mission in order. A leg starts where the last one ended.
    route: legs.length ? [legs[0].path[0], ...legs.flatMap((leg) => leg.path.slice(1))] : [],
  };
}

/** Plan: from start, collect the packages, and finish at the base. */
export function planMission(warehouse, start, packages, algorithm, heuristic, order) {
  const base = warehouse.base;
  if (!astar(warehouse, start, base).path) return makePlan({ canReturn: false });

  const reachable = [];
  const unreachable = [];
  for (const cell of packages) {
    (astar(warehouse, start, cell).path ? reachable : unreachable).push(cell);
  }

  const cost = pairwiseCosts(warehouse, start, reachable, base);
  const chooseOrder = order === "best" ? bestOrder : nearestOrder;
  let waiting = chooseOrder(cost, start, reachable, base);

  const legs = [];
  const pickupOrder = [];
  let position = start;
  while (waiting.length) {
    const leg = runSearch(warehouse, position, waiting[0], algorithm, heuristic);
    legs.push(leg);
    // The robot picks up any wanted package it drives over, so a package met on
    // the way to another one must not get a leg of its own later.
    for (const cell of leg.path) {
      if (waiting.some((other) => sameCell(other, cell))) {
        waiting = waiting.filter((other) => !sameCell(other, cell));
        pickupOrder.push(cell);
      }
    }
    position = leg.path.at(-1);
  }
  if (!sameCell(position, base)) {
    legs.push(runSearch(warehouse, position, base, algorithm, heuristic));
  }
  return makePlan({ legs, pickupOrder, unreachable });
}

/**
 * The same, but slow zones count as blocked. If that would leave a package or the
 * base out of reach, the normal plan is used, and plan.avoidedSlow stays false.
 */
export function planAvoidingSlow(warehouse, start, packages, algorithm, heuristic, order) {
  const normal = planMission(warehouse, start, packages, algorithm, heuristic, order);
  const closed = warehouse.copy();
  for (const cell of warehouse.find(SLOW)) closed.setCell(cell, SHELF);
  const plan = planMission(closed, start, packages, algorithm, heuristic, order);
  if (!plan.canReturn || plan.unreachable.length > normal.unreachable.length) return normal;
  return { ...plan, avoidedSlow: true };
}

// ---- choosing the pickup order ----

/** The cheapest cost between every two stops, as a function cost(from, to). */
export function pairwiseCosts(warehouse, start, packages, base) {
  const costs = new Map();
  const name = (from, to) => `${from}>${to}`;
  for (const from of [start, ...packages]) {
    for (const to of [...packages, base]) {
      costs.set(name(from, to), astar(warehouse, from, to).cost);
    }
  }
  return (from, to) => costs.get(name(from, to));
}

/** Try every order and keep the cheapest. n packages have n! orders. */
function bestOrder(cost, start, packages, base) {
  let best = [];
  let lowest = Infinity;
  for (const order of permutations(packages)) {
    const stops = [start, ...order, base];
    let total = 0;
    for (let i = 1; i < stops.length; i += 1) total += cost(stops[i - 1], stops[i]);
    if (total < lowest) {
      lowest = total;
      best = order;
    }
  }
  return best;
}

function* permutations(items) {
  if (!items.length) yield [];
  for (let i = 0; i < items.length; i += 1) {
    const others = [...items.slice(0, i), ...items.slice(i + 1)];
    for (const rest of permutations(others)) yield [items[i], ...rest];
  }
}

/** Always go to the closest package next. Quick, but it does not think ahead. */
function nearestOrder(cost, start, packages) {
  const order = [];
  const waiting = [...packages];
  let position = start;
  while (waiting.length) {
    const from = position;
    position = waiting.reduce((closest, cell) =>
      (cost(from, cell) < cost(from, closest) ? cell : closest));
    waiting.splice(waiting.indexOf(position), 1);
    order.push(position);
  }
  return order;
}
