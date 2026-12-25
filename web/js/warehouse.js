// The warehouse map: a grid of single characters. No searching happens here.
// This is the JavaScript version of warehouse.py.
// A cell is written [row, col], counted from 0 at the top left.

export const FLOOR = ".";
export const SHELF = "#";
export const SLOW = "~";
export const PACKAGE = "P";
export const BASE = "R";

// What it costs the robot to ENTER a cell. Shelves are missing on purpose:
// they can never be entered.
export const ENTRY_COST = { [FLOOR]: 1, [SLOW]: 5, [PACKAGE]: 1, [BASE]: 1 };

const SYMBOLS = new Set([FLOOR, SHELF, SLOW, PACKAGE, BASE]);

// The planner tries every pickup order. 7 packages means 7! = 5040 orders,
// which is quick. 10 packages would already mean more than 3 million.
export const MAX_PACKAGES = 7;

/** Two arrays are never === in JavaScript, so cells are compared with this. */
export function sameCell(a, b) {
  return a[0] === b[0] && a[1] === b[1];
}

export class Warehouse {
  constructor(grid) {
    checkGrid(grid);
    this.grid = grid.map((row) => [...row]);
    this.rows = this.grid.length;
    this.cols = this.grid[0].length;
  }

  static fromText(text) {
    return new Warehouse(text.trim().split(/\r?\n/));
  }

  toText() {
    return this.grid.map((row) => row.join("")).join("\n");
  }

  copy() {
    return new Warehouse(this.grid);
  }

  // ---- questions about the map ----

  /** One number per cell, so that a cell can be used in a Set or a Map. */
  key([row, col]) {
    return row * this.cols + col;
  }

  symbol([row, col]) {
    return this.grid[row][col];
  }

  cost(cell) {
    return ENTRY_COST[this.symbol(cell)];
  }

  contains([row, col]) {
    return row >= 0 && row < this.rows && col >= 0 && col < this.cols;
  }

  /** The open cells directly up, right, down and left of this one. */
  neighbours([row, col]) {
    const around = [[row - 1, col], [row, col + 1], [row + 1, col], [row, col - 1]];
    return around.filter((cell) => this.contains(cell) && this.symbol(cell) !== SHELF);
  }

  find(symbol) {
    const found = [];
    for (let row = 0; row < this.rows; row += 1) {
      for (let col = 0; col < this.cols; col += 1) {
        if (this.grid[row][col] === symbol) found.push([row, col]);
      }
    }
    return found;
  }

  get base() {
    return this.find(BASE)[0];
  }

  get packages() {
    return this.find(PACKAGE);
  }

  // ---- changing the map ----

  /** Change one cell, or throw an Error if that would break the map. */
  setCell(cell, symbol) {
    if (!SYMBOLS.has(symbol)) throw new Error(`Unknown symbol ${symbol}.`);
    if (!this.contains(cell)) throw new Error("That cell is outside the map.");

    const oldSymbol = this.symbol(cell);
    if (symbol === oldSymbol) return;
    if (oldSymbol === BASE) {
      throw new Error("The base cannot be overwritten. Place it elsewhere first.");
    }
    if (symbol === PACKAGE && this.packages.length >= MAX_PACKAGES) {
      throw new Error(`The limit is ${MAX_PACKAGES} packages.`);
    }

    if (symbol === BASE) {
      // There is only ever one base, so placing it means moving it.
      const [oldRow, oldCol] = this.base;
      this.grid[oldRow][oldCol] = FLOOR;
    }
    this.grid[cell[0]][cell[1]] = symbol;
  }
}

/** Throw an Error, saying what is wrong, if the grid is not a valid map. */
function checkGrid(grid) {
  if (!grid.length || !grid[0].length) throw new Error("The map is empty.");
  if (grid.some((row) => row.length !== grid[0].length)) {
    throw new Error("Every row of the map must be the same length.");
  }
  const cells = grid.flatMap((row) => [...row]);
  const unknown = [...new Set(cells)].filter((symbol) => !SYMBOLS.has(symbol));
  if (unknown.length) throw new Error(`Unknown symbol in the map: ${unknown.join(" ")}`);

  const count = (wanted) => cells.filter((symbol) => symbol === wanted).length;
  if (count(BASE) !== 1) {
    throw new Error(`The map needs exactly one base (R), but has ${count(BASE)}.`);
  }
  if (count(PACKAGE) > MAX_PACKAGES) throw new Error(`The limit is ${MAX_PACKAGES} packages.`);
}

// ---- random maps ----

const randomInt = (low, high) => low + Math.floor(Math.random() * (high - low + 1));

/** Make a random map in which the robot can reach every package. */
export function randomWarehouse(rows, cols, packageCount) {
  // Fewer shelves on each try. The last try has none, so it always works.
  for (let shelves = Math.floor((rows * cols) / 18); shelves >= 0; shelves -= 1) {
    const grid = Array.from({ length: rows }, () => Array(cols).fill(FLOOR));
    for (let i = 0; i < Math.floor((rows * cols) / 60); i += 1) {
      drawBlock(grid, SLOW, randomInt(2, 3), randomInt(2, 4));
    }
    for (let i = 0; i < shelves; i += 1) {
      const length = randomInt(3, 6);
      if (Math.random() < 0.5) drawBlock(grid, SHELF, 1, length);
      else drawBlock(grid, SHELF, length, 1);
    }

    const base = [randomInt(0, rows - 1), randomInt(0, cols - 1)];
    grid[base[0]][base[1]] = BASE;
    // Packages are only placed on cells the base is connected to.
    // That is what guarantees that they can all be reached.
    const reachable = connectedCells(new Warehouse(grid), base).slice(1);
    if (reachable.length < packageCount) continue;
    for (let i = 0; i < packageCount; i += 1) {
      const [cell] = reachable.splice(randomInt(0, reachable.length - 1), 1);
      grid[cell[0]][cell[1]] = PACKAGE;
    }
    return new Warehouse(grid);
  }
  throw new Error("The map is too small for that many packages.");
}

/** Fill a rectangle at a random place, cutting off what falls outside. */
function drawBlock(grid, symbol, height, width) {
  const top = randomInt(0, grid.length - 1);
  const left = randomInt(0, grid[0].length - 1);
  for (let row = top; row < Math.min(top + height, grid.length); row += 1) {
    for (let col = left; col < Math.min(left + width, grid[0].length); col += 1) {
      grid[row][col] = symbol;
    }
  }
}

/** Every cell that can be reached from start, with the start itself first. */
function connectedCells(warehouse, start) {
  const reached = new Set([warehouse.key(start)]);
  const cells = [start];
  for (const cell of cells) {              // the list grows while we go through it
    for (const next of warehouse.neighbours(cell)) {
      if (!reached.has(warehouse.key(next))) {
        reached.add(warehouse.key(next));
        cells.push(next);
      }
    }
  }
  return cells;
}
