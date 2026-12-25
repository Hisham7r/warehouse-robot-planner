"""The robot carrying out a mission, one cell at a time. Nothing here draws anything.

Keeping this apart from the window means the rules can be tested without one.
"""

from planner import plan_mission
from warehouse import FLOOR, PACKAGE, SHELF

MOVING = "moving"
TRAPPED = "trapped"   # no way back to base: wait until the map changes
DONE = "done"


class Simulation:
    def __init__(self, warehouse, algorithm, heuristic, order):
        # The robot works on its own copy, so that picking up a package does not
        # remove it from the map the user drew. To change the map during a run,
        # change sim.warehouse and then call replan().
        self.warehouse = warehouse.copy()
        self.algorithm = algorithm
        self.heuristic = heuristic
        self.order = order

        self.position = self.warehouse.base
        self.trail = [self.position]   # every cell driven so far, for drawing
        self.collected = []        # in the order they were picked up
        self.travelled_cost = 0
        self.replans = 0
        self.explored_count = 0    # adds up over every plan made
        self.time_ms = 0
        self.make_plan()

    @property
    def remaining(self):
        """Packages still on the floor. A collected one is taken off the map."""
        return self.warehouse.packages

    @property
    def leg(self):
        return self.plan.legs[self.leg_index]

    @property
    def route(self):
        """The cells still ahead of the robot."""
        if self.status != MOVING:
            return []
        return self.plan.route[self.steps_taken + 1:]

    def make_plan(self):
        """Plan from where the robot is now, for the packages that are left."""
        self.pick_up_package()
        self.plan = plan_mission(self.warehouse, self.position, self.remaining,
                                 self.algorithm, self.heuristic, self.order)
        self.explored_count += self.plan.explored_count
        self.time_ms += self.plan.time_ms
        self.steps_taken = 0       # steps along the current plan
        self.leg_index = 0
        self.steps_into_leg = 0

        if not self.plan.can_return:
            self.status = TRAPPED
        elif not self.plan.legs:
            self.status = DONE
        else:
            self.status = MOVING

    def replan(self):
        """Call this after changing the map. It also frees a trapped robot if it can."""
        if self.status == DONE:
            return
        self.replans += 1
        self.make_plan()

    def switch_algorithm(self, algorithm):
        """Finish the mission with another algorithm, starting from where the robot is."""
        self.algorithm = algorithm
        self.replan()

    def step(self):
        """Move one cell. Returns False if the robot is trapped or done."""
        if self.status == MOVING and self.warehouse.symbol(self.route[0]) == SHELF:
            self.replan()   # a safety net: never drive into a shelf
        if self.status != MOVING:
            return False

        self.position = self.route[0]
        self.trail.append(self.position)
        self.travelled_cost += self.warehouse.cost(self.position)
        self.pick_up_package()

        self.steps_taken += 1
        self.steps_into_leg += 1
        if self.steps_into_leg == len(self.leg.path) - 1:
            self.leg_index += 1
            self.steps_into_leg = 0
        if self.leg_index == len(self.plan.legs):
            self.status = DONE
        return True

    def pick_up_package(self):
        if self.warehouse.symbol(self.position) == PACKAGE:
            self.collected.append(self.position)
            self.warehouse.set_cell(self.position, FLOOR)
