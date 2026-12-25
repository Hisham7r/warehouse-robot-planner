// Says whether web/.env.local holds a Gemini key, without showing it:  node scripts/key-check.js

import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const file = fileURLToPath(new URL("../.env.local", import.meta.url));
if (existsSync(file)) process.loadEnvFile(file);
console.log(process.env.GEMINI_API_KEY?.trim() ? "Key filled in: yes" : "Key filled in: no");
