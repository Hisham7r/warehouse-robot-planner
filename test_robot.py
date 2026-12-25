"""Tests for the warehouse robot. Run with:  python -m unittest -v"""

import os
import random
import tempfile
import tkinter as tk
import unittest

from app import NO_NUMBER, App
from compare import COMPARED, compare_all, sample_maps
from planner import plan_mission
from search import astar, bfs, euclidean, greedy, manhattan, ucs
from simulation import DONE, MOVING, TRAPPED, Simulation
from warehouse import BASE, FLOOR, PACKAGE, SHELF, SLOW, Warehouse, random_warehouse

# The slow zone is on the straight line from R to P.
# Straight through: 4 steps, cost 5+5+5+1 = 16.  Around: 6 steps, cost 6.
SLOW_SHORTCUT = """
R~~~P
.....
"""


def seeded_maps(count, rows=12, cols=16, packages=4):
    """The same 'random' maps on every run, so a failure can be repeated."""
    return [random_warehouse(rows, cols, packages, random.Random(seed))
            for seed in range(count)]


class RobotTestCase(unittest.TestCase):
    def assert_legal(self, warehouse, result, start, goal):
        """The path joins start to goal, one open cell at a time, at the stated cost."""
        self.assertEqual(result.path[0], start)
        self.assertEqual(result.path[-1], goal)
        for here, there in zip(result.path, result.path[1:]):
            self.assertIn(there, warehouse.neighbours(here))
        self.assertEqual(result.cost, sum(warehouse.cost(c) for c in result.path[1:]))


class WarehouseTests(RobotTestCase):
    def test_reads_base_and_packages_from_text(self):
        w = Warehouse.from_text("R.P\n#~P")
        self.assertEqual((w.rows, w.cols), (2, 3))
        self.assertEqual(w.base, (0, 0))
        self.assertEqual(w.packages, [(0, 2), (1, 2)])

    def test_text_survives_a_round_trip(self):
        text = "R.P\n#~P"
        self.assertEqual(Warehouse.from_text(text).to_text(), text)

    def test_file_survives_a_round_trip(self):
        w = Warehouse.from_text("R.P\n#~P")
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "map.txt")
            w.save(path)
            self.assertEqual(Warehouse.load(path).to_text(), w.to_text())

    def test_only_slow_zones_cost_more(self):
        w = Warehouse.from_text("R.P~")
        self.assertEqual([w.cost((0, c)) for c in range(4)], [1, 1, 1, 5])

    def test_neighbours_skip_shelves_edges_and_diagonals(self):
        w = Warehouse.from_text("R#.\n...\n...")
        self.assertEqual(w.neighbours((0, 0)), [(1, 0)])
        self.assertEqual(sorted(w.neighbours((1, 1))), [(1, 0), (1, 2), (2, 1)])

    def test_bad_maps_are_rejected(self):
        bad_maps = {
            "empty": "",
            "ragged rows": "R..\n..",
            "unknown character": "R.X",
            "no base": "..P",
            "two bases": "R.R",
            "eight packages": "RPPPPPPPP",
        }
        for reason, text in bad_maps.items():
            with self.subTest(reason), self.assertRaises(ValueError):
                Warehouse.from_text(text)

    def test_base_cannot_be_overwritten(self):
        w = Warehouse.from_text("R..")
        for symbol in (SHELF, FLOOR, SLOW, PACKAGE):
            with self.subTest(symbol), self.assertRaises(ValueError):
                w.set_cell((0, 0), symbol)
        self.assertEqual(w.to_text(), "R..")

    def test_placing_the_base_moves_it_and_leaves_floor(self):
        w = Warehouse.from_text("R.P")
        w.set_cell((0, 1), BASE)
        self.assertEqual(w.to_text(), ".RP")
        self.assertEqual(w.base, (0, 1))

    def test_eighth_package_is_refused_but_repainting_one_is_fine(self):
        w = Warehouse.from_text("RPPPPPPP.")
        with self.assertRaises(ValueError):
            w.set_cell((0, 8), PACKAGE)
        w.set_cell((0, 1), PACKAGE)
        self.assertEqual(len(w.packages), 7)

    def test_set_cell_refuses_unknown_symbols_and_cells_off_the_map(self):
        w = Warehouse.from_text("R..")
        with self.assertRaises(ValueError):
            w.set_cell((0, 1), "X")
        with self.assertRaises(ValueError):
            w.set_cell((0, -1), SHELF)

    def test_changing_a_copy_leaves_the_original_alone(self):
        w = Warehouse.from_text("R..")
        w.copy().set_cell((0, 1), SHELF)
        self.assertEqual(w.to_text(), "R..")

    def test_random_maps_always_have_reachable_packages(self):
        sizes = [(12, 16, 4), (15, 24, 7), (3, 3, 7), (1, 8, 7), (2, 2, 3)]
        for rows, cols, count in sizes:
            for seed in range(30):
                w = random_warehouse(rows, cols, count, random.Random(seed))
                self.assertEqual((w.rows, w.cols, len(w.packages)), (rows, cols, count))
                for package in w.packages:
                    self.assertIsNotNone(bfs(w, w.base, package).path)

    def test_random_map_refuses_impossible_requests(self):
        with self.assertRaises(ValueError):
            random_warehouse(10, 10, 8, random.Random(0))
        with self.assertRaises(ValueError):
            random_warehouse(1, 3, 3, random.Random(0))


class SearchTests(RobotTestCase):
    def test_every_algorithm_gives_a_legal_path(self):
        for w in seeded_maps(40):
            for search in (bfs, ucs, greedy, astar):
                for package in w.packages:
                    with self.subTest(search=search.__name__, map=w.to_text()):
                        self.assert_legal(w, search(w, w.base, package), w.base, package)

    def test_explored_has_no_duplicates_and_ends_at_the_goal(self):
        for w in seeded_maps(10):
            for search in (bfs, ucs, greedy, astar):
                result = search(w, w.base, w.packages[0])
                self.assertEqual(len(result.explored), len(set(result.explored)))
                self.assertEqual(result.explored[-1], w.packages[0])

    def test_astar_matches_ucs_cost_and_never_explores_more(self):
        for w in seeded_maps(40):
            for package in w.packages:
                best = ucs(w, w.base, package)
                for heuristic in (manhattan, euclidean):
                    with self.subTest(heuristic=heuristic.__name__, map=w.to_text()):
                        result = astar(w, w.base, package, heuristic)
                        self.assertEqual(result.cost, best.cost)
                        self.assertLessEqual(len(result.explored), len(best.explored))

    def test_heuristics_never_overestimate(self):
        for w in seeded_maps(10):
            for package in w.packages:
                true_cost = ucs(w, w.base, package).cost
                self.assertLessEqual(manhattan(w.base, package), true_cost)
                self.assertLessEqual(euclidean(w.base, package), manhattan(w.base, package))

    def test_bfs_takes_fewest_steps_but_pays_more_on_a_slow_shortcut(self):
        w = Warehouse.from_text(SLOW_SHORTCUT)
        fewest_steps = bfs(w, w.base, (0, 4))
        cheapest = ucs(w, w.base, (0, 4))
        self.assertEqual((len(fewest_steps.path) - 1, fewest_steps.cost), (4, 16))
        self.assertEqual((len(cheapest.path) - 1, cheapest.cost), (6, 6))

    def test_greedy_can_miss_the_cheapest_path(self):
        w = Warehouse.from_text(SLOW_SHORTCUT)
        self.assertGreater(greedy(w, w.base, (0, 4)).cost, astar(w, w.base, (0, 4)).cost)

    def test_no_route(self):
        w = Warehouse.from_text("R.#P")
        for search in (bfs, ucs, greedy, astar):
            result = search(w, w.base, (0, 3))
            self.assertIsNone(result.path)
            self.assertIsNone(result.cost)
            self.assertEqual(set(result.explored), {(0, 0), (0, 1)})

    def test_start_equals_goal(self):
        w = Warehouse.from_text("R.P")
        for search in (bfs, ucs, greedy, astar):
            result = search(w, w.base, w.base)
            self.assertEqual((result.path, result.cost), ([(0, 0)], 0))


class PlannerTests(RobotTestCase):
    CORRIDOR = "P......P.R..P"

    def plan(self, w, algorithm="A*", heuristic="Manhattan", order="best"):
        return plan_mission(w, w.base, w.packages, algorithm, heuristic, order)

    def test_mission_collects_everything_and_ends_at_base(self):
        for w in seeded_maps(20):
            for algorithm in ("BFS", "UCS", "Greedy", "A*"):
                plan = self.plan(w, algorithm)
                self.assertTrue(plan.can_return)
                self.assertEqual(sorted(plan.pickup_order), w.packages)
                self.assertEqual((plan.route[0], plan.route[-1]), (w.base, w.base))
                self.assertEqual(plan.cost, sum(w.cost(c) for c in plan.route[1:]))
                start = w.base
                for leg in plan.legs:
                    self.assert_legal(w, leg, start, leg.path[-1])
                    start = leg.path[-1]

    def test_best_order_beats_nearest_first(self):
        w = Warehouse.from_text(self.CORRIDOR)
        self.assertEqual(self.plan(w, order="best").cost, 24)
        self.assertEqual(self.plan(w, order="nearest").cost, 28)

    def test_best_order_is_never_worse_than_nearest_first(self):
        for w in seeded_maps(20):
            self.assertLessEqual(self.plan(w, order="best").cost,
                                 self.plan(w, order="nearest").cost)

    def test_astar_mission_costs_the_same_as_ucs_mission(self):
        for w in seeded_maps(20):
            best = self.plan(w, "UCS")
            for heuristic in ("Manhattan", "Euclidean"):
                result = self.plan(w, "A*", heuristic)
                self.assertEqual(result.cost, best.cost)
                self.assertLessEqual(result.explored_count, best.explored_count)

    def test_package_passed_on_the_way_is_not_revisited(self):
        # The far package is cheaper to reach (10, along the bottom) than the middle
        # one (11, through slow cells), so nearest first plans the far one first.
        # BFS ignores cost: it goes straight along the top and meets the middle one.
        w = Warehouse.from_text("R~~P~~P\n..###..\n.......")
        middle, far = (0, 3), (0, 6)
        self.assertEqual(self.plan(w, "A*", order="nearest").pickup_order, [far, middle])

        plan = self.plan(w, "BFS", order="nearest")
        self.assertEqual(plan.pickup_order, [middle, far])
        self.assertEqual([leg.path[-1] for leg in plan.legs], [far, w.base])

    def test_unreachable_package_is_reported_and_skipped(self):
        w = Warehouse.from_text("P.R.#P")
        plan = self.plan(w)
        self.assertEqual(plan.unreachable, [(0, 5)])
        self.assertEqual(plan.pickup_order, [(0, 0)])
        self.assertEqual(plan.route[-1], w.base)

    def test_no_legs_when_the_base_is_cut_off(self):
        w = Warehouse.from_text("R#.P")
        plan = plan_mission(w, (0, 2), w.packages, "A*", "Manhattan", "best")
        self.assertFalse(plan.can_return)
        self.assertEqual((plan.legs, plan.route, plan.cost), ([], [], 0))

    def test_no_packages_at_base_means_nothing_to_do(self):
        plan = self.plan(Warehouse.from_text("R.."))
        self.assertTrue(plan.can_return)
        self.assertEqual((plan.legs, plan.cost), ([], 0))

    def test_unknown_order_is_refused(self):
        with self.assertRaises(ValueError):
            self.plan(Warehouse.from_text("R.P"), order="fastest")


class SimulationTests(RobotTestCase):
    def simulate(self, text):
        return Simulation(Warehouse.from_text(text), "A*", "Manhattan", "best")

    def finish(self, sim):
        for _ in range(1000):
            if not sim.step():
                return
        self.fail("The robot never stopped.")

    def test_full_run_matches_the_plan(self):
        for w in seeded_maps(20):
            sim = Simulation(w, "A*", "Manhattan", "best")
            planned_cost, planned_order = sim.plan.cost, sim.plan.pickup_order
            self.finish(sim)
            self.assertEqual(sim.status, DONE)
            self.assertEqual(sim.position, w.base)
            self.assertEqual(sim.travelled_cost, planned_cost)
            self.assertEqual(sim.collected, planned_order)
            self.assertEqual((sim.remaining, sim.replans), ([], 0))

    def test_step_moves_exactly_one_cell(self):
        sim = self.simulate("R.P")
        self.assertEqual(sim.route, [(0, 1), (0, 2), (0, 1), (0, 0)])
        self.assertTrue(sim.step())
        self.assertEqual((sim.position, sim.travelled_cost), ((0, 1), 1))
        self.assertEqual(sim.route, [(0, 2), (0, 1), (0, 0)])
        self.assertEqual(sim.remaining, [(0, 2)])
        sim.step()
        self.assertEqual((sim.remaining, sim.collected), ([], [(0, 2)]))

    def test_trail_lists_every_cell_driven_even_across_a_replan(self):
        sim = self.simulate("R.P")
        self.assertEqual(sim.trail, [(0, 0)])
        sim.step()
        sim.replan()
        self.finish(sim)
        self.assertEqual(sim.trail, [(0, 0), (0, 1), (0, 2), (0, 1), (0, 0)])

    def test_original_map_keeps_its_packages(self):
        w = Warehouse.from_text("R.P")
        self.finish(Simulation(w, "A*", "Manhattan", "best"))
        self.assertEqual(w.to_text(), "R.P")

    def test_replans_around_a_new_shelf(self):
        sim = self.simulate("R...P\n.....")
        sim.step()
        sim.warehouse.set_cell((0, 2), SHELF)
        sim.replan()
        self.assertEqual(sim.position, (0, 1))
        self.assertNotIn((0, 2), sim.route)
        self.finish(sim)
        self.assertEqual((sim.status, sim.replans, sim.remaining), (DONE, 1, []))
        self.assertEqual(sim.travelled_cost, 1 + 5 + 6)

    def test_robot_never_drives_into_a_shelf_even_without_a_replan_call(self):
        sim = self.simulate("R...P\n.....")
        sim.warehouse.set_cell((0, 1), SHELF)
        self.assertTrue(sim.step())
        self.assertEqual((sim.position, sim.replans), ((1, 0), 1))

    def test_replanning_does_not_go_back_for_collected_packages(self):
        sim = self.simulate("RP..P")
        sim.step()
        sim.replan()
        self.assertEqual(sim.plan.pickup_order, [(0, 4)])

    def test_trapped_robot_waits_and_continues_once_freed(self):
        sim = self.simulate("R...P")
        sim.step()
        sim.step()
        sim.warehouse.set_cell((0, 1), SHELF)
        sim.replan()
        self.assertEqual((sim.status, sim.route), (TRAPPED, []))
        self.assertFalse(sim.step())
        self.assertEqual((sim.position, sim.travelled_cost), ((0, 2), 2))

        sim.warehouse.set_cell((0, 1), FLOOR)
        sim.replan()
        self.assertEqual(sim.status, MOVING)
        self.finish(sim)
        self.assertEqual((sim.status, sim.remaining, sim.travelled_cost), (DONE, [], 8))

    def test_package_and_base_can_change_mid_run(self):
        sim = self.simulate("R...P...")
        sim.step()
        sim.warehouse.set_cell((0, 6), PACKAGE)
        sim.warehouse.set_cell((0, 7), BASE)
        sim.replan()
        self.finish(sim)
        self.assertEqual(sim.collected, [(0, 4), (0, 6)])
        self.assertEqual((sim.position, sim.status), ((0, 7), DONE))

    def test_unreachable_package_is_left_behind(self):
        sim = self.simulate("P.R#P")
        self.finish(sim)
        self.assertEqual((sim.status, sim.remaining), (DONE, [(0, 4)]))

    def test_nothing_to_collect_is_done_at_once(self):
        self.assertEqual(self.simulate("R..").status, DONE)

    def test_switching_algorithm_mid_run_replans_from_the_current_cell(self):
        sim = Simulation(Warehouse.from_text("R.~~~P\n......"), "A*", "Manhattan", "best")
        sim.step()
        here = sim.position
        sim.switch_algorithm("BFS")
        self.assertEqual((sim.position, sim.algorithm, sim.replans), (here, "BFS", 1))
        self.assertEqual(sim.plan.cost, plan_mission(sim.warehouse, here, [(0, 5)], "BFS",
                                                     "Manhattan", "best").cost)
        self.finish(sim)
        self.assertEqual((sim.status, sim.remaining), (DONE, []))

    def test_search_effort_adds_up_over_replans(self):
        sim = self.simulate("R...P")
        before = sim.explored_count
        sim.replan()
        self.assertEqual(sim.explored_count, before + sim.plan.explored_count)


class SampleMapTests(RobotTestCase):
    def test_there_are_three_sample_maps(self):
        self.assertEqual(len(sample_maps()), 3)

    def test_comparison_covers_all_five_settings(self):
        w = Warehouse.from_text("R.P")
        self.assertEqual([label for label, plan in compare_all(w, "best")],
                         ["BFS", "UCS", "Greedy", "A* Manhattan", "A* Euclidean"])
        self.assertEqual(len(COMPARED), 5)

    def test_sample_maps_show_the_differences_between_algorithms(self):
        for name, w in sample_maps():
            with self.subTest(name):
                plans = dict(compare_all(w, "best"))
                cheapest = plans["UCS"].cost
                self.assertEqual(plans["UCS"].unreachable, [])
                self.assertEqual(plans["A* Manhattan"].cost, cheapest)
                self.assertEqual(plans["A* Euclidean"].cost, cheapest)
                self.assertGreater(plans["BFS"].cost, cheapest)
                self.assertGreater(plans["Greedy"].cost, cheapest)
                self.assertLess(plans["A* Manhattan"].explored_count,
                                plans["UCS"].explored_count)


class CardTests(RobotTestCase):
    """The algorithm cards, tested on the real window without showing it."""

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("There is no screen to open a window on.")
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.app = App(self.root)
        self.app.use_map(Warehouse.from_text("R~~~P..\n......."), "")

    def expected(self, algorithm, heuristic="Manhattan"):
        w = self.app.warehouse
        return plan_mission(w, w.base, w.packages, algorithm, heuristic, "best")

    def assert_cards_are_right(self, heuristic="Manhattan"):
        for name in ("BFS", "UCS", "Greedy", "A*"):
            plan = self.expected(name, heuristic)
            self.assertEqual(self.app.card_numbers(name),
                             (str(plan.cost), str(plan.explored_count)))

    def test_cards_show_the_numbers_for_the_map(self):
        self.assert_cards_are_right()

    def test_clicking_a_card_highlights_what_that_algorithm_did(self):
        for name in ("BFS", "UCS", "Greedy", "A*"):
            self.app.choose_algorithm(name)
            plan = self.expected(name)
            self.assertEqual(self.app.algorithm, name)
            self.assertEqual(self.app.preview.route, plan.route)
            self.assertEqual(set(self.app.explored),
                             {cell for leg in plan.legs for cell in leg.explored})

    def test_changing_the_map_never_leaves_old_numbers(self):
        self.app.choose_algorithm("BFS")
        self.app.change_cell((1, 2), SHELF)
        # While the mouse is still down: dashes, and no highlight.
        self.assertEqual(self.app.card_numbers("BFS"), (NO_NUMBER, NO_NUMBER))
        self.assertIsNone(self.app.preview)
        self.assertEqual(self.app.explored, {})
        # When the mouse is let go: numbers for the new map.
        self.app.stop_drawing()
        self.assert_cards_are_right()

    def test_changing_the_heuristic_updates_the_cards(self):
        self.app.heuristic.set("Euclidean")
        self.app.heuristic.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assert_cards_are_right("Euclidean")

    def test_map_change_during_a_run_shows_dashes_until_the_run_ends(self):
        self.app.run_or_pause()
        self.app.pause()
        self.app.change_cell((1, 6), SHELF)
        self.app.stop_drawing()
        self.assertEqual(self.app.card_numbers("A*"), (NO_NUMBER, NO_NUMBER))
        self.run_to_the_end()
        self.assert_cards_are_right()

    def test_clicking_a_card_during_a_run_replans_from_the_current_cell(self):
        self.app.run_or_pause()
        while len(self.app.sim.trail) < 3:
            self.app.tick()
        here = self.app.sim.position
        self.app.choose_algorithm("BFS")
        sim = self.app.sim
        self.assertEqual((sim.position, sim.algorithm, sim.replans), (here, "BFS", 1))
        self.assertIn("Switched to BFS", self.app.status["text"])
        self.run_to_the_end()
        self.assertEqual(self.app.sim.remaining, [])

    def test_says_so_when_no_package_can_be_reached(self):
        self.app.use_map(Warehouse.from_text("R.#P"), "")
        self.app.run_or_pause()
        self.assertEqual(self.app.status["text"],
                         "Nothing collected. Shelves block the way to every package.")

    def test_a_new_shelf_is_not_shown_as_explored(self):
        self.app.run_or_pause()
        self.app.pause()
        self.app.explored[(1, 1)] = None
        self.app.change_cell((1, 1), SHELF)
        self.assertNotIn((1, 1), self.app.explored)

    def test_comparison_window_closes_when_the_map_changes(self):
        self.app.compare()
        self.assertIsNotNone(self.app.compare_window)
        self.app.change_cell((1, 2), SHELF)
        self.assertIsNone(self.app.compare_window)

    def run_to_the_end(self):
        self.app.pause()          # stop the timer: the test does the ticking
        self.app.playing = True
        for _ in range(2000):
            if not self.app.playing:
                return
            self.app.tick()
        self.fail("The mission never ended.")


if __name__ == "__main__":
    unittest.main()
