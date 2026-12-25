// The assistant panel: sends the message and the facts to our server function, checks
// the answer again, and shows what was understood and what the app calculated.

import { MAX_SIDE, checkActions, readSituation } from "./actions.js";

const EXAMPLES = ["Get the two nearest packages, avoid slow zones", "Aisle 3 is blocked",
  "Why this route?"];
const WELCOME = "Order packages by number, report a blocked aisle or a wet floor, or ask about the "
  + "route. The labels on the map show what everything is called.";
const STILL_WORKS = "The map, the search and the drawing tools still work without it.";
const WAIT_MS = 30000;
const MAX_HISTORY = 4;

export class AssistantPanel {
  /** before() is called right before the facts are read, after(done) when something was done. */
  constructor(world, { before, after }) {
    Object.assign(this, { world, before, after });
    this.talk = document.querySelector("#talk");
    this.input = document.querySelector("#message");
    this.sendButton = document.querySelector("#send");
    this.history = [];
    this.undoButtons = [];

    this.add("muted", WELCOME);
    document.querySelector("#ask-form").addEventListener("submit", (event) => {
      event.preventDefault();
      this.ask(this.input.value.trim());
    });
    for (const text of EXAMPLES) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.textContent = text;
      chip.addEventListener("click", () => this.ask(text));
      document.querySelector("#examples").append(chip);
    }
  }

  // ---- asking ----

  async ask(message) {
    if (!message || this.waiting) return;
    this.setWaiting(true);
    this.input.value = "";
    this.add("from-user", message);
    const wait = this.add("muted", "The AI is reading your message…");
    const answer = await this.callServer(message);
    wait.remove();
    if (answer.error) {
      const isMine = ["invalid", "too_many", "too_large", "bad_answer"].includes(answer.error);
      this.add("notice", `${answer.message}${isMine ? "" : ` ${STILL_WORKS}`}`);
      this.input.value = message;    // so that it does not have to be typed again
    } else {
      this.show(answer);
      this.history.push({ from: "user", text: message }, { from: "assistant", text: answer.reply });
      this.history = this.history.slice(-MAX_HISTORY);
    }
    this.setWaiting(false);
  }

  setWaiting(waiting) {
    this.waiting = waiting;
    this.sendButton.disabled = waiting;
  }

  /** Returns the answer, or { error, message }. */
  async callServer(message) {
    const { rows, cols } = this.world.map;
    if (Math.max(rows, cols) > MAX_SIDE) {
      return { error: "invalid", message: `The AI only takes maps up to ${MAX_SIDE} × ${MAX_SIDE}.` };
    }
    this.before();
    try {
      const response = await fetch("api/assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history: this.history, facts: this.world.facts() }),
        signal: AbortSignal.timeout(WAIT_MS),
      });
      const answer = await response.json();
      if (!response.ok || typeof answer.reply !== "string") {
        return { error: answer.error ?? "failed", message: answer.message ?? "The AI is not available." };
      }
      return answer;
    } catch {
      return { error: "failed", message: "The AI is not available right now." };
    }
  }

  // ---- answering ----

  show({ reply, actions, problems = [], unknownNumbers = [] }) {
    const line = this.add("from-ai", "");
    const name = document.createElement("b");
    name.textContent = "AI: ";
    line.append(name, reply);

    if (unknownNumbers.length) {
      this.add("notice", `Careful: the app did not calculate ${unknownNumbers.join(", ")}. `
        + "Trust the numbers beside the map.");
    }
    // The robot may have moved on since, so the actions are checked again on the
    // facts of this moment. The browser does not simply trust the server either.
    this.before();
    const checked = checkActions(actions, readSituation(this.world.facts()));
    const refused = [...problems, ...checked.problems];
    if (refused.length) {
      this.add("notice", `Nothing was changed. ${refused.join(" ")}`);
    } else if (checked.actions.length) {
      const result = this.world.apply(checked.actions);
      this.after(checked.actions);
      this.showResult(result);
    }
    this.scrollDown();   // only now is all the text there
  }

  showResult({ done, changes }) {
    const box = this.add("calculated", "");
    const title = document.createElement("b");
    title.textContent = "Done and calculated by the app";
    box.append(title, done.join(" "));
    if (!changes.length) return;

    const undo = document.createElement("button");
    undo.className = "button";
    undo.textContent = "Undo map change";
    undo.addEventListener("click", () => {
      this.before();
      this.world.undo(changes);
      this.after([{ type: "undo" }]);
      undo.replaceWith(" The map change was undone.");
      this.undoButtons = this.undoButtons.filter((other) => other !== undo);
    });
    box.append(document.createElement("br"), undo);
    this.undoButtons.push(undo);
  }

  /** Another map was opened, so old changes and old answers do not fit any more. */
  mapReplaced() {
    this.undoButtons.forEach((button) => button.remove());
    this.undoButtons = [];
    this.history = [];
  }

  /** textContent, never innerHTML: what people or the AI write is not run as code. */
  add(className, text) {
    const line = document.createElement("div");
    line.className = className;
    line.textContent = text;
    this.talk.append(line);
    this.scrollDown();
    return line;
  }

  scrollDown() {
    this.talk.scrollTop = this.talk.scrollHeight;
  }
}
