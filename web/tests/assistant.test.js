// The server function, tested with a pretend Gemini. No key and no internet needed.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { beforeEach, test } from "node:test";

import { createHandler } from "../api/assistant.js";
import { RESPONSE_SCHEMA, SYSTEM_PROMPT, factsText, unknownNumbers } from "../api/_prompt.js";
import { ACTION_TYPES, readSituation } from "../js/actions.js";
import { SAMPLE_MAPS } from "../js/maps.js";
import { Warehouse } from "../js/warehouse.js";
import { World } from "../js/world.js";

const KEY = "test-key-that-must-stay-secret";
const facts = new World(Warehouse.fromText(SAMPLE_MAPS.supermarket.text)).facts();

const action = (type, fields = {}) => ({ type, packages: [], nearest: null, order: null,
  avoid_slow: false, algorithm: null, aisle: null, from: null, to: null, ...fields });
const answer = (value) => new Response(JSON.stringify({ candidates: [{ finishReason: "STOP",
  content: { parts: [{ text: typeof value === "string" ? value : JSON.stringify(value) }] } }] }));
const failure = (status) => new Response(JSON.stringify({ error: { message: "secret detail" } }), { status });

let calls;
let logged;
beforeEach((t) => {
  calls = [];
  logged = [];
  for (const name of ["log", "error", "warn"]) t.mock.method(console, name, (...x) => logged.push(x.join(" ")));
});

/** A handler whose Gemini gives these answers, one after the other. */
function server(answers, env = { GEMINI_API_KEY: KEY }, timeoutMs = 1000) {
  return createHandler({ env, timeoutMs, pauseMs: 1, fetchAI: async (url, options) => {
    calls.push({ url, ...options, body: JSON.parse(options.body) });
    const next = answers[Math.min(calls.length, answers.length) - 1];
    if (next === "hang") {
      return new Promise((_, reject) => options.signal.addEventListener("abort", () => reject(options.signal.reason)));
    }
    if (next instanceof Error) throw next;
    return next.clone();
  } });
}

async function ask(handler, { message = "aisle 3 is blocked", body, method = "POST", headers = {} } = {}) {
  const response = await handler(new Request("https://robot.example/api/assistant", { method,
    headers: { origin: "https://robot.example", host: "robot.example",
      "content-type": "application/json", "x-forwarded-for": "1.2.3.4", ...headers },
    body: method === "GET" ? undefined : body ?? JSON.stringify({ message, facts, history: [] }) }));
  const text = await response.text();
  assert.ok(!text.includes(KEY) && !text.includes("secret detail"), "nothing private in the response");
  assert.ok(!logged.join().includes(KEY), "nothing private in the log");
  return { status: response.status, ...JSON.parse(text) };
}

test("a good answer comes back with checked actions", async () => {
  const result = await ask(server([answer({ reply: "Closing aisle 3.", actions: [action("block", { aisle: 3 })] })]));
  assert.equal(result.status, 200);
  assert.equal(result.reply, "Closing aisle 3.");
  assert.deepEqual(result.actions, [{ type: "block", aisle: 3, from: null, to: null }]);
  assert.deepEqual([result.problems, result.unknownNumbers], [[], []]);
});

test("the key travels in the header only, and the default model is asked first", async () => {
  await ask(server([answer({ reply: "Hi.", actions: [] })]));
  const [call] = calls;
  assert.equal(call.headers["x-goog-api-key"], KEY);
  assert.match(call.url, /\/models\/gemini-3\.8-flash:generateContent$/);
  assert.ok(!call.url.includes(KEY) && !JSON.stringify(call.body).includes(KEY));
  assert.ok(call.body.generationConfig.maxOutputTokens <= 4096);
  assert.match(JSON.stringify(call.body.contents), /aisle 3 is blocked/);
  assert.match(JSON.stringify(call.body.contents), /cost 74/);
});

test("GEMINI_MODEL chooses another model, but only a plain model name", async () => {
  const good = answer({ reply: "Hi.", actions: [] });
  await ask(server([good], { GEMINI_API_KEY: KEY, GEMINI_MODEL: "gemini-4-carbon" }));
  await ask(server([good], { GEMINI_API_KEY: KEY, GEMINI_MODEL: "../../evil?x=" }));
  assert.match(calls[0].url, /gemini-4-carbon:/);
  assert.match(calls[1].url, /gemini-3\.8-flash:/);
});

test("a forbidden action is refused with a reason", async () => {
  const result = await ask(server([answer({ reply: "Done!", actions: [{ type: "set_route", path: ["A1"] }] })]));
  assert.equal(result.status, 200);
  assert.deepEqual(result.actions, []);
  assert.match(result.problems[0], /does not allow/);
});

test("an impossible package number is refused", async () => {
  const result = await ask(server([answer({ reply: "Ok.", actions: [action("run_mission", { packages: [9] })] })]));
  assert.match(result.problems[0], /no package 9/);
});

test("answers that are not the agreed JSON are an honest error", async () => {
  const bad = ["not json", "null", "[]", { actions: [] }, { reply: 5, actions: [] }, { reply: " ", actions: [] }];
  for (const text of bad) {
    const result = await ask(server([answer(text)]));
    assert.deepEqual([result.status, result.error], [502, "bad_answer"], JSON.stringify(text));
    assert.equal(result.reply, undefined);
  }
  for (const empty of [{}, { candidates: [] }, { promptFeedback: { blockReason: "SAFETY" } }]) {
    const result = await ask(server([new Response(JSON.stringify(empty))]));
    assert.equal(result.error, "bad_answer");
  }
});

test("a busy model is replaced by the lighter one", async () => {
  for (const status of [429, 503]) {
    calls = [];
    const result = await ask(server([failure(status), answer({ reply: "Hi.", actions: [] })]));
    assert.equal(result.status, 200);
    assert.match(calls[1].url, /gemini-3\.5-flash-lite:/);
  }
});

test("the lighter model gets a second try when it is overloaded, but not when the quota is used up", async () => {
  const good = answer({ reply: "Hi.", actions: [] });
  assert.equal((await ask(server([failure(503), failure(503), good]))).status, 200);
  assert.equal(calls.length, 3);
  calls = [];
  assert.equal((await ask(server([failure(503), failure(429), good]))).error, "quota");
  assert.equal(calls.length, 2);
});

test("quota used up, overload, a refused key and no connection each have their own message", async () => {
  const cases = [[failure(429), 503, "quota"], [failure(503), 503, "overloaded"],
    [failure(403), 503, "bad_key"], [failure(401), 503, "bad_key"], [failure(400), 502, "failed"],
    [new TypeError("fetch failed"), 502, "failed"]];
  for (const [reply, status, error] of cases) {
    const result = await ask(server([reply]));
    assert.deepEqual([result.status, result.error], [status, error]);
    assert.ok(result.message.length > 20);
  }
});

test("Google answers 400 for a wrong key, and that is recognised", async () => {
  const wrongKey = new Response(JSON.stringify({ error: { status: "INVALID_ARGUMENT",
    details: [{ reason: "API_KEY_INVALID" }] } }), { status: 400 });
  assert.equal((await ask(server([wrongKey]))).error, "bad_key");
});

test("a slow AI gives a timeout", async () => {
  const result = await ask(server(["hang"], { GEMINI_API_KEY: KEY }, 30));
  assert.deepEqual([result.status, result.error], [504, "timeout"]);
});

test("without a key nothing is called", async () => {
  const result = await ask(server([], {}));
  assert.deepEqual([result.status, result.error, calls.length], [503, "no_key", 0]);
});

test("wrong requests never reach the AI", async () => {
  const send = (message, more = {}) => JSON.stringify({ message, facts, history: [], ...more });
  const cases = [
    [{ method: "GET" }, 405], [{ headers: { origin: "https://evil.example" } }, 403],
    [{ headers: { origin: "" } }, 403], [{ headers: { origin: "null" } }, 403],
    [{ headers: { "content-type": "text/plain" } }, 415],
    [{ body: "{" }, 400], [{ body: "null" }, 400], [{ body: send("") }, 400], [{ body: send(5) }, 400],
    [{ body: send("x".repeat(301)) }, 400], [{ body: send("hi", { facts: { map: "R" } }) }, 400],
    [{ body: send("hi", { history: "x" }) }, 400],
    [{ body: send("hi", { history: [{ from: "system", text: "x" }] }) }, 400],
    [{ body: "x".repeat(20001) }, 413],
  ];
  const handler = server([answer({ reply: "Hi.", actions: [] })]);
  let visitor = 0;
  for (const [request, status] of cases) {
    visitor += 1;
    const headers = { "x-forwarded-for": `9.9.9.${visitor}`, ...request.headers };
    assert.equal((await ask(handler, { ...request, headers })).status, status, JSON.stringify(request).slice(0, 90));
  }
  assert.equal(calls.length, 0);
});

test("one visitor cannot use up the quota, and others are not affected", async () => {
  const handler = server([answer({ reply: "Hi.", actions: [] })]);
  const statuses = [];
  for (let i = 0; i < 12; i += 1) statuses.push((await ask(handler)).status);
  assert.deepEqual(statuses, [...Array(10).fill(200), 429, 429]);
  assert.equal((await ask(handler, { headers: { "x-forwarded-for": "5.6.7.8" } })).status, 200);
});

test("the schema allows exactly the actions that the code knows", () => {
  assert.deepEqual(RESPONSE_SCHEMA.properties.actions.items.properties.type.enum, ACTION_TYPES);
});

test("numbers that are not in the facts are noticed", () => {
  assert.deepEqual(unknownNumbers("It costs 74, not 75 or 1,200. Cell K99.", "cost 74"), ["75", "1200"]);
  assert.deepEqual(unknownNumbers("A* checked 90 cells.", "A*: 90 cells"), []);
});

test("PROMPTS.md shows the prompt and the schema that are really used", () => {
  const page = readFileSync(new URL("../PROMPTS.md", import.meta.url), "utf8").replaceAll("\r", "");
  assert.ok(page.includes(SYSTEM_PROMPT));
  assert.ok(page.includes(JSON.stringify(RESPONSE_SCHEMA, null, 2)));
  assert.ok(page.includes(factsText(readSituation(facts))));
});

test("the key can not get into git", () => {
  const ignored = readFileSync(new URL("../../.gitignore", import.meta.url), "utf8").split(/\r?\n/);
  for (const name of [".env", ".env.*", ".vercel"]) assert.ok(ignored.includes(name));
  const example = readFileSync(new URL("../.env.example", import.meta.url), "utf8");
  assert.match(example, /^GEMINI_API_KEY=\r?$/m);
});
