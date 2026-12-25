# Warehouse Robot Planner

A robot has to collect packages in a warehouse and return to base by a cheap route. You tell
it what to do in plain language, and four search algorithms (BFS, UCS, Greedy and A*) solve
the same mission, so you can see how they differ. You can also change the map while the robot
is driving, and it plans again from where it is.

![A finished A* mission](screenshots/1_finished_run.png)

## The problem it solves

In a warehouse, someone or something has to walk past the shelves to collect every order.
This is called order picking. A longer route costs time and energy, and spills, crowds and
blocked aisles change which route is best. This app plans the pickup order and the route,
and plans again when something gets in the way.

It is a simulation: one robot on a grid. A real system would also need sensors and would
have to coordinate many robots.

## What you can do

- **Give orders:** "Collect the two nearest packages and avoid the slow zones."
- **Report problems, also during a run:** "Aisle 2 is blocked." The map changes, the robot
  replans, and you can undo it.
- **Ask why:** "Why did you choose this route?"
- **Compare the algorithms:** click a card to see the cells it explores, its route and its
  two rings. **Compare all** shows them side by side.
- **Draw your own warehouse** with shelves, slow zones, packages and the base, or use a
  sample map, a random map or a saved file.
- **Run, pause or move one cell at a time.** Space runs and pauses, R resets, 1 to 5 choose
  a drawing tool.

| An order in plain language | A blocked aisle during a run |
|---|---|
| ![The assistant handling an order](screenshots/2_assistant_order.png) | ![The robot replanning around aisle 2](screenshots/3_blocked_aisle_replanned.png) |
| **A "why" question** | **Compare all** |
| ![The assistant explaining the route](screenshots/4_why_answer.png) | ![Five settings compared](screenshots/5_compare_all.png) |

It also works on a small screen: [phone layout](screenshots/6_phone.png).

## How the AI is used

The assistant uses **Google Gemini** (`gemini-3.5-flash-lite`, with `gemini-3.8-flash` as
backup). It has two jobs: turn a sentence into a few allowed actions, or explain the numbers.

It **never supplies a route or a cost**. Our own search code calculates those.

```
your sentence + facts  ->  Gemini  ->  reply + actions  ->  checked by our code
                                                        ->  our search code plans the route
```

- There are only five actions: run a mission, block a place, unblock it, add a slow zone, and
  choose an algorithm. Everything else is refused.
- Every action is checked twice in plain code, on the server and again in the browser. For
  example, the package must exist, and the base and real shelves cannot be changed.
- If a request is unclear, the assistant asks a question and does nothing.
- If the AI is not available, the page says so, and everything else still works.

Read [PROMPTS.md](PROMPTS.md) for the full prompt and the reason for each rule.

## How the search works

The map is a grid. The robot moves up, down, left or right, and pays to **enter** a cell:

| Cell | Cost |
|---|---|
| floor, package, base | 1 |
| slow zone | 5 |
| shelf | cannot be entered |

A mission is planned in two steps:

1. **Choose the pickup order.** A* finds the cheapest cost between every two stops.
   Then every order is tried and the cheapest is kept.
2. **Find the path for each leg.** The algorithm you selected finds a path from each
   stop to the next, and finally back to base.

All four algorithms repeat the same loop: take a cell off the frontier, stop if it is
the goal, otherwise add its neighbours. The only difference is which cell is taken next:

| Algorithm | Takes next | Always the cheapest path? |
|---|---|---|
| BFS | the cell added first | No. It finds the fewest steps and ignores cost |
| UCS | the lowest cost so far, `g` | Yes |
| Greedy | the lowest estimate to the goal, `h` | No |
| A* | the lowest `g + h` | Yes, because `h` never overestimates |

### What the two rings mean

- **Cells explored:** how much of the warehouse the search had to look at. The full ring
  is every open cell (every cell that is not a shelf). The teal part is the *different*
  cells the algorithm explored.
- **Route cost:** the total is in the middle. The blue part was paid on normal floor and
  the amber part in slow zones.
- **Cell checks**, below the rings, adds up the cells explored on every leg, so a cell
  explored on three legs counts three times.

### Results on the sample maps

With the best pickup order. "Checks" is the number of cell checks.

| Map | | BFS | UCS | Greedy | A* Manhattan | A* Euclidean |
|---|---|---|---|---|---|---|
| Small shop | cost | 54 | **48** | 54 | **48** | **48** |
| | checks | 229 | 216 | 56 | 72 | 90 |
| Supermarket | cost | 92 | **74** | 92 | **74** | **74** |
| | checks | 548 | 537 | 73 | 90 | 155 |
| Big warehouse | cost | 144 | **112** | 144 | **112** | **112** |
| | checks | 924 | 800 | 106 | 149 | 185 |

- **UCS and A\* always find the lowest cost**, but A* checks far fewer cells.
- **Greedy checks the fewest cells but pays for it** with a more expensive route.
- **BFS uses the fewest steps** but drives straight through slow zones.

These three maps were designed to show the differences.

## Run it on your computer

You need [Node.js](https://nodejs.org) 20.12 or newer. There is nothing else to install.

```
git clone https://github.com/Hisham7r/warehouse-robot-planner.git
cd warehouse-robot-planner
npm run dev
```

Then open http://localhost:3000.

For the assistant, copy `.env.example`, name the copy `.env.local`, and paste a
[Gemini API key](https://aistudio.google.com/apikey) after `GEMINI_API_KEY=`. Git ignores
that file. Never put the key in a file that is pushed to GitHub.

## Put it online with Vercel

1. On Vercel choose **Add New**, then **Project**, and import this GitHub repository.
2. Leave the framework on **Other** and the other settings as they are.
3. Under **Environment Variables** add `GEMINI_API_KEY` with your key.
4. Press **Deploy**.

The key stays on the server. Visitors never receive it.

## Tests

- `npm test` runs the automated tests. One of them compares 704 missions with an earlier
  Python version of the search: cost, route, pickup order and cells explored are the same.
- `npm run ai-check` sends 14 messages to the real Gemini and saves the replies.

[TESTING.md](TESTING.md) has all results, what we changed after trying the real AI, and what
has not been tested yet.

## Built with

Plain HTML, CSS and JavaScript, SVG for the map and the rings, one Vercel function for the
server side, and the Google Gemini API. There is no framework and no build step.

| File | What it does |
|---|---|
| `index.html`, `styles.css` | The page and its look |
| `js/warehouse.js` | The map: costs, neighbours, random maps |
| `js/search.js` | The four algorithms and the two heuristics |
| `js/planner.js` | Pickup order, then one search for each leg |
| `js/simulation.js` | The robot driving, picking up and replanning |
| `js/performance.js` | The numbers behind the two rings |
| `js/world.js` | The map, the plan and the run together, and carrying out the assistant's actions |
| `js/actions.js` | The list of allowed actions and the code that checks them |
| `js/labels.js` | Names of cells, packages and aisles |
| `js/player.js` | The animation of a mission |
| `js/map-view.js`, `js/charts.js` | Drawing the map, the rings and the comparison |
| `js/assistant.js` | The assistant panel |
| `js/maps.js` | The three sample maps |
| `js/app.js` | Connects the buttons to the other files |
| `api/assistant.js`, `api/_prompt.js` | The server function that asks Gemini, and what it tells it |
| `scripts/`, `tests/` | The local server, the check with the real AI, and the tests |
