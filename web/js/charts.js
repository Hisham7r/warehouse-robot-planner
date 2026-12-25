// The two rings and the comparison table.

import { timeText } from "./performance.js";

const RADIUS = 38;
const LENGTH = 2 * Math.PI * RADIUS;

/** parts: [{ value, colour, text }]. With no parts the ring is empty. */
export function drawRing(figure, title, middle, parts) {
  const total = parts.reduce((sum, part) => sum + part.value, 0);
  let start = 0;
  const arcs = parts.filter((part) => part.value > 0).map((part) => {
    const length = (part.value / total) * LENGTH;
    // A dash as long as the part, moved along the circle to where the last one ended.
    const arc = `<circle cx="50" cy="50" r="${RADIUS}" fill="none" stroke="${part.colour}"
      stroke-width="13" stroke-dasharray="${length} ${LENGTH - length}" stroke-dashoffset="${-start}"/>`;
    start += length;
    return arc;
  });
  figure.innerHTML = `<figcaption>${title}</figcaption>
    <svg viewBox="0 0 100 100" role="img" aria-label="${title}: ${middle}">
      <g transform="rotate(-90 50 50)">
        <circle cx="50" cy="50" r="${RADIUS}" fill="none" stroke="var(--ring-track)" stroke-width="13"/>
        ${arcs.join("")}
      </g>
      <text class="ring-text" x="50" y="57.5">${middle}</text>
    </svg>
    <ul>${parts.map((part) => `<li><i style="background:${part.colour}"></i>${part.text}</li>`).join("")}</ul>`;
}

export function comparisonTable(rows) {
  const lowest = Math.min(...rows.filter((row) => row.canReturn).map((row) => row.routeCost));
  const most = Math.max(1, ...rows.map((row) => row.checks));
  const lines = rows.map((row) => {
    if (!row.canReturn) return `<tr><th scope="row">${row.name}</th><td colspan="3">No route back to base</td></tr>`;
    const cheapest = row.routeCost === lowest;
    return `<tr><th scope="row">${row.name}</th>
      <td class="number ${cheapest ? "lowest" : ""}">${cheapest ? "✓ " : ""}${row.routeCost}</td>
      <td><span class="bar" style="width:${Math.round((130 * row.checks) / most)}px"></span>${row.checks}</td>
      <td class="number">${timeText(row.timeMs).replace("<", "&lt;")}</td></tr>`;
  });
  return `<table><thead><tr><th scope="col">Algorithm</th><th scope="col" class="number">Route cost</th>
    <th scope="col">Cell checks</th><th scope="col" class="number">Search time</th></tr></thead>
    <tbody>${lines.join("")}</tbody></table><p class="small lowest">✓ lowest cost</p>`;
}
