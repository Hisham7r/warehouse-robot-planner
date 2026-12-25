"""Writes fixtures/python_cases.json: what the tested Python version answers.

The JavaScript version has to give exactly the same answers (see search.test.js).
Run from the project folder:  python web/tests/export_python_cases.py
"""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

from compare import sample_maps  # noqa: E402
from performance import measure  # noqa: E402
from planner import plan_mission  # noqa: E402
from search import ALGORITHMS, HEURISTICS  # noqa: E402
from warehouse import Warehouse, random_warehouse  # noqa: E402

SIZES = [(8, 10, 3), (12, 16, 4), (15, 24, 5), (16, 22, 6)]


def all_maps():
    maps = sample_maps()
    for seed in range(36):
        rows, cols, packages = SIZES[seed % len(SIZES)]
        maps.append((f"random_{seed}", random_warehouse(rows, cols, packages, random.Random(seed))))
    # Small maps for the special cases.
    maps += [("corridor", Warehouse.from_text("P......P.R..P")),
             ("unreachable", Warehouse.from_text("P.R.#P")),
             ("passed_on_the_way", Warehouse.from_text("R~~P~~P\n..###..\n.......")),
             ("no_packages", Warehouse.from_text("R..")),
             ("seven_packages", random_warehouse(14, 18, 7, random.Random(99)))]
    return maps


def text(cells):
    return " ".join(f"{row},{col}" for row, col in cells)


def main():
    cases = []
    for name, warehouse in all_maps():
        results = []
        for algorithm in ALGORITHMS:
            for heuristic in HEURISTICS:
                for order in ("best", "nearest"):
                    plan = plan_mission(warehouse, warehouse.base, warehouse.packages,
                                        algorithm, heuristic, order)
                    numbers = measure(warehouse, plan)
                    results.append({
                        "algorithm": algorithm, "heuristic": heuristic, "order": order,
                        "cost": plan.cost, "route": text(plan.route),
                        "pickupOrder": text(plan.pickup_order),
                        "unreachable": text(plan.unreachable),
                        "exploredPerLeg": [len(leg.explored) for leg in plan.legs],
                        "lastExplored": text(plan.legs[-1].explored) if plan.legs else "",
                        "differentCells": numbers.explored, "openCells": numbers.open_cells,
                        "floorCost": numbers.floor_cost, "slowCost": numbers.slow_cost})
        cases.append({"name": name, "map": warehouse.to_text(), "results": results})

    file = HERE / "fixtures" / "python_cases.json"
    file.write_text(json.dumps(cases, separators=(",", ":")), encoding="utf-8")
    print(f"{len(cases)} maps, {sum(len(c['results']) for c in cases)} missions, "
          f"{file.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
