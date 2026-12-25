// Four search algorithms that find a path between two cells.
// This is the JavaScript version of search.py and gives exactly the same answers.
//
// All four are the same loop: take a cell off the frontier, stop if it is the
// goal, otherwise add its neighbours. They differ only in WHICH cell comes off
// the frontier next:
//
//     BFS      the one that was added first   (a queue)
//     UCS      the lowest g                   (a priority queue)
//     Greedy   the lowest h                   (a priority queue)
//     A*       the lowest g + h               (a priority queue)
//
// g is the cost paid so far. h is the heuristic: an estimate of the cost to go.

import { sameCell } from "./warehouse.js";

// ---- heuristics ----

/** Rows plus columns to the goal: the exact step count if nothing is in the way. */
export function manhattan(cell, goal) {
  return Math.abs(cell[0] - goal[0]) + Math.abs(cell[1] - goal[1]);
}

/** Straight-line distance. Never more than Manhattan, so it guides less strongly. */
export function euclidean(cell, goal) {
  return Math.sqrt((cell[0] - goal[0]) ** 2 + (cell[1] - goal[1]) ** 2);
}

// ---- the four algorithms ----

/** Breadth-first search: fewest steps. It never looks at the cost of a cell. */
export function bfs(warehouse, start, goal) {
  const began = performance.now();
  const frontier = [start];
  const cameFrom = new Map([[warehouse.key(start), null]]);
  const explored = [];

  // Reading along the list, instead of removing the first item, is much faster.
  for (let first = 0; first < frontier.length; first += 1) {
    const cell = frontier[first];
    explored.push(cell);
    // BFS could test for the goal earlier, when a cell is added. It is done
    // here so that all four algorithms count explored cells the same way.
    if (sameCell(cell, goal)) break;
    for (const neighbour of warehouse.neighbours(cell)) {
      if (!cameFrom.has(warehouse.key(neighbour))) {
        cameFrom.set(warehouse.key(neighbour), cell);
        frontier.push(neighbour);
      }
    }
  }
  return makeResult(warehouse, cameFrom, goal, explored, began);
}

/** Uniform-cost search: always the cheapest path, but it spreads in every direction. */
export function ucs(warehouse, start, goal) {
  return prioritySearch(warehouse, start, goal, () => 0, (g) => g);
}

/** Greedy best-first: rushes to the goal and ignores the cost already paid. */
export function greedy(warehouse, start, goal, heuristic = manhattan) {
  return prioritySearch(warehouse, start, goal, heuristic, (g, h) => h);
}

/** A*: the cheapest path, as with UCS, but aimed at the goal by the heuristic. */
export function astar(warehouse, start, goal, heuristic = manhattan) {
  return prioritySearch(warehouse, start, goal, heuristic, (g, h) => g + h);
}

/** The loop shared by UCS, Greedy and A*. priority(g, h): lowest comes off first. */
function prioritySearch(warehouse, start, goal, heuristic, priority) {
  const began = performance.now();
  const costSoFar = new Map([[warehouse.key(start), 0]]);
  const cameFrom = new Map([[warehouse.key(start), null]]);
  const explored = [];
  const exploredKeys = new Set();   // the same cells as the list, but quick to look up

  // Entries are [priority, h, number, cell]. Equal priorities are settled by the
  // lower h, and then by the entry that was added first.
  let number = 0;
  const firstH = heuristic(start, goal);
  const frontier = [];
  pushEntry(frontier, [priority(0, firstH), firstH, number, start]);

  while (frontier.length) {
    const cell = popLowest(frontier)[3];
    const key = warehouse.key(cell);
    // A cell is added again whenever a cheaper way to it is found, so
    // out-of-date copies can still be waiting here. Skip those.
    if (exploredKeys.has(key)) continue;
    explored.push(cell);
    exploredKeys.add(key);
    if (sameCell(cell, goal)) break;

    for (const neighbour of warehouse.neighbours(cell)) {
      const nextKey = warehouse.key(neighbour);
      if (exploredKeys.has(nextKey)) continue;
      const newCost = costSoFar.get(key) + warehouse.cost(neighbour);
      if (!costSoFar.has(nextKey) || newCost < costSoFar.get(nextKey)) {
        costSoFar.set(nextKey, newCost);
        cameFrom.set(nextKey, cell);
        const h = heuristic(neighbour, goal);
        number += 1;
        pushEntry(frontier, [priority(newCost, h), h, number, neighbour]);
      }
    }
  }
  return makeResult(warehouse, cameFrom, goal, explored, began);
}

/** Follow the cameFrom links back from the goal to get the path. */
function makeResult(warehouse, cameFrom, goal, explored, began) {
  let path = null;
  let cost = null;
  if (cameFrom.has(warehouse.key(goal))) {
    path = [];
    for (let cell = goal; cell !== null; cell = cameFrom.get(warehouse.key(cell))) {
      path.push(cell);
    }
    path.reverse();
    // The start is free: the robot is already standing there.
    cost = path.slice(1).reduce((total, cell) => total + warehouse.cost(cell), 0);
  }
  return { path, cost, explored, timeMs: performance.now() - began };
}

// ---- the priority queue ----
// Python has heapq built in; JavaScript has nothing like it, so this is a small
// binary heap. The entry at position i is never higher than the ones at 2i + 1
// and 2i + 2, which keeps the lowest entry at position 0.

function isLower(a, b) {
  return (a[0] - b[0] || a[1] - b[1] || a[2] - b[2]) < 0;
}

function pushEntry(heap, entry) {
  let place = heap.length;
  heap.push(entry);
  while (place > 0) {
    const parent = (place - 1) >> 1;
    if (!isLower(heap[place], heap[parent])) return;
    [heap[place], heap[parent]] = [heap[parent], heap[place]];
    place = parent;
  }
}

function popLowest(heap) {
  const lowest = heap[0];
  const last = heap.pop();
  if (!heap.length) return lowest;
  heap[0] = last;
  let place = 0;
  for (;;) {
    let smallest = place;
    for (const child of [2 * place + 1, 2 * place + 2]) {
      if (child < heap.length && isLower(heap[child], heap[smallest])) smallest = child;
    }
    if (smallest === place) return lowest;
    [heap[place], heap[smallest]] = [heap[smallest], heap[place]];
    place = smallest;
  }
}

// ---- choosing by name ----

export const ALGORITHMS = { BFS: bfs, UCS: ucs, Greedy: greedy, "A*": astar };
export const HEURISTICS = { Manhattan: manhattan, Euclidean: euclidean };
export const USES_HEURISTIC = new Set(["Greedy", "A*"]);

export function runSearch(warehouse, start, goal, algorithm, heuristic) {
  // BFS and UCS simply ignore the last argument.
  return ALGORITHMS[algorithm](warehouse, start, goal, HEURISTICS[heuristic]);
}
