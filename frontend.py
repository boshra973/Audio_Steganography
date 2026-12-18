"""
template_1.py - Accordio-style skin with a moving background. Needs Pillow.
Keep it next to backend.py, report.py and app.py's `stego` package, then run:
    python template_1.py

Pages: Hide and Reveal (amber, drifting bits) and Attack lab (red, dripping blood). All processing,
validation, threading, drag and drop and the PDF report come from backend.py and
report.py; this file is only the skin, the player and the animated background.
"""
import os
import random
import shutil
import sys
import tempfile
import threading
import time
import wave
import tkinter as tk
from tkinter import filedialog
from tkinter import font as tkfont

import customtkinter as ctk
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk


import backend

# ------------------------------------------------------------ design tokens
BASE = {
    "Light": dict(rim="#ffffff", bg="#dde4ee", card="#f8faff", tile="#e9eef6", field="#f8faff",
                  border="#d0d8e6", text="#141a26", muted="#66718a",
                  ok="#2f7d4a", err="#bf4330"),
    "Dark": dict(rim="#3b4862", bg="#070a11", card="#101622", tile="#19212f", field="#101622",
                 border="#2a3548", text="#e8edf7", muted="#8f9ab0",
                 ok="#7fd69b", err="#ff7b66"),
}
# the third page leans red everywhere (background, cards, borders), not just the accent
PAGE_TINT = {
    "Light": {2: dict(bg="#ecdcda", card="#fcf8f7", tile="#f3e8e6", field="#fcf8f7",
                      border="#e0cdca", text="#241616", muted="#7c6663", err="#9d1f2b")},
    "Dark": {2: dict(bg="#120708", card="#221314", tile="#2f1a1b", field="#221314",
                     border="#472a2c", rim="#613a3c", text="#f3e5e4", muted="#ac9190",
                     err="#ff9486")},
}
# one accent per page: amber to hide and reveal (the same on both), red to attack
# (colour, hover, text on the colour)
_AMBER = {"Light": ("#d99f37", "#c58d28", "#17180d"), "Dark": ("#dca848", "#ecbd62", "#17180d")}
ACCENTS = (
    _AMBER,
    _AMBER,
    {"Light": ("#c8323a", "#ad262e", "#ffffff"), "Dark": ("#ff4d58", "#ff737c", "#1a0809")},
)
THEMES = {}
for mode, p in BASE.items():
    for page, accent in enumerate(ACCENTS):
        colour, hover, ink = accent[mode]
        THEMES[f"{mode}{page}"] = dict(
            p, **PAGE_TINT[mode].get(page, {}), info=PAGE_TINT[mode].get(page, p)["text"],
            brand=colour, accent=colour, accent_hover=hover,
            accent_text=ink, btn2=PAGE_TINT[mode].get(page, p)["tile"],
            btn2_hover=PAGE_TINT[mode].get(page, p)["border"],
            seg_sel=colour, seg_sel_hover=hover)
CARD_R, FIELD_R = 18, 8
FONTS = ("Inter", "SF Pro Text", "Segoe UI", "Helvetica Neue", "DejaVu Sans")
TEMP_STEGO = os.path.join(tempfile.gettempdir(), "enigma_stego.wav")   # "Hide" output

backend.THEMES.clear()
backend.THEMES.update(THEMES)
backend.DEFAULT_THEME = "Dark0"
backend.T.clear()
backend.T.update(THEMES["Dark0"])
T, themed = backend.T, backend.themed


class _Actor:
    """One moving sprite: its canvas item, position, speed and sprite index."""
    __slots__ = ("item", "x", "y", "speed", "layer", "n", "h")

    def __init__(self, item, x, y, speed, layer, n, h):
        self.item, self.x, self.y = item, x, y
        self.speed, self.layer, self.n, self.h = speed, layer, n, h


class Backdrop(tk.Canvas):
    """Animated background.
    mode "bits":  blurred columns of 0s and 1s drifting down.
    mode "blood": blood running down.
    Near layers are bigger and faster. Everything moves in whole pixels per frame
    so nothing judders, and the frosted panes copy the positions kept here."""

    BITS = ((12, 2.6, 70, 1), (16, 1.3, 120, 2), (22, .6, 165, 3))    # size, blur, alpha, px/frame
    BLOOD = ((9, 2.4, 95, 1), (15, 1.4, 150, 2), (24, .6, 205, 4))    # width, blur, alpha, px/frame
    SPACING = {"bits": (48, 64, 88), "blood": (120, 180, 280)}
    FRAME_MS = 40                 # 25 fps; doubled while a job is running

    def __init__(self, master):
        super().__init__(master, highlightthickness=0, bd=0)
        self.mode, self.size, self.w, self.h = "bits", None, 1000, 740
        self.drops, self.panes, self.cache, self._job = [], [], {}, None
        self.frame, self.paused = 0, False
        self.bind("<Configure>", self._on_resize)
        self.after(self.FRAME_MS, self._tick)

    # -- sprites -------------------------------------------------------------
    def layers(self, mode):
        return self.BITS if mode == "bits" else self.BLOOD

    def look(self, frost=False, mode=None, colour=None):
        """The sprite set for a mode and colour (made once, then cached).
        frost=True gives the extra-blurred copies shown through the glass."""
        key = (mode or self.mode, colour or T["brand"], frost)
        if key not in self.cache:
            self.cache[key] = self._make(*key)
        return self.cache[key]

    def _make(self, mode, colour, frost):
        rng = random.Random(7)                      # same shapes in every colour
        make = self._bits if mode == "bits" else self._blood
        return [[make(size, blur, alpha, colour, rng, frost) for _ in range(4)]
                for size, blur, alpha, _speed in self.layers(mode)]

    @staticmethod
    def _rgb(colour):
        return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))

    def _bits(self, size, blur, alpha, colour, rng, frost):
        pad = size if frost else 0
        if frost:
            blur, alpha = blur * 1.5 + 4, min(255, alpha + 40)
        h = size * 14
        img = Image.new("RGBA", (size * 2 + pad * 2, h + pad * 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default(size=size)
        rgb = self._rgb(colour)
        for n in range(11):
            draw.text((pad + size // 2, pad + size + n * size * 1.1), rng.choice("01"),
                      font=font, fill=rgb + (int(alpha * (n + 2) / 12),))
        return ImageTk.PhotoImage(img.filter(ImageFilter.GaussianBlur(blur))), h, pad

    def _blood(self, width, blur, alpha, colour, rng, frost):
        """A drip drawn per pixel: a thin wobbling rivulet that fades upward and ends
        in a teardrop. Edges are anti-aliased analytically, the body is shaded like a
        wet cylinder (dark rim, bright core) and carries a soft specular streak."""
        pad = width * 2 if frost else 0
        if frost:
            blur, alpha = blur * 1.5 + 4, min(255, alpha + 40)
        length = rng.randint(230, 350)
        W, H = width * 4 + pad * 2, length + pad * 2
        r = width * rng.uniform(.5, .66)                 # radius of the drop
        tail = r * rng.uniform(2.8, 3.8)                 # how long the teardrop tapers
        ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
        y = np.arange(H, dtype=np.float32)[:, None]
        x = np.arange(W, dtype=np.float32)[None, :]
        top, end = float(pad), float(pad + length - 1)
        t = np.clip((y - top) / length, 0, 1)            # 0 at the top of the streak, 1 at the drop
        cx = W / 2 + .9 * np.sin(y * .021 + ph1) * (1 - t ** 4)
        trail = (.45 + width * .045) * (1 + .28 * np.sin(y * .05 + ph2)) * (.6 + .4 * t)
        yc = end - r
        s_ = np.clip((y - (yc - tail)) / tail, 0, 1)
        bulb = np.where(y <= yc, r * s_ ** 1.7,
                        np.sqrt(np.maximum(0, r * r - (y - yc) ** 2)))
        w = np.maximum(trail, bulb) * ((y >= top) & (y <= end + .5))
        cov = np.clip(w - np.abs(x - cx) + .5, 0, 1) * (w > 0)
        fade = np.clip(t / .45, 0, 1) ** 1.5
        u = np.clip((x - cx) / np.maximum(w, .6), -1, 1)
        nz = np.sqrt(1 - u * u)                          # surface normal of a round bead
        base = np.array([c * .56 for c in self._rgb(colour)], dtype=np.float32)
        col = base * (.42 + .78 * nz)[..., None]
        thick = np.clip((w - .8) / 2.2, 0, 1) * (.35 + .65 * np.clip(bulb / r, 0, 1))
        spec = np.exp(-((u + .42) / .17) ** 2) * thick   # glossy streak on the left
        col = np.clip(col + spec[..., None] * np.array([255, 190, 185], np.float32) * .42, 0, 255)
        a = np.clip(alpha * cov * fade * (.88 + .12 * nz) + spec * 70 * cov * fade, 0, 255)
        img = Image.fromarray(np.dstack([col, a]).astype(np.uint8), "RGBA")
        return ImageTk.PhotoImage(img.filter(ImageFilter.GaussianBlur(blur * .6))), length, pad

    def prewarm(self, looks):
        """Make the sprites of the other pages in the background, one per call."""
        if looks:
            mode, colour, frost = looks[0]
            self.look(frost, mode, colour)
            self.after(60, self.prewarm, looks[1:])

    # -- scene ---------------------------------------------------------------
    def _on_resize(self, event):
        self.w, self.h = event.width, event.height
        if (event.width, event.height) == self.size:
            return
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(90, self.build)         # rebuild once the resizing stops

    def build(self):
        self._job = None
        self.delete("all")
        self.size = (self.winfo_width(), self.winfo_height())
        self.w, self.h = self.size
        self.configure(bg=T["bg"])
        look = self.look()
        self.drops = []
        w, h = max(self.w, 1000), max(self.h, 740)
        for layer, (_size, _blur, _alpha, speed) in enumerate(self.layers(self.mode)):
            gap = self.SPACING[self.mode][layer]
            for x in range(0, w, gap):
                n = random.randrange(4)
                img, sprite_h, _pad = look[layer][n]
                ax, ay = x + random.randint(0, gap // 2), random.randint(-sprite_h, h)
                item = self.create_image(ax, ay, image=img, anchor="nw")
                jitter = random.uniform(.75, 1.3) if self.mode == "blood" else 1
                self.drops.append(_Actor(item, ax, ay, speed * jitter, layer, n, sprite_h))
        for pane in self.panes:
            pane.build_items()

    def restyle(self, mode):
        """New palette and/or page. Same mode: swap the images and keep every
        sprite where it is. Different mode: build the other scene."""
        self.configure(bg=T["bg"])
        if mode != self.mode or not self.drops:
            self.mode = mode
            return self.build()
        look = self.look()
        for a in self.drops:
            self.itemconfigure(a.item, image=look[a.layer][a.n][0])
        for pane in self.panes:
            pane.recolour()

    def _tick(self):
        if self.paused:                              # hidden behind another view
            self.after(120, self._tick)
            return
        self.frame += 1
        for a in self.drops:
            a.y += a.speed
            if a.y > self.h:
                a.y = -a.h - random.randint(0, 160)
                if self.mode == "blood":                 # a new drip starts somewhere else
                    a.x = random.randint(-10, max(self.w, 1000))
            self.coords(a.item, a.x, a.y)
        for pane in self.panes:
            pane.sync()
        self.after(self.FRAME_MS * (2 if backend.BUSY[0] else 1), self._tick)


def logo(colour, size=256):
    """Enigma mark: a notched cipher rotor around a sound wave."""
    n = 1024                                   # draw large, then smooth down
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((120, 120, 904, 904), outline=colour, width=64)
    for angle in range(0, 360, 30):            # rotor teeth
        d.pieslice((40, 40, 984, 984), angle, angle + 13, fill=colour)
    d.ellipse((150, 150, 874, 874), fill=(0, 0, 0, 0))
    d.ellipse((150, 150, 874, 874), outline=colour, width=34)
    for x, half in zip(range(292, 733, 110), (80, 180, 250, 130, 60)):
        d.rounded_rectangle((x - 30, 512 - half, x + 30, 512 + half), 30, fill=colour)
    return img.resize((size, size), Image.LANCZOS)


# ------------------------------------------------------------ components

def justified_paragraph(parent, text, width=420, font_size=15):
    family = ctk.ThemeManager.theme["CTkFont"]["family"]
    font = tkfont.Font(family=family, size=font_size)

    padding = 2
    available_width = width - 2 * padding

    canvas = tk.Canvas(
        parent,
        width=width,
        height=10,
        bg=T["card"],
        highlightthickness=0,
        bd=0
    )

    words = text.split()
    lines = []
    current = []

    # Wrap words according to the available width
    for word in words:
        candidate = " ".join(current + [word])

        if font.measure(candidate) <= available_width:
            current.append(word)
        else:
            if current:
                lines.append(current)
            current = [word]

    if current:
        lines.append(current)

    line_height = font.metrics("linespace") + 6
    y = padding

    # Draw justified lines
    for i, line in enumerate(lines):

        # Keep the final line left-aligned
        if i == len(lines) - 1 or len(line) == 1:
            canvas.create_text(
                padding,
                y,
                text=" ".join(line),
                anchor="nw",
                font=font,
                fill=T["muted"]
            )

        else:
            words_width = sum(font.measure(word) for word in line)
            spacing = (available_width - words_width) / (len(line) - 1)

            x = padding

            for word in line:
                canvas.create_text(
                    x,
                    y,
                    text=word,
                    anchor="nw",
                    font=font,
                    fill=T["muted"]
                )

                x += font.measure(word) + spacing

        y += line_height

    canvas.configure(height=y + padding)

    return canvas

def entry(master, **kw):
    """Borderless field with a single underline that lights up on focus."""
    e = themed(ctk.CTkEntry(master, height=36, corner_radius=0, border_width=0, **kw),
               fg_color="field", text_color="text", placeholder_text_color="muted")
    line = themed(tk.Frame(e, height=1), bg="border")
    line.place(relx=0, rely=1, anchor="sw", relwidth=1)
    e.bind("<FocusIn>", lambda _e: line.configure(bg=T["brand"]))
    e.bind("<FocusOut>", lambda _e: line.configure(bg=T["border"]))
    return e


def textbox(master, **kw):
    return themed(ctk.CTkTextbox(master, border_width=1, corner_radius=FIELD_R, **kw),
                  fg_color="field", border_color="border", text_color="text",
                  scrollbar_button_color="border",
                  scrollbar_button_hover_color="muted")


def button(master, text, command, height=36, **kw):
    return themed(ctk.CTkButton(master, text=text, command=command, height=height,
                                corner_radius=FIELD_R, border_width=0, **kw),
                  fg_color="btn2", hover_color="btn2_hover", text_color="text",
                  text_color_disabled="muted")


def primary_button(master, text, command):
    return themed(button(master, text, command, height=44, font=backend.bold(14)),
                  fg_color="accent", hover_color="accent_hover",
                  text_color="accent_text")


def box(master):
    return ctk.CTkFrame(master, fg_color="transparent")


def card(master, **kw):
    return themed(ctk.CTkFrame(master, corner_radius=CARD_R, border_width=1, **kw),
                  fg_color="card", border_color="rim")


class FileRow(backend.FileRow):
    def _paint(self):                       # outline appears only on drag hover
        self.configure(border_width=1,
                       border_color=T["brand"] if self._hot else T["card"])


class Progress(backend.StatusArea):
    """StatusArea with a rounded progress bar; same states and animation."""

    def __init__(self, master):
        self.track = None
        super().__init__(master)
        self.bar.destroy()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", before=self.msg)
        self.percent = ctk.CTkLabel(row, text="0%", width=44, anchor="e")
        self.percent.pack(side="right")
        self.track = ctk.CTkProgressBar(row, height=10, corner_radius=5)
        self.track.pack(side="left", fill="x", expand=True)
        self._repaint()

    def _set_bar(self, fraction, role):
        self._bar_state = (fraction, role)
        if self.track is None:
            return
        colour = T["brand" if role in ("info", "muted") else role]
        self.track.configure(fg_color=T["tile"], progress_color=colour if fraction else T["tile"])
        self.track.set(fraction)
        self.percent.configure(text=f"{fraction:.0%}", text_color=T["muted"])


backend.entry, backend.textbox, backend.box = entry, textbox, box
backend.secondary_button, backend.primary_button = button, primary_button
backend.FileRow, backend.StatusArea = FileRow, Progress


# ------------------------------------------------------------ frosted glass
class Glass(tk.Canvas):
    """A window in a card: the background shows through, heavily blurred, under a
    soft tint with rounded corners.

    It copies the positions kept by the Backdrop, so it needs no animation of its
    own. Two things are kept apart on purpose, so that nothing is ever stale:
      * the sprites (build_items / recolour) only change with the page or palette;
      * the veil and the text (layout) follow the pane's size straight away, with
        no delay, and the position of the pane is measured on every frame."""

    _veils = {}                                   # (size, colours) -> image

    def __init__(self, master, rain, height):
        super().__init__(master, height=master._apply_widget_scaling(height),
                         highlightthickness=0, bd=0)
        self.scale, self.rain = master._apply_widget_scaling, rain
        self.items, self.lines, self.off, self.veil = [], (), (0, 0), None
        rain.panes.append(self)
        self.bind("<Configure>", lambda _e: self.layout())

    def set_text(self, *lines):
        self.lines = lines
        self.layout()

    def _veil_image(self, w, h):
        """Card colour outside a rounded window, a light tint inside, thin rim."""
        key = (w, h, T["card"], T["border"])
        if key not in self._veils:
            if len(self._veils) > 24:
                self._veils.clear()
            card, rim = self.rain._rgb(T["card"]), self.rain._rgb(T["border"])
            k, r = 3, round(self.scale(12)) * 3
            img = Image.new("RGBA", (w * k, h * k), card + (255,))
            d = ImageDraw.Draw(img)
            box_ = (0, 0, w * k - 1, h * k - 1)
            d.rounded_rectangle(box_, r, fill=card + (72,))
            d.rounded_rectangle(box_, r, outline=rim + (255,), width=k)
            self._veils[key] = ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))
        return self._veils[key]

    def build_items(self):
        """Copies of the background sprites (new page or new window size)."""
        self.delete("sprite")
        look = self.rain.look(frost=True)
        self.items = []
        for a in self.rain.drops:
            img, _h, pad = look[a.layer][a.n]
            self.items.append((self.create_image(0, -9999, image=img, anchor="nw",
                                                 tags="sprite"), a, pad))
        self.layout()                             # keeps the veil and text on top
        self.measure()
        self.sync()

    def recolour(self):
        """Same sprites, new palette: swap the images in place."""
        self.configure(bg=T["card"])
        look = self.rain.look(frost=True)
        for item, a, _pad in self.items:
            self.itemconfigure(item, image=look[a.layer][a.n][0])
        self.layout()

    def layout(self):
        """Veil and text, drawn above the sprites; follows the size at once."""
        self.delete("veil", "text")
        self.configure(bg=T["card"])
        w, h = self.winfo_width(), self.winfo_height()
        if w > 24 and h > 24:
            self.veil = self._veil_image(w, h)
            self.create_image(0, 0, image=self.veil, anchor="nw", tags="veil")
        family = ctk.ThemeManager.theme["CTkFont"]["family"]
        y = self.scale(24)
        for text, size, weight, role in self.lines:
            self.create_text(w / 2, y, text=text, fill=T[role], tags="text",
                             font=(family, -round(self.scale(size)), weight))
            y += self.scale(size + 14)

    def measure(self):
        self.off = (self.winfo_rootx() - self.rain.winfo_rootx(),
                    self.winfo_rooty() - self.rain.winfo_rooty())

    def sync(self):
        if not self.winfo_ismapped():
            return
        self.measure()                            # cheap, and never out of date
        dx, dy = self.off
        for item, a, pad in self.items:
            self.coords(item, a.x - dx - pad, a.y - dy - pad)


# ------------------------------------------------------------ sliding switch
class SlideSwitch(tk.Canvas):
    """Segmented control whose highlight glides to the chosen option."""

    def __init__(self, master, items, command, width, height=38, size=13):
        self.s = master._apply_widget_scaling
        super().__init__(master, width=self.s(width), height=self.s(height),
                         highlightthickness=0, bd=0, cursor="hand2")
        self.items, self.command, self.size = items, command, size
        self.index, self.x, self.v, self.job = 0, 0.0, 0.0, None
        self.shapes, self.dragged = {}, False
        self.bind("<ButtonPress-1>", lambda _e: setattr(self, "dragged", False))
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Configure>", lambda _e: self.paint())
        backend._hooks.append(self.paint)

    def _pill(self, w, h, fill, rim):
        key = (round(w), round(h), fill, rim)
        if key not in self.shapes:
            img = Image.new("RGBA", (key[0] * 4, key[1] * 4), (0, 0, 0, 0))
            ImageDraw.Draw(img).rounded_rectangle(
                (0, 0, key[0] * 4 - 1, key[1] * 4 - 1), key[1] * 2,
                fill=fill, outline=rim, width=4)
            self.shapes[key] = ImageTk.PhotoImage(img.resize(key[:2], Image.LANCZOS))
        return self.shapes[key]

    def paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        step = w / len(self.items)
        if w < 20 or h < 14:                  # not laid out yet
            return
        self.delete("all")
        self.configure(bg=T["card"])
        self.create_image(0, 0, anchor="nw",
                          image=self._pill(w, h, T["tile"], T["rim"]))
        stretch = min(step * .22, abs(self.v) * step * .035)    # liquid squash
        self.create_image((self.x + .5) * step, h / 2,
                          image=self._pill(step - 8 + stretch, h - 8 - stretch * .15,
                                           T["accent"], T["rim"]))
        for i, (_value, text) in enumerate(self.items):
            self.create_text((i + .5) * step, h / 2, text=text,
                             fill=T["accent_text"] if abs(self.x - i) < .5 else T["muted"],
                             font=(ctk.ThemeManager.theme["CTkFont"]["family"],
                                   -round(self.s(self.size)), "bold"))

    def select(self, value, then=None):
        self.index = [v for v, _ in self.items].index(value)
        if self.job:
            self.after_cancel(self.job)
        last = time.perf_counter()

        def step():
            nonlocal last, then
            now = time.perf_counter()
            dt, last = min(now - last, .034), now
            for _ in range(4):               # damped spring, like iOS controls
                self.v += (320 * (self.index - self.x) - 29 * self.v) * dt / 4
                self.x += self.v * dt / 4
            settled = abs(self.index - self.x) < .004 and abs(self.v) < .06
            if settled:
                self.x, self.v = float(self.index), 0.0
            self.paint()
            self.job = None if settled else self.after(8, step)
            if then and abs(self.index - self.x) < .02:
                self.after(1 if settled else 60, then)    # heavy work near the end
                then = None

        step()

    def _drag(self, event):
        if self.job:
            self.after_cancel(self.job)
            self.job = None
        self.dragged = True
        pos = event.x * len(self.items) / self.winfo_width() - .5
        self.x = min(max(pos, 0), len(self.items) - 1)
        self.paint()

    def _click(self, event):
        n = len(self.items)
        i = round(self.x) if self.dragged else int(event.x * n / self.winfo_width())
        value = self.items[min(max(i, 0), n - 1)][0]
        changed = self.items.index(next(p for p in self.items if p[0] == value)) != self.index
        self.select(value, (lambda: self.command(value)) if changed else None)


# ------------------------------------------------------------ attack picker
def selector(master, items, command):
    """Same job as backend.selector, with the sliding switch. Starts on the last item."""
    sw = SlideSwitch(master, items, command, width=420, height=36)
    sw.index = len(items) - 1
    sw.x = float(sw.index)
    return sw


backend.selector = selector


# ------------------------------------------------------------ audio player
class Player(ctk.CTkFrame):
    """Play, pause and seek 16-bit PCM WAV files, and save a copy with "Save as".
    `sources` maps name -> getter that returns a file path."""

    def __init__(self, master):
        super().__init__(master, corner_radius=CARD_R, border_width=1)
        themed(self, fg_color="card", border_color="rim")
        self.sources, self.choice = {}, None
        self.saves = None                 # (getter, default file name) of the NEW song
        self.volume = 0.8
        self.stream = self.data = self.loaded = None
        self.pos, self.frame, self.rate, self.resume = 0, 4, 44100, 0.0
        self._busy = False
        backend.label(self, "Player", font=backend.bold(16)).pack(anchor="w", padx=16, pady=(12, 4))
        self.tabs = ctk.CTkFrame(self, fg_color="transparent", height=1)
        self.tabs.pack(fill="x", padx=12)
        self.switch = SlideSwitch(self.tabs, [(n, n) for n in ("Original", "With message")],
                                  self._pick, width=280, height=34)
        self.info = backend.label(self, "", role="muted", wraplength=290)
        self.info.pack(fill="x", padx=16, pady=4)
        self.slider = themed(ctk.CTkSlider(self, from_=0, to=1, command=self._seek),
                             fg_color="border", progress_color="brand",
                             button_color="brand", button_hover_color="accent_hover")
        self.slider.pack(fill="x", padx=12)
        self.clock = backend.label(self, "0:00 / 0:00", role="muted")
        self.clock.pack()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(2, 12))
        row.columnconfigure((0, 2), weight=1, uniform="side")
        vol = ctk.CTkFrame(row, fg_color="transparent")
        vol.grid(row=0, column=0, sticky="w")
        backend.label(vol, "Vol", role="muted").pack(side="left", padx=(4, 4))
        self.vol = themed(ctk.CTkSlider(vol, from_=0, to=1, width=72, command=self._volume),
                          fg_color="border", progress_color="brand",
                          button_color="brand", button_hover_color="accent_hover")
        self.vol.set(self.volume)
        self.vol.pack(side="left")
        self.play = themed(ctk.CTkButton(row, text="▶", width=48, height=48,
                                         corner_radius=24, command=self.toggle),
                           fg_color="accent", hover_color="accent_hover",
                           text_color="accent_text")
        self.play.grid(row=0, column=1, padx=8)
        self.save = button(row, "Save as…", self.save_as, height=34, width=88)
        self.save.grid(row=0, column=2, sticky="e")
        self._poll()

    def _volume(self, value):
        self.volume = float(value)

    def show(self, sources, saves=None):
        """sources: name -> getter of the tracks to play. saves: (getter, file name)
        of the song "Save as" keeps, whichever track is selected; None = nothing to save."""
        self.stop()
        self.resume = 0.0
        self.saves = saves
        self.save.configure(state="normal" if saves else "disabled")
        self.sources, self.choice = sources, next(iter(sources))
        if len(sources) > 1:
            self.switch.items = [(n, n) for n in sources]
            self.switch.index, self.switch.x, self.switch.v = 0, 0.0, 0.0
            self.switch.pack()
            self.switch.paint()
        else:
            self.switch.pack_forget()
        self.info.configure(text="Choose a file, then press play.")

    def _pick(self, name):
        """Swap tracks and carry on from the same moment."""
        playing = bool(self.stream)
        if self.data:
            self.resume = self.pos / self.frame / self.rate
        self._close()
        self.data = self.loaded = None
        self.pos, self.choice = 0, name
        if playing:
            self._load(self._start)
        else:
            path = self._path()
            self.info.configure(text=os.path.basename(path) if path
                                else "There is no file to play yet.")

    def _path(self):
        getter = self.sources.get(self.choice)
        path = getter() if getter else ""
        return path if path and os.path.isfile(path) else ""

    def _load(self, then):
        """Read the WAV on a helper thread so the window keeps moving, then call `then`."""
        path = self._path()
        if not path:
            return self.info.configure(text="There is no file to play yet.")
        try:
            version = (path, os.path.getmtime(path))
        except OSError:
            return self.info.configure(text="There is no file to play yet.")
        if version == self.loaded and self.data is not None:
            return then()
        if self._busy:
            return
        self._busy = True
        self.info.configure(text="Loading...")
        box = {}

        def work():
            try:
                with wave.open(path, "rb") as w:
                    if w.getsampwidth() != 2:
                        raise ValueError("Only 16-bit PCM WAV can be played.")
                    box["ok"] = (w.getnchannels(), w.getframerate(), w.readframes(w.getnframes()))
            except Exception as exc:
                box["err"] = exc

        def check():
            if not box:
                return self.after(40, check)
            self._busy = False
            if "err" in box:
                return self.info.configure(text=f"Cannot play: {box['err']}")
            self.channels, self.rate, self.data = box["ok"]
            self.frame, self.loaded = 2 * self.channels, version
            self.pos = min(int(self.resume * self.rate) * self.frame, len(self.data))
            self.resume = 0.0
            self.info.configure(text=os.path.basename(path))
            then()

        threading.Thread(target=work, daemon=True).start()
        check()

    def save_as(self):
        """Copy the NEW song (the stego or the attacked file) to a place the user
        picks, whichever track the switch is on."""
        getter, name = self.saves if self.saves else (None, "song.wav")
        path = getter() if getter else ""
        if not path or not os.path.isfile(path):
            return self.info.configure(text="There is no new song to save yet.")
        target = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(), defaultextension=".wav",
            filetypes=[("WAV audio", "*.wav")], initialfile=name)
        backend.refresh_drops()                        # native dialogs can break drag and drop
        if not target:
            return
        target = os.path.normpath(target)
        if os.path.abspath(target) == os.path.abspath(path):
            return self.info.configure(text=f"Saved to {target}")
        self.info.configure(text="Saving...")
        self.save.configure(state="disabled")
        box = {}

        def work():
            try:
                shutil.copyfile(path, target)
                box["ok"] = True
            except OSError as exc:
                box["err"] = exc

        def check():
            if not box:
                return self.after(40, check)
            self.save.configure(state="normal")
            self.info.configure(text=f"Saved to {target}" if "ok" in box
                                else f"Cannot save: {box['err']}")

        threading.Thread(target=work, daemon=True).start()
        check()

    def toggle(self):
        if self.stream:                        # playing -> pause, position kept
            return self._close()
        self._load(self._start)

    def _start(self):
        try:
            import sounddevice as sd
            if self.pos >= len(self.data):
                self.pos = 0

            def feed(out, frames, _time, _status):
                chunk = self.data[self.pos:self.pos + frames * self.frame]
                if self.volume < 0.995 and chunk:
                    chunk = (np.frombuffer(chunk, dtype=np.int16) * self.volume
                             ).astype(np.int16).tobytes()
                out[:len(chunk)] = chunk
                out[len(chunk):] = bytes(len(out) - len(chunk))
                self.pos += len(chunk)
                if self.pos >= len(self.data):
                    raise sd.CallbackStop

            self.stream = sd.RawOutputStream(samplerate=self.rate, channels=self.channels,
                                             dtype="int16", callback=feed)
            self.stream.start()
        except Exception as exc:
            self._close()
            return self.info.configure(text=f"Cannot play: {exc}")
        self.play.configure(text="❚❚")

    def _close(self):
        if self.stream:
            self.stream.close()
            self.stream = None
        self.play.configure(text="▶")

    def stop(self):
        self._close()
        self.data = self.loaded = None
        self.pos = 0

    def _seek(self, value):
        if self.data:
            self.pos = int(value * (len(self.data) // self.frame)) * self.frame

    def _poll(self):
        if self.stream and not self.stream.active:
            self._close()
        total = len(self.data) if self.data else 0
        self.slider.set(self.pos / total if total else 0)
        now, end = (int(n / self.frame / self.rate) for n in (self.pos, total))
        self.clock.configure(text=f"{now // 60}:{now % 60:02} / {end // 60}:{end % 60:02}")
        self.after(150, self._poll)


# ------------------------------------------------------------ panels
class EmbedPanel(backend.EmbedPanel):
    """The output is written to a temporary file; "Save as" next to the player
    keeps a copy wherever the user wants, so there is no output path to type."""

    def __init__(self, master, debug):
        super().__init__(master, debug)
        self.out.pack_forget()
        self.out.set_path(TEMP_STEGO)

    def on_success(self, debug_items):
        self.status.success("Done. Press play to listen, or use Save as to keep the file.")
        self.debug.show_embed_ok(debug_items)

    def on_failure(self, exc):
        try:
            os.remove(TEMP_STEGO)                  # never leave an old result to be played
        except OSError:
            pass
        super().on_failure(exc)


# ------------------------------------------------------------ window
class ModernApp(backend.App):
    TITLES = ("Hide a message", "Reveal a message", "Attack the stego file")
    SUBTITLES = ("Choose a song, write your message and protect it with a key.",
                 "Open a stego file and enter the key to read its message.",
                 "Filter and compress it, then see what survives.")

    def __init__(self):
        super(backend.App, self).__init__()       # window + drag-and-drop setup
        installed = set(tkfont.families(self))
        family = next((f for f in FONTS if f in installed), "TkDefaultFont")
        ctk.ThemeManager.theme["CTkFont"]["family"] = family
        for path in (TEMP_STEGO,):             # nothing left over from an earlier run
            try:
                os.remove(path)
            except OSError:
                pass

        self.title("Enigma")
        self._set_icon()
        self.geometry("1120x840")
        self.minsize(1000, 800)
        themed(self, fg_color="bg")
        self.protocol("WM_DELETE_WINDOW", self._quit)
        self.rain = Backdrop(self)
        self.rain.place(x=0, y=0, relwidth=1, relheight=1)
        self.columnconfigure((0, 3), weight=1, minsize=56)
        self.columnconfigure(1, minsize=500)
        self.columnconfigure(2, minsize=340)
        self.rowconfigure(2, weight=1)

        bar = card(self)
        bar.grid(row=0, column=1, columnspan=2, sticky="ew", pady=(20, 14))
        self.brand = themed(ctk.CTkLabel(bar, text="  Enigma", compound="left",
                                         font=ctk.CTkFont(size=19, weight="bold")),
                            text_color="text")
        self.brand.pack(side="left", padx=16, pady=10)
        self.brand.configure(cursor="hand2")
        self.brand.bind("<Button-1>", lambda _e: self._show_team(), add="+")
        self._team_busy = self.team_open = False
        self.bind("<Escape>", lambda _e: self._hide_team())
        backend._hooks.append(self._paint_logo)
        self._paint_logo()
        self.modes = SlideSwitch(bar, [("Light", "☀"), ("Dark", "☾")],
                                 self._on_theme, width=92)
        self.modes.pack(side="right", padx=(0, 12))
        self.nav = SlideSwitch(bar, [(n, n) for n in self.TAB_NAMES],
                               self._show, width=440, height=44, size=12)
        self.nav.pack(side="right", padx=(0, 10))

        self.stack = card(self)
        self.stack.grid(row=1, column=1, rowspan=2, sticky="nsew", padx=(0, 8), pady=(0, 20))
        self.stack.columnconfigure(0, weight=1)
        self.stack.rowconfigure(2, weight=1)
        self.top = Glass(self.stack, self.rain, 92)
        self.top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 0))
        self.bottom = Glass(self.stack, self.rain, 10)
        self.bottom.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 16))

        self.debug = backend.DebugPanel(self)
        self.debug.grid(row=2, column=2, sticky="nsew", padx=(8, 0), pady=(0, 20))
        self.debug.configure(corner_radius=CARD_R, border_width=1)
        themed(self.debug, border_color="rim")
        for child in self.debug.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                child.configure(text="Run details", font=backend.bold(16))

        self.player = Player(self)
        self.player.grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(0, 14))
        self.embed_panel = EmbedPanel(self.stack, self.debug)
        self.decode_panel = backend.DecodePanel(self.stack, self.debug)
        self.attack_panel = backend.AttackPanel(self.stack, self.debug)
        self.panels = dict(zip(self.TAB_NAMES,
                               (self.embed_panel, self.decode_panel, self.attack_panel)))
        for panel in self.panels.values():
            panel.grid(row=1, column=0, sticky="new", padx=12, pady=(0, 8))
            key = panel.key
            key.configure(border_width=1)
            themed(key, border_color="card")
            backend.enable_drop(panel, panel.song._on_drop,
                            panel.song._drag_enter, panel.song._drag_leave)

        for target in (self.player, self.debug):     # drop here too
            backend.enable_drop(target, lambda d: self.panels[self.current].song._on_drop(d))

        for panel in self.panels.values():
            panel.status.msg.configure(wraplength=420)
        looks = [("blood" if name.endswith("2") else "bits", t["brand"], frost)
                 for name, t in THEMES.items() for frost in (False, True)]
        self.after(700, self.rain.prewarm, looks)

        self.mode = "Dark"
        self.current = self.TAB_NAMES[0]
        backend._hooks.append(self._paint_chrome)
        self._show(self.current)

    def _paint_logo(self):                     # follows the page accent
        mark = ctk.CTkImage(logo(T["brand"]), size=(30, 30))
        self.brand.configure(image=mark)

    # TEAM = (
    #     "Abdrahman Ezzat\t\t20241700493",
    #     "Abdelrahman Elshahed\t20241700487",
    #     "Ahmed Wael\t\t20241700083"
    #     "Alia Wael\t\t\t20241700446",
    #     "Aly Anany\t\t\t820241700529",
    #     "Bushra Akram\t\t20241700184",
    #     "Doha Ayman\t\t20241700434"
    # )

    TEAM = (
        "Abdrahman Ezzat\t\t2024170****",
        "Abdelrahman Elshahed\t2024170****",
        "Ahmed Wael\t\t2024170****",
        "Alia Wael\t\t\t2024170****",
        "Aly Anany\t\t2024170****",
        "Bushra Akram\t\t2024170****",
        "Doha Ayman\t\t2024170****"
    )

    PARAGRAPH = ("This project was completed as part of the Digital Signal Processing "
                 "course at the Faculty of Computer and Information Sciences (FCIS), "
                 "under the supervision of Dr. Mervat Alkutt and the backenddance of "
                 "Teaching Assistant Ahmed Darweesh.")

    def _build_team(self):
        """A full-window view with its own moving background. It lives off-screen
        until the logo is clicked, then glides up over the main page."""
        view = themed(tk.Frame(self, bd=0, highlightthickness=0), bg="bg")
        self.team_view = view
        self.team_rain = Backdrop(view)
        self.team_rain.cache = self.rain.cache            # same sprites, made once
        self.team_rain.place(x=0, y=0, relwidth=1, relheight=1)
        self.team_rain.bind("<Button-1>", lambda _e: self._hide_team())
        panel = card(view)
        panel.place(relx=.5, rely=.5, anchor="center")
        self.team_logo = ctk.CTkLabel(panel, text="")
        self.team_logo.pack(pady=(26, 6), padx=48)
        themed(ctk.CTkLabel(panel, text="Enigma team",
                            font=ctk.CTkFont(size=22, weight="bold")),
               text_color="text").pack(pady=(0, 12))
        for name in self.TEAM:
            themed(ctk.CTkLabel(panel, text=name, font=ctk.CTkFont(size=14)),
                   text_color="text").pack(pady=3)
        themed(tk.Frame(panel, height=1, width=360), bg="border").pack(pady=(16, 12))

        themed(ctk.CTkLabel(panel, text=self.PARAGRAPH, wraplength=320, justify="left",
                            font=ctk.CTkFont(size=10)),
               text_color="muted").pack(padx=32)

        # justified_paragraph(
        #     panel,
        #     self.PARAGRAPH,
        #     width=340,
        #     font_size=9
        # ).pack(padx=32)

        primary_button(panel, "Back", self._hide_team).pack(pady=(18, 24), padx=60, fill="x")
        backend._hooks.append(self._paint_team_logo)
        self._paint_team_logo()

    def _paint_team_logo(self):
        if getattr(self, "team_logo", None):
            self.team_logo.configure(image=ctk.CTkImage(logo(T["brand"]), size=(64, 64)))

    def _glide(self, start, end, done=None, ms=420):
        """Move the team view from rely=start to rely=end with an ease-in-out curve."""
        t0 = time.perf_counter()
        self._team_busy = True

        def step():
            p = min((time.perf_counter() - t0) * 1000 / ms, 1)
            e = 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2
            self.team_view.place_configure(rely=start + (end - start) * e)
            if p < 1:
                self.after(8, step)
            else:
                self._team_busy = False
                if done:
                    done()

        step()

    def _show_team(self):
        if self._team_busy or self.team_open:
            return
        if not hasattr(self, "team_view"):
            self._build_team()
        self.team_view.place(x=0, rely=1, relwidth=1, relheight=1)
        self.team_view.lift()
        self.team_rain.paused = False
        self.update_idletasks()
        rain = self.team_rain
        if rain._job:
            rain.after_cancel(rain._job)
            rain._job = None
        rain.restyle("blood" if self.TAB_NAMES.index(self.current) == 2 else "bits")
        if rain.size != (rain.winfo_width(), rain.winfo_height()):
            rain.build()
        self._paint_team_logo()
        self.team_open = True

        def settled():
            self.rain.paused = True

        self._glide(1, 0, settled)

    def _hide_team(self):
        if self._team_busy or not self.team_open:
            return
        self.team_open = False
        self.rain.paused = False

        def gone():
            self.team_view.place_forget()
            self.team_rain.paused = True

        self._glide(0, 1, gone)

    def _set_icon(self):
        icon = logo("#dca848")
        if sys.platform.startswith("win"):
            path = os.path.join(tempfile.gettempdir(), "enigma.ico")
            icon.save(path)
            self.iconbitmap(path)
        else:
            self._icon = ImageTk.PhotoImage(icon)
            self.iconphoto(True, self._icon)

    def _quit(self):
        self.player.stop()
        for path in (TEMP_STEGO,):
            try:
                os.remove(path)
            except OSError:
                pass
        shutil.rmtree(backend.WORK_DIR, ignore_errors=True)
        self.destroy()

    def _show(self, name):
        if name != self.current or not self.player.sources:
            self.debug.show_placeholder()      # drop the other page's run details
            panel = self.panels[name]
            if name == self.TAB_NAMES[0]:
                self.player.show({"Original": panel.song.get, "With message": panel.out.get},
                                 saves=(panel.out.get, "stego.wav"))
            elif name == self.TAB_NAMES[1]:
                self.player.show({"Stego file": panel.song.get})      # nothing new to save
            else:
                self.player.show({"Stego file": panel.song.get, "Attacked": panel.attacked_path},
                                 saves=(panel.attacked_path, "attacked.wav"))
        self.current = name
        for other, panel in self.panels.items():   # only one panel is ever drawn
            panel.grid() if other == name else panel.grid_remove()
        i = self.TAB_NAMES.index(name)
        self._retint()
        self.top.set_text((self.TITLES[i], 26, "bold", "text"),
                          (self.SUBTITLES[i], 13, "normal", "muted"))

    def _on_theme(self, mode):
        self.mode = mode
        ctk.set_appearance_mode(mode.lower())
        self._retint()

    def _retint(self):
        page = self.TAB_NAMES.index(self.current)
        backend.apply_theme(f"{self.mode}{page}")
        self.rain.restyle("blood" if page == 2 else "bits")

    def _paint_chrome(self):
        for switch, value in ((self.nav, self.current), (self.modes, self.mode)):
            if not switch.job:
                switch.index = [v for v, _ in switch.items].index(value)
                switch.x = float(switch.index)
                switch.paint()


if __name__ == "__main__":
    ctk.set_appearance_mode("Dark")
    ModernApp().mainloop()