# Warehouse Robot Planner

University AI project: a robot collects packages on a grid using BFS, UCS, Greedy or A*.
The student must be able to explain every file, so keep the code short and plain.

## Commands

- `python app.py` starts the window
- `python -m unittest` runs all tests; `python -m unittest test_robot.SearchTests` runs one group
- `python compare.py` prints the comparison and rewrites `results.csv`

## Rules

- Python standard library only, 3.9 or newer. Nothing to pip install.
- Write a failing test before changing behaviour.
- `warehouse`, `search`, `planner` and `simulation` must never import tkinter.
- Cells are `(row, col)`. Cost is paid on entering a cell. The start is free.
- All algorithms test for the goal when a cell comes off the frontier. Keep it that way,
  or the explored counts can no longer be compared.
- Each algorithm solves the same whole mission. Do not write that they share the work.
- Card numbers must never be out of date: change the map only through `App.change_cell`
  or `App.use_map`.
- If the maps or searches change, run `compare.py` and update the numbers in `README.md`.
