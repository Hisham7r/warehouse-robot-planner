"""The warehouse map: a grid of single characters. No searching happens here."""

FLOOR = "."
SHELF = "#"
SLOW = "~"
PACKAGE = "P"
BASE = "R"

# What it costs the robot to ENTER a cell. Shelves are missing on purpose:
# they can never be entered.
ENTRY_COST = {FLOOR: 1, SLOW: 5, PACKAGE: 1, BASE: 1}

SYMBOLS = {FLOOR, SHELF, SLOW, PACKAGE, BASE}

# The planner tries every pickup order. 7 packages means 7! = 5040 orders,
# which is quick. 10 packages would already mean more than 3 million.
MAX_PACKAGES = 7


class Warehouse:
    """A rectangular grid. A cell is written (row, col), counted from the top left."""

    def __init__(self, grid):
        check_grid(grid)
        self.grid = [list(row) for row in grid]
        self.rows = len(self.grid)
        self.cols = len(self.grid[0])

    # ---- text and files ----

    @classmethod
    def from_text(cls, text):
        return cls(text.strip().splitlines())

    def to_text(self):
        return "\n".join("".join(row) for row in self.grid)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as file:
            return cls.from_text(file.read())

    def save(self, path):
        with open(path, "w", encoding="utf-8") as file:
            file.write(self.to_text() + "\n")

    def copy(self):
        return Warehouse(self.grid)

    # ---- questions about the map ----

    def symbol(self, cell):
        row, col = cell
        return self.grid[row][col]

    def cost(self, cell):
        return ENTRY_COST[self.symbol(cell)]

    def contains(self, cell):
        row, col = cell
        return 0 <= row < self.rows and 0 <= col < self.cols

    def neighbours(self, cell):
        """The open cells directly up, right, down and left of this one."""
        row, col = cell
        around = [(row - 1, col), (row, col + 1), (row + 1, col), (row, col - 1)]
        return [c for c in around if self.contains(c) and self.symbol(c) != SHELF]

    def find(self, symbol):
        return [(r, c) for r in range(self.rows) for c in range(self.cols)
                if self.grid[r][c] == symbol]

    @property
    def base(self):
        return self.find(BASE)[0]

    @property
    def packages(self):
        return self.find(PACKAGE)

    # ---- changing the map ----

    def set_cell(self, cell, symbol):
        """Change one cell, or raise ValueError if that would break the map."""
        if symbol not in SYMBOLS:
            raise ValueError(f"Unknown symbol {symbol!r}.")
        if not self.contains(cell):
            raise ValueError("That cell is outside the map.")

        old_symbol = self.symbol(cell)
        if symbol == old_symbol:
            return
        if old_symbol == BASE:
            raise ValueError("The base cannot be overwritten. Place it elsewhere first.")
        if symbol == PACKAGE and len(self.packages) >= MAX_PACKAGES:
            raise ValueError(f"The limit is {MAX_PACKAGES} packages.")

        if symbol == BASE:
            # There is only ever one base, so placing it means moving it.
            old_row, old_col = self.base
            self.grid[old_row][old_col] = FLOOR
        row, col = cell
        self.grid[row][col] = symbol


def check_grid(grid):
    """Raise ValueError, saying what is wrong, if the grid is not a valid map."""
    if not grid or not grid[0]:
        raise ValueError("The map is empty.")
    if any(len(row) != len(grid[0]) for row in grid):
        raise ValueError("Every row of the map must be the same length.")

    cells = [symbol for row in grid for symbol in row]
    unknown = sorted(set(cells) - SYMBOLS)
    if unknown:
        raise ValueError(f"Unknown symbol in the map: {' '.join(unknown)}")
    if cells.count(BASE) != 1:
        raise ValueError(f"The map needs exactly one base (R), but has {cells.count(BASE)}.")
    if cells.count(PACKAGE) > MAX_PACKAGES:
        raise ValueError(f"The limit is {MAX_PACKAGES} packages.")


# ---- random maps ----

def random_warehouse(rows, cols, package_count, rng):
    """Make a random map in which the robot can reach every package.

    rng is a random.Random. Passing it in means a seed gives the same map again.
    """
    if not 0 <= package_count <= MAX_PACKAGES:
        raise ValueError(f"Choose from 0 to {MAX_PACKAGES} packages.")
    if rows * cols < package_count + 1:
        raise ValueError("The map is too small for that many packages.")

    # Fewer shelves on each try. The last try has none, so it always works.
    most_shelves = rows * cols // 18
    for shelf_count in range(most_shelves, -1, -1):
        grid = [[FLOOR] * cols for _ in range(rows)]
        for _ in range(rows * cols // 60):
            draw_block(grid, SLOW, rng.randint(2, 3), rng.randint(2, 4), rng)
        for _ in range(shelf_count):
            length = rng.randint(3, 6)
            height, width = rng.choice([(1, length), (length, 1)])
            draw_block(grid, SHELF, height, width, rng)

        open_cells = [(r, c) for r in range(rows) for c in range(cols)
                      if grid[r][c] != SHELF]
        if not open_cells:
            continue
        base = rng.choice(open_cells)
        # Packages are only placed on cells the base is connected to.
        # That is what guarantees that they can all be reached.
        reachable = connected_cells(grid, base)
        reachable.remove(base)
        if len(reachable) < package_count:
            continue

        grid[base[0]][base[1]] = BASE
        # Sorted because a set has no fixed order, and a seed must repeat exactly.
        for row, col in rng.sample(sorted(reachable), package_count):
            grid[row][col] = PACKAGE
        return Warehouse(grid)


def draw_block(grid, symbol, height, width, rng):
    """Fill a rectangle at a random place, cutting off what falls outside."""
    top = rng.randrange(len(grid))
    left = rng.randrange(len(grid[0]))
    for row in range(top, min(top + height, len(grid))):
        for col in range(left, min(left + width, len(grid[0]))):
            grid[row][col] = symbol


def connected_cells(grid, start):
    """Every cell that can be reached from start without crossing a shelf."""
    reached = {start}
    to_visit = [start]
    while to_visit:
        row, col = to_visit.pop()
        for r, c in [(row - 1, col), (row, col + 1), (row + 1, col), (row, col - 1)]:
            inside = 0 <= r < len(grid) and 0 <= c < len(grid[0])
            if inside and grid[r][c] != SHELF and (r, c) not in reached:
                reached.add((r, c))
                to_visit.append((r, c))
    return reached
