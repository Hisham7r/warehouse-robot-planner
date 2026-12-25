// Connects the page to the other files: reads the controls, and shows the results.
// No planning happens here.

import { MAX_SIDE } from "./actions.js";
import { AssistantPanel } from "./assistant.js";
import { comparisonTable, drawRing } from "./charts.js";
import { AISLE_DEFINITION } from "./labels.js";
import { MapView, PICTURES, describeCell } from "./map-view.js";
import { SAMPLE_MAPS } from "./maps.js";
import { percentText, timeText } from "./performance.js";
import { Player } from "./player.js";
import { ALGORITHMS, USES_HEURISTIC } from "./search.js";
import { DONE, TRAPPED } from "./simulation.js";
import { BASE, FLOOR, PACKAGE, SHELF, SLOW, Warehouse, randomWarehouse, sameCell }
  from "./warehouse.js";
import { World } from "./world.js";

const $ = (selector) => document.querySelector(selector);

// key to press, symbol, name
const TOOLS = [["1", SHELF, "Shelf"], ["2", SLOW, "Slow zone"], ["3", PACKAGE, "Package"],
  ["4", BASE, "Base"], ["5", FLOOR, "Erase"]];
const DRAG_TOOLS = [SHELF, SLOW, FLOOR];   // packages and the base go down one at a time

// What each algorithm takes off the frontier first. All four solve the same mission.
const RULES = { BFS: "fewest steps", UCS: "lowest cost so far", Greedy: "looks closest to goal",
  "A*": "cost + estimate" };
const COMPARED = [
  { name: "BFS", algorithm: "BFS", heuristic: "Manhattan" },
  { name: "UCS", algorithm: "UCS", heuristic: "Manhattan" },
  { name: "Greedy (Manhattan)", algorithm: "Greedy", heuristic: "Manhattan" },
  { name: "A* (Manhattan)", algorithm: "A*", heuristic: "Manhattan" },
  { name: "A* (Euclidean)", algorithm: "A*", heuristic: "Euclidean" },
];
const NO_NUMBER = "–";   // shown when there is no up-to-date result

const calm = matchMedia("(prefers-reduced-motion: reduce)");
if (calm.matches) $("#animate").checked = false;

const world = new World(Warehouse.fromText(SAMPLE_MAPS.supermarket.text));
const view = new MapView($("#map"));
const player = new Player(world, {
  speed: () => Number($("#speed").value),
  animateSearch: () => $("#animate").checked,
  onChange: drawRun,
});
const assistant = new AssistantPanel(world, { before: replanIfNeeded, after: assistantActed });
let tool = SHELF;
let pointed = null;      // the cell under the mouse, or under the keyboard cursor
let lastDrawn = null;    // while the mouse button is held down

// ---- drawing the page ----

function drawAll() {
  $("#map-size").textContent = `${world.map.cols} × ${world.map.rows}`;
  view.drawMap(world, $("#show-labels").checked);
  drawRun();
  point(pointed && world.map.contains(pointed) ? pointed : null);
}

function drawRun() {
  const explored = $("#show-explored").checked ? player.explored : new Map();
  view.drawRun(world, explored, player.newest, player.playing ? 1000 / player.speed() : 0);
  drawControls();
  drawPerformance();
}

function drawControls() {
  setText("#status-word", player.status.word);
  setText("#status-text", player.status.text);
  $(".map-card").classList.toggle("trapped", world.sim?.status === TRAPPED);

  const waiting = world.isRunning && !player.playing;
  const runText = player.playing ? "Pause" : (waiting ? "Resume" : "Run mission");
  setText("#run span", runText);
  $("#run use").setAttribute("href", player.playing ? "#icon-pause" : "#icon-play");

  // The heuristic and the order are fixed while a mission is under way.
  const usesHeuristic = USES_HEURISTIC.has(world.algorithm);
  $("#heuristic").disabled = world.isRunning;
  $("#heuristic").hidden = !usesHeuristic;
  $("#order").disabled = world.isRunning;
  $("#order").value = world.order;
  setText("#heuristic-note", usesHeuristic ? "" : `Not used by ${world.algorithm}`);
  setText("#speed-value", `${$("#speed").value} cells/s`);

  for (const button of $("#algorithms").children) {
    button.setAttribute("aria-pressed", button.dataset.name === world.algorithm);
  }
  for (const button of $("#tools").children) {
    button.setAttribute("aria-pressed", button.dataset.symbol === tool);
  }

  const parts = [];
  if (world.targets) parts.push(`only ${world.nameOf(world.targets.filter((cell) => world.packageNumber(cell)))}`);
  if (world.avoidSlow) {
    parts.push(world.plan.avoidedSlow ? "slow zones avoided" : "slow zones could not be avoided");
  }
  $("#orders").hidden = !parts.length;
  setText("#orders-text", `Order: ${parts.join(", ")}.`);
}

/** Only touch the text if it changed, so that screen readers do not repeat it. */
function setText(selector, text) {
  if ($(selector).textContent !== text) $(selector).textContent = text;
}

/** The numbers of the selected algorithm only. Comparisons belong in Compare all. */
function drawPerformance() {
  const numbers = world.numbers();
  const { sim, plan } = world;
  setText("#performance-title", `Performance: ${world.algorithm}`);

  let note = "Full mission from base";
  if (!numbers) note = "Waiting for a new plan";
  else if (!numbers.hasRoute) note = "No route back to base";
  else if (sim?.replans) {
    note = `${sim.status === DONE ? "Last" : "Current"} plan only, made at replan ${sim.replans}`;
  } else if (world.targets) note = "The ordered packages, from base";
  setText("#performance-note", note);

  const known = numbers?.hasRoute;
  drawRing($("#explored-ring"), "Cells explored",
    known ? percentText(numbers.explored, numbers.openCells) : NO_NUMBER, known ? [
      { value: numbers.explored, colour: "var(--teal)", text: `${numbers.explored} of ${numbers.openCells} open cells` },
      { value: numbers.notExplored, colour: "var(--ring-track)", text: `${numbers.notExplored} not explored` },
    ] : []);
  drawRing($("#cost-ring"), "Route cost", known ? numbers.routeCost : NO_NUMBER, known ? [
    { value: numbers.floorCost, colour: "var(--route)", text: `${numbers.floorCost} on normal floor` },
    { value: numbers.slowCost, colour: "var(--slow-line)", text: `${numbers.slowCost} in slow zones` },
  ] : []);

  const collected = sim ? sim.collected.length : 0;
  const total = sim ? collected + sim.remaining.length
    : plan.pickupOrder.length + plan.unreachable.length;
  const order = plan.pickupOrder.map((cell) => world.packageNumber(cell)).filter(Boolean);
  const lines = [
    ["Pickup order", known && order.length ? order.join(", ") : NO_NUMBER],
    ["Cell checks", known ? `${numbers.checks} over ${numbers.legs} leg${numbers.legs === 1 ? "" : "s"}` : NO_NUMBER],
    ["Search time", known ? timeText(plan.timeMs).replace("<", "&lt;") : NO_NUMBER],
    ["Packages collected", `${collected} of ${total}`],
    ["Replans", sim ? sim.replans : 0],
  ];
  $("#progress").innerHTML = lines.map(([name, value]) => `<dt>${name}</dt><dd>${value}</dd>`).join("");
}

// ---- pointing at the map and drawing on it ----

function point(cell, aisle) {
  pointed = cell;
  view.mark(cell, aisle);
  setText("#readout", aisle ? `Aisle ${aisle.number}: ${aisle.cells.length} cells between shelves`
    : (cell ? describeCell(world, view, cell) : ""));
}

function drawCell(cell) {
  try {
    world.draw(cell, tool);
  } catch (problem) {
    player.say("Not here.", problem.message);
    drawRun();
    return;
  }
  if (world.sim) {
    // Replanning waits for the next tick, so that dragging a long wall causes
    // one replan and not one for every cell.
    player.explored.delete(world.map.key(cell));
    if (!player.playing) player.say("Paused", "Map changed. Press Resume and the robot will replan.");
  } else {
    player.showPreview();
  }
  drawAll();
}

$("#map").addEventListener("pointerdown", (event) => {
  const { cell } = view.whatIsAt(event, world.map);
  // On a touch screen a drag scrolls, so there a tap (a click) draws instead.
  if (!cell || event.button !== 0 || event.pointerType === "touch") return;
  lastDrawn = cell;
  $("#map").setPointerCapture(event.pointerId);
  drawCell(cell);
  point(cell);
});
$("#map").addEventListener("pointermove", (event) => {
  const { cell, aisle } = view.whatIsAt(event, world.map);
  if (cell && lastDrawn && !sameCell(cell, lastDrawn) && DRAG_TOOLS.includes(tool)) {
    // A fast mouse jumps over cells, so fill in the ones between.
    const [down, right] = [cell[0] - lastDrawn[0], cell[1] - lastDrawn[1]];
    const steps = Math.max(Math.abs(down), Math.abs(right));
    for (let i = 1; i <= steps; i += 1) {
      drawCell([lastDrawn[0] + Math.round((down * i) / steps), lastDrawn[1] + Math.round((right * i) / steps)]);
    }
    lastDrawn = cell;
  }
  point(cell ?? null, aisle);
});
for (const name of ["pointerup", "pointercancel"]) {
  $("#map").addEventListener(name, () => { lastDrawn = null; });
}
$("#map").addEventListener("pointerleave", () => point(null));
$("#map").addEventListener("click", (event) => {
  const { cell, aisle } = view.whatIsAt(event, world.map);
  if (event.pointerType === "touch" && cell) drawCell(cell);
  if (event.pointerType === "touch") point(cell ?? null, aisle);
});
$("#map").addEventListener("keydown", (event) => {
  const move = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[event.key];
  if (!move && event.key !== "Enter") return;
  event.preventDefault();
  const from = pointed ?? world.map.base;
  const next = move ? [from[0] + move[0], from[1] + move[1]] : from;
  if (event.key === "Enter") drawCell(from);
  point(world.map.contains(next) ? next : from);
});

// ---- the assistant ----

/** The AI and its actions need a plan that fits the map of this moment. */
function replanIfNeeded() {
  if (!world.needsReplan) return;
  player.replan();
  drawRun();
}

/** Something was done to the world: show it, and drive if a mission was ordered. */
function assistantActed(actions) {
  if (world.sim) player.planChanged(actions.some((one) => one.type === "run_mission") ? "New order. " : "Replanned. ");
  else player.showPreview();
  if (actions.some((one) => one.type === "run_mission") && world.sim) player.play();
  drawAll();
}

// ---- the controls ----

function resetRobot() {
  world.reset();
  player.showPreview();
  drawAll();
}

function useMap(map) {
  world.useMap(map);
  assistant.mapReplaced();
  player.showPreview();
  drawAll();
}

function chooseAlgorithm(name) {
  if (world.isRunning && name === world.algorithm) return;
  world.selectAlgorithm(name);
  if (world.isRunning) player.planChanged(`Switched to ${name}. `);
  else player.showPreview();
  drawAll();
}

function chooseTool(symbol) {
  tool = symbol;
  drawControls();
}

for (const name of Object.keys(ALGORITHMS)) {
  const button = document.createElement("button");
  button.dataset.name = name;
  button.innerHTML = `<b>${name}</b><small>${RULES[name]}</small>
    <svg class="icon" aria-hidden="true"><use href="#icon-check"/></svg>`;
  button.addEventListener("click", () => chooseAlgorithm(name));
  $("#algorithms").append(button);
}
for (const [key, symbol, name] of TOOLS) {
  const button = document.createElement("button");
  button.dataset.symbol = symbol;
  button.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${PICTURES[symbol]}</svg>${name}<kbd>${key}</kbd>`;
  button.addEventListener("click", () => chooseTool(symbol));
  $("#tools").append(button);
}
for (const [name, { title }] of Object.entries(SAMPLE_MAPS)) $("#sample").add(new Option(title, name));
$("#sample").add(new Option("Own map", "own"));
$("#sample option[value=own]").disabled = true;
$("#sample").value = "supermarket";
$("#aisle-help").title = AISLE_DEFINITION;
$("#aisle-help").addEventListener("click", () => {
  player.say("Aisles.", AISLE_DEFINITION);
  drawControls();
});

$("#run").addEventListener("click", () => { player.runOrPause(); drawAll(); });
$("#step").addEventListener("click", () => { player.stepOnce(); drawAll(); });
$("#reset").addEventListener("click", resetRobot);
$("#clear-orders").addEventListener("click", resetRobot);
$("#speed").addEventListener("input", drawControls);
$("#show-explored").addEventListener("change", drawRun);
$("#show-labels").addEventListener("change", drawAll);
for (const name of ["order", "heuristic"]) {
  $(`#${name}`).addEventListener("change", (event) => {
    world[name] = event.target.value;
    world.backToBase();
    player.showPreview();
    drawAll();
  });
}
$("#compare").addEventListener("click", () => {
  $("#comparison-table").innerHTML = comparisonTable(world.compare(COMPARED));
  $("#comparison").showModal();
});

// ---- maps ----

$("#sample").addEventListener("change", (event) =>
  useMap(Warehouse.fromText(SAMPLE_MAPS[event.target.value].text)));
$("#random").addEventListener("click", () => useOwnMap(randomWarehouse(16, 22, 5)));
$("#clear").addEventListener("click", () => {
  const empty = world.map.copy();
  for (const symbol of [SHELF, SLOW, PACKAGE]) {
    for (const cell of empty.find(symbol)) empty.setCell(cell, FLOOR);
  }
  useOwnMap(empty);
});
$("#save").addEventListener("click", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([`${world.map.toText()}\n`], { type: "text/plain" }));
  link.download = "warehouse-map.txt";
  link.click();
  URL.revokeObjectURL(link.href);
  player.say("Saved.", "The map is in your downloads. Load map opens it again.");
  drawControls();
});
$("#load").addEventListener("click", () => $("#file").click());
$("#file").addEventListener("change", async (event) => {
  const [file] = event.target.files;
  if (!file) return;
  try {
    const map = Warehouse.fromText(await file.text());
    if (Math.max(map.rows, map.cols) > MAX_SIDE) {
      throw new Error(`The web version takes maps up to ${MAX_SIDE} × ${MAX_SIDE}.`);
    }
    useOwnMap(map);
  } catch (problem) {
    player.say("This map cannot be used.", problem.message);
    drawControls();
  }
  event.target.value = "";   // so that the same file can be chosen again
});

function useOwnMap(map) {
  $("#sample").value = "own";
  useMap(map);
}

// ---- keyboard shortcuts ----

document.addEventListener("keydown", (event) => {
  const typing = event.target.closest("input:not([type=checkbox], [type=range]), select, dialog");
  if (typing || event.ctrlKey || event.altKey || event.metaKey || event.repeat) return;
  const number = TOOLS.find(([key]) => key === event.key);
  if (number) chooseTool(number[1]);
  if (event.key.toLowerCase() === "r") resetRobot();
  // On a button or a switch that has the focus, Space has to press that button.
  if (event.key === " " && !event.target.closest("button, input")) {
    event.preventDefault();
    $("#run").click();
  }
});
// After a mouse click the button lets go of the focus, so that Space runs the robot.
document.addEventListener("click", (event) => {
  if (event.detail > 0) event.target.closest("button, .toggle input")?.blur();
});

drawAll();
