"""
template_1.py - Accordio-style skin with a moving background. Needs Pillow.
Keep it next to gui.py, report.py and app.py's `stego` package, then run:
    python template_1.py

Pages: Hide (amber, drifting bits), Reveal (ice blue, drifting bits) and
Attack lab (red, jittering scope and dripping blood). All processing,
validation, threading, drag and drop and the PDF report come from gui.py and
report.py; this file is only the skin, the player and the animated background.
"""
import math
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk


import gui

# ------------------------------------------------------------ design tokens
BASE = {
    "Light": dict(rim="#ffffff", bg="#e2e5d8", card="#fbfcf8", tile="#eeefe6", field="#fbfcf8",
                  border="#d8d9cc", text="#1e1f14", muted="#727364",
                  ok="#2f7d4a", err="#bf4330"),
    "Dark": dict(rim="#57594a", bg="#0e0f08", card="#202216", tile="#2a2b1b", field="#202216",
                 border="#3d3e2c", text="#eeede4", muted="#9b9c8a",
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
# one accent per page: amber to hide, ice blue to reveal, red to attack
# (colour, hover, text on the colour)
ACCENTS = (
    {"Light": ("#d99f37", "#c58d28", "#17180d"), "Dark": ("#dca848", "#ecbd62", "#17180d")},
    {"Light": ("#2b86c5", "#2272aa", "#17180d"), "Dark": ("#67c1f0", "#8fd2f6", "#17180d")},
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

gui.THEMES.clear()
gui.THEMES.update(THEMES)
gui.DEFAULT_THEME = "Dark0"
gui.T.clear()
gui.T.update(THEMES["Dark0"])
T, themed = gui.T, gui.themed


class _Actor:
    """One moving sprite: its canvas item, position, speed and sprite index."""
    __slots__ = ("item", "x", "y", "speed", "layer", "n", "h")

    def __init__(self, item, x, y, speed, layer, n, h):
        self.item, self.x, self.y = item, x, y
        self.speed, self.layer, self.n, self.h = speed, layer, n, h


class Backdrop(tk.Canvas):
    """Animated background.
    mode "bits":  blurred columns of 0s and 1s drifting down.
    mode "blood": a red scope that sways and jitters, with blood running down.
    Near layers are bigger and faster. Everything moves in whole pixels per frame
    so nothing judders, and the frosted panes copy the positions kept here."""

    BITS = ((12, 2.6, 70, 1), (16, 1.3, 120, 2), (22, .6, 165, 3))    # size, blur, alpha, px/frame
    BLOOD = ((9, 2.4, 95, 1), (15, 1.4, 150, 2), (24, .6, 205, 4))    # width, blur, alpha, px/frame
    SPACING = {"bits": (48, 64, 88), "blood": (120, 180, 280)}
    SCOPE = 1800
    FRAME_MS = 40                 # 25 fps; doubled while a job is running

    def __init__(self, master):
        super().__init__(master, highlightthickness=0, bd=0)
        self.mode, self.size, self.w, self.h = "bits", None, 1000, 740
        self.drops, self.scope, self.panes, self.cache = [], None, [], {}
        self.frame, self.kick, self.shake, self._job = 0, (0, 0), (0, 0), None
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
        layers = [[make(size, blur, alpha, colour, rng, frost) for _ in range(4)]
                  for size, blur, alpha, _speed in self.layers(mode)]
        return {"layers": layers, "scope": self._scope(colour, frost) if mode == "blood" else None}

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
        """A drip: a thin streak that fades upward and ends in a round, glossy head."""
        pad = width * 2 if frost else 0
        if frost:
            blur, alpha = blur * 1.5 + 4, min(255, alpha + 40)
        length = rng.randint(230, 350)
        head = width * rng.uniform(.55, .8)
        rgb = tuple(int(c * .78) for c in self._rgb(colour))       # blood is darker than the accent
        glint = tuple(min(255, int(c * 1.6 + 40)) for c in rgb)
        img = Image.new("RGBA", (width * 4 + pad * 2, length + pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cx = img.width / 2
        end = pad + length - head * 2.2
        half = .7 + width * .09 * 1.5
        for y in range(pad, int(end)):
            t = (y - pad) / max(1, end - pad)
            w = .7 + width * .09 * (.5 + t)
            d.line((cx - w, y, cx + w, y), fill=rgb + (int(alpha * t ** 1.4),))
        d.polygon([(cx - half, end), (cx + half, end), (cx + head * .9, end + head),
                   (cx - head * .9, end + head)], fill=rgb + (alpha,))
        d.ellipse((cx - head, end + head * .2, cx + head, end + head * 2.2), fill=rgb + (alpha,))
        d.ellipse((cx - head * .55, end + head * .75, cx - head * .15, end + head * 1.35),
                  fill=glint + (int(alpha * .7),))
        return ImageTk.PhotoImage(img.filter(ImageFilter.GaussianBlur(blur))), length, pad

    def _scope(self, colour, frost):
        """Just the reticle lines: a duplex crosshair with mil-dots, no ring."""
        pad = 48 if frost else 0
        blur, alpha = (7, 125) if frost else (1.1, 85)
        S = self.SCOPE
        big = 2 * (S + 2 * pad)                      # draw at 2x, then smooth down
        c, R = big / 2, S
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ink = self._rgb(colour) + (alpha,)
        gap = R * .05
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):            # four crosshair arms
            def pt(r):
                return (c + dx * r, c + dy * r)
            d.line((*pt(R * .98), *pt(R * .30)), fill=ink, width=26)   # thick outer post
            d.line((*pt(R * .30), *pt(gap)), fill=ink, width=7)        # thin inner wire
            for k in range(1, 7):                                      # mil-dots
                x, y = pt(gap + k * R * .04)
                d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=ink)
        d.ellipse((c - 11, c - 11, c + 11, c + 11), fill=ink)
        img = img.resize((big // 2, big // 2), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))
        return ImageTk.PhotoImage(img), S, pad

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
        self.drops, self.scope = [], None
        if look["scope"]:
            img, h, _pad = look["scope"]
            self.scope = _Actor(self.create_image(0, 0, image=img, anchor="nw"), 0, 0, 0, -1, 0, h)
            self._place_scope()
        w, h = max(self.w, 1000), max(self.h, 740)
        for layer, (_size, _blur, _alpha, speed) in enumerate(self.layers(self.mode)):
            gap = self.SPACING[self.mode][layer]
            for x in range(0, w, gap):
                n = random.randrange(4)
                img, sprite_h, _pad = look["layers"][layer][n]
                ax, ay = x + random.randint(0, gap // 2), random.randint(-sprite_h, h)
                item = self.create_image(ax, ay, image=img, anchor="nw")
                self.drops.append(_Actor(item, ax, ay, speed, layer, n, sprite_h))
        for pane in self.panes:
            pane.build()

    def restyle(self, mode):
        """New palette and/or page. Same mode: swap the images and keep every
        sprite where it is. Different mode: build the other scene."""
        self.configure(bg=T["bg"])
        if mode != self.mode or not self.drops:
            self.mode = mode
            return self.build()
        look = self.look()
        for a in self.drops:
            self.itemconfigure(a.item, image=look["layers"][a.layer][a.n][0])
        if self.scope:
            self.itemconfigure(self.scope.item, image=look["scope"][0])
        for pane in self.panes:
            pane.build()

    def _place_scope(self):
        """Centre of the window plus breathing sway, hand tremor and the odd kick."""
        a, t = self.scope, self.frame
        if t % 2 == 0:
            self.shake = (random.randint(-2, 2), random.randint(-2, 2))
        if random.random() < .02:
            self.kick = (random.randint(-11, 11), random.randint(-9, 9))
        self.kick = (int(self.kick[0] * .82), int(self.kick[1] * .82))
        a.x = (self.w - self.SCOPE) // 2 + round(8 * math.sin(t * .045) + 3 * math.sin(t * .11)) \
            + self.shake[0] + self.kick[0]
        a.y = (self.h - self.SCOPE) // 2 + round(6 * math.cos(t * .037) + 2.5 * math.sin(t * .13)) \
            + self.shake[1] + self.kick[1]
        self.coords(a.item, a.x, a.y)

    def _tick(self):
        self.frame += 1
        for a in self.drops:
            a.y += a.speed
            if a.y > self.h:
                a.y = -a.h - random.randint(0, 160)
                if self.mode == "blood":                 # a new drip starts somewhere else
                    a.x = random.randint(-10, max(self.w, 1000))
            self.coords(a.item, a.x, a.y)
        if self.scope and self.frame % 2 == 0:       # the big reticle image: every other frame
            self._place_scope()
        for pane in self.panes:
            pane.sync()
        self.after(self.FRAME_MS * (2 if gui.BUSY[0] else 1), self._tick)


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
    return themed(button(master, text, command, height=44, font=gui.bold(14)),
                  fg_color="accent", hover_color="accent_hover",
                  text_color="accent_text")


def box(master):
    return ctk.CTkFrame(master, fg_color="transparent")


def card(master, **kw):
    return themed(ctk.CTkFrame(master, corner_radius=CARD_R, border_width=1, **kw),
                  fg_color="card", border_color="rim")


class FileRow(gui.FileRow):
    def _paint(self):                       # outline appears only on drag hover
        self.configure(border_width=1,
                       border_color=T["brand"] if self._hot else T["card"])


class Progress(gui.StatusArea):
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


gui.entry, gui.textbox, gui.box = entry, textbox, box
gui.secondary_button, gui.primary_button = button, primary_button
gui.FileRow, gui.StatusArea = FileRow, Progress


# ------------------------------------------------------------ frosted glass
class Glass(tk.Canvas):
    """A window in a card: the background shows through, heavily blurred, under a
    soft tint with rounded corners. It copies the positions kept by the Backdrop,
    so it needs no animation of its own."""

    _veils = {}                                   # (size, colours) -> image

    def __init__(self, master, rain, height):
        super().__init__(master, height=master._apply_widget_scaling(height),
                         highlightthickness=0, bd=0)
        self.scale, self.rain = master._apply_widget_scaling, rain
        self.items, self.lines, self.off, self._job = [], (), (0, 0), None
        self.veil = None
        rain.panes.append(self)
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, _event):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.build)    # once, after the layout settles

    def set_text(self, *lines):
        self.lines = lines
        self.build()

    def _veil_image(self, w, h):
        """Card colour outside a rounded window, a light tint inside, thin rim."""
        key = (w, h, T["card"], T["border"])
        if key not in self._veils:
            if len(self._veils) > 12:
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

    def build(self):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self.delete("all")
        self.configure(bg=T["card"])
        w, h = self.winfo_width(), self.winfo_height()
        look = self.rain.look(frost=True)
        self.items = []
        if self.rain.scope:
            self.items.append((self.create_image(0, -9999, image=look["scope"][0], anchor="nw"),
                               self.rain.scope, look["scope"][2]))
        for a in self.rain.drops:
            img, _h, pad = look["layers"][a.layer][a.n]
            self.items.append((self.create_image(0, -9999, image=img, anchor="nw"), a, pad))
        if w > 24 and h > 24:
            self.veil = self._veil_image(w, h)
            self.create_image(0, 0, image=self.veil, anchor="nw")
        family = ctk.ThemeManager.theme["CTkFont"]["family"]
        y = self.scale(24)
        for text, size, weight, role in self.lines:
            self.create_text(w / 2, y, text=text, fill=T[role],
                             font=(family, -round(self.scale(size)), weight))
            y += self.scale(size + 14)
        self.measure()
        self.sync()

    def measure(self):
        self.off = (self.winfo_rootx() - self.rain.winfo_rootx(),
                    self.winfo_rooty() - self.rain.winfo_rooty())

    def sync(self):
        if not self.winfo_ismapped():
            return
        if self.rain.frame % 12 == 0:             # catches layout shifts without a resize
            self.measure()
        dx, dy = self.off
        for item, a, pad in self.items:
            self.coords(item, a.x - dx - pad, a.y - dy - pad)


# ------------------------------------------------------------ sliding switch
class SlideSwitch(tk.Canvas):
    """Segmented control whose highlight glides to the chosen option."""

    def __init__(self, master, items, command, width, height=38):
        self.s = master._apply_widget_scaling
        super().__init__(master, width=self.s(width), height=self.s(height),
                         highlightthickness=0, bd=0, cursor="hand2")
        self.items, self.command = items, command
        self.index, self.x, self.v, self.job = 0, 0.0, 0.0, None
        self.shapes, self.dragged = {}, False
        self.bind("<ButtonPress-1>", lambda _e: setattr(self, "dragged", False))
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Configure>", lambda _e: self.paint())
        gui._hooks.append(self.paint)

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
                                   -round(self.s(13)), "bold"))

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
    """Same job as gui.selector, with the sliding switch. Starts on the last item."""
    sw = SlideSwitch(master, items, command, width=420, height=36)
    sw.index = len(items) - 1
    sw.x = float(sw.index)
    return sw


gui.selector = selector


# ------------------------------------------------------------ audio player
class Player(ctk.CTkFrame):
    """Play, pause and seek 16-bit PCM WAV files, and save a copy with "Save as".
    `sources` maps name -> getter that returns a file path."""

    SAVE_NAMES = {"With message": "stego.wav", "Attacked": "attacked.wav"}

    def __init__(self, master):
        super().__init__(master, corner_radius=CARD_R, border_width=1)
        themed(self, fg_color="card", border_color="rim")
        self.sources, self.choice = {}, None
        self.stream = self.data = self.loaded = None
        self.pos, self.frame, self.rate, self.resume = 0, 4, 44100, 0.0
        self._busy = False
        gui.label(self, "Player", font=gui.bold(16)).pack(anchor="w", padx=16, pady=(12, 4))
        self.tabs = ctk.CTkFrame(self, fg_color="transparent", height=1)
        self.tabs.pack(fill="x", padx=12)
        self.switch = SlideSwitch(self.tabs, [(n, n) for n in ("Original", "With message")],
                                  self._pick, width=280, height=34)
        self.info = gui.label(self, "", role="muted", wraplength=290)
        self.info.pack(fill="x", padx=16, pady=4)
        self.slider = themed(ctk.CTkSlider(self, from_=0, to=1, command=self._seek),
                             fg_color="border", progress_color="brand",
                             button_color="brand", button_hover_color="accent_hover")
        self.slider.pack(fill="x", padx=12)
        self.clock = gui.label(self, "0:00 / 0:00", role="muted")
        self.clock.pack()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(2, 12))
        row.columnconfigure((0, 2), weight=1, uniform="side")
        self.play = themed(ctk.CTkButton(row, text="▶", width=48, height=48,
                                         corner_radius=24, command=self.toggle),
                           fg_color="accent", hover_color="accent_hover",
                           text_color="accent_text")
        self.play.grid(row=0, column=1, padx=8)
        self.save = button(row, "Save as…", self.save_as, height=34, width=88)
        self.save.grid(row=0, column=2, sticky="e")
        self._poll()

    def show(self, sources):
        self.stop()
        self.resume = 0.0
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
        """Copy the track that is selected to a place the user picks."""
        path = self._path()
        if not path:
            return self.info.configure(text="There is no file to save yet.")
        target = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(), defaultextension=".wav",
            filetypes=[("WAV audio", "*.wav")],
            initialfile=self.SAVE_NAMES.get(self.choice, os.path.basename(path)))
        gui.refresh_drops()                        # native dialogs can break drag and drop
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
class EmbedPanel(gui.EmbedPanel):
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
class ModernApp(gui.App):
    TITLES = ("Hide a message", "Reveal a message", "Attack the stego file")
    SUBTITLES = ("Choose a song, write your message and protect it with a key.",
                 "Open a stego file and enter the key to read its message.",
                 "Filter and compress it, then see what survives.")

    def __init__(self):
        super(gui.App, self).__init__()       # window + drag-and-drop setup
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
        gui._hooks.append(self._paint_logo)
        self._paint_logo()
        self.modes = SlideSwitch(bar, [("Light", "☀"), ("Dark", "☾")],
                                 self._on_theme, width=92)
        self.modes.pack(side="right", padx=(0, 12))
        self.nav = SlideSwitch(bar, [(n, n) for n in self.TAB_NAMES],
                               self._show, width=400)
        self.nav.pack(side="right", padx=(0, 10))

        self.stack = card(self)
        self.stack.grid(row=1, column=1, rowspan=2, sticky="nsew", padx=(0, 8), pady=(0, 20))
        self.stack.columnconfigure(0, weight=1)
        self.stack.rowconfigure(2, weight=1)
        self.top = Glass(self.stack, self.rain, 92)
        self.top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 0))
        self.bottom = Glass(self.stack, self.rain, 10)
        self.bottom.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 16))

        self.debug = gui.DebugPanel(self)
        self.debug.grid(row=2, column=2, sticky="nsew", padx=(8, 0), pady=(0, 20))
        self.debug.configure(corner_radius=CARD_R, border_width=1)
        themed(self.debug, border_color="rim")
        for child in self.debug.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                child.configure(text="Run details", font=gui.bold(16))

        self.player = Player(self)
        self.player.grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(0, 14))
        self.embed_panel = EmbedPanel(self.stack, self.debug)
        self.decode_panel = gui.DecodePanel(self.stack, self.debug)
        self.attack_panel = gui.AttackPanel(self.stack, self.debug)
        self.panels = dict(zip(self.TAB_NAMES,
                               (self.embed_panel, self.decode_panel, self.attack_panel)))
        for panel in self.panels.values():
            panel.grid(row=1, column=0, sticky="new", padx=12, pady=(0, 8))
            key = panel.key
            key.configure(border_width=1)
            themed(key, border_color="card")
            gui.enable_drop(panel, panel.song._on_drop,
                            panel.song._drag_enter, panel.song._drag_leave)

        for target in (self.player, self.debug):     # drop here too
            gui.enable_drop(target, lambda d: self.panels[self.current].song._on_drop(d))

        for panel in self.panels.values():
            panel.status.msg.configure(wraplength=420)
        looks = [("blood" if name.endswith("2") else "bits", t["brand"], frost)
                 for name, t in THEMES.items() for frost in (False, True)]
        self.after(700, self.rain.prewarm, looks)

        self.mode = "Dark"
        self.current = self.TAB_NAMES[0]
        gui._hooks.append(self._paint_chrome)
        self._show(self.current)

    def _paint_logo(self):                     # follows the page accent
        mark = ctk.CTkImage(logo(T["brand"]), size=(30, 30))
        self.brand.configure(image=mark)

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
        shutil.rmtree(gui.WORK_DIR, ignore_errors=True)
        self.destroy()

    def _show(self, name):
        if name != self.current or not self.player.sources:
            self.debug.show_placeholder()      # drop the other page's run details
            panel = self.panels[name]
            if name == self.TAB_NAMES[0]:
                self.player.show({"Original": panel.song.get, "With message": panel.out.get})
            elif name == self.TAB_NAMES[1]:
                self.player.show({"Stego file": panel.song.get})
            else:
                self.player.show({"Stego file": panel.song.get,
                                  "Attacked": panel.attacked_path})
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
        gui.apply_theme(f"{self.mode}{page}")
        self.rain.restyle("blood" if page == 2 else "bits")

    def _paint_chrome(self):
        for switch, value in ((self.nav, self.current), (self.modes, self.mode)):
            if not switch.job:
                switch.index = [v for v, _ in switch.items].index(value)
                switch.x = float(switch.index)
                switch.paint()


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ModernApp().mainloop()