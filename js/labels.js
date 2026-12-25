// The names people use for places: cells (K4), packages (1 to 7) and aisles.
// The map shows exactly these names, so an order can only mean one place.

import { PACKAGE, SHELF } from "./warehouse.js";

export const AISLE_DEFINITION = "An aisle is an up-and-down passage, 1 to 3 cells wide, "
  + "with a shelf or the outer wall on both its left and right side in at least two rows. "
  + "Cross corridors are not part of it. Aisles are numbered from left to right.";

const WIDEST_AISLE = 3;

// ---- cells ----

/** Columns are A to Z, then AA, AB and so on, like in a spreadsheet. */
export function columnName(col) {
  const last = String.fromCharCode(65 + (col % 26));
  return col < 26 ? last : columnName(Math.floor(col / 26) - 1) + last;
}

/** [3, 10] is K4: column K, and row 4 because people count from 1. */
export function cellName([row, col]) {
  return `${columnName(col)}${row + 1}`;
}

/** The opposite of cellName. Gives null for anything that is not a cell name. */
export function parseCell(name) {
  const match = typeof name === "string" && /^([A-Z]{1,2})([1-9]\d?)$/i.exec(name.trim());
  if (!match) return null;
  let col = 0;
  for (const letter of match[1].toUpperCase()) col = col * 26 + letter.charCodeAt(0) - 64;
  return [Number(match[2]) - 1, col - 1];
}

// ---- aisles ----

/** Every aisle on the map: { number, from, to, cells }, from and to being columns. */
export function findAisles(warehouse) {
  // 1. In every row, find the open stretches between two shelves or walls.
  const stretches = [];
  for (let row = 0; row < warehouse.rows; row += 1) {
    let from = 0;
    for (let col = 0; col <= warehouse.cols; col += 1) {
      const atEnd = col === warehouse.cols || warehouse.symbol([row, col]) === SHELF;
      if (!atEnd) continue;
      const width = col - from;
      if (width >= 1 && width <= WIDEST_AISLE && width < warehouse.cols) {
        stretches.push({ row, from, to: col - 1 });
      }
      from = col + 1;
    }
  }

  // 2. Keep those that have the same left and right side in at least two rows.
  const repeated = stretches.filter((a) =>
    stretches.filter((b) => a.from === b.from && a.to === b.to).length >= 2);

  // 3. Stretches that share a column belong to the same aisle.
  repeated.sort((a, b) => a.from - b.from);
  const aisles = [];
  for (const { row, from, to } of repeated) {
    let aisle = aisles.at(-1);
    if (!aisle || from > aisle.to) {
      aisle = { number: aisles.length + 1, from, to, cells: [] };
      aisles.push(aisle);
    }
    aisle.to = Math.max(aisle.to, to);
    for (let col = from; col <= to; col += 1) aisle.cells.push([row, col]);
  }
  return aisles;
}

// ---- packages ----

/**
 * Give every package a number, as a Map from cell key to number. A package that
 * had a number keeps it, and a new one gets the lowest number that is free.
 */
export function numberPackages(warehouse, old = new Map()) {
  const numbers = new Map();
  for (const [key, number] of old) {
    const cell = [Math.floor(key / warehouse.cols), key % warehouse.cols];
    if (warehouse.symbol(cell) === PACKAGE) numbers.set(key, number);
  }
  for (const cell of warehouse.packages) {
    if (numbers.has(warehouse.key(cell))) continue;
    let number = 1;
    while ([...numbers.values()].includes(number)) number += 1;
    numbers.set(warehouse.key(cell), number);
  }
  return numbers;
}
