"""The pictures on the map: one function for each thing that can be in a cell.

x, y is the top left corner of the cell and size is its width in pixels. The map, the
legend and the tool buttons all use these, so they always look the same.
"""

import ui_kit as ui


def tile(kit, canvas, x, y, size, fill, border, gap=1, behind=ui.CARD, tags=(), thickness=1):
    """A softly rounded square with a small gap around it."""
    kit.rounded(canvas, x + gap, y + gap, size - 2 * gap, size - 2 * gap,
                max(2, round(size * 0.16)), fill, border, thickness, behind, tags)


def draw_floor(kit, canvas, x, y, size, behind=ui.CARD, tags=()):
    tile(kit, canvas, x, y, size, ui.FLOOR, "#E3EAF2", behind=behind, tags=tags)


def draw_shelf(kit, canvas, x, y, size, behind=ui.CARD, tags=()):
    """A storage rack: two light boards between two posts."""
    tile(kit, canvas, x, y, size, ui.SHELF, ui.SHELF, behind=behind, tags=tags)
    board = max(2, round(size * 0.1))
    left, right = x + round(size * 0.2), x + size - round(size * 0.2)
    for part in (0.32, 0.62):
        top = y + round(size * part)
        canvas.create_rectangle(left, top, right, top + board, width=0,
                                fill=ui.SHELF_LIGHT, tags=tags)


def draw_slow(kit, canvas, x, y, size, behind=ui.CARD, tags=()):
    """Pale amber with diagonal hatching."""
    tile(kit, canvas, x, y, size, ui.SLOW, "#EBCB85", behind=behind, tags=tags)
    low, high = round(size * 0.14), size - round(size * 0.14)
    half = (low + high) // 2
    for x1, y1, x2, y2 in ((low, half, half, low), (low, high, high, low),
                           (half, high, high, half)):
        canvas.create_line(x + x1, y + y1, x + x2, y + y2, fill=ui.SLOW_LINE,
                           width=max(1, round(size * 0.05)), tags=tags)


def draw_explored(kit, canvas, x, y, size, on_slow=False, newest=False, tags=()):
    """A cell the search looked at. On a slow zone it is smaller, so that shows too."""
    tile(kit, canvas, x, y, size, ui.EXPLORED_EDGE if newest else ui.EXPLORED,
         ui.EXPLORED_EDGE, gap=round(size * 0.2) if on_slow else 1,
         behind=ui.SLOW if on_slow else ui.FLOOR, tags=tags)


def draw_package(kit, canvas, x, y, size, number=None, behind=ui.FLOOR, tags=()):
    """A box. The number is its place in the pickup order."""
    tile(kit, canvas, x, y, size, ui.PACKAGE, "#7F3F10", gap=round(size * 0.1),
         behind=behind, tags=tags)
    if number is None:   # a strip of tape
        middle, half = x + size // 2, max(1, round(size * 0.06))
        canvas.create_rectangle(middle - half, y + round(size * 0.14), middle + half,
                                y + size - round(size * 0.14), width=0, fill="#F6D9BC",
                                tags=tags)
    else:
        write_number(kit, canvas, x, y, size, number, ui.WHITE, tags)


def draw_collected(kit, canvas, x, y, size, number, tags=()):
    """Where a package used to be: an empty outline with its pickup number."""
    tile(kit, canvas, x, y, size, ui.CARD, ui.GREEN, gap=round(size * 0.1),
         behind=ui.FLOOR, tags=tags, thickness=max(1, round(size * 0.07)))
    write_number(kit, canvas, x, y, size, number, ui.GREEN, tags)


def write_number(kit, canvas, x, y, size, number, colour, tags):
    canvas.create_text(x + size / 2, y + size / 2, text=str(number), fill=colour,
                       font=(ui.FONT, -max(9, round(size * 0.52)), "bold"), tags=tags)


def draw_base(kit, canvas, x, y, size, behind=ui.CARD, tags=()):
    """A green outline with a house in it."""
    tile(kit, canvas, x, y, size, "#E3F5EB", ui.GREEN, behind=behind, tags=tags,
         thickness=max(2, round(size * 0.08)))
    canvas.create_text(x + size / 2, y + size / 2, text=ui.ICONS["home"], fill=ui.GREEN,
                       font=(ui.ICON_FONT, -round(size * 0.56)), tags=tags)


def draw_robot(kit, canvas, x, y, size, behind=ui.FLOOR, tags=()):
    """A blue robot: antenna, body, and a white screen with two eyes."""
    middle, thin = x + size / 2, max(1, round(size * 0.07))
    canvas.create_line(middle, y + size * 0.08, middle, y + size * 0.3, fill=ui.INK,
                       width=thin, tags=tags)
    left, width = round(size * 0.12), size - 2 * round(size * 0.12)
    top, height = round(size * 0.24), round(size * 0.64)
    kit.rounded(canvas, x + left, y + top, width, height, round(size * 0.18), ui.ROUTE,
                ui.WHITE, 1, behind, tags)
    screen, screen_height = round(size * 0.12), round(size * 0.3)
    canvas.create_rectangle(x + left + screen, y + top + screen, x + left + width - screen,
                            y + top + screen + screen_height, fill=ui.WHITE, width=0, tags=tags)
    eye = max(2, round(size * 0.1))
    eye_top = y + top + screen + (screen_height - eye) // 2
    for eye_left in (x + left + screen + eye, x + left + width - screen - 2 * eye):
        canvas.create_rectangle(eye_left, eye_top, eye_left + eye, eye_top + eye,
                                fill=ui.INK, width=0, tags=tags)


def draw_driven(canvas, points, size, tags=()):
    """The part of the route already driven: a solid line."""
    if len(points) > 1:
        canvas.create_line(points, fill=ui.ROUTE, width=max(2, round(size * 0.15)),
                           capstyle="round", joinstyle="round", tags=tags)


def draw_ahead(canvas, points, size, tags=()):
    """The part of the route still to come: one dash between every two cells."""
    # A set, because a route often uses the same piece of floor twice.
    for (x1, y1), (x2, y2) in {tuple(sorted(pair)) for pair in zip(points, points[1:])}:
        across, down = (x2 - x1) * 0.24, (y2 - y1) * 0.24
        canvas.create_line(x1 + across, y1 + down, x2 - across, y2 - down, fill=ui.ROUTE,
                           width=max(2, round(size * 0.13)), tags=tags)
