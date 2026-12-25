// Runs the web version on this computer:  npm run dev   (then open the address it shows)
// Vercel does the same two jobs online: send the files, and run api/assistant.js.

import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";

const ROOT = new URL("../", import.meta.url);
const PORT = Number(process.env.PORT) || 3000;
const TYPES = { html: "text/html", css: "text/css", js: "text/javascript", svg: "image/svg+xml" };
// Only the public files. This server must never send .env.local.
const PUBLIC = /^\/(index\.html|styles\.css|favicon\.svg|js\/[\w-]+\.js)$/;

// The same safety headers as on Vercel, so that a mistake in them shows up here too.
const { headers: [{ headers }] } = JSON.parse(await readFile(new URL("vercel.json", ROOT), "utf8"));
const SAFETY = Object.fromEntries(headers.map(({ key, value }) => [key, value]));

// Loads the Gemini key into this program, without showing it.
const secrets = fileURLToPath(new URL(".env.local", ROOT));
if (existsSync(secrets)) process.loadEnvFile(secrets);
const { default: assistant } = await import("../api/assistant.js");

createServer(async (request, response) => {
  const path = new URL(request.url, "http://localhost").pathname;
  if (path === "/api/assistant") {
    const chunks = [];
    for await (const chunk of request) chunks.push(chunk);
    const answer = await assistant.fetch(new Request(`http://${request.headers.host}${path}`, {
      method: request.method,
      headers: request.headers,
      body: ["GET", "HEAD"].includes(request.method) ? undefined : Buffer.concat(chunks),
    }));
    response.writeHead(answer.status, Object.fromEntries(answer.headers));
    response.end(await answer.text());
    return;
  }
  const file = path === "/" ? "/index.html" : path;
  if (!PUBLIC.test(file) || !existsSync(new URL(`.${file}`, ROOT))) {
    response.writeHead(404).end("Not found");
    return;
  }
  response.writeHead(200, { "Content-Type": `${TYPES[file.split(".").pop()]}; charset=utf-8`,
    "Cache-Control": "no-store", ...SAFETY });
  response.end(await readFile(new URL(`.${file}`, ROOT)));
}).listen(PORT, "127.0.0.1", () => {
  console.log(`Open http://localhost:${PORT}`);
  console.log(process.env.GEMINI_API_KEY ? "The AI assistant has a key." : "No Gemini key: the AI assistant is off.");
});
