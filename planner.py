"""Turns "collect these packages" into a list of single searches, called legs.

There are two separate decisions:
  1. In what ORDER to visit the packages. This always uses A* costs.
  2. Which PATH to take on each leg. This uses the algorithm the user picked.
Fixing the first makes comparing algorithms on the second fair.
"""

from dataclasses import dataclass, field
from itertools import permutations

from search import astar, run_search

ORDERS = ("best", "nearest")


@dataclass
class MissionPlan:
    legs: list = field(default_factory=list)           # one SearchResult per leg
    pickup_order: list = field(default_factory=list)   # packages, as they get collected
    unreachable: list = field(default_factory=list)    # packages with no route to them
    can_return: bool = True                            # False if the base is cut off

    @property
    def cost(self):
        return sum(leg.cost for leg in self.legs)

    @property
    def explored_count(self):
        return sum(len(leg.explored) for leg in self.legs)

    @property
    def time_ms(self):
        """Time spent on the legs only. Choosing the order is not included."""
        return sum(leg.time_ms for leg in self.legs)

    @property
    def route(self):
        """Every cell of the mission in order, including the start."""
        if not self.legs:
            return []
        cells = [self.legs[0].path[0]]
        for leg in self.legs:
            cells += leg.path[1:]   # a leg starts where the last one ended
        return cells


def plan_mission(warehouse, start, packages, algorithm, heuristic, order):
    """Plan: from start, collect the packages, and finish at the base."""
    if order not in ORDERS:
        raise ValueError(f"Unknown pickup order {order!r}. Choose from {ORDERS}.")
    base = warehouse.base
    if astar(warehouse, start, base).path is None:
        return MissionPlan(can_return=False)

    plan = MissionPlan()
    reachable = []
    for package in packages:
        found = astar(warehouse, start, package).path is not None
        (reachable if found else plan.unreachable).append(package)

    costs = pairwise_costs(warehouse, start, reachable, base)
    choose_order = best_order if order == "best" else nearest_order
    waiting = choose_order(costs, start, reachable, base)

    position = start
    while waiting:
        leg = run_search(warehouse, position, waiting[0], algorithm, heuristic)
        plan.legs.append(leg)
        # The robot picks up any package it drives over, so a package met on the
        # way to another one must not get a leg of its own later.
        for cell in leg.path:
            if cell in waiting:
                waiting.remove(cell)
                plan.pickup_order.append(cell)
        position = leg.path[-1]

    if position != base:
        plan.legs.append(run_search(warehouse, position, base, algorithm, heuristic))
    return plan


# ---- choosing the pickup order ----

def pairwise_costs(warehouse, start, packages, base):
    """The cheapest cost between every two stops, as {(from, to): cost}."""
    costs = {}
    for origin in {start, *packages}:
        for target in {*packages, base}:
            costs[origin, target] = astar(warehouse, origin, target).cost
    return costs


def best_order(costs, start, packages, base):
    """Try every order and keep the cheapest. n packages have n! orders."""
    def total_cost(order):
        stops = [start, *order, base]
        return sum(costs[here, there] for here, there in zip(stops, stops[1:]))

    return list(min(permutations(packages), key=total_cost))


def nearest_order(costs, start, packages, base):
    """Always go to the closest package next. Quick, but it does not think ahead."""
    order = []
    waiting = list(packages)
    position = start
    while waiting:
        position = min(waiting, key=lambda package: costs[position, package])
        waiting.remove(position)
        order.append(position)
    return order
