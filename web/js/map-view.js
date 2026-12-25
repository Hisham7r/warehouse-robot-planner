// Draws the warehouse as SVG, which stays sharp at any size.
// Everything is drawn in cells of 24 units; the browser scales the whole picture.

import { cellName, columnName, findAisles } from "./labels.js";
import { FLOOR, PACKAGE, SHELF, SLOW, sameCell } from "./warehouse.js";

const SIZE = 24;
const LEFT = 42;    // room for the row numbers and the word Aisle
const TOP = 40;     // room for the aisle numbers and the column letters
const EDGE = 4;

/** The small pictures, also used for the tool buttons. Each fills one cell. */
export const PICTURES = {
  "#": `<rect class="shelf" x="1" y="1" width="22" height="22" rx="3"/>
        <rect class="shelf-top" x="4" y="5" width="16" height="2.5"/>
        <rect class="shelf-top" x="4" y="11" width="16" height="2.5"/>
        <rect class="shelf-top" x="4" y="17" width="16" height="2.5"/>`,
  "~": `<rect class="slow" x="1" y="1" width="22" height="22" rx="3"/>
        <path class="wave" d="M5 9q3.5-4 7 0t7 0M5 16q3.5-4 7 0t7 0"/>`,
  P: '<rect class="package" x="3" y="3" width="18" height="18" rx="3"/>',
  R: `<rect class="base" x="2" y="2" width="20" height="20" rx="4"/>
      <path class="base-mark" d="M6 12l6-6 6 6M8 11v7h8v-7"/>`,
  ".": '<rect class="floor" x="1" y="1" width="22" height="22" rx="3"/>',
};
const BLOCKED = '<rect fill="url(#stripes)" x="1" y="1" width="22" height="22" rx="3"/>';
const STRIPES = `<defs><pattern id="stripes" width="8" height="8" patternUnits="userSpaceOnUse"
  patternTransform="rotate(45)"><rect width="8" height="8" fill="#F2B632"/>
  <rect width="4" height="8" fill="#14213D"/></pattern></defs>`;
const CHECK = `<circle class="collected" cx="12" cy="12" r="9"/>
  <path class="collected-mark" d="M8 12.5l3 3 5.5-6.5"/>`;
const ROBOT = `<rect class="robot-body" x="3" y="4" width="18" height="16" rx="6"/>
  <circle class="robot-eye" cx="9" cy="11" r="2.2"/><circle class="robot-eye" cx="15" cy="11" r="2.2"/>`;

export class MapView {
  constructor(svg) {
    this.svg = svg;
    svg.innerHTML = `${STRIPES}<g class="cells"></g><g class="labels"></g><g class="explored"></g>
      <g class="run"></g><g class="robot">${ROBOT}</g><g class="marks"></g>`;
    this.layer = Object.fromEntries(["cells", "labels", "explored", "run", "robot", "marks"]
      .map((name) => [name, svg.querySelector(`g.${name}`)]));
  }

  corner([row, col]) {
    return [LEFT + col * SIZE, TOP + row * SIZE];
  }

  place(cell, picture) {
    return `<g transform="translate(${this.corner(cell)})">${picture}</g>`;
  }

  line(cells, name) {
    if (cells.length < 2) return "";
    const points = cells.map((cell) => this.corner(cell).map((value) => value + SIZE / 2));
    return `<polyline class="route ${name}" points="${points.join(" ")}"/>`;
  }

  /** The parts that only change when the map does: cells and labels. */
  drawMap(world, showLabels) {
    const { map } = world;
    const width = LEFT + map.cols * SIZE + EDGE;
    const height = TOP + map.rows * SIZE + EDGE;
    this.svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    this.svg.style.setProperty("--map-width", `${Math.round(width * 0.9)}px`);

    let cells = "";
    for (let row = 0; row < map.rows; row += 1) {
      for (let col = 0; col < map.cols; col += 1) {
        const cell = [row, col];
        const symbol = [SHELF, SLOW].includes(map.symbol(cell)) ? map.symbol(cell) : FLOOR;
        cells += this.place(cell, world.isBlocked(cell) ? BLOCKED : PICTURES[symbol]);
      }
    }
    this.layer.cells.innerHTML = cells;
    this.aisles = findAisles(world.openMap());
    this.layer.labels.innerHTML = showLabels ? this.labels(map) : "";
  }

  labels(map) {
    let text = "";
    for (let row = 0; row < map.rows; row += 1) {
      const y = TOP + row * SIZE + 16;
      text += `<text class="map-label" x="${LEFT - 13}" y="${y}">${row + 1}</text>`;
    }
    for (let col = 0; col < map.cols; col += 1) {
      const x = LEFT + col * SIZE + SIZE / 2;
      text += `<text class="map-label" x="${x}" y="${TOP - 5}">${columnName(col)}</text>`;
    }
    if (this.aisles.length) text += `<text class="aisle-word" x="${LEFT - 5}" y="15">Aisle</text>`;
    for (const { number, from, to } of this.aisles) {
      const x = LEFT + from * SIZE + 2;
      const width = (to - from + 1) * SIZE - 4;
      text += `<rect class="aisle-label" x="${x}" y="2" width="${width}" height="18" rx="6"/>
        <text class="aisle-number" x="${x + width / 2}" y="15.5">${number}</text>`;
    }
    return text;
  }

  /** Everything that moves. explored is a Map from cell key to cell. */
  drawRun(world, explored, newest, moveTime) {
    const { map, sim, plan } = world;
    this.layer.explored.innerHTML = [...explored].map(([key, cell]) => {
      const names = `explored-cell${map.symbol(cell) === SLOW ? " on-slow" : ""}`
        + `${newest.has(key) ? " newest" : ""}`;
      const [x, y] = this.corner(cell);
      return `<rect class="${names}" x="${x + 1.5}" y="${y + 1.5}" width="21" height="21" rx="3"/>`;
    }).join("");

    const ahead = sim ? [sim.position, ...sim.route] : plan.route;
    // A shelf put down behind the robot covers the line, so the line is cut there.
    const driven = [[]];
    for (const cell of sim?.trail ?? []) {
      if (map.symbol(cell) === SHELF) driven.push([]);
      else driven.at(-1).push(cell);
    }
    this.layer.run.innerHTML = this.line(ahead, "ahead")
      + driven.map((part) => this.line(part, "driven")).join("")
      + this.place(map.base, PICTURES.R)
      + map.packages.map((cell) => this.place(cell, this.package(world, cell))).join("");

    this.layer.robot.style.setProperty("--move-time", `${moveTime}ms`);
    const [x, y] = this.corner(world.robot);
    this.layer.robot.style.transform = `translate(${x}px, ${y}px)`;
  }

  package(world, cell) {
    if (world.current.symbol(cell) !== PACKAGE) return CHECK;
    const wanted = !world.targets || world.targets.some((target) => sameCell(target, cell));
    const style = wanted ? "" : " not-wanted";
    return `${PICTURES.P.replace('"package"', `"package${style}"`)}
      <text class="package-number${style}" x="12" y="17">${world.packageNumber(cell)}</text>`;
  }

  /** The cell under the mouse, or the outline of a whole aisle. */
  mark(cell, aisle) {
    const box = (at, name) => {
      const [x, y] = this.corner(at);
      return `<rect class="${name}" x="${x + 0.5}" y="${y + 0.5}" width="23" height="23" rx="3"/>`;
    };
    this.layer.marks.innerHTML = aisle ? aisle.cells.map((at) => box(at, "aisle-cells")).join("")
      : (cell ? box(cell, "cursor") : "");
  }

  /** From a mouse position to { cell } or { aisle } (its number was pointed at). */
  whatIsAt(event, map) {
    const point = new DOMPoint(event.clientX, event.clientY)
      .matrixTransform(this.svg.getScreenCTM().inverse());
    const cell = [Math.floor((point.y - TOP) / SIZE), Math.floor((point.x - LEFT) / SIZE)];
    if (map.contains(cell)) return { cell };
    const overLabel = point.y >= 0 && point.y < 22;
    return { aisle: overLabel && this.aisles.find((a) => cell[1] >= a.from && cell[1] <= a.to) };
  }

  aisleOf(cell) {
    return this.aisles.find((aisle) => aisle.cells.some((other) => sameCell(other, cell)));
  }
}

const CELL_NAMES = { ".": "floor", "#": "shelf", "~": "slow zone", P: "package", R: "base" };

/** The sentence below the map: "K5: floor, cost 1, aisle 3". */
export function describeCell(world, view, cell) {
  const symbol = world.map.symbol(cell);
  let what = CELL_NAMES[symbol];
  if (symbol === PACKAGE) what += ` ${world.packageNumber(cell)}`;
  if (world.isBlocked(cell)) what = "reported blockage";
  const cost = symbol === SHELF ? "cannot be entered" : `cost ${world.map.cost(cell)}`;
  const aisle = view.aisleOf(cell);
  return `${cellName(cell)}: ${what}, ${cost}${aisle ? `, aisle ${aisle.number}` : ""}`;
}
