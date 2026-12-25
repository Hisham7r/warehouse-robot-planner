"""The numbers behind the two rings in the window. No drawing happens here."""

from dataclasses import dataclass

from warehouse import SHELF, SLOW


@dataclass
class Performance:
    has_route: bool
    open_cells: int     # every cell that is not a shelf
    explored: int       # DIFFERENT cells explored, so never more than open_cells
    checks: int         # cells explored, counted again on every leg
    legs: int
    floor_cost: int     # paid on cells that cost 1
    slow_cost: int      # paid in slow zones

    @property
    def not_explored(self):
        return self.open_cells - self.explored

    @property
    def route_cost(self):
        return self.floor_cost + self.slow_cost


def measure(warehouse, plan):
    """Work out the numbers for one plan on the map it was made for."""
    # A set keeps each cell once, however many legs explored it.
    different_cells = {cell for leg in plan.legs for cell in leg.explored}
    entered = plan.route[1:]   # the start is free
    slow_cells = [cell for cell in entered if warehouse.symbol(cell) == SLOW]
    slow_cost = sum(warehouse.cost(cell) for cell in slow_cells)

    return Performance(
        has_route=plan.can_return,
        open_cells=warehouse.rows * warehouse.cols - len(warehouse.find(SHELF)),
        explored=len(different_cells),
        checks=plan.explored_count,
        legs=len(plan.legs),
        floor_cost=plan.cost - slow_cost,
        slow_cost=slow_cost,
    )


def percent_text(part, whole):
    """Rounded, but '0%' and '100%' are kept for when they are exactly true."""
    if part == 0:
        return "0%"
    if part == whole:
        return "100%"
    return f"{min(99, max(1, round(100 * part / whole)))}%"
