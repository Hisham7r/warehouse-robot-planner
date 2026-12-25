"""Our own light, rounded controls, because tkinter does not have any.

The one trick behind all of them: tkinter's rounded shapes have jagged edges. So the
shapes are made here as small pictures, one pixel at a time. A pixel on the edge gets
a mix of the two colours next to it, and that makes the edge look smooth.
"""

import math
import tkinter as tk

# ---- colours ----

PAGE = "#F3F6FA"
CARD = "#FFFFFF"
BORDER = "#DCE3EC"
INK = "#14213D"          # main text
MUTED = "#56657D"        # less important text
WHITE = "#FFFFFF"
TEAL = "#0B7285"         # the accent: anything selected
TEAL_TINT = "#E3F4F7"
GREEN = "#0B7A4B"        # the Run button, the base, collected packages
AMBER = "#8A5200"        # warnings
HOVER = "#EEF3F8"
PRESSED = "#DFE7F0"
RING_TRACK = "#DDE5EE"

FLOOR = "#EDF2F7"
SHELF = "#64758C"
SHELF_LIGHT = "#C9D4E1"
SLOW = "#FFE8B3"
SLOW_LINE = "#D19A2E"
EXPLORED = "#B5E0E8"
EXPLORED_EDGE = "#5FB3C2"
PACKAGE = "#A85518"
ROUTE = "#1B57D6"        # the route and the robot

FONT = "Bahnschrift"              # comes with Windows 10 and 11
ICON_FONT = "Segoe MDL2 Assets"   # Windows' own icons, used as letters
ICONS = {"clear": "\uE74D", "random": "\uE8B1", "load": "\uE8E5", "save": "\uE74E",
         "play": "\uE768", "pause": "\uE769", "step": "\uE893", "reset": "\uE72C",
         "down": "\uE70D", "check": "\uE73E", "home": "\uE80F", "box": "\uE7B8",
         "chart": "\uE9D2", "close": "\uE8BB"}


# ---- pictures made pixel by pixel ----

def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def mix(colour_a, colour_b, amount):
    """amount 0 gives colour_a, 1 gives colour_b. Colours are (red, green, blue)."""
    return tuple(round(a + (b - a) * amount) for a, b in zip(colour_a, colour_b))


def limit(value):
    return max(0.0, min(1.0, value))


def make_picture(pieces, width, height):
    """Join the pixels, row by row, into a picture. A pixel is 3 bytes: red, green, blue."""
    header = f"P6 {width} {height} 255 ".encode()   # PPM, the simplest picture format
    return tk.PhotoImage(data=header + b"".join(pieces))


def rounded_picture(width, height, radius, fill, border, thickness, behind):
    """A rounded rectangle. behind is the colour that shows outside its corners."""
    fill, border, behind = rgb(fill), rgb(border), rgb(behind)

    def coverage(x, y, inset, corner):
        """How much of the pixel is inside the shape: 1 inside, 0 outside."""
        across = max(corner + inset - x, x - (width - corner - inset), 0)
        down = max(corner + inset - y, y - (height - corner - inset), 0)
        return limit(corner - math.hypot(across, down) + 0.5)

    def pixel(column, row):
        x, y = column + 0.5, row + 0.5
        outside = mix(behind, border, coverage(x, y, 0, radius))
        inside = coverage(x, y, thickness, max(0.5, radius - thickness))
        return bytes(mix(outside, fill, inside))

    # Only the corners need working out. The middle repeats, and the right and the
    # bottom are mirror images of the left and the top.
    edge = int(max(radius, thickness)) + 2
    side, end = min(edge, width // 2), min(edge, height // 2)

    def line(row):
        left = [pixel(column, row) for column in range(side)]
        middle = pixel(side, row) * (width - 2 * side)
        return b"".join(left) + middle + b"".join(left[::-1])

    top = [line(row) for row in range(end)]
    middle = [line(end)] * (height - 2 * end)
    return make_picture(top + middle + top[::-1], width, height)


class RingPainter:
    """Draws the ring of a donut chart, one pixel at a time.

    This also avoids a tkinter trap: an arc of 360 degrees draws nothing at all.
    """

    def __init__(self, size, thickness, behind):
        self.size = size
        # For every pixel, once: how much of it is on the ring, and at what angle.
        # The angle runs from 0 to 1, clockwise from the top.
        self.pixels = []
        middle, outer = size / 2, size / 2 - 0.5
        for row in range(size):
            for column in range(size):
                x, y = column + 0.5 - middle, row + 0.5 - middle
                distance = math.hypot(x, y)
                amount = limit(outer - distance + 0.5) * limit(
                    distance - (outer - thickness) + 0.5)
                self.pixels.append((amount, math.atan2(x, -y) / (2 * math.pi) % 1))
        self.behind = rgb(behind)

    def paint(self, parts):
        """parts is [(share, colour), ...] and the shares add up to 1."""
        ends, total = [], 0
        for share, colour in parts:
            total += share
            ends.append((total, rgb(colour)))

        background = bytes(self.behind)
        plain = [bytes(colour) for _, colour in ends]

        def pixel(amount, angle):
            if amount == 0:
                return background
            part = 0
            while part < len(ends) - 1 and angle >= ends[part][0]:
                part += 1
            if amount == 1:
                return plain[part]
            return bytes(mix(self.behind, ends[part][1], amount))   # the smooth edge

        return make_picture([pixel(amount, angle) for amount, angle in self.pixels],
                            self.size, self.size)


# ---- the kit: sizes, fonts and finished pictures ----

class Kit:
    """Knows how big things are on this screen, and keeps pictures for reuse."""

    def __init__(self, root, scale):
        self.root = root
        self.scale = scale
        self.pictures = {}

    def px(self, size):
        """Turn a design size into pixels on this screen."""
        return round(size * self.scale)

    def font(self, size, weight="normal"):
        # A negative size means pixels, so text and shapes scale together.
        return (FONT, -self.px(size), weight)

    def icon_font(self, size):
        return (ICON_FONT, -self.px(size))

    def rounded(self, canvas, x, y, width, height, radius=7, fill=CARD, border=BORDER,
                thickness=1, behind=CARD, tags=()):
        """Put a rounded rectangle on a canvas. All sizes are in real pixels."""
        look = (round(width), round(height), radius, fill, border, thickness, behind)
        if look not in self.pictures:
            self.pictures[look] = rounded_picture(*look)
        canvas.create_image(x, y, image=self.pictures[look], anchor="nw", tags=tags)

    def write(self, canvas, x, y, text, size=14, weight="normal", colour=INK,
              anchor="w", tags=()):
        """Write text at a design position. Returns the x where the text ends."""
        item = canvas.create_text(self.px(x), self.px(y), text=text, anchor=anchor,
                                  fill=colour, font=self.font(size, weight), tags=tags)
        return canvas.bbox(item)[2] / self.scale if text else x


class Panel(tk.Canvas):
    """A white rounded card that other things are placed on."""

    def __init__(self, kit, parent, width):
        super().__init__(parent, width=kit.px(width), height=10, bg=PAGE,
                         highlightthickness=0)
        self.kit = kit
        self.bind("<Configure>", self.draw_background)

    def draw_background(self, event):
        # Kept here and not in the kit: old sizes are of no use after a resize.
        self.picture = rounded_picture(event.width, event.height, self.kit.px(12),
                                       CARD, BORDER, 1, PAGE)
        self.delete("background")
        self.create_image(0, 0, image=self.picture, anchor="nw", tags="background")
        self.tag_lower("background")


# ---- controls ----

class Control(tk.Canvas):
    """Something to press. A paint function draws it, looking at the state kept here.

    Works with the mouse, and with Tab and then Space or Enter.
    """

    focus_colour = INK   # the dashed outline that shows where the keyboard is

    def __init__(self, kit, parent, width, height, command, paint, behind=CARD):
        super().__init__(parent, width=kit.px(width), height=kit.px(height), bg=behind,
                         highlightthickness=0, cursor="hand2", takefocus=True)
        self.kit, self.command, self.paint, self.behind = kit, command, paint, behind
        self.width, self.height = kit.px(width), kit.px(height)
        self.enabled = True
        self.hovered = self.pressed = self.focused = False
        self.bind("<Enter>", lambda event: self.change(hovered=True))
        self.bind("<Leave>", lambda event: self.change(hovered=False))
        self.bind("<Button-1>", lambda event: self.change(pressed=True))
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<FocusIn>", lambda event: self.change(focused=True))
        self.bind("<FocusOut>", lambda event: self.change(focused=False))
        self.bind("<space>", self.press_key)
        self.bind("<Return>", self.press_key)
        self.redraw()

    def change(self, **state):
        for name, value in state.items():
            setattr(self, name, value)
        self.redraw()

    def release(self, event):
        inside = 0 <= event.x < self.width and 0 <= event.y < self.height
        self.change(pressed=False)
        if inside:
            self.invoke()

    def press_key(self, event):
        self.invoke()
        return "break"   # otherwise Space would also reach the Run shortcut

    def invoke(self):
        if self.enabled:
            self.command()

    def enable(self, enabled):
        if enabled != self.enabled:
            self.configure(cursor="hand2" if enabled else "arrow", takefocus=enabled)
            self.change(enabled=enabled)

    def redraw(self):
        self.delete("all")
        self.paint(self)
        if self.focused:
            self.create_rectangle(3, 3, self.width - 4, self.height - 4,
                                  outline=self.focus_colour, dash=(2, 2))

    def background(self, plain, hover, pressed):
        """The colour that suits what the mouse is doing."""
        if not self.enabled:
            return PAGE
        return pressed if self.pressed else hover if self.hovered else plain


# style: (normal, hover, pressed, border, text)
BUTTON_STYLES = {
    "outline": (CARD, HOVER, PRESSED, BORDER, INK),
    "accent": (TEAL_TINT, "#D3EDF2", "#BFE3EA", TEAL, TEAL),
    "solid": (GREEN, "#096B42", "#075636", GREEN, WHITE),
    "quiet": (CARD, HOVER, PRESSED, CARD, TEAL),
}


class Button(Control):
    def __init__(self, kit, parent, text, icon, command, width, height=34,
                 style="outline", size=14, behind=CARD):
        self.text, self.icon, self.style, self.size = text, icon, style, size
        if style == "solid":
            self.focus_colour = WHITE
        super().__init__(kit, parent, width, height, command, Button.draw, behind)

    def set(self, text, icon):
        self.text, self.icon = text, icon
        self.redraw()

    def draw(self):
        kit = self.kit
        plain, hover, pressed, border, colour = BUTTON_STYLES[self.style]
        if not self.enabled:
            border, colour = BORDER, MUTED
        kit.rounded(self, 0, 0, self.width, self.height, kit.px(8),
                    self.background(plain, hover, pressed), border, 1, self.behind)
        # Draw the icon and the text from the left, then slide both to the middle.
        middle = self.height / 2
        self.create_text(0, middle, text=ICONS[self.icon], anchor="w", fill=colour,
                         font=kit.icon_font(self.size + 1), tags="content")
        if self.text:
            right = self.bbox("content")[2]
            weight = "bold" if self.style == "solid" else "normal"
            self.create_text(right + kit.px(8), middle, text=self.text, anchor="w",
                             fill=colour, font=kit.font(self.size, weight), tags="content")
        left, _, right, _ = self.bbox("content")
        self.move("content", (self.width - right - left) / 2, 0)


class Toggle(Control):
    """On or off, with a tick when it is on. Used as a checkbox and as a small button."""

    def __init__(self, kit, parent, text, on, command, width, height=26, outlined=True):
        self.text, self.on, self.outlined = text, on, outlined
        self.when_changed = command
        super().__init__(kit, parent, width, height, self.flip, Toggle.draw)

    def flip(self):
        self.on = not self.on
        self.redraw()
        self.when_changed()

    def draw(self):
        kit, middle = self.kit, self.height / 2
        if self.outlined:
            fill = TEAL_TINT if self.on else self.background(CARD, HOVER, PRESSED)
            kit.rounded(self, 0, 0, self.width, self.height, kit.px(7), fill,
                        TEAL if self.on else BORDER)
        box = kit.px(16)
        left = kit.px(8) if self.outlined else 1
        kit.rounded(self, left, middle - box / 2, box, box, kit.px(4),
                    TEAL if self.on else CARD, TEAL if self.on else MUTED,
                    behind=TEAL_TINT if self.outlined and self.on else CARD)
        if self.on:
            self.create_text(left + box / 2, middle, text=ICONS["check"], fill=WHITE,
                             font=kit.icon_font(11))
        self.create_text(left + box + kit.px(7), middle, text=self.text, anchor="w",
                         fill=TEAL if self.on and self.outlined else INK,
                         font=kit.font(13))


class Dropdown(Control):
    """Shows the current choice and opens a menu with the others."""

    def __init__(self, kit, parent, choices, command, width, height=32):
        self.choice = choices[0]
        self.when_changed = command
        super().__init__(kit, parent, width, height, self.open_menu, Dropdown.draw)
        self.menu = tk.Menu(self, tearoff=False, font=kit.font(14), bg=CARD, fg=INK,
                            activebackground=TEAL_TINT, activeforeground=INK)
        for choice in choices:
            self.menu.add_command(label=choice, command=lambda c=choice: self.choose(c))

    def get(self):
        return self.choice

    def choose(self, choice):
        if self.enabled and choice != self.choice:
            self.choice = choice
            self.redraw()
            self.when_changed()

    def open_menu(self):
        self.menu.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self.height)

    def draw(self):
        kit, colour = self.kit, INK if self.enabled else MUTED
        kit.rounded(self, 0, 0, self.width, self.height, kit.px(8),
                    self.background(CARD, HOVER, PRESSED), BORDER)
        self.create_text(kit.px(11), self.height / 2, text=self.choice, anchor="w",
                         fill=colour, font=kit.font(14))
        self.create_text(self.width - kit.px(11), self.height / 2, text=ICONS["down"],
                         anchor="e", fill=MUTED, font=kit.icon_font(11))


class Slider(Control):
    """Drag the knob, or use the arrow keys."""

    def __init__(self, kit, parent, lowest, highest, value, command, width, height=22):
        self.lowest, self.highest, self.value = lowest, highest, value
        self.when_changed = command
        super().__init__(kit, parent, width, height, lambda: None, Slider.draw)
        self.knob = kit.px(18)
        self.bind("<Button-1>", self.drag)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<Left>", lambda event: self.set(self.value - 1))
        self.bind("<Right>", lambda event: self.set(self.value + 1))

    def set(self, value):
        self.value = max(self.lowest, min(self.highest, round(value)))
        self.redraw()
        self.when_changed()

    def drag(self, event):
        share = (event.x - self.knob / 2) / (self.width - self.knob)
        self.set(self.lowest + share * (self.highest - self.lowest))

    def draw(self):
        kit, knob, track = self.kit, self.kit.px(18), self.kit.px(6)
        share = (self.value - self.lowest) / (self.highest - self.lowest)
        left, top = share * (self.width - knob), (self.height - track) / 2
        kit.rounded(self, 0, top, self.width, track, track / 2, RING_TRACK, RING_TRACK)
        if left > track:
            kit.rounded(self, 0, top, left + knob / 2, track, track / 2, TEAL, TEAL)
        kit.rounded(self, left, (self.height - knob) / 2, knob, knob, knob / 2,
                    TEAL_TINT if self.hovered else CARD, TEAL, kit.px(2))


class Donut(tk.Canvas):
    """A ring chart with a text in the middle. New numbers fill in over a moment."""

    FRAMES = 8

    def __init__(self, kit, parent, size, thickness):
        super().__init__(parent, width=kit.px(size), height=kit.px(size), bg=CARD,
                         highlightthickness=0)
        self.kit = kit
        self.painter = RingPainter(kit.px(size), kit.px(thickness), CARD)
        self.parts, self.centre, self.timer = None, None, None
        self.bind("<Destroy>", lambda event: self.stop())

    def show(self, parts, centre):
        """parts is [(amount, colour), ...]. The part left empty is a part too."""
        if (parts, centre) == (self.parts, self.centre):
            return
        self.stop()
        self.parts, self.centre = parts, centre
        self.draw_frame(1 if centre != "–" else self.FRAMES)

    def stop(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None

    def draw_frame(self, frame):
        filled = frame / self.FRAMES
        total = sum(amount for amount, _ in self.parts)
        shares = [(filled * amount / total, colour)
                  for amount, colour in self.parts if amount and total]
        shares.append((1 - sum(share for share, _ in shares), RING_TRACK))

        self.picture = self.painter.paint([part for part in shares if part[0] > 1e-9])
        self.delete("all")
        self.create_image(0, 0, image=self.picture, anchor="nw")
        middle = self.painter.size / 2
        self.create_text(middle, middle, text=self.centre, fill=INK,
                         font=self.kit.font(22, "bold"))
        self.timer = None
        if frame < self.FRAMES:
            self.timer = self.after(25, lambda: self.draw_frame(frame + 1))
