"""Colours and pictures. Every function draws one thing in a square cell.

x, y is the top left corner and size is the width of the cell. The map, the
legend and the tool buttons all use these, so they always look the same.
"""

INK = "#17263A"
MUTED = "#5B6B7D"
PANEL = "#FFFFFF"
BACKGROUND = "#E9EEF3"
LINE = "#D3DBE4"

RACK_BLUE = "#1D4E89"
BEAM_ORANGE = "#F28C28"
FLOOR_COLOUR = "#F8FAFC"
HAZARD_YELLOW = "#FFD23F"
CARDBOARD = "#C98F56"
CARDBOARD_EDGE = "#8A5A2B"
SEARCH_BLUE = "#A9D6E5"
SEARCH_DARK = "#4C9DB8"
ROBOT_GREEN = "#12805C"

FONT = "Bahnschrift"   # the road-sign typeface that comes with Windows 10 and 11


def draw_floor(canvas, x, y, size, tags=()):
    canvas.create_rectangle(x, y, x + size, y + size,
                            fill=FLOOR_COLOUR, outline=LINE, tags=tags)


def draw_shelf(canvas, x, y, size, tags=()):
    """A storage rack: blue, with two orange beams."""
    canvas.create_rectangle(x, y, x + size, y + size,
                            fill=RACK_BLUE, outline=RACK_BLUE, tags=tags)
    for part in (0.34, 0.68):
        canvas.create_line(x, y + size * part, x + size + 1, y + size * part,
                           fill=BEAM_ORANGE, width=max(1, size * 0.08), tags=tags)


def draw_slow(canvas, x, y, size, tags=()):
    """Yellow with diagonal stripes, like hazard tape."""
    canvas.create_rectangle(x, y, x + size, y + size,
                            fill=HAZARD_YELLOW, outline=LINE, tags=tags)
    for start, end in ((0.5, 0.5), (1.0, 1.0)):
        canvas.create_line(x, y + size * end, x + size * start, y,
                           fill=INK, width=max(1, size * 0.05), tags=tags)
    canvas.create_line(x + size * 0.5, y + size, x + size, y + size * 0.5,
                       fill=INK, width=max(1, size * 0.05), tags=tags)


def draw_package(canvas, x, y, size, number=None, tags=()):
    """A cardboard box. The number is its place in the pickup order."""
    edge = size * 0.13
    canvas.create_rectangle(x + edge, y + edge, x + size - edge, y + size - edge,
                            fill=CARDBOARD, outline=CARDBOARD_EDGE,
                            width=max(1, size * 0.06), tags=tags)
    if number is None:
        canvas.create_line(x + size / 2, y + edge, x + size / 2, y + size - edge,
                           fill="#F3DFC3", width=max(2, size * 0.13), tags=tags)
    else:
        draw_number(canvas, x, y, size, number, INK, tags)


def draw_collected(canvas, x, y, size, number, tags=()):
    """Where a package used to be: an empty outline with its pickup number."""
    edge = size * 0.13
    canvas.create_rectangle(x + edge, y + edge, x + size - edge, y + size - edge,
                            fill=PANEL, outline=ROBOT_GREEN,
                            width=max(1, size * 0.08), tags=tags)
    draw_number(canvas, x, y, size, number, ROBOT_GREEN, tags)


def draw_number(canvas, x, y, size, number, colour, tags):
    canvas.create_text(x + size / 2, y + size / 2, text=str(number), fill=colour,
                       font=(FONT, -int(size * 0.55), "bold"), tags=tags)


def draw_base(canvas, x, y, size, tags=()):
    """A charging pad with a lightning bolt."""
    edge = size * 0.07
    canvas.create_rectangle(x + edge, y + edge, x + size - edge, y + size - edge,
                            fill="#D5F0E5", outline=ROBOT_GREEN,
                            width=max(2, size * 0.1), tags=tags)
    bolt = [(0.56, 0.2), (0.3, 0.55), (0.47, 0.55), (0.43, 0.8), (0.7, 0.44), (0.53, 0.44)]
    points = [(x + size * a, y + size * b) for a, b in bolt]
    canvas.create_polygon(points, fill=ROBOT_GREEN, tags=tags)


def draw_explored(canvas, x, y, size, newest=False, tags=()):
    """A cell the search has looked at. Smaller than the cell, so stripes still show."""
    edge = size * 0.16
    canvas.create_rectangle(x + edge, y + edge, x + size - edge, y + size - edge,
                            fill=SEARCH_DARK if newest else SEARCH_BLUE,
                            outline=SEARCH_DARK, tags=tags)


def draw_route(canvas, points, size, tags=()):
    """The part of the route already driven: a solid line."""
    if len(points) > 1:
        canvas.create_line(points, fill=ROBOT_GREEN, width=max(2, size * 0.17),
                           capstyle="round", joinstyle="round", tags=tags)


def draw_step_ahead(canvas, x, y, size, tags=()):
    """A cell the robot will drive over: a dot."""
    middle_x, middle_y, radius = x + size / 2, y + size / 2, size * 0.17
    canvas.create_oval(middle_x - radius, middle_y - radius,
                       middle_x + radius, middle_y + radius,
                       fill=ROBOT_GREEN, outline=PANEL, tags=tags)


def draw_robot(canvas, x, y, size, tags=()):
    """A green robot: antenna, body, a white screen with two eyes, and two wheels."""
    def box(left, top, right, bottom):
        return x + size * left, y + size * top, x + size * right, y + size * bottom

    thin = max(1, size * 0.05)
    canvas.create_line(*box(0.5, 0.12, 0.5, 0.3), fill=INK, width=thin * 1.5, tags=tags)
    canvas.create_oval(*box(0.43, 0.06, 0.57, 0.2), fill=BEAM_ORANGE, outline=INK, tags=tags)
    for left in (0.2, 0.58):
        canvas.create_oval(*box(left, 0.7, left + 0.22, 0.92), fill=INK, outline=INK, tags=tags)
    canvas.create_rectangle(*box(0.13, 0.27, 0.87, 0.8), fill=ROBOT_GREEN,
                            outline=PANEL, width=thin, tags=tags)
    canvas.create_rectangle(*box(0.24, 0.38, 0.76, 0.64), fill=PANEL, outline=PANEL, tags=tags)
    for left in (0.32, 0.56):
        canvas.create_rectangle(*box(left, 0.44, left + 0.12, 0.58),
                                fill=INK, outline=INK, tags=tags)
