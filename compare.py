"""Runs the five search settings on the same missions and compares them.

    python compare.py      prints the tables and writes results.csv
"""

import csv
import random
from pathlib import Path

from planner import plan_mission
from warehouse import Warehouse, random_warehouse

# (label, algorithm, heuristic). BFS and UCS do not use the heuristic.
COMPARED = [
    ("BFS", "BFS", "Manhattan"),
    ("UCS", "UCS", "Manhattan"),
    ("Greedy", "Greedy", "Manhattan"),
    ("A* Manhattan", "A*", "Manhattan"),
    ("A* Euclidean", "A*", "Euclidean"),
]

PROJECT_FOLDER = Path(__file__).resolve().parent
MAPS_FOLDER = PROJECT_FOLDER / "maps"
RESULTS_FILE = PROJECT_FOLDER / "results.csv"
RANDOM_MAPS = 30


def compare_all(warehouse, order):
    """Plan the full mission from base with each setting: [(label, plan), ...]"""
    return [(label, plan_mission(warehouse, warehouse.base, warehouse.packages,
                                 algorithm, heuristic, order))
            for label, algorithm, heuristic in COMPARED]


def sample_maps():
    return [(path.stem, Warehouse.load(path)) for path in sorted(MAPS_FOLDER.glob("*.txt"))]


def random_maps():
    """The seed is the map's number, so everyone gets the same 30 maps."""
    return [(f"random_{seed}", random_warehouse(15, 24, 5, random.Random(seed)))
            for seed in range(1, RANDOM_MAPS + 1)]


def measure(maps):
    """One row for each map and setting."""
    rows = []
    for name, warehouse in maps:
        for label, plan in compare_all(warehouse, "best"):
            rows.append({"map": name, "algorithm": label, "cost": plan.cost,
                         "steps": len(plan.route) - 1,
                         "explored": plan.explored_count,
                         "time_ms": round(plan.time_ms, 3)})
    return rows


def print_averages(title, rows):
    """Average the rows of each setting. For a single map that is just its result."""
    print(f"\n{title}")
    print(f"{'Algorithm':<14}{'Cost':>8}{'Steps':>8}{'Explored':>10}{'Time ms':>9}")
    for label, _, _ in COMPARED:
        mine = [row for row in rows if row["algorithm"] == label]
        cost, steps, explored, time_ms = (
            sum(row[column] for row in mine) / len(mine)
            for column in ("cost", "steps", "explored", "time_ms"))
        print(f"{label:<14}{cost:>8.1f}{steps:>8.1f}{explored:>10.1f}{time_ms:>9.2f}")


def main():
    all_rows = []
    for name, warehouse in sample_maps():
        rows = measure([(name, warehouse)])
        print_averages(name, rows)
        all_rows += rows

    rows = measure(random_maps())
    print_averages(f"Average of {RANDOM_MAPS} random maps", rows)
    all_rows += rows

    with open(RESULTS_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"\nEvery run is in {RESULTS_FILE.name}")


if __name__ == "__main__":
    main()
