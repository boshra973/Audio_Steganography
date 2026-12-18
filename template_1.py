"""
template_1.py - Accordio-style skin with drifting bits. Needs Pillow. Keep next to gui.py and run:
    python template_1.py
All processing, validation, threading and drag and drop still come from gui.py.
"""
import os
import random
import sys
import tempfile
import time
import wave
import tkinter as tk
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
# one accent per page: amber to hide, ice blue to reveal  (colour, hover)
ACCENTS = (
    {"Light": ("#d99f37", "#c58d28"), "Dark": ("#dca848", "#ecbd62")},
    {"Light": ("#2b86c5", "#2272aa"), "Dark": ("#67c1f0", "#8fd2f6")},
)
THEMES = {}
for mode, p in BASE.items():
    for page, accent in enumerate(ACCENTS):
        colour, hover = accent[mode]
        THEMES[f"{mode}{page}"] = dict(
            p, info=p["text"], brand=colour, accent=colour, accent_hover=hover,
            accent_text="#17180d", btn2=p["tile"], btn2_hover=p["border"],
            seg_sel=colour, seg_sel_hover=hover)
CARD_R, FIELD_R = 18, 8
FONTS = ("Inter", "SF Pro Text", "Segoe UI", "Helvetica Neue", "DejaVu Sans")

gui.THEMES.clear()
gui.THEMES.update(THEMES)
gui.DEFAULT_THEME = "Dark0"
gui.T.clear()
gui.T.update(THEMES["Dark0"])
T, themed = gui.T, gui.themed


class BitRain(tk.Canvas):
    """Blurred columns of 0s and 1s drifting down; near ones are bigger and faster."""

    LAYERS = ((12, 2.6, 70, .5), (16, 1.3, 120, .9), (22, .6, 165, 1.5))

    def __init__(self, master):
        super().__init__(master, highlightthickness=0, bd=0)
        self.drops, self.images, self.size, self.cache = [], [], None, {}
        self.panes, self.frost = [], {}
        self.bind("<Configure>", lambda e: self.build() if (e.width, e.height) != self.size else None)
        self.after(40, self._tick)

    def _sprite(self, size, blur, alpha, colour, pad=0):
        img = Image.new("RGBA", (size * 2 + pad * 2, size * 14 + pad * 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default(size=size)
        rgb = tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))
        for n in range(11):
            draw.text((pad + size // 2, pad + size + n * size * 1.1), self.digits.choice("01"),
                      font=font, fill=rgb + (int(alpha * (n + 2) / 12),))
        return ImageTk.PhotoImage(img.filter(ImageFilter.GaussianBlur(blur)))

    def build(self):
        self.delete("all")
        self.size = (self.winfo_width(), self.winfo_height())
        self.configure(bg=T["bg"])
        self.drops, self.images = [], []
        w, h = max(self.winfo_width(), 1000), max(self.winfo_height(), 740)
        self.images = self._sprites()
        for layer, (size, _blur, _alpha, speed) in enumerate(self.LAYERS):
            for x in range(0, w, size * 4):
                n = random.randrange(4)
                item = self.create_image(x + random.randint(0, size * 2),
                                         random.randint(-size * 14, h),
                                         image=self.images[layer][n], anchor="nw")
                self.drops.append((item, speed, layer, n))
        for pane in self.panes:
            pane.build()

    def _sprites(self, colour=None):
        colour = colour or T["brand"]
        if colour not in self.cache:
            self.digits = random.Random(7)     # same digits in every colour
            self.cache[colour] = [[self._sprite(size, blur, alpha, colour)
                                   for _ in range(4)]
                                  for size, blur, alpha, _speed in self.LAYERS]
        return self.cache[colour]

    def frosted(self):
        """Extra-blurred copies, seen through the glass."""
        colour = T["brand"]
        if colour not in self.frost:
            self.digits = random.Random(7)
            self.frost[colour] = [[self._sprite(size, blur * 1.5 + 4, min(255, alpha + 40),
                                                colour, size)
                                   for _ in range(4)]
                                  for size, blur, alpha, _speed in self.LAYERS]
        return self.frost[colour]

    def prewarm(self, colours):
        if colours:
            self._sprites(colours[0])
            self.after(60, self.prewarm, colours[1:])

    def recolour(self):
        self.configure(bg=T["bg"])
        images = self._sprites()
        for item, _speed, layer, n in self.drops:
            self.itemconfigure(item, image=images[layer][n])
        self.images = images
        for pane in self.panes:
            pane.build()

    def _tick(self):
        h = self.winfo_height()
        for item, speed, _layer, _n in self.drops:
            self.move(item, 0, speed)
            x, y = self.coords(item)
            if y > h:
                self.coords(item, x, -320)
        for pane in self.panes:
            pane.sync()
        self.after(40, self._tick)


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
    """A window in a card: the bits behind show through, heavily blurred."""

    def __init__(self, master, rain, height):
        super().__init__(master, height=master._apply_widget_scaling(height),
                         highlightthickness=0, bd=0)
        self.scale, self.rain = master._apply_widget_scaling, rain
        self.items, self.lines = [], ()
        rain.panes.append(self)
        self.bind("<Configure>", lambda _e: self.build())

    def set_text(self, *lines):
        self.lines = lines
        self.build()

    def build(self):
        self.delete("all")
        self.configure(bg=T["card"])
        images = self.rain.frosted()
        self.items = [(self.create_image(0, -999, image=images[layer][n], anchor="nw"),
                       drop, self.rain.LAYERS[layer][0])
                      for drop, _speed, layer, n in self.rain.drops]
        family = ctk.ThemeManager.theme["CTkFont"]["family"]
        y = self.scale(24)
        for text, size, weight, role in self.lines:
            self.create_text(self.winfo_width() / 2, y, text=text, fill=T[role],
                             font=(family, -round(self.scale(size)), weight))
            y += self.scale(size + 14)
        self.sync()

    def sync(self):
        if not self.winfo_ismapped():
            return
        dx = self.winfo_rootx() - self.rain.winfo_rootx()
        dy = self.winfo_rooty() - self.rain.winfo_rooty()
        for item, drop, pad in self.items:
            x, y = self.rain.coords(drop)
            self.coords(item, x - dx - pad, y - dy - pad)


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
        if w < 20:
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


# ------------------------------------------------------------ audio player
class Player(ctk.CTkFrame):
    """Play, pause and seek 16-bit PCM WAV files. `sources` maps name -> getter."""

    def __init__(self, master):
        super().__init__(master, corner_radius=CARD_R, border_width=1)
        themed(self, fg_color="card", border_color="rim")
        self.sources, self.choice = {}, None
        self.stream = self.data = self.loaded = None
        self.pos, self.frame, self.rate, self.resume = 0, 4, 44100, 0.0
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
        self.play = themed(ctk.CTkButton(self, text="▶", width=48, height=48,
                                         corner_radius=24, command=self.toggle),
                           fg_color="accent", hover_color="accent_hover",
                           text_color="accent_text")
        self.play.pack(pady=(2, 12))
        self._poll()

    def show(self, sources):
        self.stop()
        self.resume = 0.0
        self.sources, self.choice = sources, next(iter(sources))
        if len(sources) > 1:
            self.switch.index, self.switch.x = 0, 0.0
            self.switch.pack()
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
        if self._load() and playing:
            self.toggle()

    def _load(self):
        path = self.sources[self.choice]()
        if not path or not os.path.isfile(path):
            self.info.configure(text="There is no file to play yet.")
            return False
        try:
            version = (path, os.path.getmtime(path))
            if version != self.loaded:
                with wave.open(path, "rb") as w:
                    if w.getsampwidth() != 2:
                        raise ValueError("Only 16-bit PCM WAV can be played.")
                    self.channels, self.rate = w.getnchannels(), w.getframerate()
                    self.data = w.readframes(w.getnframes())
                self.frame, self.loaded = 2 * self.channels, version
                self.pos = min(int(self.resume * self.rate) * self.frame, len(self.data))
                self.resume = 0.0
        except Exception as exc:
            self.info.configure(text=f"Cannot play: {exc}")
            return False
        self.info.configure(text=os.path.basename(path))
        return True

    def toggle(self):
        if self.stream:                        # playing -> pause, position kept
            return self._close()
        if not self._load():
            return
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


# ------------------------------------------------------------ window
class ModernApp(gui.App):
    TITLES = ("Hide a message", "Reveal a message")
    SUBTITLES = ("Choose a song, write your message and protect it with a key.",
                 "Open a stego file and enter the key to read its message.")

    def __init__(self):
        super(gui.App, self).__init__()       # window + drag-and-drop setup
        installed = set(tkfont.families(self))
        family = next((f for f in FONTS if f in installed), "TkDefaultFont")
        ctk.ThemeManager.theme["CTkFont"]["family"] = family

        self.title("Enigma")
        self._set_icon()
        self.geometry("1120x780")
        self.minsize(1000, 740)
        themed(self, fg_color="bg")
        self.rain = BitRain(self)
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
                               self._show, width=320)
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
        self.embed_panel = gui.EmbedPanel(self.stack, self.debug)
        self.decode_panel = gui.DecodePanel(self.stack, self.debug)
        self.panels = dict(zip(self.TAB_NAMES,
                               (self.embed_panel, self.decode_panel)))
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
        self.after(700, self.rain.prewarm,
                   [t["brand"] for t in THEMES.values()])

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

    def _show(self, name):
        if name != self.current or not self.player.sources:
            self.debug.show_placeholder()      # drop the other page's run details
            panel = self.panels[name]
            if name == self.TAB_NAMES[0]:
                self.player.show({"Original": panel.song.get, "With message": panel.out.get})
            else:
                self.player.show({"Stego file": panel.song.get})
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
        gui.apply_theme(f"{self.mode}{self.TAB_NAMES.index(self.current)}")
        self.rain.recolour()

    def _paint_chrome(self):
        for switch, value in ((self.nav, self.current), (self.modes, self.mode)):
            if not switch.job:
                switch.index = [v for v, _ in switch.items].index(value)
                switch.x = float(switch.index)
                switch.paint()


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ModernApp().mainloop()