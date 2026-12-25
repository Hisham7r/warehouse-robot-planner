# Warehouse Robot Planner

A robot has to collect every package in a warehouse and return to base by a cheap
route. Four search algorithms (BFS, UCS, Greedy and A*) solve the same mission, so
you can see how they differ. You can also change the map while the robot is driving,
and it plans again from where it is.

This is the order picking problem of real warehouses: workers and robots spend much of
their time travelling between shelves, and spills or blocked aisles change the best route.

There are two versions with the same search logic: a **desktop app** in Python, and a
**web app** with an AI assistant that takes orders in plain language.

![A finished A* mission](screenshots/2_finished_run.png)

## The web app

![The web app](screenshots/6_web_version.jpg)

Everything from the desktop app, plus an assistant you can write to:

- **Orders:** "Collect the two nearest packages and avoid the slow zones."
- **Problems, also during a run:** "Aisle 3 is blocked." The map changes and the robot replans.
- **Questions:** "Why this route?"

The assistant uses **Google Gemini** (`gemini-3.5-flash-lite`, with `gemini-3.8-flash` as
backup). Gemini only turns sentences into a few allowed actions,
or explains the numbers. It never supplies a route or a cost: our own search code calculates
those, and it checks every action first. See [the prompt](web/PROMPTS.md) and
[the test records](web/TESTING.md).

**Run it on your computer** ([Node.js](https://nodejs.org) 20.12 or newer, nothing to install):

```
cd web
npm run dev
```

For the assistant, copy `web/.env.example` to `web/.env.local` and paste a
[Gemini API key](https://aistudio.google.com/apikey) into it. Without a key everything
else still works. `npm test` runs the tests, and `npm run ai-check` tries the real AI.

**Put it online with Vercel:**

1. On Vercel choose **Add New**, then **Project**, and import this GitHub repository.
2. Set **Root Directory** to `web` and leave the framework on **Other**.
3. Under **Environment Variables** add `GEMINI_API_KEY` with your key.
4. Press **Deploy**.

Never put the key in a file that is pushed to GitHub.

## The desktop app: how to run

You need Windows and [Python 3.9 or newer](https://www.python.org/downloads/). There is
nothing else to install.

1. Get the files. Either press **Code**, then **Download ZIP** on GitHub and unzip it, or
   clone the repository:

   ```
   git clone https://github.com/Hisham7r/warehouse-robot-planner.git
   cd warehouse-robot-planner
   ```

2. Use these from inside the folder:

   - **Start the app:** double-click `run.bat`, or run `python app.py`
   - **Run the tests:** `python -m unittest -v`
   - **Run the comparison:** `python compare.py` (prints tables and writes `results.csv`)

## Using the desktop app

- **Algorithm cards:** click one to select it. The map shows the cells it explores
  and the route it chooses, and the two rings show how it performed. Click another card
  during a run and the robot replans from its current cell with that algorithm.
- **Run mission** (or Space) starts, pauses and resumes. The button next to it moves the
  robot one cell at a time. **Reset robot** (or R) puts it back at base.
- **Draw on the map:** pick a tool (or press 1 to 5) and click or drag. This also
  works during a run. The rings go blank until the new map has been planned.
- **Animate search:** turn it off to skip the spreading cells and only see the driving.
- **Explored** and **Coords** above the map show or hide the explored cells and the row
  and column numbers. Point at a cell to read what it is and what it costs.
- **Heuristic:** used by Greedy and A* only.
- **Pickup order:** "Best order" tries every order. "Nearest first" always goes to
  the closest package next.
- **Compare all:** a table of five settings, including A* with both heuristics. The main
  window only shows the algorithm you selected.

### What the two rings mean

![BFS selected](screenshots/4_bfs_card_selected.png)

- **Cells explored:** how much of the warehouse the search had to look at. The full ring
  is every open cell (every cell that is not a shelf). The teal part is the *different*
  cells the algorithm explored.
- **Route cost:** the total is in the middle. The blue part was paid on normal floor and
  the amber part in slow zones. The two parts add up to the total.
- **Cell checks**, below the rings, adds up the cells explored on every leg. A cell
  explored on three legs counts three times, so this can be more than the number of open
  cells. `compare.py` and Compare all use this number, because it shows the real work.

After a replan the rings show only the current plan, and the line above them says so.

## How it works

The map is a grid. The robot moves up, down, left or right, and pays to **enter** a cell:

| Symbol | Meaning | Cost |
|---|---|---|
| `.` | floor | 1 |
| `~` | slow zone | 5 |
| `P` | package | 1 |
| `R` | base | 1 |
| `#` | shelf | cannot be entered |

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

### The files

| File | What it does |
|---|---|
| `warehouse.py` | The map: costs, neighbours, loading, saving, random maps |
| `search.py` | The four algorithms and the two heuristics |
| `planner.py` | Pickup order, then one search for each leg |
| `simulation.py` | The robot driving, picking up and replanning, without any graphics |
| `performance.py` | The numbers behind the two rings |
| `app.py` | The window: layout, clicks and animation |
| `ui_kit.py` | Colours, rounded buttons, menus, the slider and the ring chart |
| `drawing.py` | The pictures on the map: robot, shelves, packages, route |
| `compare.py` | Runs all settings on all maps |
| `test_robot.py` | The tests |

The web app in `web/` has the same five logic files in JavaScript (`js/warehouse.js`,
`search.js`, `planner.js`, `simulation.js`, `performance.js`). A test compares 704 missions
with the Python version. The other files are:

| File in `web/` | What it does |
|---|---|
| `index.html`, `styles.css` | The page and its look |
| `js/app.js` | Connects the buttons to the other files |
| `js/world.js` | The map, the plan and the run together, and carrying out the assistant's actions |
| `js/actions.js` | The list of allowed actions and the code that checks them |
| `js/labels.js` | Names of cells, packages and aisles |
| `js/player.js` | The animation of a mission |
| `js/map-view.js`, `js/charts.js` | Drawing the map, the rings and the comparison |
| `js/assistant.js` | The assistant panel |
| `js/maps.js` | The three sample maps |
| `api/assistant.js`, `api/_prompt.js` | The server function that asks Gemini, and what it tells it |
| `scripts/` | The local server and the check with the real AI |

## Results

From `python compare.py`, using the best pickup order. "Explored" is the number of cell
checks: a cell explored on two legs counts twice.

| Map | | BFS | UCS | Greedy | A* Manhattan | A* Euclidean |
|---|---|---|---|---|---|---|
| Small shop | cost | 54 | **48** | 54 | **48** | **48** |
| | explored | 229 | 216 | 56 | 72 | 90 |
| Supermarket | cost | 92 | **74** | 92 | **74** | **74** |
| | explored | 548 | 537 | 73 | 90 | 155 |
| Big warehouse | cost | 144 | **112** | 144 | **112** | **112** |
| | explored | 924 | 800 | 106 | 149 | 185 |
| Average of 30 random maps | cost | 95.8 | **81.5** | 101.3 | **81.5** | **81.5** |
| | explored | 614.7 | 599.2 | 105.7 | 167.7 | 250.4 |

- **UCS and A\* always tie on cost.** On the random maps, A* with Manhattan explored
  72% fewer cells than UCS to get there.
- **Greedy explores the least but pays for it:** 24% more than the cheapest cost on
  the random maps.
- **BFS uses the fewest steps** (71.1 against 73.5 for UCS) but costs 18% more, because
  it drives straight through slow zones.
- **Manhattan beats Euclidean** as a guide for A*: same cost, fewer cells explored.

The three sample maps were designed to show these differences. The random maps were not,
so use those for general claims. Search times are in `results.csv`. They are a few
milliseconds and change from run to run, so compare cells explored instead.

## Two-minute demo

1. **0:00** Open the app. "The robot must collect four packages and return. Yellow
   zones cost 5 to enter and normal floor costs 1."
2. **0:15** Click **BFS**. "It explored 100% of the open cells. The route costs 92, and
   30 of that was paid in slow zones, because BFS only counts steps."
3. **0:35** Click **Greedy**. "It explored only 27%, but the route also costs 92."
4. **0:50** Click **A\***. "It explored 33% and found the cheapest route, 74, with
   nothing paid in slow zones."
5. **1:05** Press **Run mission**. While the robot drives, choose **Shelf** and click
   on the dashed line ahead of it. "The path is blocked, so it replans from where it is."
6. **1:35** When it finishes, press **Compare all**. "Both A* versions find the
   cheapest route, but Manhattan explores fewer cells than Euclidean."

![The robot replanning around a new shelf](screenshots/3_replanned_around_a_new_shelf.png)


