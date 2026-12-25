// The numbers behind the two rings. No drawing happens here.
// This is the JavaScript version of performance.py.

import { SHELF, SLOW } from "./warehouse.js";

/** Work out the numbers for one plan on the map it was made for. */
export function measure(warehouse, plan) {
  // A Set keeps each cell once, however many legs explored it.
  const differentCells = new Set(
    plan.legs.flatMap((leg) => leg.explored.map((cell) => warehouse.key(cell))));
  const entered = plan.route.slice(1);   // the start is free
  const slowCells = entered.filter((cell) => warehouse.symbol(cell) === SLOW);
  const slowCost = slowCells.reduce((total, cell) => total + warehouse.cost(cell), 0);
  const openCells = warehouse.rows * warehouse.cols - warehouse.find(SHELF).length;

  return {
    hasRoute: plan.canReturn,
    openCells,                       // every cell that is not a shelf
    explored: differentCells.size,   // DIFFERENT cells, so never more than openCells
    notExplored: openCells - differentCells.size,
    checks: plan.exploredCount,      // cells explored, counted again on every leg
    legs: plan.legs.length,
    steps: entered.length,
    slowCells: slowCells.length,
    floorCost: plan.cost - slowCost, // paid on cells that cost 1
    slowCost,                        // paid in slow zones
    routeCost: plan.cost,
  };
}

/** Browsers only measure in steps of about 0.1 ms, so 0.0 would not be true. */
export function timeText(timeMs) {
  return timeMs < 0.05 ? "< 0.1 ms" : `${timeMs.toFixed(1)} ms`;
}

/** Rounded, but "0%" and "100%" are kept for when they are exactly true. */
export function percentText(part, whole) {
  if (part === 0) return "0%";
  if (part === whole) return "100%";
  return `${Math.min(99, Math.max(1, Math.round((100 * part) / whole)))}%`;
}
