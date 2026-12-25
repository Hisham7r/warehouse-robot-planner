"""The window. It draws the map and passes the user's choices to the other files.

No planning happens here: Simulation decides what the robot does, and this file
shows it, one small piece per timer tick.
"""

import ctypes
import random
import time
import tkinter as tk
from tkinter import filedialog, messagebox

import drawing as art
import ui_kit as ui
from compare import MAPS_FOLDER, compare_all
from performance import measure, percent_text
from planner import plan_mission
from search import ALGORITHMS, HEURISTICS, USES_HEURISTIC
from simulation import DONE, TRAPPED, Simulation
from warehouse import BASE, FLOOR, PACKAGE, SHELF, SLOW, Warehouse, random_warehouse

FIRST_MAP = MAPS_FOLDER / "2_supermarket.txt"
DESIGN_WIDTH, DESIGN_HEIGHT = 1240, 640   # before scaling to the screen
GAP = 10                                  # between the cards

# key to press, symbol, name, picture
TOOLS = [
    ("1", SHELF, "Shelf", art.draw_shelf),
    ("2", SLOW, "Slow zone", art.draw_slow),
    ("3", PACKAGE, "Package", art.draw_package),
    ("4", BASE, "Base", art.draw_base),
    ("5", FLOOR, "Erase", art.draw_floor),
]
DRAG_TOOLS = {SHELF, SLOW, FLOOR}   # packages and the base go down one click at a time

CELL_NAMES = {FLOOR: "floor", SHELF: "shelf", SLOW: "slow zone",
              PACKAGE: "package", BASE: "base"}

# What each algorithm takes off the frontier first. All four solve the same mission.
RULES = {
    "BFS": "fewest steps, ignores cost",
    "UCS": "lowest cost so far",
    "Greedy": "closest-looking to the goal",
    "A*": "cost so far + estimate",
}
ORDER_NAMES = {"Best order": "best", "Nearest first": "nearest"}
NO_NUMBER = "–"   # shown when there is no up-to-date result

# What the animation is showing at the moment.
SEARCHING = "searching"
DRIVING = "driving"


class App:
    def __init__(self, root):
        self.root = root
        self.kit = ui.Kit(root, choose_scale(root))
        self.px = self.kit.px
        self.warehouse = Warehouse.load(FIRST_MAP)
        self.algorithm = "A*"
        self.tool = SHELF
        self.sim = None            # a Simulation once a run has started
        self.preview = None        # the plan shown on the map when no run is on
        self.performance = None    # the numbers behind the rings, None if out of date
        self.playing = False
        self.map_changed = False   # drawn on during a run, so the robot must replan
        self.timer = None
        self.compare_window = None
        self.note = ""             # why the robot replanned, for the status line
        self.hovered = None        # the cell under the mouse
        self.clear_animation()

        root.title("Warehouse Robot Planner")
        root.configure(bg=ui.PAGE)
        self.icon = make_icon(root)   # tkinter needs us to keep hold of it
        root.iconphoto(True, self.icon)
        self.build_header()
        body = tk.Frame(root, bg=ui.PAGE)
        body.pack(fill="both", expand=True, padx=self.px(GAP), pady=self.px(GAP))
        self.build_left_panel(body)
        self.build_right_panel(body)
        self.build_map_panel(body)
        self.bind_keys()
        self.use_map(Warehouse.load(FIRST_MAP))

    # ---- building the window ----

    def build_header(self):
        header = tk.Canvas(self.root, height=self.px(48), bg=ui.CARD, highlightthickness=0)
        header.pack(fill="x")
        tk.Frame(self.root, bg=ui.BORDER, height=1).pack(fill="x")
        logo = self.px(30)
        self.kit.rounded(header, self.px(14), self.px(9), logo, logo, self.px(8),
                         ui.TEAL, ui.TEAL)
        header.create_text(self.px(14) + logo / 2, self.px(24), text=ui.ICONS["box"],
                           fill=ui.WHITE, font=self.kit.icon_font(18))
        self.title_end = self.kit.write(header, 54, 24, "Warehouse Robot Planner", 20, "bold")
        self.header = header

        buttons = [("Save map", "save", self.save_map, "accent"),
                   ("Load map", "load", self.load_map, "outline"),
                   ("Random map", "random", self.random_map, "outline"),
                   ("Clear map", "clear", self.clear_map, "outline")]
        from_right = 14
        self.map_buttons = {}
        for text, icon, command, style in buttons:
            width = 132 if text == "Random map" else 114
            button = ui.Button(self.kit, header, text, icon, command, width, 32, style)
            button.place(relx=1, x=-self.px(from_right), y=self.px(8), anchor="ne")
            self.map_buttons[text] = button
            from_right += width + 8

    def build_left_panel(self, body):
        kit = self.kit
        panel = ui.Panel(kit, body, 212)
        panel.pack(side="left", fill="y")

        def place(widget, y, x=14):
            widget.place(x=self.px(x), y=self.px(y))
            return widget

        kit.write(panel, 14, 24, "Draw on the map", 15, "bold")
        self.tool_rows = {}
        for number, (key, symbol, name, draw) in enumerate(TOOLS):
            row = ui.Control(kit, panel, 188, 28, lambda s=symbol: self.choose_tool(s),
                             lambda control, t=TOOLS[number]: self.paint_tool(control, *t))
            self.tool_rows[symbol] = place(row, 40 + number * 29, 12)

        panel.create_line(self.px(14), self.px(196), self.px(198), self.px(196), fill=ui.BORDER)
        kit.write(panel, 14, 216, "Plan the mission", 15, "bold")
        kit.write(panel, 14, 240, "Heuristic", 13, colour=ui.MUTED)
        self.heuristic = place(ui.Dropdown(kit, panel, list(HEURISTICS),
                                           self.go_to_start, 184), 250)
        kit.write(panel, 14, 298, "Pickup order", 13, colour=ui.MUTED)
        self.order = place(ui.Dropdown(kit, panel, list(ORDER_NAMES),
                                       self.go_to_start, 184), 308)
        kit.write(panel, 14, 358, "Speed", 13, colour=ui.MUTED)
        self.left_panel = panel
        self.speed = place(ui.Slider(kit, panel, 2, 30, 12, self.show_speed, 184), 370)
        self.show_speed()
        self.animate = place(ui.Toggle(kit, panel, "Animate search", True, lambda: None,
                                       184, 26, outlined=False), 402)

        def place_low(widget, up, x=14):
            """Measured from the bottom, so that these stay down there."""
            widget.place(x=self.px(x), rely=1, y=-self.px(up), anchor="sw")
            return widget

        self.run_button = place_low(ui.Button(kit, panel, "Run mission", "play",
                                              self.run_or_pause, 138, 42, "solid", 15), 80)
        self.step_button = place_low(ui.Button(kit, panel, "", "step",
                                               self.step_once, 40, 42), 80, 158)
        place_low(ui.Button(kit, panel, "Reset robot", "reset", self.reset, 184, 32), 40)
        hint = tk.Label(panel, text="Space: run or pause.  R: reset.", bg=ui.CARD,
                        fg=ui.MUTED, font=kit.font(12), bd=0, padx=0)
        place_low(hint, 14)

    def paint_tool(self, control, key, symbol, name, draw):
        chosen = symbol == self.tool
        fill = ui.TEAL_TINT if chosen else control.background(ui.CARD, ui.HOVER, ui.PRESSED)
        self.kit.rounded(control, 0, 0, control.width, control.height, self.px(7), fill,
                         ui.TEAL if chosen else fill)
        size = self.px(20)
        draw(self.kit, control, self.px(7), (control.height - size) // 2, size, behind=fill)
        self.kit.write(control, 36, 14, name, 14, "bold" if chosen else "normal")
        self.kit.write(control, 178, 14, key, 12, colour=ui.MUTED, anchor="e")

    def build_right_panel(self, body):
        kit = self.kit
        panel = ui.Panel(kit, body, 308)
        panel.pack(side="right", fill="y")
        self.right_panel = panel
        kit.write(panel, 14, 24, "Algorithms", 15, "bold")
        kit.write(panel, 14, 43, "Each one plans the same full mission from base.", 12,
                  colour=ui.MUTED)
        self.cards = {}
        for number, name in enumerate(ALGORITHMS):
            card = ui.Control(kit, panel, 280, 42, lambda n=name: self.choose_algorithm(n),
                              lambda control, n=name: self.paint_card(control, n))
            card.place(x=self.px(14), y=self.px(56 + number * 47))
            self.cards[name] = card
        panel.create_line(self.px(14), self.px(253), self.px(294), self.px(253), fill=ui.BORDER)

        self.explored_ring = ui.Donut(kit, panel, 92, 13)
        self.explored_ring.place(x=self.px(32), y=self.px(320))
        self.cost_ring = ui.Donut(kit, panel, 92, 13)
        self.cost_ring.place(x=self.px(182), y=self.px(320))
        ui.Button(kit, panel, "Compare all", "chart", self.compare, 124, 26, "quiet", 13).place(
            relx=0.5, rely=1, y=-self.px(6), anchor="s")

    def paint_card(self, control, name):
        """Selected shows in three ways: a thick border, a tint and the word itself."""
        chosen = name == self.algorithm
        fill = ui.TEAL_TINT if chosen else control.background(ui.CARD, ui.HOVER, ui.PRESSED)
        self.kit.rounded(control, 0, 0, control.width, control.height, self.px(8), fill,
                         ui.TEAL if chosen else ui.BORDER, self.px(2) if chosen else 1)
        self.kit.write(control, 12, 13, name, 15, "bold")
        self.kit.write(control, 12, 30, RULES[name], 12, colour=ui.MUTED)
        if chosen:
            self.kit.write(control, 268, 21, "Selected", 13, "bold", ui.TEAL, "e")

    def build_map_panel(self, body):
        kit = self.kit
        panel = ui.Panel(kit, body, 300)
        panel.pack(side="left", fill="both", expand=True, padx=self.px(GAP))
        self.map_panel = panel
        self.coords_toggle = ui.Toggle(kit, panel, "Coords", False, self.draw_everything, 80)
        self.coords_toggle.place(relx=1, x=-self.px(12), y=self.px(9), anchor="ne")
        self.explored_toggle = ui.Toggle(kit, panel, "Explored", True, self.draw_run, 90)
        self.explored_toggle.place(relx=1, x=-self.px(98), y=self.px(9), anchor="ne")

        self.canvas = tk.Canvas(panel, bg=ui.CARD, highlightthickness=0, cursor="crosshair")
        self.canvas.place(x=self.px(12), y=self.px(42), relwidth=1, width=-self.px(24),
                          relheight=1, height=-self.px(42 + 32))
        self.footer = tk.Canvas(panel, bg=ui.CARD, highlightthickness=0, height=self.px(24))
        self.footer.place(x=self.px(12), rely=1, y=-self.px(5), anchor="sw", relwidth=1,
                          width=-self.px(24))
        self.draw_legend()

        self.canvas.bind("<Configure>", lambda event: self.draw_everything())
        self.footer.bind("<Configure>", lambda event: self.show_hover(self.hovered))
        self.canvas.bind("<Button-1>", self.start_drawing)
        self.canvas.bind("<B1-Motion>", self.keep_drawing)
        self.canvas.bind("<ButtonRelease-1>", lambda event: self.stop_drawing())
        self.canvas.bind("<Motion>",
                         lambda event: self.show_hover(self.cell_at(event.x, event.y)))
        self.canvas.bind("<Leave>", lambda event: self.show_hover(None))

    def draw_legend(self):
        """What the tool buttons do not already explain."""
        size, top, middle = self.px(16), self.px(4), self.px(12)

        def line(draw):
            def draw_at(x):
                points = [(x, middle), (x + size, middle), (x + 2 * size, middle)]
                draw(self.footer, points, size * 1.4)
            return draw_at

        entries = [
            ("Explored", 16, lambda x: art.draw_explored(self.kit, self.footer, x, top, size)),
            ("Route ahead", 32, line(art.draw_ahead)),
            ("Driven", 32, line(art.draw_driven)),
            ("Collected", 16, lambda x: art.draw_collected(self.kit, self.footer, x, top,
                                                           size, "1")),
        ]
        x = 2
        for name, width, draw_at in entries:
            draw_at(self.px(x))
            x = self.kit.write(self.footer, x + width + 6, 12, name, 12, colour=ui.MUTED) + 16

    def bind_keys(self):
        self.root.bind("<space>", lambda event: self.run_or_pause())
        for key in ("<r>", "<R>"):
            self.root.bind(key, lambda event: self.reset())
        for key, symbol, _, _ in TOOLS:
            self.root.bind(f"<Key-{key}>", lambda event, s=symbol: self.choose_tool(s))

    # ---- the map on screen ----

    def cell_corner(self, cell):
        row, col = cell
        return self.left + col * self.size, self.top + row * self.size

    def cell_middle(self, cell):
        x, y = self.cell_corner(cell)
        return x + self.size / 2, y + self.size / 2

    def cell_at(self, x, y):
        cell = (int((y - self.top) // self.size), int((x - self.left) // self.size))
        return cell if self.warehouse.contains(cell) else None

    def draw_everything(self):
        """Redraw the parts that only change when the map does, then the rest."""
        w = self.warehouse
        margin = self.px(16)   # room for the row and column numbers
        width = self.canvas.winfo_width() - margin
        height = self.canvas.winfo_height() - margin
        self.size = max(6, min(width // w.cols, height // w.rows))
        self.left = margin + max(0, (width - self.size * w.cols) // 2)
        self.top = margin + max(0, (height - self.size * w.rows) // 2)

        self.canvas.delete("all")
        pictures = {SHELF: art.draw_shelf, SLOW: art.draw_slow}
        for row in range(w.rows):
            for col in range(w.cols):
                draw = pictures.get(w.symbol((row, col)), art.draw_floor)
                draw(self.kit, self.canvas, *self.cell_corner((row, col)), self.size)
        if self.coords_toggle.on:
            self.draw_coords()
        self.draw_run()
        self.show_hover(self.hovered)   # the cell under the mouse may have changed too

    def draw_coords(self):
        def write(x, y, number):
            self.canvas.create_text(x, y, text=str(number), fill=ui.MUTED,
                                    font=self.kit.font(11), tags="coords")

        for row in range(self.warehouse.rows):
            write(self.left - self.px(8), self.cell_middle((row, 0))[1], row)
        for col in range(self.warehouse.cols):
            write(self.cell_middle((0, col))[0], self.top - self.px(8), col)

    def draw_run(self):
        """Redraw everything that moves. Later drawings lie on top of earlier ones."""
        kit, canvas, size = self.kit, self.canvas, self.size
        canvas.delete("run")
        if self.explored_toggle.on:
            for cell in self.explored:
                art.draw_explored(kit, canvas, *self.cell_corner(cell), size,
                                  on_slow=self.warehouse.symbol(cell) == SLOW,
                                  newest=cell in self.newest, tags=("run", "explored"))

        if self.sim:
            ahead = [self.sim.position] + self.sim.route
            driven = self.sim.trail
        else:
            ahead = self.preview.route if self.preview else []
            driven = []
        art.draw_ahead(canvas, [self.cell_middle(c) for c in ahead], size, "run")
        art.draw_driven(canvas, [self.cell_middle(c) for c in driven], size, "run")
        for cell in set(driven):   # a shelf put down behind the robot covers the line
            if self.warehouse.symbol(cell) == SHELF:
                art.draw_shelf(kit, canvas, *self.cell_corner(cell), size,
                               tags=("run", "covering"))
        art.draw_base(kit, canvas, *self.cell_corner(self.warehouse.base), size, tags="run")
        self.draw_packages()
        robot = self.sim.position if self.sim else self.warehouse.base
        art.draw_robot(kit, canvas, *self.cell_corner(robot), size, tags="run")
        self.draw_hover()

    def draw_packages(self):
        world = self.sim.warehouse if self.sim else self.warehouse
        plan = self.sim.plan if self.sim else self.preview
        collected = self.sim.collected if self.sim else []
        # Packages this plan has already collected are not in the world any more.
        planned = [c for c in plan.pickup_order if c in world.packages] if plan else []
        for cell in world.packages:
            number = len(collected) + planned.index(cell) + 1 if cell in planned else None
            art.draw_package(self.kit, self.canvas, *self.cell_corner(cell), self.size,
                             number, tags="run")
        for number, cell in enumerate(collected, start=1):
            if cell not in world.packages and cell != world.base:
                art.draw_collected(self.kit, self.canvas, *self.cell_corner(cell), self.size,
                                   number, tags="run")

    def show_hover(self, cell):
        """Write the cell under the mouse, and its cost, below the map."""
        self.hovered = cell
        self.footer.delete("hover")
        self.footer.create_text(self.footer.winfo_width() - 2, self.px(12), anchor="e",
                                text=self.hover_text(), fill=ui.INK,
                                font=self.kit.font(12), tags="hover")
        self.draw_hover()

    def draw_hover(self):
        self.canvas.delete("hover")
        if self.hovered and self.warehouse.contains(self.hovered):
            x, y = self.cell_corner(self.hovered)
            self.canvas.create_rectangle(x, y, x + self.size - 1, y + self.size - 1,
                                         outline=ui.INK, tags="hover")

    def hover_text(self):
        if self.hovered is None or not self.warehouse.contains(self.hovered):
            return ""
        row, col = self.hovered
        symbol = self.warehouse.symbol(self.hovered)
        cost = "blocked" if symbol == SHELF else f"cost {self.warehouse.cost(self.hovered)}"
        return f"Row {row}, col {col}: {CELL_NAMES[symbol]}, {cost}"

    # ---- drawing on the map ----

    def choose_tool(self, symbol):
        self.tool = symbol
        for row in self.tool_rows.values():
            row.redraw()

    def start_drawing(self, event):
        self.root.focus_set()
        self.last_cell = None
        self.keep_drawing(event, first=True)

    def keep_drawing(self, event, first=False):
        cell = self.cell_at(event.x, event.y)
        if cell is None or cell == self.last_cell:
            return
        self.last_cell = cell
        if first or self.tool in DRAG_TOOLS:
            self.change_cell(cell, self.tool)
        self.show_hover(cell)

    def change_cell(self, cell, symbol):
        # After a finished run, drawing starts a fresh mission.
        if self.sim and self.sim.status == DONE:
            self.go_to_start()
        if self.sim and cell == self.sim.position:
            self.say("Not here", "The robot is standing on that cell.")
            return

        # During a run there are two maps: the user's, and the robot's own copy.
        maps = [self.warehouse] + ([self.sim.warehouse] if self.sim else [])
        before = [m.to_text() for m in maps]
        try:
            for m in maps:
                m.set_cell(cell, symbol)
        except ValueError as problem:
            self.say("Not here", str(problem))
            return
        if before == [m.to_text() for m in maps]:
            return

        # Every number so far belongs to the old map.
        self.close_comparison()
        if self.sim:
            # Replanning waits for the next tick, so that dragging a long wall
            # causes one replan and not one for every cell.
            self.map_changed = True
            if symbol == SHELF:
                self.explored.pop(cell, None)   # do not paint the search over it
            if not self.playing:
                self.say("Paused", "Map changed. Press Resume and the robot will replan.")
        else:
            self.preview = None
            self.clear_animation()
            self.say("Drawing", "Let go of the mouse to plan the new map.")
        self.update_performance()
        self.draw_everything()

    def stop_drawing(self):
        """The mouse was let go, so the map is final for now: plan it again."""
        if self.preview is None and self.sim is None:
            self.show_preview()

    # ---- choosing an algorithm ----

    def choose_algorithm(self, name):
        """A card was clicked."""
        running = self.is_running()
        if running and name == self.algorithm:
            return
        self.algorithm = name
        for card in self.cards.values():
            card.redraw()
        if running:
            self.switch_during_run(name)
        else:
            self.go_to_start()
        self.show_heuristic_note()

    def switch_during_run(self, name):
        self.map_changed = False   # this replan takes any map change into account too
        self.clear_animation()     # from here on, show the new algorithm's work only
        self.sim.switch_algorithm(name)
        self.note = f"Switched to {name}. "
        self.say_next_stop("Searching" if self.playing else "Paused")
        self.update_performance()
        self.draw_everything()

    def show_preview(self):
        """Plan the mission and show its explored cells and route on the map."""
        w = self.warehouse
        self.preview = plan_mission(w, w.base, w.packages, self.algorithm,
                                    self.heuristic.get(), ORDER_NAMES[self.order.get()])
        for leg in self.preview.legs:
            self.explored.update(dict.fromkeys(leg.explored))

        pickups = len(self.preview.pickup_order)
        blocked = len(self.preview.unreachable)
        if not w.packages:
            self.say("Ready", "There are no packages yet. Draw one on the map.")
        else:
            text = f"{self.algorithm} planned {pickups} pickup{'' if pickups == 1 else 's'}."
            if blocked:
                text += f" Shelves block {blocked} package{'' if blocked == 1 else 's'}."
            self.say("Ready", text)
        self.update_performance()
        self.draw_everything()

    # ---- running a mission ----

    def is_running(self):
        """True from Run mission until the robot is done, also while it is paused."""
        return self.sim is not None and self.sim.status != DONE

    def clear_animation(self):
        self.phase = SEARCHING
        self.reveal_index = 0    # how much of this leg's search is on screen
        self.explored = {}       # cells on screen (a dict keeps their order)
        self.newest = set()

    def go_to_start(self):
        """Forget any run, put the robot back at base and plan the mission again."""
        self.pause()
        self.sim = None
        self.map_changed = False
        self.note = ""
        self.close_comparison()
        self.clear_animation()
        self.run_button.set("Run mission", "play")
        self.enable_choices(True)
        self.show_preview()

    def reset(self):
        self.go_to_start()

    def start_run(self):
        """Make a Simulation if none is under way. Returns False if there is no work."""
        if self.is_running():
            return True
        if not self.warehouse.packages:
            self.go_to_start()
            return False
        self.go_to_start()
        self.preview = None
        self.clear_animation()
        self.sim = Simulation(self.warehouse, self.algorithm, self.heuristic.get(),
                              ORDER_NAMES[self.order.get()])
        self.enable_choices(False)
        self.update_performance()
        return True

    def run_or_pause(self):
        if self.playing:
            self.pause()
            self.say_next_stop("Paused")
        elif self.start_run():
            self.playing = True
            self.run_button.set("Pause", "pause")
            self.tick()

    def pause(self):
        self.playing = False
        self.cancel_timer()
        if self.sim:
            self.run_button.set("Resume", "play")

    def cancel_timer(self):
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None

    def step_once(self):
        """The single-step button: move one cell, then wait."""
        self.pause()
        if not self.start_run():
            return
        if self.map_changed:
            self.replan()
        if self.sim.status == TRAPPED:
            self.say_trapped()
        elif self.sim.status != DONE:
            self.show_whole_search()
            self.drive()
            if self.sim.status != DONE:
                self.say_next_stop("Paused")
        self.run_button.set("Resume", "play")
        if self.sim.status == DONE:
            self.finish()
        self.show_progress()
        self.draw_run()

    def tick(self):
        """One small piece of animation, and then ask for the next one."""
        began = time.perf_counter()
        self.cancel_timer()   # there must never be two timers at once
        if self.map_changed:
            self.replan()
        if self.sim.status == DONE:
            self.finish()
            return
        if self.sim.status == TRAPPED:
            self.say_trapped()
        else:
            if self.phase == SEARCHING and not self.animate.on:
                self.show_whole_search()
            if self.phase == SEARCHING:
                self.reveal_search()
            else:
                self.drive()
        self.show_progress()
        self.draw_run()
        # Take off the time this tick took, so that the speed is the one shown.
        spent = (time.perf_counter() - began) * 1000
        self.timer = self.root.after(max(1, round(self.delay() - spent)), self.tick)

    def delay(self):
        """Milliseconds between ticks."""
        return round(1000 / self.speed.value)

    def replan(self):
        self.map_changed = False
        self.note = "Map changed, replanned. "
        self.sim.replan()
        self.phase = SEARCHING
        self.reveal_index = 0
        self.update_performance()
        self.draw_everything()

    def reveal_search(self):
        """Show the next few cells that the search explored on this leg."""
        explored = self.sim.leg.explored
        group = max(1, len(explored) // 12)   # so that any leg takes about 12 ticks
        cells = explored[self.reveal_index:self.reveal_index + group]
        self.reveal_index += group
        self.explored.update(dict.fromkeys(cells))
        self.newest = set(cells)
        self.say_next_stop("Searching")
        if self.reveal_index >= len(explored):
            self.start_driving()

    def show_whole_search(self):
        """Show this leg's search at once, without the animation."""
        self.explored.update(dict.fromkeys(self.sim.leg.explored))
        self.start_driving()

    def start_driving(self):
        self.phase = DRIVING
        self.newest = set()

    def drive(self):
        self.say_next_stop("Driving")
        leg_before = self.sim.leg_index
        self.sim.step()
        if self.sim.status != DONE and self.sim.leg_index != leg_before:
            self.phase = SEARCHING
            self.reveal_index = 0
            self.note = ""

    def finish(self):
        self.playing = False
        self.start_driving()
        self.run_button.set("Run mission", "play")
        self.enable_choices(True)
        blocked = len(self.sim.remaining)
        if blocked and not self.sim.collected:
            self.say("Done", "Nothing collected. Shelves block every package.")
        else:
            text = f"Mission complete. Total cost {self.sim.travelled_cost}."
            if blocked:
                text += f" Shelves block {blocked} package{'' if blocked == 1 else 's'}."
            self.say("Done", text)
        self.update_performance()
        self.draw_run()

    # ---- the status line ----

    def say(self, word, sentence, colour=ui.INK):
        self.status = (word, sentence)
        self.map_panel.delete("status")
        end = self.kit.write(self.map_panel, 16, 22, word, 15, "bold", colour, tags="status")
        self.kit.write(self.map_panel, end + 10, 22, sentence, 13, tags="status")

    def status_text(self):
        return " ".join(self.status)

    def say_trapped(self):
        self.say("Trapped", "No way back to base. Erase a shelf to free the robot.", ui.AMBER)

    def say_next_stop(self, word):
        if self.sim.status == TRAPPED:
            self.say_trapped()
        elif self.sim.status != DONE:
            self.say(word, f"{self.note}Next stop: {self.next_stop()}.")

    def next_stop(self):
        target = self.sim.leg.path[-1]
        if target == self.sim.warehouse.base or target not in self.sim.remaining:
            return "the base"
        # Packages passed on the way there are collected before it.
        waiting = [c for c in self.sim.plan.pickup_order if c in self.sim.remaining]
        return f"package {len(self.sim.collected) + waiting.index(target) + 1}"

    # ---- the performance of the selected algorithm ----

    def update_performance(self):
        """Work out the numbers again. Call this whenever the plan or the map changed."""
        if self.map_changed:
            self.performance = None   # the robot has not replanned yet
        elif self.sim:
            self.performance = measure(self.sim.warehouse, self.sim.plan)
        elif self.preview:
            self.performance = measure(self.warehouse, self.preview)
        else:
            self.performance = None
        self.show_performance()
        self.show_progress()

    def performance_title(self):
        return f"Performance: {self.algorithm}"

    def performance_note(self):
        """Says which plan the numbers belong to."""
        if self.performance is None:
            return "Waiting for a new plan"
        if not self.performance.has_route:
            return "No route back to base"
        if self.sim and self.sim.replans:
            which = "Last" if self.sim.status == DONE else "Current"
            return f"{which} plan only, made at replan {self.sim.replans}"
        return "Full mission from base"

    def show_performance(self):
        p = self.performance
        panel, write = self.right_panel, self.kit.write
        panel.delete("performance")
        style = {"tags": "performance"}
        write(panel, 14, 270, self.performance_title(), 15, "bold", **style)
        write(panel, 14, 288, self.performance_note(), 12, colour=ui.MUTED, **style)
        write(panel, 78, 309, "Cells explored", 13, "bold", anchor="center", **style)
        write(panel, 228, 309, "Route cost", 13, "bold", anchor="center", **style)

        if p is None or not p.has_route:
            self.explored_ring.show([(0, ui.TEAL)], NO_NUMBER)
            self.cost_ring.show([(0, ui.TEAL)], NO_NUMBER)
            return
        self.explored_ring.show([(p.explored, ui.TEAL), (p.not_explored, ui.RING_TRACK)],
                                percent_text(p.explored, p.open_cells))
        self.cost_ring.show([(p.floor_cost, ui.ROUTE), (p.slow_cost, ui.SLOW_LINE)],
                            str(p.route_cost))
        legend = [(14, 428, ui.TEAL, f"{p.explored} of {p.open_cells} open cells"),
                  (14, 445, ui.RING_TRACK, f"{p.not_explored} not explored"),
                  (170, 428, ui.ROUTE, f"{p.floor_cost} on normal floor"),
                  (170, 445, ui.SLOW_LINE, f"{p.slow_cost} in slow zones")]
        for x, y, colour, text in legend:
            self.kit.rounded(panel, self.px(x), self.px(y - 5), self.px(10), self.px(10),
                             self.px(3), colour, colour, **style)
            write(panel, x + 15, y, text, 12, **style)

    def show_progress(self):
        """The small lines under the rings."""
        p, sim = self.performance, self.sim
        checks = search_time = NO_NUMBER
        if p and p.has_route:
            checks = f"{p.checks} over {p.legs} leg{'' if p.legs == 1 else 's'}"
            plan = sim.plan if sim else self.preview
            search_time = f"{plan.time_ms:.1f} ms"
        collected = len(sim.collected) if sim else 0
        total = collected + len(sim.remaining if sim else self.warehouse.packages)
        lines = [("Cell checks", checks), ("Search time", search_time),
                 ("Packages collected", f"{collected} of {total}"),
                 ("Replans", str(sim.replans if sim else 0))]

        self.right_panel.delete("progress")
        for number, (name, value) in enumerate(lines):
            y = 470 + number * 18
            self.kit.write(self.right_panel, 14, y, name, 13, colour=ui.MUTED, tags="progress")
            self.kit.write(self.right_panel, 294, y, value, 13, "bold", anchor="e",
                           tags="progress")

    # ---- comparing all algorithms, in a window of its own ----

    def compare(self):
        """Open a table of all five settings on the map as it is now."""
        self.close_comparison()
        plans = compare_all(self.warehouse, ORDER_NAMES[self.order.get()])

        window = tk.Toplevel(self.root, bg=ui.CARD)
        window.title("Compare all")
        window.resizable(False, False)
        window.transient(self.root)   # stays in front of the main window
        window.geometry(f"+{self.root.winfo_rootx() + self.px(300)}"
                        f"+{self.root.winfo_rooty() + self.px(120)}")
        window.protocol("WM_DELETE_WINDOW", self.close_comparison)
        self.compare_window = window
        chart = tk.Canvas(window, bg=ui.CARD, highlightthickness=0,
                          width=self.px(608), height=self.px(336))
        chart.pack()
        self.draw_comparison(chart, plans)
        ui.Button(self.kit, chart, "Close", "close", self.close_comparison, 100, 32).place(
            x=self.px(484), y=self.px(288))

    def close_comparison(self):
        if self.compare_window:
            self.compare_window.destroy()
            self.compare_window = None

    def draw_comparison(self, chart, plans):
        """The table, with a bar for the number of cell checks."""
        write = self.kit.write
        write(chart, 24, 32, "The same mission, planned five ways", 20, "bold")
        for x, text, anchor in [(24, "Algorithm", "w"), (232, "Route cost", "e"),
                                (272, "Cell checks", "w"), (584, "Search time", "e")]:
            write(chart, x, 70, text, 13, colour=ui.MUTED, anchor=anchor)

        lowest_cost = min(plan.cost for _, plan in plans)
        most_checks = max(plan.explored_count for _, plan in plans) or 1
        for number, (label, plan) in enumerate(plans):
            y = 102 + number * 35
            chart.create_line(self.px(24), self.px(y - 18), self.px(584), self.px(y - 18),
                              fill=ui.BORDER)
            cheapest = plan.cost == lowest_cost
            write(chart, 24, y, label, 15, "bold")
            write(chart, 232, y, f"✓ {plan.cost}" if cheapest else str(plan.cost), 15,
                  "bold" if cheapest else "normal", ui.GREEN if cheapest else ui.INK, "e")
            bar = self.px(max(6, 170 * plan.explored_count / most_checks))
            self.kit.rounded(chart, self.px(272), self.px(y - 7), bar, self.px(14),
                             self.px(3), ui.TEAL, ui.TEAL)
            write(chart, 280 + bar / self.kit.scale, y, str(plan.explored_count), 15)
            write(chart, 584, y, f"{plan.time_ms:.1f} ms", 15, anchor="e")
        write(chart, 24, 304, "✓ lowest cost", 13, colour=ui.GREEN)

    # ---- map buttons ----

    def use_map(self, warehouse):
        self.warehouse = warehouse
        self.show_map_size()
        self.go_to_start()

    def show_map_size(self):
        self.header.delete("size")
        self.kit.write(self.header, self.title_end + 12, 25,
                       f"{self.warehouse.cols}×{self.warehouse.rows}", 14,
                       colour=ui.MUTED, tags="size")

    def random_map(self):
        self.use_map(random_warehouse(16, 22, 5, random.Random()))

    def clear_map(self):
        empty = [[FLOOR] * self.warehouse.cols for _ in range(self.warehouse.rows)]
        row, col = self.warehouse.base
        empty[row][col] = BASE
        self.use_map(Warehouse(empty))

    def load_map(self):
        path = filedialog.askopenfilename(title="Load map", initialdir=MAPS_FOLDER,
                                          filetypes=[("Map files", "*.txt")])
        if not path:
            return
        try:
            self.use_map(Warehouse.load(path))
        except (OSError, ValueError) as problem:
            messagebox.showerror("This map cannot be used", str(problem))

    def save_map(self):
        path = filedialog.asksaveasfilename(title="Save map", initialdir=MAPS_FOLDER,
                                            defaultextension=".txt",
                                            filetypes=[("Map files", "*.txt")])
        if not path:
            return
        try:
            self.warehouse.save(path)
            self.say("Saved", "The map is saved. Load map opens it again.")
        except OSError as problem:
            messagebox.showerror("The map was not saved", str(problem))

    # ---- keeping the controls up to date ----

    def enable_choices(self, enabled):
        """The heuristic and the order are fixed while a mission is under way."""
        self.heuristic.enable(enabled and self.algorithm in USES_HEURISTIC)
        self.order.enable(enabled)
        self.show_heuristic_note()

    def show_heuristic_note(self):
        """BFS and UCS have no heuristic, so say that it is not used."""
        self.left_panel.delete("note")
        if self.algorithm not in USES_HEURISTIC:
            self.kit.write(self.left_panel, 198, 240, f"Unused by {self.algorithm}", 12,
                           colour=ui.MUTED, anchor="e", tags="note")

    def show_speed(self):
        self.left_panel.delete("speed")
        self.kit.write(self.left_panel, 198, 358, f"{self.speed.value} cells/s", 13, "bold",
                       ui.TEAL, "e", tags="speed")


def make_icon(root):
    """A box on a teal square for the title bar, instead of tkinter's feather."""
    icon = tk.PhotoImage(master=root, width=32, height=32)
    icon.put(ui.TEAL, to=(1, 1, 31, 31))
    icon.put(ui.WHITE, to=(8, 8, 24, 24))
    icon.put(ui.TEAL, to=(14, 8, 18, 14))
    return icon


def make_text_sharp():
    """Without this, Windows stretches the window on scaled displays and blurs it."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass   # not Windows, or a version that is too old


def choose_scale(root):
    """Follow the display scaling, but never grow bigger than the screen."""
    display_scale = root.winfo_fpixels("1i") / 96
    return min(display_scale,
               (root.winfo_screenwidth() - 20) / DESIGN_WIDTH,
               (root.winfo_screenheight() - 80) / DESIGN_HEIGHT)   # title and taskbar


def main():
    make_text_sharp()
    root = tk.Tk()
    app = App(root)
    width, height = app.px(DESIGN_WIDTH), app.px(DESIGN_HEIGHT)
    left = (root.winfo_screenwidth() - width) // 2
    root.geometry(f"{width}x{height}+{max(0, left - 8)}+0")
    root.minsize(width, height)
    root.mainloop()


if __name__ == "__main__":
    main()
