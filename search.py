"""Four search algorithms that find a path between two cells.

All four are the same loop: take a cell off the frontier, stop if it is the
goal, otherwise add its neighbours. They differ only in WHICH cell comes off
the frontier next:

    BFS      the one that was added first   (a queue)
    UCS      the lowest g                   (a priority queue)
    Greedy   the lowest h                   (a priority queue)
    A*       the lowest g + h               (a priority queue)

g is the cost paid so far. h is the heuristic: an estimate of the cost to go.
"""

import heapq
import math
import time
from collections import deque
from dataclasses import dataclass


@dataclass
class SearchResult:
    path: list        # cells from start to goal, or None if there is no route
    cost: int         # total cost of entering the cells, or None
    explored: list    # cells in the order they were taken off the frontier
    time_ms: float


# ---- heuristics ----

def manhattan(cell, goal):
    """Rows plus columns to the goal: the exact step count if nothing is in the way."""
    return abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])


def euclidean(cell, goal):
    """Straight-line distance. Never more than Manhattan, so it guides less strongly."""
    return math.hypot(cell[0] - goal[0], cell[1] - goal[1])


def no_heuristic(cell, goal):
    """UCS has no idea where the goal is."""
    return 0


# ---- the four algorithms ----

def bfs(warehouse, start, goal):
    """Breadth-first search: fewest steps. It never looks at the cost of a cell."""
    began = time.perf_counter()
    frontier = deque([start])
    came_from = {start: None}
    explored = []

    while frontier:
        cell = frontier.popleft()
        explored.append(cell)
        # BFS could test for the goal earlier, when a cell is added. It is done
        # here so that all four algorithms count explored cells the same way.
        if cell == goal:
            break
        for neighbour in warehouse.neighbours(cell):
            if neighbour not in came_from:
                came_from[neighbour] = cell
                frontier.append(neighbour)

    return make_result(warehouse, came_from, goal, explored, began)


def ucs(warehouse, start, goal):
    """Uniform-cost search: always the cheapest path, but it spreads in every direction."""
    return priority_search(warehouse, start, goal, no_heuristic, lambda g, h: g)


def greedy(warehouse, start, goal, heuristic=manhattan):
    """Greedy best-first: rushes to the goal and ignores the cost already paid."""
    return priority_search(warehouse, start, goal, heuristic, lambda g, h: h)


def astar(warehouse, start, goal, heuristic=manhattan):
    """A*: the cheapest path, as with UCS, but aimed at the goal by the heuristic."""
    return priority_search(warehouse, start, goal, heuristic, lambda g, h: g + h)


def priority_search(warehouse, start, goal, heuristic, priority):
    """The loop shared by UCS, Greedy and A*. priority(g, h): lowest comes off first."""
    began = time.perf_counter()
    cost_so_far = {start: 0}
    came_from = {start: None}
    explored = []
    explored_set = set()   # the same cells as the list, but quick to look up

    h = heuristic(start, goal)
    # Entries are (priority, h, number, cell). Equal priorities are settled by the
    # lower h, and then by the entry that was added first.
    number = 0
    frontier = [(priority(0, h), h, number, start)]

    while frontier:
        cell = heapq.heappop(frontier)[-1]
        # A cell is added again whenever a cheaper way to it is found, so
        # out-of-date copies can still be waiting here. Skip those.
        if cell in explored_set:
            continue
        explored.append(cell)
        explored_set.add(cell)
        if cell == goal:
            break

        for neighbour in warehouse.neighbours(cell):
            if neighbour in explored_set:
                continue
            new_cost = cost_so_far[cell] + warehouse.cost(neighbour)
            if neighbour not in cost_so_far or new_cost < cost_so_far[neighbour]:
                cost_so_far[neighbour] = new_cost
                came_from[neighbour] = cell
                h = heuristic(neighbour, goal)
                number += 1
                heapq.heappush(frontier, (priority(new_cost, h), h, number, neighbour))

    return make_result(warehouse, came_from, goal, explored, began)


def make_result(warehouse, came_from, goal, explored, began):
    """Follow the came_from links back from the goal to get the path."""
    path = None
    cost = None
    if goal in came_from:
        path = [goal]
        while came_from[path[-1]] is not None:
            path.append(came_from[path[-1]])
        path.reverse()
        # The start is free: the robot is already standing there.
        cost = sum(warehouse.cost(cell) for cell in path[1:])
    time_ms = (time.perf_counter() - began) * 1000
    return SearchResult(path, cost, explored, time_ms)


# ---- choosing by name, for the window and the comparison ----

ALGORITHMS = {"BFS": bfs, "UCS": ucs, "Greedy": greedy, "A*": astar}
HEURISTICS = {"Manhattan": manhattan, "Euclidean": euclidean}
USES_HEURISTIC = {"Greedy", "A*"}


def run_search(warehouse, start, goal, algorithm, heuristic="Manhattan"):
    search = ALGORITHMS[algorithm]
    if algorithm in USES_HEURISTIC:
        return search(warehouse, start, goal, HEURISTICS[heuristic])
    return search(warehouse, start, goal)
