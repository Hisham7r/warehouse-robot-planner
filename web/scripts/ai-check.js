// Tries the messages of tests/ai-cases.js on the REAL Gemini and saves what it answers:
//   npm run ai-check
// It needs a key in web/.env.local. The key is loaded but never shown.
// The results go to tests/ai-replies.json and into the table in TESTING.md.

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { createHandler } from "../api/assistant.js";
import { SAMPLE_MAPS } from "../js/maps.js";
import { Warehouse } from "../js/warehouse.js";
import { World } from "../js/world.js";
import { CASES } from "../tests/ai-cases.js";

const file = (name) => fileURLToPath(new URL(`../${name}`, import.meta.url));
const PAUSE_MS = 7000;   // the free quota also has a limit per minute

if (existsSync(file(".env.local"))) process.loadEnvFile(file(".env.local"));
const hasKey = Boolean(process.env.GEMINI_API_KEY);

let model = "";
const handler = createHandler({ fetchAI: (url, options) => {
  model = /models\/(.+):/.exec(url)[1];
  return fetch(url, options);
} });

async function tryCase({ message, setup }) {
  const world = new World(Warehouse.fromText(SAMPLE_MAPS.supermarket.text));
  setup?.(world);
  const response = await handler(new Request("http://localhost/api/assistant", {
    method: "POST",
    headers: { origin: "http://localhost", host: "localhost", "content-type": "application/json",
      "x-forwarded-for": message },   // a visitor per message, so that our own limit is not reached
    body: JSON.stringify({ message, history: [], facts: world.facts() }),
  }));
  return response.json();
}

const results = [];
for (const [index, one] of CASES.entries()) {
  const result = { message: one.message, when: one.when ?? "before a run", expected: one.expected };
  if (hasKey) {
    if (index) await new Promise((resolve) => setTimeout(resolve, PAUSE_MS));
    const answer = await tryCase(one);
    const passed = answer.error ? "not run" : (one.wanted(answer) ? "pass" : "FAIL");
    Object.assign(result, { model, answer, result: passed });
  } else {
    result.result = "not run yet";
  }
  results.push(result);
  console.log(`${result.result.padEnd(12)}${one.message}`);
}

/** One line of the table. A | would start a new column, so it is replaced. */
function row({ message, when, expected, answer, model: used, result }, index) {
  let observed = "not run yet";
  if (answer?.error) observed = `No answer: ${answer.message}`;
  else if (answer) {
    const actions = answer.actions.length ? JSON.stringify(answer.actions) : "none";
    observed = `"${answer.reply}" Actions: ${actions}`
      + `${answer.problems.length ? ` Refused: ${answer.problems.join(" ")}` : ""}`;
  }
  const cells = [index + 1, `${message} (${when})`, expected, observed, used ?? "–", result];
  return `| ${cells.map((cell) => String(cell).replace(/\s+/g, " ").replaceAll("|", "/")).join(" | ")} |`;
}

const table = ["| # | Input | Expected | Observed | Model | Result |", "|---|---|---|---|---|---|", ...results.map(row)];
const date = hasKey ? `Run on ${new Date().toISOString().slice(0, 10)}.`
  : "Not run yet: this needs a Gemini key.";
const page = readFileSync(file("TESTING.md"), "utf8");
writeFileSync(file("TESTING.md"), page.replace(/(<!-- ai-check -->)[\s\S]*(<!-- end -->)/,
  (_, start, end) => `${start}\n${date}\n\n${table.join("\n")}\n${end}`));
if (hasKey) writeFileSync(file("tests/ai-replies.json"), `${JSON.stringify(results, null, 2)}\n`);
console.log(hasKey ? "Saved in tests/ai-replies.json and TESTING.md." : "There is no key in web/.env.local, so nothing was sent.");
