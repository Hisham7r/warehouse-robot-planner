// The only code that runs on the server. It exists for one reason: the Gemini key
// must stay secret, so the browser cannot call Gemini itself.
//
//   browser  ->  this function: check the request  ->  Gemini
//   browser  <-  this function: check the answer   <-  Gemini
//
// It never calculates or returns a route. That is done by the search code in /js.

import { checkActions, readSituation } from "../js/actions.js";
import { GENERAL_NUMBERS, RESPONSE_SCHEMA, SYSTEM_PROMPT, factsText, unknownNumbers }
  from "./_prompt.js";

const GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/";
const DEFAULT_MODEL = "gemini-3.5-flash-lite";
const BACKUP_MODEL = "gemini-3.8-flash";   // only 20 free requests a day, so not the first choice

// The link is public, so everything a visitor can send has a limit.
const MAX_BODY = 20000;          // characters
const MAX_MESSAGE = 300;
const MAX_HISTORY = 4;           // earlier messages, so that a short answer makes sense
const MAX_REPLY = 700;
const MAX_OUTPUT_TOKENS = 2048;
const VISITS_PER_MINUTE = 10;

// Three tries of 8 seconds and a pause stay below the 30 seconds that vercel.json allows.
const TIMEOUT_MS = 8000;
const PAUSE_MS = 1000;

const MESSAGES = {
  no_key: "The AI assistant is not set up yet: the server has no Gemini key.",
  bad_key: "Google did not accept the Gemini key on the server.",
  quota: "The free Gemini quota is used up for now. Please try again later.",
  overloaded: "Gemini is overloaded at the moment. Please try again in a minute.",
  timeout: "The AI took too long to answer. Please try again.",
  bad_answer: "The AI gave an answer that this app cannot use. Please say it in another way.",
  failed: "The AI could not be reached. Please try again later.",
};

class Problem extends Error {
  constructor(status, code, message = MESSAGES[code]) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

/** env and fetchAI can be replaced, so the tests can use a pretend Gemini. */
export function createHandler({ env = process.env, fetchAI = fetch, timeoutMs = TIMEOUT_MS,
  pauseMs = PAUSE_MS } = {}) {
  const allowVisit = createVisitLimit();

  return async function handle(request) {
    try {
      checkOrigin(request);
      if (!allowVisit(visitorOf(request))) {
        throw new Problem(429, "too_many", "That was a lot of messages. Please wait a minute.");
      }
      const { message, history, situation } = await readRequest(request);
      if (!env.GEMINI_API_KEY) throw new Problem(503, "no_key");

      const facts = factsText(situation);
      const text = await askGemini({ env, fetchAI, timeoutMs, pauseMs, message,
        history, facts });
      const { reply, rawActions } = readAnswer(text);
      const { actions, problems } = checkActions(rawActions, situation);
      return send(200, { reply, actions, problems,
        unknownNumbers: unknownNumbers(reply, `${facts} ${message} ${GENERAL_NUMBERS}`) });
    } catch (problem) {
      if (problem instanceof Problem) {
        return send(problem.status, { error: problem.code, message: problem.message });
      }
      console.error("Unexpected problem:", problem.name);   // the name only, no details
      return send(500, { error: "failed", message: MESSAGES.failed });
    }
  };
}

function send(status, body) {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

// ---- checking the request ----

/** Only our own page may use this function, not other websites. */
function checkOrigin(request) {
  if (request.method !== "POST") throw new Problem(405, "method", "Only POST is allowed.");
  const origin = request.headers.get("origin");
  const host = request.headers.get("host");
  if (!origin || !URL.canParse(origin) || !host || new URL(origin).host !== host) {
    throw new Problem(403, "origin", "This assistant only works on its own page.");
  }
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    throw new Problem(415, "type", "The message must be JSON.");
  }
}

function visitorOf(request) {
  return request.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "unknown";
}

/**
 * A simple limit per visitor. It is best effort only: the counts live in memory, and
 * Vercel may run several copies of this function or restart it, which empties them.
 * The free Gemini quota is the hard limit behind it.
 */
function createVisitLimit() {
  const visits = new Map();
  return (visitor) => {
    const now = Date.now();
    for (const [name, times] of visits) {
      if (now - times.at(-1) > 60000) visits.delete(name);   // forget old visitors
    }
    const recent = (visits.get(visitor) ?? []).filter((time) => now - time < 60000);
    if (recent.length >= VISITS_PER_MINUTE) return false;
    visits.set(visitor, [...recent, now]);
    return true;
  };
}

async function readRequest(request) {
  const invalid = (text) => new Problem(400, "invalid", text);
  const body = await request.text();
  if (body.length > MAX_BODY) throw new Problem(413, "too_large", "That message is too large.");

  let data;
  try {
    data = JSON.parse(body);
  } catch {
    throw invalid("The message is not valid JSON.");
  }
  const message = typeof data?.message === "string" ? data.message.trim() : "";
  if (!message) throw invalid("Please type a message first.");
  if (message.length > MAX_MESSAGE) {
    throw invalid(`Please keep the message below ${MAX_MESSAGE} characters.`);
  }
  const history = data.history;
  const good = Array.isArray(history) && history.length <= MAX_HISTORY && history.every((one) =>
    ["user", "assistant"].includes(one?.from) && typeof one.text === "string"
    && one.text.length <= MAX_REPLY);
  if (!good) throw invalid("The earlier messages are not valid.");

  try {
    return { message, history, situation: readSituation(data.facts) };
  } catch (problem) {
    throw invalid(problem.message);
  }
}

// ---- talking to Gemini ----

async function askGemini({ env, fetchAI, timeoutMs, pauseMs, message, history, facts }) {
  const chosen = /^[\w.-]+$/.test(env.GEMINI_MODEL ?? "") ? env.GEMINI_MODEL : DEFAULT_MODEL;
  const body = JSON.stringify({
    systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
    contents: [
      ...history.map(({ from, text }) =>
        ({ role: from === "user" ? "user" : "model", parts: [{ text }] })),
      { role: "user", parts: [{ text: `FACTS\n${facts}` }, { text: `USER MESSAGE\n${message}` }] },
    ],
    generationConfig: {
      maxOutputTokens: MAX_OUTPUT_TOKENS,
      thinkingConfig: { thinkingLevel: "LOW" },
      responseFormat: { text: { mimeType: "APPLICATION_JSON", schema: RESPONSE_SCHEMA } },
    },
  });

  let problem;
  for (const model of [chosen, chosen, BACKUP_MODEL]) {
    // Asking the same model again only helps if it was busy, and after a short pause.
    if (problem?.model === model) {
      if (problem.code === "quota") continue;
      await new Promise((resolve) => setTimeout(resolve, pauseMs));
    }
    try {
      return await askModel(model, { key: env.GEMINI_API_KEY, body, fetchAI, timeoutMs });
    } catch (error) {
      problem = Object.assign(error, { model });
      if (!["quota", "overloaded", "timeout"].includes(problem.code)) break;
    }
  }
  throw problem;
}

async function askModel(model, { key, body, fetchAI, timeoutMs }) {
  let response;
  let data;
  try {
    response = await fetchAI(`${GEMINI}${model}:generateContent`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-goog-api-key": key },
      body,
      signal: AbortSignal.timeout(timeoutMs),
    });
    data = await response.json().catch((error) => {
      if (error.name === "TimeoutError") throw error;
      return null;   // not JSON, which is handled below
    });
  } catch (error) {
    if (error.name === "TimeoutError") throw new Problem(504, "timeout");
    throw new Problem(502, "failed");
  }

  if (!response.ok) {
    // Google's own text may hold private details, so only the status is logged.
    console.error(`Gemini ${model} answered with status ${response.status}`);
    const wrongKey = JSON.stringify(data ?? "").includes("API_KEY_INVALID");
    if (wrongKey || [401, 403].includes(response.status)) throw new Problem(503, "bad_key");
    if (response.status === 429) throw new Problem(503, "quota");
    if (response.status >= 500) throw new Problem(503, "overloaded");
    throw new Problem(502, "failed");
  }
  const parts = data?.candidates?.[0]?.content?.parts ?? [];
  return parts.filter((part) => !part.thought).map((part) => part.text ?? "").join("");
}

/** The schema should guarantee this form, but it is checked anyway. */
function readAnswer(text) {
  let answer;
  try {
    answer = JSON.parse(text);
  } catch {
    throw new Problem(502, "bad_answer");
  }
  const reply = typeof answer?.reply === "string" ? answer.reply.trim().slice(0, MAX_REPLY) : "";
  if (!reply) throw new Problem(502, "bad_answer");
  return { reply, rawActions: answer.actions };
}

// Vercel runs this for every request to /api/assistant.
export default { fetch: createHandler() };
