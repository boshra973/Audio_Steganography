"""
gui.py - CustomTkinter front-end for the audio steganography project.

Put this file next to app.py (project root) so `from stego import ...` works.

Install:  pip install customtkinter tkinterdnd2
Run:      python gui.py
Package:  pyinstaller --noconsole --onefile --collect-all customtkinter
                      --collect-all tkinterdnd2 gui.py

Drag and drop needs tkinterdnd2. Without it the app still works (use Browse).
Pick the look with the theme switch in the top-right corner, or change
DEFAULT_THEME below.

Only the BACKEND ADAPTER section touches your project code. It mirrors the flow
of app.py, with the key taken from the GUI. If a name differs in your repo, fix
it there and nothing else in this file needs to change.
"""
import os
import queue
import sys
import threading
import traceback
from tkinter import TclError, filedialog

import customtkinter as ctk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_IMPORTED = True
except Exception:                      # package missing: run without drop support
    DND_IMPORTED = False

# ----------------------------------------------------------------------------
# Settings (same arguments app.py passes to Constants, except the key)
# ----------------------------------------------------------------------------
CONSTANTS_ARGS = (128, 32, (32, 22, 2, 1), 35)
MAX_MSG_BYTES = 128      # first Constants argument: max payload size in bytes

# ----------------------------------------------------------------------------
# Themes. Success is always green and failure always red (as in the CLI);
# everything else comes from the palette.
# ----------------------------------------------------------------------------
OK = "#6fdc8c"
ERR = "#ff6b6b"

THEMES = {
    # palette 1: space indigo / dusty grape / lilac ash / almond silk / parchment
    "Mauve": dict(
        bg="#22223b", card="#2b2c47", field="#22223b", border="#4a4e69",
        text="#f2e9e4", muted="#9a8c98", info="#c9ada7",
        accent="#c9ada7", accent_hover="#ddc3bd", accent_text="#22223b",
        btn2="#363755", btn2_hover="#4a4e69",
        seg_sel="#4a4e69", seg_sel_hover="#5a5f7d", ok=OK, err=ERR),
    # palette 2: ink black / prussian blue / dusk blue / dusty denim / alabaster
    "Midnight": dict(
        bg="#0d1b2a", card="#1b263b", field="#0d1b2a", border="#415a77",
        text="#e0e1dd", muted="#778da9", info="#9db2cc",
        accent="#415a77", accent_hover="#4d6a8c", accent_text="#e0e1dd",
        btn2="#24324a", btn2_hover="#415a77",
        seg_sel="#415a77", seg_sel_hover="#4d6a8c", ok=OK, err=ERR),
    # palette 3: deep space blue ... light blue
    "Ocean": dict(
        bg="#012a4a", card="#013a63", field="#012a4a", border="#2a6f97",
        text="#e3f2f8", muted="#89c2d9", info="#a9d6e5",
        accent="#2c7da0", accent_hover="#468faf", accent_text="#ffffff",
        btn2="#01497c", btn2_hover="#014f86",
        seg_sel="#2a6f97", seg_sel_hover="#2c7da0", ok=OK, err=ERR),
}
DEFAULT_THEME = "Midnight"

T = dict(THEMES[DEFAULT_THEME])    # live palette, updated in place by apply_theme
_themed = []                        # (widget, {option: palette role})
_hooks = []                         # callables that repaint state-dependent colours

if sys.platform.startswith("win"):
    MONO_FAMILY = "Consolas"
elif sys.platform == "darwin":
    MONO_FAMILY = "Menlo"
else:
    MONO_FAMILY = "DejaVu Sans Mono"

dnd_active = False   # set to True once the drag-and-drop library loads


def themed(widget, **roles):
    """Colour `widget` from the palette now, and again on every theme change."""
    _themed.append((widget, roles))
    widget.configure(**{opt: T[role] for opt, role in roles.items()})
    return widget


def apply_theme(name):
    T.clear()
    T.update(THEMES[name])
    for widget, roles in _themed:
        try:
            widget.configure(**{opt: T[role] for opt, role in roles.items()})
        except TclError:
            pass                    # widget no longer exists
    for hook in _hooks:
        hook()


def mono(size=13, bold=False):
    return ctk.CTkFont(family=MONO_FAMILY, size=size,
                       weight="bold" if bold else "normal")


def bold(size=13):
    return ctk.CTkFont(size=size, weight="bold")


# ----------------------------------------------------------------------------
# BACKEND ADAPTER - the only place that calls your own modules.
# It repeats the flow of app.py; the key now comes from the user.
# `rep.stage(done, ceiling, text)` feeds the progress bar.
# ----------------------------------------------------------------------------
def _setup(song_path, key, rep, chips_end):
    """Common steps: constants, WAV reader, chip sequence."""
    import stego.ChipsGenerator as pn
    import stego.Constants as pm
    import stego.wavio as wv

    rep.stage(0.00, 0.05, "Reading the song...")
    consts = pm.Constants(*CONSTANTS_ARGS, key)
    wav = wv.WavIO(consts.max_msg_size_in_bits)
    wav.read_song(song_path)

    rep.stage(0.05, chips_end, "Generating the chip sequence...")
    gen = pn.ChipsGenerator(consts.bit_to_chip, consts.lfsr_bits, consts.lfsr_taps)
    chips = gen.generate_chips(consts.key, wav.final_song_length)
    return consts, wav, chips


def run_embed(song_path, message, key, out_path, rep):
    """Hide `message` in the song and write `out_path`.
    Returns the debugging info to display; raises on failure."""
    import stego.Embedder as em
    import stego.Encoder as enc
    import stego.spreader as sp

    consts, wav, chips = _setup(song_path, key, rep, chips_end=0.35)

    rep.stage(0.35, 0.40, "Encoding the message...")
    encoder = enc.BitEncoder(
        consts.max_payload_size_in_bytes, consts.max_header_size_in_bytes
    )
    encoded = encoder.encode_message(message)

    rep.stage(0.40, 0.45, "Spreading the bits over the chips...")
    spread = sp.Spreader(
        encoded, chips, wav.segments_count, wav.chips_per_segment,
        wav.final_song_length,
    ).spread()

    rep.stage(0.45, 0.92, "Embedding (searching for the best strength)...")
    stego_song = em.Embedder(
        encoded, consts.target_snr, chips, spread,
        wav.segments_count, wav.chips_per_segment, wav.song,
    ).embed()

    rep.stage(0.92, 0.99, "Writing the stego file...")
    wav.write_song(stego_song, out_path)

    return [
        ("Message Bytes", getattr(encoder, "binary_msg_bytes_stream", "n/a")),
        ("Encoder's FCS", getattr(encoder, "fcs", "n/a")),
    ]


def run_decode(stego_path, key, rep):
    """Returns {"ok": bool, "msg": str, "debug": [(name, value), ...]}."""
    import stego.Decoder as dec

    consts, wav, chips = _setup(stego_path, key, rep, chips_end=0.65)

    rep.stage(0.65, 0.97, "Correlating and decoding...")
    decoder = dec.Decoder(
        wav.song, wav.chips_per_segment, wav.segments_count,
        wav.final_song_length, chips,
        consts.max_payload_size_in_bytes + consts.max_header_size_in_bytes,
    )
    status = decoder.decode()
    return {
        "ok": status != -1,
        "msg": decoder.msg,
        "debug": [
            ("Message Bytes", getattr(decoder, "msg_stream", "n/a")),
            ("Decoder's FCS", getattr(decoder, "calculated_fcs", "n/a")),
            ("Stored FCS", getattr(decoder, "stego_fcs", "n/a")),
        ],
    }


# ----------------------------------------------------------------------------
# Worker thread plumbing
# ----------------------------------------------------------------------------
class Reporter:
    """Handed to the backend; thread-safe because it only writes to a queue."""

    def __init__(self, q):
        self._q = q

    def stage(self, done, ceiling, text):
        self._q.put(("stage", done, ceiling, text))


# ----------------------------------------------------------------------------
# Drag and drop
# ----------------------------------------------------------------------------
_drop_targets = []     # (widget, on_drop, on_enter, on_leave)


def _register_tree(widget, on_drop, on_enter, on_leave):
    def drop(event):
        try:
            if on_leave:
                on_leave()
            on_drop(event.data)
        except Exception:
            traceback.print_exc()
        return event.action

    def enter(event):
        try:
            if on_enter:
                on_enter()
        except Exception:
            traceback.print_exc()
        return event.action

    def leave(event):
        try:
            if on_leave:
                on_leave()
        except Exception:
            traceback.print_exc()
        return event.action

    def register(w):
        try:
            w.drop_target_register(DND_FILES)
            w.dnd_bind("<<Drop>>", drop)
            w.dnd_bind("<<DropEnter>>", enter)
            w.dnd_bind("<<DropLeave>>", leave)
        except Exception:
            pass
        for child in w.winfo_children():
            register(child)

    register(widget)


def enable_drop(widget, on_drop, on_enter=None, on_leave=None):
    """Make `widget` and all its children accept dropped files."""
    if not dnd_active:
        return
    _drop_targets.append((widget, on_drop, on_enter, on_leave))
    _register_tree(widget, on_drop, on_enter, on_leave)


def refresh_drops():
    """Register every drop target again. Native file dialogs can leave the
    drop registration broken on some systems, so this runs after Browse."""
    for widget, on_drop, on_enter, on_leave in _drop_targets:
        try:
            _register_tree(widget, on_drop, on_enter, on_leave)
        except Exception:
            pass


# ----------------------------------------------------------------------------
# Small widget factories (all colours come from the palette)
# ----------------------------------------------------------------------------
def label(master, text="", role="text", **kw):
    return themed(ctk.CTkLabel(master, text=text, **kw), text_color=role)


def entry(master, **kw):
    return themed(ctk.CTkEntry(master, height=34, **kw), fg_color="field",
                  border_color="border", text_color="text",
                  placeholder_text_color="muted")


def textbox(master, **kw):
    return themed(ctk.CTkTextbox(master, border_width=1, **kw), fg_color="field",
                  border_color="border", text_color="text")


def secondary_button(master, text, command, **kw):
    return themed(ctk.CTkButton(master, text=text, command=command, border_width=1,
                                **kw),
                  fg_color="btn2", hover_color="btn2_hover", border_color="border",
                  text_color="text")


def primary_button(master, text, command):
    return themed(ctk.CTkButton(master, text=text, command=command, height=42,
                                font=bold(14), corner_radius=10),
                  fg_color="accent", hover_color="accent_hover",
                  text_color="accent_text")


def box(master):
    """Outlined section with a transparent fill."""
    return themed(ctk.CTkFrame(master, fg_color="transparent", corner_radius=10,
                               border_width=2), border_color="border")


# ----------------------------------------------------------------------------
# Debugging panel (fills the space at the bottom)
# ----------------------------------------------------------------------------
class DebugPanel(ctk.CTkFrame):
    """Shows the same debugging prints as app.py, in the app's colours."""

    PLACEHOLDER = "Debugging info from the last run appears here."
    TAGS = ("ok", "err", "info", "text", "muted")

    def __init__(self, master):
        super().__init__(master, corner_radius=12, border_width=1)
        themed(self, fg_color="card", border_color="border")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        label(self, "DEBUGGING INFO", role="muted", font=mono(12, True)).grid(
            row=0, column=0, sticky="w", padx=16, pady=(10, 0))
        self.box = themed(
            ctk.CTkTextbox(self, font=mono(13), wrap="word", state="disabled",
                           fg_color="transparent"),
            text_color="text")
        self.box.grid(row=1, column=0, sticky="nsew", padx=8, pady=(2, 8))
        _hooks.append(self._retag)
        self._retag()
        self.show_placeholder()

    def _retag(self):
        for tag in self.TAGS:
            self.box.tag_config(tag, foreground=T[tag])

    def show(self, lines):
        """`lines` is a list of lines; each line is a list of (text, tag)."""
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        for i, parts in enumerate(lines):
            for text, tag in parts:
                self.box.insert("end", str(text), tag)
            if i < len(lines) - 1:
                self.box.insert("end", "\n")
        self.box.configure(state="disabled")

    def show_placeholder(self):
        self.show([[(self.PLACEHOLDER, "muted")]])

    @staticmethod
    def _debug_lines(items):
        lines = [[], [("Debugging Info:", "text")], []]
        for name, value in items:
            lines.append([(f"{name}: ", "muted"), (value, "text")])
        return lines

    def show_embed_ok(self, items):
        self.show([[("Audio Saved Successfully.", "ok")]] + self._debug_lines(items))

    def show_decode(self, ok, msg, items):
        head = [[("Success:", "ok")] if ok else [("Failure:", "err")],
                [("Decoded Message is: '", "muted"),
                 (msg, "info" if ok else "text"), ("'", "muted")]]
        self.show(head + self._debug_lines(items))

    def show_failure(self, text):
        self.show([[("Failure:", "err")], [(text, "err")]])


# ----------------------------------------------------------------------------
# Input rows
# ----------------------------------------------------------------------------
class FileRow(ctk.CTkFrame):
    """Label + path box + Browse button. mode is 'open' (accepts drops) or 'save'."""

    def __init__(self, master, label_text, mode="open"):
        super().__init__(master, fg_color="transparent", corner_radius=10,
                         border_width=2)
        self.mode = mode
        self.notify = None          # set by the panel: notify(text) shows a warning
        self._hot = False
        self._leave_job = None
        self.columnconfigure(0, weight=1)
        label(self, label_text, anchor="w", font=bold()).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 0))
        hint = ("Drop a .wav here or click Browse..." if mode == "open" and dnd_active
                else "No file selected" if mode == "open" else "Choose where to save...")
        self.entry = entry(self, placeholder_text=hint)
        self.entry.grid(row=1, column=0, sticky="ew", padx=(12, 8), pady=(4, 10))
        secondary_button(self, "Browse...", self._browse, width=90, height=34).grid(
            row=1, column=1, padx=(0, 12), pady=(4, 10))
        _hooks.append(self._paint)
        self._paint()
        if mode == "open":
            enable_drop(self, self._on_drop, self._drag_enter, self._drag_leave)

    # -- hover highlight -------------------------------------------------
    def _paint(self):
        self.configure(border_color=T["info"] if self._hot else T["border"])

    def _set_hot(self, hot):
        self._hot = hot
        self._paint()

    def _drag_enter(self):
        if self._leave_job is not None:
            self.after_cancel(self._leave_job)
            self._leave_job = None
        self._set_hot(True)

    def _drag_leave(self):
        # Moving between child widgets sends Leave then Enter. Wait a moment so
        # the highlight does not flicker or get stuck off.
        if self._leave_job is None:
            self._leave_job = self.after(80, self._end_hover)

    def _end_hover(self):
        self._leave_job = None
        self._set_hot(False)

    # -- choosing a file -------------------------------------------------
    def set_path(self, path):
        self.entry.delete(0, "end")
        self.entry.insert(0, path)

    def _on_drop(self, data):
        if self._leave_job is not None:
            self.after_cancel(self._leave_job)
            self._leave_job = None
        self._set_hot(False)
        try:
            paths = self.tk.splitlist(data)
        except Exception:
            paths = [data]
        if not paths:
            return
        path = os.path.normpath(paths[0])
        if not path.lower().endswith(".wav"):
            if self.notify:
                self.notify(f"Only .wav files can be used: {os.path.basename(path)}")
            return
        self.set_path(path)

    def _browse(self):
        types = [("WAV audio", "*.wav")]
        parent = self.winfo_toplevel()
        if self.mode == "open":
            path = filedialog.askopenfilename(parent=parent, filetypes=types)
        else:
            path = filedialog.asksaveasfilename(parent=parent, defaultextension=".wav",
                                                filetypes=types)
        if path:
            self.set_path(os.path.normpath(path))
        # Native dialogs can break drag and drop; register the targets again.
        self.after(100, refresh_drops)

    def get(self):
        # Strip spaces and the quotes Windows adds with "Copy as path".
        raw = self.entry.get().strip().strip('"')
        return os.path.normpath(raw) if raw else ""


class KeyRow(ctk.CTkFrame):
    """Secret key box with a show/hide switch."""

    def __init__(self, master, label_text="Secret key"):
        super().__init__(master, fg_color="transparent", corner_radius=10,
                         border_width=2)
        themed(self, border_color="border")
        self.columnconfigure(0, weight=1)
        label(self, label_text, anchor="w", font=bold()).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 0))
        self.entry = entry(self, show="*", placeholder_text="Enter the key")
        self.entry.grid(row=1, column=0, sticky="ew", padx=(12, 8), pady=(4, 10))
        self.show = themed(
            ctk.CTkCheckBox(self, text="Show", width=70, command=self._toggle),
            fg_color="accent", hover_color="accent_hover", border_color="border",
            text_color="muted", checkmark_color="accent_text")
        self.show.grid(row=1, column=1, padx=(0, 12), pady=(4, 10))

    def _toggle(self):
        self.entry.configure(show="" if self.show.get() else "*")

    def get(self):
        return self.entry.get()


class StatusArea(ctk.CTkFrame):
    """Text progress bar like `|█████-----| 50%` plus a message line."""

    BAR_LEN = 34

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.bar = ctk.CTkLabel(self, text="", anchor="w", font=mono(15, True))
        self.bar.pack(fill="x")
        self.msg = ctk.CTkLabel(self, text="", anchor="w", justify="left",
                                wraplength=620)
        self.msg.pack(fill="x", pady=(4, 0))
        self._running = False
        self._shown = self._floor = self._ceil = 0.0
        self._bar_state = (0.0, "muted")
        self._msg_state = ("Ready", "muted")
        _hooks.append(self._repaint)
        self.idle()

    # -- painting --------------------------------------------------------
    def _set_bar(self, fraction, role):
        self._bar_state = (fraction, role)
        filled = int(self.BAR_LEN * fraction)
        bar = "█" * filled + "-" * (self.BAR_LEN - filled)
        self.bar.configure(text=f"|{bar}| {fraction:.0%}", text_color=T[role])

    def _set_msg(self, text, role):
        self._msg_state = (text, role)
        self.msg.configure(text=text, text_color=T[role])

    def _repaint(self):
        self._set_bar(*self._bar_state)
        self._set_msg(*self._msg_state)

    # -- states ----------------------------------------------------------
    def idle(self):
        self._running = False
        self._shown = self._floor = self._ceil = 0.0
        self._set_bar(0.0, "muted")
        self._set_msg("Ready", "muted")

    def notice(self, text, role="err"):
        """A message that is not about a run (bad input, rejected file...)."""
        if not self._running:
            self._set_bar(0.0, "muted")
        self._set_msg(text, role)

    def begin(self, text):
        self._shown = self._floor = 0.0
        self._ceil = 0.03
        self._running = True
        self._set_msg(text, "info")
        self._tick()

    def stage(self, done, ceiling, text):
        """Jump to `done`, then creep slowly toward `ceiling` until the next stage."""
        self._floor = max(self._floor, done)
        self._ceil = max(self._ceil, ceiling)
        self._set_msg(text, "info")

    def _tick(self):
        if not self._running:
            return
        if self._shown < self._floor:
            self._shown = min(self._floor,
                              self._shown + max(0.01, (self._floor - self._shown) * 0.2))
        else:
            self._shown += (self._ceil - self._shown) * 0.012
        self._shown = min(self._shown, 0.99)      # 100% only when really finished
        self._set_bar(self._shown, "info")
        self.after(50, self._tick)

    def success(self, text):
        self._running = False
        self._set_bar(1.0, "ok")
        self._set_msg("✔  " + text, "ok")

    def failure(self, text):
        self._running = False
        self._set_bar(self._shown, "err")
        self._set_msg("✖  " + text, "err")


class TaskPanel(ctk.CTkFrame):
    """Runs a job on a worker thread so the window never freezes."""

    def __init__(self, master, debug):
        super().__init__(master, fg_color="transparent")
        self.debug = debug
        self._queue = queue.Queue()
        self._running = False
        self.button = None   # subclasses set these two
        self.status = None

    def run_task(self, work, first_text):
        if self._running:
            return
        self._running = True
        self.button.configure(state="disabled")
        self.status.begin(first_text)
        rep = Reporter(self._queue)

        def target():
            try:
                self._queue.put(("ok", work(rep)))
            except Exception as exc:  # shown in the UI, traceback in the terminal
                traceback.print_exc()
                self._queue.put(("err", exc))

        threading.Thread(target=target, daemon=True).start()
        self.after(50, self._poll)

    def _poll(self):
        finished = None
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            if item[0] == "stage":
                _, done, ceiling, text = item
                self.status.stage(done, ceiling, text)
            else:
                finished = item
                break
        if finished is None:
            self.after(50, self._poll)
            return
        self._running = False
        self.button.configure(state="normal")
        if finished[0] == "ok":
            self.on_success(finished[1])
        else:
            self.on_failure(finished[1])

    def on_success(self, result):
        raise NotImplementedError

    def on_failure(self, exc):
        text = str(exc) or exc.__class__.__name__
        self.status.failure(text)
        self.debug.show_failure(text)


# ----------------------------------------------------------------------------
# Embed tab
# ----------------------------------------------------------------------------
class EmbedPanel(TaskPanel):
    def __init__(self, master, debug):
        super().__init__(master, debug)
        pad = {"padx": 18, "pady": (10, 0)}

        self.song = FileRow(self, "1. Cover song (16-bit PCM stereo WAV)")
        self.song.pack(fill="x", **pad)

        msg_box = box(self)
        msg_box.pack(fill="x", **pad)
        head = ctk.CTkFrame(msg_box, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(8, 0))
        label(head, "2. Secret message", anchor="w", font=bold()).pack(side="left")
        self.counter = ctk.CTkLabel(head, text="")
        self.counter.pack(side="right")
        self.message = textbox(msg_box, height=64)
        self.message.pack(fill="x", padx=12, pady=(4, 10))
        self.message.bind("<KeyRelease>", lambda _e: self._update_counter())
        _hooks.append(self._update_counter)
        self._update_counter()

        self.key = KeyRow(self, "3. Secret key")
        self.key.pack(fill="x", **pad)

        self.out = FileRow(self, "4. Save the stego file as", mode="save")
        self.out.pack(fill="x", **pad)

        self.button = primary_button(self, "Hide message", self._on_click)
        self.button.pack(fill="x", padx=18, pady=(14, 0))

        self.status = StatusArea(self)
        self.status.pack(fill="x", padx=18, pady=(12, 12))
        self.song.notify = lambda text: self.status.notice(text, "err")

    def _message_text(self):
        return self.message.get("1.0", "end").rstrip("\n")

    def _update_counter(self):
        used = len(self._message_text().encode("utf-8"))
        self.counter.configure(text=f"{used} / {MAX_MSG_BYTES} bytes",
                               text_color=T["err"] if used > MAX_MSG_BYTES else T["muted"])

    def _validate(self, song, text, key, out):
        if not song or not os.path.isfile(song):
            return "Choose an existing song file."
        if not song.lower().endswith(".wav"):
            return "The song must be a .wav file."
        if not text:
            return "Type a message to hide."
        if len(text.encode("utf-8")) > MAX_MSG_BYTES:
            return f"The message is longer than {MAX_MSG_BYTES} bytes."
        if not key:
            return "Enter a secret key."
        if not out:
            return "Choose where to save the output file."
        if not os.path.isdir(os.path.dirname(out) or "."):
            return "The output folder does not exist."
        if os.path.abspath(out) == os.path.abspath(song):
            return "The output must be a different file from the input."
        return None

    def _on_click(self):
        song, text = self.song.get(), self._message_text()
        key, out = self.key.get(), self.out.get()
        problem = self._validate(song, text, key, out)
        if problem:
            self.status.notice(problem, "err")
            return
        self._out_path = out
        self.run_task(lambda rep: run_embed(song, text, key, out, rep), "Starting...")

    def on_success(self, debug_items):
        self.status.success(f"Done. Saved to {self._out_path}")
        self.debug.show_embed_ok(debug_items)


# ----------------------------------------------------------------------------
# Decode tab
# ----------------------------------------------------------------------------
class DecodePanel(TaskPanel):
    def __init__(self, master, debug):
        super().__init__(master, debug)
        pad = {"padx": 18, "pady": (10, 0)}

        self.song = FileRow(self, "1. Stego file (WAV)")
        self.song.pack(fill="x", **pad)

        self.key = KeyRow(self, "2. Secret key")
        self.key.pack(fill="x", **pad)

        self.button = primary_button(self, "Reveal message", self._on_click)
        self.button.pack(fill="x", padx=18, pady=(14, 0))

        self.status = StatusArea(self)
        self.status.pack(fill="x", padx=18, pady=(12, 0))
        self.song.notify = lambda text: self.status.notice(text, "err")

        result_box = box(self)
        result_box.pack(fill="x", padx=18, pady=(10, 12))
        head = ctk.CTkFrame(result_box, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(8, 0))
        label(head, "Recovered message", anchor="w", font=bold()).pack(side="left")
        secondary_button(head, "Copy", self._copy, width=64, height=26).pack(side="right")
        self.result = textbox(result_box, height=64, state="disabled")
        themed(self.result, text_color="info")
        self.result.pack(fill="x", padx=12, pady=(4, 10))

    def _set_result(self, text):
        self.result.configure(state="normal")
        self.result.delete("1.0", "end")
        self.result.insert("1.0", text)
        self.result.configure(state="disabled")

    def _copy(self):
        text = self.result.get("1.0", "end").rstrip("\n")
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.status.notice("Message copied to the clipboard.", "muted")

    def _on_click(self):
        song, key = self.song.get(), self.key.get()
        if not song or not os.path.isfile(song):
            self.status.notice("Choose an existing stego file.", "err")
            return
        if not key:
            self.status.notice("Enter the secret key.", "err")
            return
        self._set_result("")
        self.run_task(lambda rep: run_decode(song, key, rep), "Starting...")

    def on_success(self, result):
        if result["ok"]:
            self._set_result(result["msg"])
            self.status.success("Message recovered. The checksum matches.")
        else:
            self._set_result("")
            self.status.failure(
                "No valid message found. The key may be wrong, the file may have "
                "been altered, or it does not contain a hidden message.")
        self.debug.show_decode(result["ok"], result["msg"], result["debug"])

    def on_failure(self, exc):
        self._set_result("")
        super().on_failure(exc)


# ----------------------------------------------------------------------------
# Main window
# ----------------------------------------------------------------------------
if DND_IMPORTED:
    class _Root(ctk.CTk, TkinterDnD.DnDWrapper):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            global dnd_active
            try:
                self.TkdndVersion = TkinterDnD._require(self)
                dnd_active = True
            except Exception:
                dnd_active = False
else:
    class _Root(ctk.CTk):
        pass


def _segmented(master, values, command):
    return themed(
        ctk.CTkSegmentedButton(master, values=values, command=command, height=32),
        fg_color="card", selected_color="seg_sel", selected_hover_color="seg_sel_hover",
        unselected_color="card", unselected_hover_color="btn2_hover", text_color="text")


class App(_Root):
    TAB_NAMES = ("Hide a message", "Reveal a message")

    def __init__(self):
        super().__init__()
        self.title("Audio Steganography")
        self.geometry("740x900")
        self.minsize(680, 780)
        themed(self, fg_color="bg")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)       # the debug panel takes the spare space

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 6))
        header.columnconfigure(0, weight=1)
        label(header, "Audio Steganography", font=ctk.CTkFont(size=24, weight="bold")
              ).grid(row=0, column=0, sticky="w")
        label(header, "Hide a secret message inside a song, and get it back "
                      "with the key.", role="muted").grid(row=1, column=0, sticky="w")
        self.theme_switch = _segmented(header, list(THEMES), self._on_theme)
        self.theme_switch.grid(row=0, column=1, rowspan=2, sticky="e")
        self.theme_switch.set(DEFAULT_THEME)

        self.tabs = _segmented(self, list(self.TAB_NAMES), self._show)
        self.tabs.grid(row=1, column=0, sticky="ew", padx=20, pady=(8, 8))

        self.stack = themed(
            ctk.CTkFrame(self, corner_radius=12, border_width=1),
            fg_color="card", border_color="border")
        self.stack.grid(row=2, column=0, sticky="ew", padx=20)
        self.stack.columnconfigure(0, weight=1)

        self.debug = DebugPanel(self)
        self.debug.grid(row=3, column=0, sticky="nsew", padx=20, pady=(12, 16))

        self.embed_panel = EmbedPanel(self.stack, self.debug)
        self.decode_panel = DecodePanel(self.stack, self.debug)
        self.panels = {self.TAB_NAMES[0]: self.embed_panel,
                       self.TAB_NAMES[1]: self.decode_panel}
        for panel in self.panels.values():
            panel.grid(row=0, column=0, sticky="nsew")
        self.tabs.set(self.TAB_NAMES[0])
        self._show(self.TAB_NAMES[0])

        # Dropping a file anywhere on a tab fills that tab's input file.
        for panel in self.panels.values():
            enable_drop(panel, panel.song._on_drop,
                        panel.song._drag_enter, panel.song._drag_leave)

    def _show(self, name):
        self.panels[name].tkraise()

    def _on_theme(self, name):
        apply_theme(name)


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("green")
    App().mainloop()