"""The window. It draws the map and passes the user's choices to the other files.

No planning happens here: Simulation decides what the robot does, and this file
shows it, one small piece per timer tick.
"""

import ctypes
import random
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import drawing as art
from compare import MAPS_FOLDER, compare_all
from planner import plan_mission
from search import ALGORITHMS, HEURISTICS, USES_HEURISTIC
from simulation import DONE, TRAPPED, Simulation
from warehouse import BASE, FLOOR, PACKAGE, SHELF, SLOW, Warehouse, random_warehouse

FIRST_MAP = MAPS_FOLDER / "2_supermarket.txt"
DESIGN_WIDTH, DESIGN_HEIGHT = 1240, 620   # before scaling to the screen

# key to press, symbol, name, picture
TOOLS = [
    ("1", SHELF, "Shelf", art.draw_shelf),
    ("2", SLOW, "Slow zone", art.draw_slow),
    ("3", PACKAGE, "Package", art.draw_package),
    ("4", BASE, "Base", art.draw_base),
    ("5", FLOOR, "Erase", art.draw_floor),
]
DRAG_TOOLS = {SHELF, SLOW, FLOOR}   # packages and the base go down one click at a time

# What each algorithm takes off the frontier first. All four solve the same mission.
RULES = {
    "BFS": "fewest steps, ignores cost",
    "UCS": "lowest cost so far",
    "Greedy": "closest-looking to the goal",
    "A*": "cost so far + estimate",
}
NO_NUMBER = "–"   # shown when there is no up-to-date result

ORDER_NAMES = {"Best order": "best", "Nearest first": "nearest"}

# What the animation is showing at the moment.
SEARCHING = "searching"
DRIVING = "driving"


class App:
    def __init__(self, root):
        self.root = root
        self.scale = choose_scale(root)
        self.warehouse = Warehouse.load(FIRST_MAP)
        self.sim = None            # a Simulation once Run has been pressed
        self.playing = False
        self.map_changed = False   # drawn on during a run, so the robot must replan
        self.timer = None
        self.algorithm = "A*"
        self.card_plans = {}       # algorithm: MissionPlan, empty when out of date
        self.preview = None        # the plan highlighted on the map when no run is on
        self.compare_window = None
        self.note = ""             # why the robot replanned, for the status line
        self.clear_animation()

        root.title("Warehouse Robot Planner")
        self.icon = make_icon(root)   # tkinter needs us to keep hold of it
        root.iconphoto(True, self.icon)
        root.configure(bg=art.BACKGROUND)
        self.set_styles()
        self.build_header()
        self.build_left_panel()
        self.build_right_panel()
        self.build_middle()
        for key, symbol, _, _ in TOOLS:
            root.bind(key, lambda event, s=symbol: self.choose_tool(s))
        self.choose_tool(SHELF)
        self.show_heuristic_state()
        self.go_to_start("Ready. Press Run mission, or draw on the map first.")

    # ---- small helpers for building the window ----

    def px(self, size):
        """Turn a design size into pixels on this screen."""
        return round(size * self.scale)

    def font(self, size, weight="normal"):
        # A negative size means pixels, so text and cells scale together.
        return (art.FONT, -self.px(size), weight)

    def label(self, parent, text="", size=14, weight="normal", colour=art.INK, **options):
        return tk.Label(parent, text=text, font=self.font(size, weight), fg=colour,
                        bg=parent["bg"], anchor="w", bd=0, padx=0, **options)

    def button(self, parent, text, command, main=False):
        colour = art.ROBOT_GREEN if main else "#E3EAF1"
        text_colour = "white" if main else art.INK
        return tk.Button(parent, text=text, command=command, relief="flat", bd=0,
                         bg=colour, fg=text_colour, cursor="hand2",
                         activebackground="#0D6447" if main else "#CBD7E3",
                         activeforeground=text_colour, disabledforeground="#94A1AE",
                         font=self.font(16 if main else 14, "bold" if main else "normal"),
                         padx=self.px(12), pady=self.px(6 if main else 4))

    def panel(self, width, side):
        """A white column of a fixed width."""
        outer = tk.Frame(self.root, bg=art.PANEL, width=self.px(width),
                         highlightbackground=art.LINE, highlightthickness=1)
        outer.pack(side=side, fill="y", padx=self.px(14), pady=self.px(14))
        outer.pack_propagate(False)
        inner = tk.Frame(outer, bg=art.PANEL)
        inner.pack(fill="both", expand=True, padx=self.px(14), pady=self.px(10))
        return inner

    def set_styles(self):
        """ttk's 'clam' theme lets us choose the colours. The Windows one does not."""
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=art.PANEL, background="#E3EAF1",
                        foreground=art.INK, bordercolor=art.LINE, lightcolor=art.PANEL,
                        darkcolor=art.PANEL, arrowcolor=art.INK, padding=self.px(4),
                        arrowsize=self.px(13))
        style.map("TCombobox",
                  fieldbackground=[("disabled", "#EEF2F6"), ("readonly", art.PANEL)],
                  foreground=[("disabled", "#94A1AE"), ("readonly", art.INK)],
                  selectbackground=[("readonly", art.PANEL)],
                  selectforeground=[("readonly", art.INK)],
                  bordercolor=[("focus", art.RACK_BLUE)])
        style.configure("Horizontal.TScale", background=art.RACK_BLUE, troughcolor="#DCE4EC",
                        bordercolor=art.LINE, lightcolor=art.RACK_BLUE,
                        darkcolor=art.RACK_BLUE)
        self.root.option_add("*TCombobox*Listbox.font", self.font(14))
        self.root.option_add("*TCombobox*Listbox.foreground", art.INK)
        self.root.option_add("*TCombobox*Listbox.selectBackground", art.RACK_BLUE)

    # ---- building the window ----

    def build_header(self):
        header = tk.Frame(self.root, bg=art.RACK_BLUE)
        header.pack(fill="x")
        # The orange line under the blue header repeats the look of the shelves.
        tk.Frame(self.root, bg=art.BEAM_ORANGE, height=self.px(4)).pack(fill="x")

        self.label(header, "Warehouse Robot Planner", 24, "bold", "white").pack(
            side="left", padx=(self.px(16), self.px(14)), pady=self.px(10))
        self.label(header, "BFS, UCS, Greedy and A* search", 15, colour="#D4E3F3").pack(
            side="left", pady=(self.px(6), 0))

        actions = [("Save map", self.save_map), ("Load map", self.load_map),
                   ("Random map", self.random_map), ("Clear map", self.clear_map)]
        for number, (text, command) in enumerate(actions):
            self.button(header, text, command).pack(
                side="right", padx=(0, self.px(14 if number == 0 else 8)))

    def build_left_panel(self):
        panel = self.panel(204, "left")
        self.label(panel, "Draw on the map", 16, "bold").pack(fill="x", pady=(0, self.px(4)))
        self.tool_rows = {}
        for key, symbol, name, draw in TOOLS:
            self.tool_rows[symbol] = self.build_tool(panel, key, symbol, name, draw)

        self.label(panel, "Plan the mission", 16, "bold").pack(
            fill="x", pady=(self.px(12), self.px(2)))
        self.heuristic = self.build_picker(panel, "Heuristic", list(HEURISTICS), "Manhattan")
        self.order = self.build_picker(panel, "Pickup order", list(ORDER_NAMES), "Best order")
        for picker in (self.heuristic, self.order):
            picker.bind("<<ComboboxSelected>>", lambda event: self.plan_changed(), add="+")

        self.label(panel, "Speed", 13, colour=art.MUTED).pack(fill="x", pady=(self.px(6), 0))
        self.speed = ttk.Scale(panel, from_=1, to=10, value=6)
        self.speed.pack(fill="x")

        self.button(panel, "Reset robot", self.reset).pack(side="bottom", fill="x")
        self.run_button = self.button(panel, "Run mission", self.run_or_pause, main=True)
        self.run_button.pack(side="bottom", fill="x", pady=self.px(8))

    def build_tool(self, panel, key, symbol, name, draw):
        row = tk.Frame(panel, bg=art.PANEL, cursor="hand2", highlightthickness=2,
                       highlightbackground=art.PANEL)
        row.pack(fill="x")
        size = self.px(20)
        icon = tk.Canvas(row, width=size + 1, height=size + 1, bg=art.PANEL,
                         highlightthickness=0)
        draw(icon, 0, 0, size)
        icon.pack(side="left", padx=self.px(6), pady=self.px(2))
        text = self.label(row, name)
        text.pack(side="left")
        shortcut = self.label(row, key, 12, colour=art.MUTED)
        shortcut.pack(side="right", padx=self.px(6))
        for widget in (row, icon, text, shortcut):
            widget.bind("<Button-1>", lambda event: self.choose_tool(symbol))
        return row

    def build_picker(self, panel, name, choices, first):
        self.label(panel, name, 13, colour=art.MUTED).pack(fill="x", pady=(self.px(3), 0))
        picker = ttk.Combobox(panel, values=choices, state="readonly", font=self.font(14))
        picker.set(first)
        picker.pack(fill="x")
        # Without this the chosen text stays highlighted after picking.
        picker.bind("<<ComboboxSelected>>", lambda event: self.root.focus_set())
        return picker

    def build_right_panel(self):
        panel = self.panel(352, "right")
        self.label(panel, "Algorithms", 16, "bold").pack(fill="x")
        self.label(panel, "Each one plans the same full mission from base.", 13,
                   colour=art.MUTED).pack(fill="x", pady=(self.px(2), self.px(6)))
        self.cards = {}
        for name in ALGORITHMS:
            card = tk.Canvas(panel, width=self.px(322), height=self.px(60),
                             bg=art.PANEL, highlightthickness=0, cursor="hand2")
            card.pack(pady=(0, self.px(6)))
            card.bind("<Button-1>", lambda event, n=name: self.choose_algorithm(n))
            self.cards[name] = card

        self.label(panel, "This mission", 16, "bold").pack(
            fill="x", pady=(self.px(8), self.px(2)))
        table = tk.Frame(panel, bg=art.PANEL)
        table.pack(fill="x")
        table.columnconfigure(1, weight=1)
        self.results = {}
        names = ["Packages collected", "Cost driven", "Cells explored",
                 "Search time", "Replans"]
        for row, name in enumerate(names):
            self.label(table, name, 14, colour=art.MUTED).grid(
                row=row, column=0, sticky="w", pady=self.px(1))
            value = self.label(table, "", 15, "bold")
            value.grid(row=row, column=1, sticky="e")
            self.results[name] = value
        self.button(panel, "Compare all", self.compare).pack(side="bottom", fill="x")

    def build_middle(self):
        middle = tk.Frame(self.root, bg=art.BACKGROUND)
        middle.pack(fill="both", expand=True, pady=self.px(14))
        self.status = self.label(middle, "", 15, "bold")
        self.status.pack(fill="x", pady=(0, self.px(8)))
        self.build_legend(middle).pack(side="bottom", pady=(self.px(8), 0))
        self.canvas = tk.Canvas(middle, bg=art.BACKGROUND, highlightthickness=0,
                                width=100, height=100, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.draw_everything())
        self.canvas.bind("<Button-1>", self.start_drawing)
        self.canvas.bind("<B1-Motion>", self.keep_drawing)
        self.canvas.bind("<ButtonRelease-1>", lambda event: self.stop_drawing())

    def build_legend(self, parent):
        legend = tk.Frame(parent, bg=art.BACKGROUND)
        size = self.px(18)

        def driven(canvas, x, y, size):
            art.draw_route(canvas, [(x + 2, y + size / 2), (x + size - 2, y + size / 2)],
                           size * 1.3)

        entries = [("Shelf", art.draw_shelf), ("Slow, cost 5", art.draw_slow),
                   ("Package", art.draw_package), ("Base", art.draw_base),
                   ("Robot", art.draw_robot), ("Explored", art.draw_explored),
                   ("Route ahead", art.draw_step_ahead), ("Driven", driven)]
        for name, draw in entries:
            icon = tk.Canvas(legend, width=size + 1, height=size + 1,
                             bg=art.BACKGROUND, highlightthickness=0)
            draw(icon, 0, 0, size)
            icon.pack(side="left", padx=(self.px(10), self.px(4)))
            self.label(legend, name, 12).pack(side="left")
        return legend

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
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        w = self.warehouse
        self.size = max(4, min((width - 2) // w.cols, (height - 2) // w.rows))
        self.left = (width - self.size * w.cols) // 2
        self.top = (height - self.size * w.rows) // 2

        self.canvas.delete("all")
        pictures = {SHELF: art.draw_shelf, SLOW: art.draw_slow}
        for row in range(w.rows):
            for col in range(w.cols):
                draw = pictures.get(w.symbol((row, col)), art.draw_floor)
                draw(self.canvas, *self.cell_corner((row, col)), self.size)
        self.draw_run()

    def draw_run(self):
        """Redraw everything that moves. Later drawings lie on top of earlier ones."""
        self.canvas.delete("run")
        style = {"size": self.size, "tags": "run"}
        for cell in self.explored:
            art.draw_explored(self.canvas, *self.cell_corner(cell),
                              newest=cell in self.newest, **style)

        art.draw_base(self.canvas, *self.cell_corner(self.warehouse.base), **style)
        world = self.sim.warehouse if self.sim else self.warehouse
        collected = self.sim.collected if self.sim else []
        plan = self.sim.plan if self.sim else self.preview
        planned = plan.pickup_order if plan else []
        for cell in world.packages:
            number = None
            if cell in planned:
                # Packages this plan has already collected are in both lists.
                still_planned = [c for c in planned if c in world.packages]
                number = len(collected) + still_planned.index(cell) + 1
            art.draw_package(self.canvas, *self.cell_corner(cell), number=number, **style)

        if self.sim:
            ahead = self.sim.route if self.phase == DRIVING else []
        else:
            ahead = self.preview.route if self.preview else []
        for cell in set(ahead) - set(world.packages) - {world.base}:
            art.draw_step_ahead(self.canvas, *self.cell_corner(cell), **style)

        if self.sim:
            art.draw_route(self.canvas, [self.cell_middle(c) for c in self.sim.trail], **style)
            for number, cell in enumerate(collected, start=1):
                if cell not in world.packages and cell != world.base:
                    art.draw_collected(self.canvas, *self.cell_corner(cell),
                                       number=number, **style)

        robot = self.sim.position if self.sim else self.warehouse.base
        art.draw_robot(self.canvas, *self.cell_corner(robot), **style)

    # ---- drawing on the map ----

    def choose_tool(self, symbol):
        self.tool = symbol
        for other, row in self.tool_rows.items():
            chosen = other == symbol
            colour = "#E4EEF8" if chosen else art.PANEL
            row.configure(bg=colour,
                          highlightbackground=art.RACK_BLUE if chosen else art.PANEL)
            for child in row.winfo_children():
                child.configure(bg=colour)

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

    def change_cell(self, cell, symbol):
        # After a finished run, drawing starts a fresh mission.
        if self.sim and self.sim.status == DONE:
            self.go_to_start("Map changed. Press Run mission to plan again.")
        if self.sim and cell == self.sim.position:
            self.say("The robot is standing on that cell. Pick another one.")
            return

        # During a run there are two maps: the user's, and the robot's own copy.
        maps = [self.warehouse] + ([self.sim.warehouse] if self.sim else [])
        before = [m.to_text() for m in maps]
        try:
            for m in maps:
                m.set_cell(cell, symbol)
        except ValueError as problem:
            self.say(str(problem))
            return
        if before == [m.to_text() for m in maps]:
            return

        self.forget_plans()
        if self.sim:
            # Replanning waits for the next tick, so that dragging a long wall
            # causes one replan and not one for every cell.
            self.map_changed = True
            if symbol == SHELF:
                self.explored.pop(cell, None)   # do not paint the search over it
            if not self.playing:
                self.say("Map changed. Press Resume and the robot will replan.")
        else:
            self.say("Map changed. Click an algorithm to see its route, or press Run mission.")
            self.show_results()
        self.draw_everything()

    def stop_drawing(self):
        """The mouse was let go, so the map is final for now: plan again for the cards."""
        if not self.card_plans and not self.sim:
            self.update_cards()

    # ---- the algorithm cards ----

    def forget_plans(self):
        """The map changed. Remove every number and highlight that came from the old one."""
        self.card_plans = {}
        self.clear_preview()
        self.close_comparison()
        self.draw_cards()

    def clear_preview(self):
        if self.preview:
            self.preview = None
            self.clear_animation()

    def update_cards(self):
        """Plan the full mission from base with each of the four algorithms."""
        w = self.warehouse
        self.card_plans = {
            name: plan_mission(w, w.base, w.packages, name, self.heuristic.get(),
                               ORDER_NAMES[self.order.get()])
            for name in ALGORITHMS}
        self.draw_cards()

    def card_numbers(self, name):
        """The route cost and cells explored to show on a card, as text."""
        plan = self.card_plans.get(name)
        if plan is None or not plan.legs:
            return NO_NUMBER, NO_NUMBER
        return str(plan.cost), str(plan.explored_count)

    def choose_algorithm(self, name):
        """A card was clicked."""
        running = self.sim and self.sim.status != DONE
        if running and name == self.algorithm:
            return
        self.algorithm = name
        if running:
            self.switch_during_run(name)
        else:
            self.go_to_start("")
            self.show_preview()
        self.show_heuristic_state()
        self.draw_cards()

    def switch_during_run(self, name):
        self.map_changed = False   # this replan takes any map change into account too
        self.clear_animation()     # from here on, show the new algorithm's work only
        self.sim.switch_algorithm(name)
        self.note = f"Switched to {name}, replanned from here. "
        self.say(self.note + ("" if self.playing else "Press Resume to continue."))
        self.show_results()
        self.draw_everything()

    def show_preview(self):
        """Highlight the chosen algorithm's explored cells and route on the map."""
        self.preview = self.card_plans[self.algorithm]
        for leg in self.preview.legs:
            self.explored.update(dict.fromkeys(leg.explored))
        if not self.preview.can_return:
            self.say("The base is walled in, so there is no route to plan.")
        elif not self.preview.legs:
            self.say("There is no package to reach. Add one to see a route.")
        else:
            self.say(f"{self.algorithm}: the cells it explores and the route it chooses.")
        self.draw_run()

    def plan_changed(self):
        """Another heuristic or pickup order was picked, so the old numbers are wrong."""
        had_preview = self.preview is not None
        self.go_to_start("Ready. Press Run mission to start.")
        if had_preview:
            self.show_preview()

    def draw_cards(self):
        for name, card in self.cards.items():
            self.draw_card(card, name)

    def draw_card(self, card, name):
        card.delete("all")
        chosen = name == self.algorithm
        width, height = int(card["width"]), int(card["height"])
        # Selected is shown three ways: a thick border, a tint and the word itself.
        border = self.px(3) if chosen else 1
        card.create_rectangle(border / 2, border / 2, width - border / 2 - 1,
                              height - border / 2 - 1, width=border,
                              fill="#E4EEF8" if chosen else art.PANEL,
                              outline=art.RACK_BLUE if chosen else art.LINE)

        def write(x, y, text, size, weight="normal", colour=art.INK, anchor="w"):
            return card.create_text(self.px(x), self.px(y), text=text, fill=colour,
                                    anchor=anchor, font=self.font(size, weight))

        title = write(14, 20, name, 18, "bold")
        if chosen:
            right_edge = card.bbox(title)[2]
            card.create_text(right_edge + self.px(8), self.px(21), text="Selected",
                             anchor="w", fill=art.RACK_BLUE, font=self.font(13, "bold"))
        write(14, 43, RULES[name], 13, colour=art.MUTED)
        cost, explored = self.card_numbers(name)
        for x, number, caption in [(240, cost, "cost"), (290, explored, "explored")]:
            write(x, 20, number, 18, "bold", anchor="center")
            write(x, 43, caption, 12, colour=art.MUTED, anchor="center")

    # ---- running a mission ----

    def clear_animation(self):
        self.phase = SEARCHING
        self.reveal_index = 0    # how much of this leg's search is on screen
        self.explored = {}       # cells on screen (a dict keeps their order)
        self.newest = set()

    def go_to_start(self, message):
        """Forget any run. The robot is back at base and the map stays as it is."""
        self.pause()
        self.sim = None
        self.map_changed = False
        self.preview = None
        self.note = ""
        self.close_comparison()
        self.clear_animation()
        self.set_run_button("Run mission")
        self.set_pickers_enabled(True)
        self.say(message)
        self.show_results()
        self.update_cards()
        self.draw_everything()

    def reset(self):
        self.go_to_start("Robot back at base. Press Run mission to start.")

    def run_or_pause(self):
        if self.playing:
            self.pause()
            self.set_run_button("Resume")
            self.say("Paused. You can draw on the map and then press Resume.")
            return
        if self.sim is None or self.sim.status == DONE:
            if not self.warehouse.packages:
                self.go_to_start("There is nothing to collect. Add a package first.")
                return
            self.go_to_start("")
            self.sim = Simulation(self.warehouse, self.algorithm,
                                  self.heuristic.get(), ORDER_NAMES[self.order.get()])
            self.set_pickers_enabled(False)
        self.playing = True
        self.set_run_button("Pause")
        self.tick()

    def pause(self):
        self.playing = False
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None

    def tick(self):
        """One small piece of animation, and then ask for the next one."""
        if self.map_changed:
            self.replan()
        if self.sim.status == DONE:
            self.finish()
            return
        if self.sim.status == TRAPPED:
            self.say("Trapped: no way back to base. Erase a shelf to free the robot.")
        elif self.phase == SEARCHING:
            self.reveal_search()
        else:
            self.drive()
        self.show_results()
        self.draw_run()
        self.timer = self.root.after(self.delay(), self.tick)

    def delay(self):
        """Milliseconds between ticks: 280 at speed 1, 20 at speed 10."""
        return round(309 - 29 * float(self.speed.get()))

    def replan(self):
        self.map_changed = False
        self.note = "Map changed, replanned. "
        self.sim.replan()
        self.phase = SEARCHING
        self.reveal_index = 0
        self.draw_everything()

    def reveal_search(self):
        """Show the next few cells that the search explored on this leg."""
        explored = self.sim.leg.explored
        group = max(1, len(explored) // 20)   # so that any leg takes about 20 ticks
        cells = explored[self.reveal_index:self.reveal_index + group]
        self.reveal_index += group
        self.explored.update(dict.fromkeys(cells))
        self.newest = set(cells)

        self.say(f"{self.note}Searching for a way to {self.leg_target()}.")
        if self.reveal_index >= len(explored):
            self.phase = DRIVING
            self.newest = set()

    def drive(self):
        self.say(f"{self.note}Driving to {self.leg_target()}.")
        leg_before = self.sim.leg_index
        self.sim.step()
        if self.sim.status != DONE and self.sim.leg_index != leg_before:
            self.phase = SEARCHING
            self.reveal_index = 0
            self.note = ""

    def leg_target(self):
        target = self.sim.leg.path[-1]
        if target == self.sim.warehouse.base:
            return "the base"
        # Packages passed on the way there are collected before it.
        waiting = [c for c in self.sim.plan.pickup_order if c in self.sim.remaining]
        return f"package {len(self.sim.collected) + waiting.index(target) + 1}"

    def finish(self):
        self.playing = False
        self.timer = None
        self.phase = DRIVING
        self.newest = set()
        self.set_run_button("Run mission")
        self.set_pickers_enabled(True)
        message = f"Mission complete. The route cost {self.sim.travelled_cost}."
        missed = len(self.sim.remaining)
        if missed and not self.sim.collected:
            message = "Nothing collected. Shelves block the way to every package."
        elif missed:
            message += f" Could not reach {missed} package{'s' if missed > 1 else ''}."
        if not self.card_plans:
            self.update_cards()   # the map was changed during the run
        self.say(message)
        self.show_results()
        self.draw_run()

    # ---- results ----

    def show_results(self):
        values = dict.fromkeys(self.results, NO_NUMBER)
        values["Packages collected"] = f"0 of {len(self.warehouse.packages)}"
        if self.sim:
            sim = self.sim
            done = len(sim.collected)
            values["Packages collected"] = f"{done} of {done + len(sim.remaining)}"
            values["Cost driven"] = str(sim.travelled_cost)
            values["Cells explored"] = str(sim.explored_count)
            values["Search time"] = f"{sim.time_ms:.1f} ms"
            values["Replans"] = str(sim.replans)
        for name, value in values.items():
            self.results[name].configure(text=value)

    def compare(self):
        """Open a table of all five settings on the map as it is now."""
        self.close_comparison()
        plans = compare_all(self.warehouse, ORDER_NAMES[self.order.get()])

        window = tk.Toplevel(self.root, bg=art.PANEL)
        window.title("Compare all")
        window.resizable(False, False)
        window.transient(self.root)   # stays in front of the main window
        window.geometry(f"+{self.root.winfo_rootx() + self.px(300)}"
                        f"+{self.root.winfo_rooty() + self.px(150)}")
        window.protocol("WM_DELETE_WINDOW", self.close_comparison)
        self.compare_window = window

        self.label(window, "The same mission, planned five ways", 20, "bold").pack(
            fill="x", padx=self.px(24), pady=(self.px(20), self.px(8)))
        chart = tk.Canvas(window, bg=art.PANEL, highlightthickness=0,
                          width=self.px(560), height=self.px(236))
        chart.pack(padx=self.px(24))
        self.draw_comparison(chart, plans)
        self.button(window, "Close", self.close_comparison).pack(
            anchor="e", padx=self.px(24), pady=(self.px(4), self.px(20)))

    def close_comparison(self):
        if self.compare_window:
            self.compare_window.destroy()
            self.compare_window = None

    def draw_comparison(self, chart, plans):
        """The table, with a bar for the number of cells explored."""
        def write(x, y, text, anchor="w", colour=art.INK, weight="normal", size=15):
            chart.create_text(self.px(x), self.px(y), text=text, anchor=anchor,
                              fill=colour, font=self.font(size, weight))

        for x, text, anchor in [(0, "Algorithm", "w"), (210, "Route cost", "e"),
                                (250, "Cells explored", "w"), (558, "Search time", "e")]:
            write(x, 14, text, anchor, art.MUTED, size=14)

        lowest_cost = min(plan.cost for _, plan in plans)
        most_explored = max(plan.explored_count for _, plan in plans) or 1
        for number, (label, plan) in enumerate(plans):
            y = 46 + number * 34
            chart.create_line(0, self.px(y - 17), self.px(560), self.px(y - 17), fill=art.LINE)
            cheapest = plan.cost == lowest_cost
            write(0, y, label, weight="bold")
            write(210, y, f"✓ {plan.cost}" if cheapest else plan.cost, "e",
                  art.ROBOT_GREEN if cheapest else art.INK, "bold" if cheapest else "normal")
            bar = max(2, 170 * plan.explored_count / most_explored)
            chart.create_rectangle(self.px(250), self.px(y - 8), self.px(250 + bar),
                                   self.px(y + 8), fill=art.SEARCH_DARK, outline="")
            write(250 + bar + 7, y, plan.explored_count)
            write(558, y, f"{plan.time_ms:.1f} ms", "e")
        write(0, 222, "✓ lowest cost", colour=art.ROBOT_GREEN, size=14)

    # ---- map buttons ----

    def use_map(self, warehouse, message):
        self.warehouse = warehouse
        self.go_to_start(message)

    def random_map(self):
        self.use_map(random_warehouse(16, 22, 5, random.Random()),
                     "New random map. Every package on it can be reached.")

    def clear_map(self):
        empty = [[FLOOR] * self.warehouse.cols for _ in range(self.warehouse.rows)]
        row, col = self.warehouse.base
        empty[row][col] = BASE
        self.use_map(Warehouse(empty), "Empty map. Draw shelves and add a package.")

    def load_map(self):
        path = filedialog.askopenfilename(title="Load map", initialdir=MAPS_FOLDER,
                                          filetypes=[("Map files", "*.txt")])
        if not path:
            return
        try:
            self.use_map(Warehouse.load(path), "Map loaded. Press Run mission to start.")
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
            self.say("Map saved.")
        except OSError as problem:
            messagebox.showerror("The map was not saved", str(problem))

    # ---- keeping the controls up to date ----

    def say(self, message):
        self.status.configure(text=message)

    def set_run_button(self, text):
        self.run_button.configure(text=text)

    def set_pickers_enabled(self, enabled):
        """The choices are fixed while a mission is under way."""
        for picker in (self.heuristic, self.order):
            picker.configure(state="readonly" if enabled else "disabled")
        if enabled:
            self.show_heuristic_state()

    def show_heuristic_state(self):
        """BFS and UCS have no heuristic, so do not offer one."""
        running = self.sim and self.sim.status != DONE
        used = self.algorithm in USES_HEURISTIC and not running
        self.heuristic.configure(state="readonly" if used else "disabled")


def make_icon(root):
    """A small shelf for the title bar, instead of tkinter's feather."""
    icon = tk.PhotoImage(master=root, width=32, height=32)
    icon.put(art.RACK_BLUE, to=(2, 2, 30, 30))
    icon.put(art.BEAM_ORANGE, to=(2, 10, 30, 13))
    icon.put(art.BEAM_ORANGE, to=(2, 20, 30, 23))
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
