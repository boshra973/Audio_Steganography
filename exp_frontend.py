"""
modern_backend.py - light/dark redesign of backend.py. Keep next to backend.py and run:
    python modern_backend.py
All processing, validation, threading and drag and drop still come from backend.py.
"""
from tkinter import font as tkfont
import customtkinter as ctk
import backend
# ------------------------------------------------------------ design tokens
def _theme(shell, bg, card, tile, field, border, text, muted, ink, ink_hover,
           on_ink, ok, err):
    return dict(shell=shell, bg=bg, card=card, tile=tile, field=field,
                border=border, text=text, muted=muted, info=text, accent=ink,
                accent_hover=ink_hover, accent_text=on_ink, btn2=tile,
                btn2_hover=border, seg_sel=ink, seg_sel_hover=ink_hover,
                brand="#ee5a2b", ok=ok, err=err)

THEMES = {
    "Light": _theme("#f6f6f5", "#eaeaea", "#ffffff", "#f3f3f2", "#ffffff",
                    "#e4e4e1", "#1d1c17", "#74746e", "#1f1e17", "#3a382c",
                    "#ffffff", "#1f8a55", "#c93a2b"),
    "Dark": _theme("#171715", "#0e0e0d", "#21211e", "#2b2b27", "#1a1a18",
                   "#3a3a35", "#f1f0ea", "#a09f97", "#f1f0ea", "#d6d5cd",
                   "#171715", "#5fcf94", "#ff7b6b"),
}
CARD_R, FIELD_R = 20, 10
FONTS = ("Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue", "DejaVu Sans")

backend.THEMES.clear()
backend.THEMES.update(THEMES)
backend.DEFAULT_THEME = "Light"
backend.T.clear()
backend.T.update(THEMES["Light"])
T, themed = backend.T, backend.themed


# ------------------------------------------------------------ components
def entry(master, **kw):
    e = themed(ctk.CTkEntry(master, height=38, corner_radius=FIELD_R,
                            border_width=1, **kw),
               fg_color="field", border_color="border", text_color="text",
               placeholder_text_color="muted")
    e.bind("<FocusIn>", lambda _e: e.configure(border_color=T["brand"]))
    e.bind("<FocusOut>", lambda _e: e.configure(border_color=T["border"]))
    return e


def textbox(master, **kw):
    return themed(ctk.CTkTextbox(master, border_width=1, corner_radius=FIELD_R, **kw),
                  fg_color="field", border_color="border", text_color="text",
                  scrollbar_button_color="border",
                  scrollbar_button_hover_color="muted")


def pill(master, text, command, height=36, **kw):
    return themed(ctk.CTkButton(master, text=text, command=command, height=height,
                                corner_radius=height // 2, border_width=0, **kw),
                  fg_color="btn2", hover_color="btn2_hover", text_color="text",
                  text_color_disabled="muted")


def primary_button(master, text, command):
    return themed(pill(master, text, command, height=44, font=backend.bold(14)),
                  fg_color="accent", hover_color="accent_hover",
                  text_color="accent_text")


def box(master):
    return ctk.CTkFrame(master, fg_color="transparent")


def card(master, **kw):
    return themed(ctk.CTkFrame(master, corner_radius=CARD_R, **kw), fg_color="card")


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
backend.secondary_button, backend.primary_button = pill, primary_button
backend.FileRow, backend.StatusArea = FileRow, Progress


# ------------------------------------------------------------ window
class ModernApp(backend.App):
    TITLES = ("Hide a message", "Reveal a message")
    SUBTITLES = ("Choose a song, write your message and protect it with a key.",
                 "Open a stego file and enter the key to read its message.")

    def __init__(self):
        super(backend.App, self).__init__()       # window + drag-and-drop setup
        installed = set(tkfont.families(self))
        family = next((f for f in FONTS if f in installed), "TkDefaultFont")
        ctk.ThemeManager.theme["CTkFont"]["family"] = family

        self.title("Audio Steganography")
        self.geometry("1120x780")
        self.minsize(1000, 740)
        themed(self, fg_color="bg")
        shell = themed(ctk.CTkFrame(self, corner_radius=CARD_R), fg_color="shell")
        shell.pack(fill="both", expand=True, padx=16, pady=16)
        shell.columnconfigure(0, weight=3, uniform="col")
        shell.columnconfigure(1, weight=2, uniform="col")
        shell.rowconfigure(2, weight=1)

        # top bar: brand, pill navigation, sun / moon switch
        bar = ctk.CTkFrame(shell, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(16, 8))
        bar.columnconfigure((0, 2), weight=1, uniform="side")
        brand = card(bar)
        brand.grid(row=0, column=0, sticky="w")
        themed(ctk.CTkLabel(brand, text="●", font=ctk.CTkFont(size=22)),
               text_color="brand").pack(side="left", padx=(14, 6), pady=6)
        backend.label(brand, "Stego", font=backend.bold(15)).pack(side="left", padx=(0, 18))

        nav = card(bar)
        nav.grid(row=0, column=1)
        self.nav = {}
        for name in self.TAB_NAMES:
            b = ctk.CTkButton(nav, text=name, width=160, height=36, corner_radius=18,
                              command=lambda n=name: self._show(n))
            b.pack(side="left", padx=4, pady=4)
            self.nav[name] = b

        switch = card(bar)
        switch.grid(row=0, column=2, sticky="e")
        self.modes = {}
        for mode, icon in (("Light", "☀"), ("Dark", "☾")):
            b = ctk.CTkButton(switch, text=icon, width=36, height=36,
                              corner_radius=18, font=ctk.CTkFont(size=18),
                              command=lambda m=mode: self._on_theme(m))
            b.pack(side="left", padx=4, pady=4)
            self.modes[mode] = b

        head = ctk.CTkFrame(shell, fg_color="transparent")
        head.grid(row=1, column=0, columnspan=2, sticky="w", padx=24, pady=(6, 10))
        self.heading = backend.label(head, "", font=ctk.CTkFont(size=30, weight="bold"))
        self.heading.pack(anchor="w")
        self.sub = backend.label(head, "", role="muted")
        self.sub.pack(anchor="w")

        self.stack = card(shell)
        self.stack.grid(row=2, column=0, sticky="nsew", padx=(20, 8), pady=(0, 20))
        self.stack.columnconfigure(0, weight=1)
        self.stack.rowconfigure(0, weight=1)

        self.debug = backend.DebugPanel(shell)
        self.debug.grid(row=2, column=1, sticky="nsew", padx=(8, 20), pady=(0, 20))
        self.debug.configure(corner_radius=CARD_R, border_width=0)
        for child in self.debug.winfo_children():
            if isinstance(child, ctk.CTkLabel):
                child.configure(text="Run details", font=backend.bold(16))

        self.embed_panel = backend.EmbedPanel(self.stack, self.debug)
        self.decode_panel = backend.DecodePanel(self.stack, self.debug)
        self.panels = dict(zip(self.TAB_NAMES,
                               (self.embed_panel, self.decode_panel)))
        for panel in self.panels.values():
            panel.grid(row=0, column=0, sticky="nsew", padx=4, pady=8)
            key = panel.key
            key.configure(border_width=1)
            themed(key, border_color="card")
            backend.enable_drop(panel, panel.song._on_drop,
                            panel.song._drag_enter, panel.song._drag_leave)

        self.mode = "Light"
        self.current = self.TAB_NAMES[0]
        backend._hooks.append(self._paint_chrome)
        self._show(self.current)

    def _show(self, name):
        self.current = name
        self.panels[name].tkraise()
        i = self.TAB_NAMES.index(name)
        self.heading.configure(text=self.TITLES[i])
        self.sub.configure(text=self.SUBTITLES[i])
        self._paint_chrome()

    def _on_theme(self, mode):
        self.mode = mode
        ctk.set_appearance_mode(mode.lower())
        backend.apply_theme(mode)

    def _paint_chrome(self):
        for group, active in ((self.nav, self.current), (self.modes, self.mode)):
            for name, b in group.items():
                on = name == active
                b.configure(fg_color=T["accent"] if on else T["card"],
                            hover_color=T["accent_hover"] if on else T["tile"],
                            text_color=T["accent_text"] if on else T["muted"])


if __name__ == "__main__":
    ctk.set_appearance_mode("light")
    ModernApp().mainloop()