# Warehouse Robot Planner

A robot has to collect every package in a warehouse and return to base by a cheap
route. Four search algorithms (BFS, UCS, Greedy and A*) solve the same mission, so
you can see how they differ. You can also change the map while the robot is driving,
and it plans again from where it is.

![A finished A* mission](screenshots/2_finished_run.png)

## How to run

You need Python 3.9 or newer on Windows. There is nothing else to install.

- **Start the app:** double-click `run.bat`, or run `python app.py`
- **Run the tests:** `python -m unittest -v`
- **Run the comparison:** `python compare.py` (prints tables and writes `results.csv`)

## Using the app

- **Algorithm cards:** click one to select it. The map shows the cells it explores
  and the route it chooses. Click another card during a run and the robot replans
  from its current cell with that algorithm.
- **Draw on the map:** pick a tool (or press 1 to 5) and click or drag. This also
  works during a run. The numbers on the cards turn into dashes until they can be
  worked out for the new map.
- **Heuristic:** used by Greedy and A* only.
- **Pickup order:** "Best order" tries every order. "Nearest first" always goes to
  the closest package next.
- **Compare all:** a table of five settings, including A* with both heuristics.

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
| `app.py` | The window |
| `drawing.py` | Colours and the pictures of the robot, shelves and so on |
| `compare.py` | Runs all settings on all maps |
| `test_robot.py` | The tests |

## Results

From `python compare.py`, using the best pickup order. "Explored" adds up the cells
taken off the frontier on every leg, so a cell explored on two legs counts twice.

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
2. **0:15** Click **BFS**. "It searches almost everywhere, then drives through the
   yellow zones, because it only counts steps. Cost 92."
3. **0:35** Click **Greedy**. "It explores very little, but the route also costs 92."
4. **0:50** Click **A\***. "The cheapest cost, 74, with 90 cells explored. UCS also
   gets 74 but needs 537."
5. **1:05** Press **Run mission**. While the robot drives, choose **Shelf** and click
   on a green dot ahead of it. "The path is blocked, so it replans from where it is."
6. **1:35** When it finishes, press **Compare all**. "Both A* versions find the
   cheapest route, but Manhattan explores fewer cells than Euclidean."

![The robot replanning around a new shelf](screenshots/3_replanned_around_a_new_shelf.png)

## Likely viva questions

**Does each algorithm do a different part of the robot's work?**
No. Each one solves the same whole mission in its own way. The robot follows the one
that is selected.

**Why is A\* optimal here?**
Its heuristic is admissible: it never overestimates. The cheapest move costs 1, so
getting to the goal costs at least the Manhattan distance. It is also consistent: one
step lowers `h` by at most 1 and costs at least 1. So once a cell is taken off the
frontier, its cheapest path is known and it is never opened again.

**Why does Manhattan explore fewer cells than Euclidean?**
The robot cannot move diagonally, so Manhattan is closer to the true cost. Euclidean is
never larger, so it is also safe, but it guides the search less strongly.

**What is the link between UCS and A\*?**
UCS is A* with `h = 0`. In `search.py` they share one function, `priority_search`, and
only the priority is different.

**Why does BFS cost more if it finds the shortest path?**
It finds the fewest *steps*. That is the cheapest path only when every step costs the same.

**When would you use Greedy?**
When a quick answer matters more than the best one.

**Why test for the goal when a cell comes off the frontier, not when it is added?**
UCS and A* need this, because a cheaper way to the goal may still be waiting. BFS could
stop earlier, but it is done the same way here so that the counts can be compared.

**How is the pickup order chosen, and why the limit of 7 packages?**
This is a small travelling salesman problem. Trying every order means `n!` orders: 5,040
for 7 packages but over 3.6 million for 10.

**Is "nearest first" always worse?**
It is never better, but it can tie. On the corridor `P......P.R..P` it costs 28 and the
best order costs 24.

**Is the whole mission optimal?**
With UCS or A* and "Best order", yes: every leg is the cheapest, and so is the order.
With BFS or Greedy, no. The order is still chosen from A* costs, so that only the path
finding differs between algorithms.

**What happens when a path is blocked during a run?**
The robot plans again from its current cell for the packages that are left. If it cannot
get back to base, it waits until the map changes.

**What are the time and memory limits?**
With `n` open cells, BFS takes O(n) time. The other three take O(n log n), because of the
priority queue. All of them store up to O(n) cells. A* has the same worst case as UCS, but
usually explores far fewer cells.

**What would you improve?**
Several robots that avoid each other, a battery limit, or D* Lite, which repairs an old
plan instead of starting again.

## How it was built

This project was built with [Claude Code](https://claude.com/claude-code), Anthropic's AI
coding assistant. It wrote the code, the tests and this README from a description of what
the project should do.
