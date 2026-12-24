"""Cat-themed desktop interface for MeowTorrent.

The layout follows a familiar torrent-client structure (toolbar, filter
sidebar, transfer list, and details tabs). Downloads run in a worker thread,
and progress events are applied to Tk widgets on the main thread.
"""

from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from download_service import download_torrent


THEMES = {
    "dark": {
        "bg": "#110f1f",
        "toolbar": "#18152b",
        "sidebar": "#161326",
        "card": "#1f1a35",
        "card_alt": "#272040",
        "selected": "#2b2448",
        "border": "#352d52",
        "text": "#f7efe5",
        "muted": "#b3a2cc",
        "accent": "#ff8f7e",
        "accent_hover": "#ffa89a",
        "on_accent": "#23172c",
        "accent_soft": "#342744",
        "accent_soft_hover": "#433356",
        "on_accent_soft": "#f7efe5",
        "trough": "#151126",
        "disabled_bg": "#2d2740",
        "disabled_text": "#a99ebe",
        "illustration_bg": "#241e38",
        "illustration_border": "#4a3d65",
        "shelf": "#443858",
        "shelf_highlight": "#b29bcf",
        "moon": "#f6d8a0",
        "star": "#e8dcff",
    },
    "light": {
        "bg": "#fff7ed",
        "toolbar": "#fffdfa",
        "sidebar": "#fdf2e8",
        "card": "#ffffff",
        "card_alt": "#fbf2ea",
        "selected": "#fbe6dd",
        "border": "#e8d9ce",
        "text": "#35273c",
        "muted": "#6f5f78",
        "accent": "#b74b3f",
        "accent_hover": "#a13f34",
        "on_accent": "#ffffff",
        "accent_soft": "#fae3da",
        "accent_soft_hover": "#f3d1c6",
        "on_accent_soft": "#4a2c30",
        "trough": "#f1e4dc",
        "disabled_bg": "#e9dfd9",
        "disabled_text": "#74676f",
        "illustration_bg": "#f6e9df",
        "illustration_border": "#ddc6b6",
        "shelf": "#e6d2c5",
        "shelf_highlight": "#b99583",
        "moon": "#e7b563",
        "star": "#d7b6d9",
    },
}


class MeowTorrentApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("MeowTorrent")
        self.root.geometry("980x720")
        self.root.minsize(820, 640)

        self.theme_name = "dark"
        self.palette = THEMES[self.theme_name]
        self._themed_widgets: list[tuple[tk.Widget, dict[str, str]]] = []

        self.torrent_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.percent = tk.StringVar(value="—")
        self.status = tk.StringVar(
            value="Choose both paths to get your download ready."
        )
        self.detail_torrent = tk.StringVar(value="Not selected")
        self.detail_output = tk.StringVar(value="Not selected")
        self.detail_action = tk.StringVar(
            value="Choose both paths to start a download."
        )
        self.peer_count = tk.StringVar(value="Connected peers: 0")
        self.download_events: queue.Queue[tuple[str, dict]] = queue.Queue()
        self.download_running = False
        self.download_started = False
        self.download_phase = "idle"
        self.completed_pieces = 0
        self.total_pieces = 0
        self.connected_peers = 0
        self.download_thread: threading.Thread | None = None
        self.mascot_state = "idle"
        self.mascot_frame = 0
        self.mascot_caption = tk.StringVar(value="Curled up and dreaming.")
        self._mascot_sprites: dict[str, list[tk.PhotoImage]] = {}
        self._mascot_playlist: list[str] = ["sleeping"]
        self._mascot_repeat_from = 0
        self._mascot_sequence_index = 0

        self.active_filter = "all"
        self.active_tab = "general"

        self.style = ttk.Style(self.root)
        if "clam" in self.style.theme_names():
            self.style.theme_use("clam")

        self._build_layout()
        self._load_mascot_sprites()
        self._draw_mascot()
        self.torrent_path.trace_add("write", self._refresh_ready_state)
        self.output_path.trace_add("write", self._refresh_ready_state)
        self._refresh_ready_state()
        self._apply_theme()
        self.root.after(140, self._animate_mascot)

    def _themed(self, widget, **options):
        """Register a widget option mapping against palette keys."""
        self._themed_widgets.append((widget, options))
        return widget

    def _apply_theme(self) -> None:
        """Apply the active palette to every widget and ttk style at once."""
        palette = self.palette
        self.root.configure(background=palette["bg"])

        for widget, options in self._themed_widgets:
            widget.configure(
                **{option: palette[key] for option, key in options.items()}
            )

        self._configure_styles(palette)
        self.theme_button.configure(
            text="Switch to light" if self.theme_name == "dark" else "Switch to dark"
        )
        self._refresh_filter_buttons()
        self._refresh_tab_buttons()
        self._refresh_transfer_row()
        self._draw_paw()
        self._draw_mascot()

    def _switch_theme(self, theme_name: str | None = None) -> None:
        """Toggle between dark and light themes and repaint immediately."""
        if theme_name is None:
            theme_name = "light" if self.theme_name == "dark" else "dark"
        self.theme_name = theme_name
        self.palette = THEMES[theme_name]
        self._apply_theme()

    def _configure_styles(self, palette: dict[str, str]) -> None:
        self.style.configure(
            "Meow.TButton",
            background=palette["accent"],
            foreground=palette["on_accent"],
            borderwidth=0,
            padding=(14, 8),
            font=("Segoe UI", 9, "bold"),
            focuscolor=palette["accent"],
        )
        self.style.map(
            "Meow.TButton",
            background=[
                ("active", palette["accent_hover"]),
                ("disabled", palette["disabled_bg"]),
            ],
            foreground=[("disabled", palette["disabled_text"])],
        )
        self.style.configure(
            "Tool.TButton",
            background=palette["card"],
            foreground=palette["text"],
            borderwidth=1,
            bordercolor=palette["border"],
            lightcolor=palette["card"],
            darkcolor=palette["card"],
            padding=(11, 7),
            font=("Segoe UI", 9, "bold"),
            focuscolor=palette["accent"],
        )
        self.style.map(
            "Tool.TButton",
            background=[
                ("pressed", palette["accent_soft_hover"]),
                ("active", palette["accent_soft"]),
            ],
            foreground=[
                ("pressed", palette["on_accent_soft"]),
                ("active", palette["on_accent_soft"]),
            ],
        )
        self.style.configure(
            "Toggle.TButton",
            background=palette["card"],
            foreground=palette["text"],
            borderwidth=1,
            bordercolor=palette["border"],
            lightcolor=palette["card"],
            darkcolor=palette["card"],
            padding=(11, 7),
            font=("Segoe UI", 9, "bold"),
            focuscolor=palette["accent"],
        )
        self.style.map(
            "Toggle.TButton",
            background=[
                ("pressed", palette["accent_soft_hover"]),
                ("active", palette["accent_soft"]),
            ],
            foreground=[
                ("pressed", palette["on_accent_soft"]),
                ("active", palette["on_accent_soft"]),
            ],
        )
        self.style.configure(
            "Meow.Horizontal.TProgressbar",
            troughcolor=palette["trough"],
            background=palette["accent"],
            bordercolor=palette["trough"],
            lightcolor=palette["accent"],
            darkcolor=palette["accent"],
        )

    def _build_layout(self) -> None:
        self.root.grid_rowconfigure(2, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        self._build_toolbar()
        self._build_separator(row=1)
        self._build_main_area()
        self._build_status_bar()

    def _build_separator(self, row: int) -> None:
        line = self._themed(
            tk.Frame(self.root, height=1, highlightthickness=0, bd=0),
            background="border",
        )
        line.grid(row=row, column=0, sticky="ew")

    def _build_toolbar(self) -> None:
        toolbar = self._themed(
            tk.Frame(self.root, padx=14, pady=10),
            background="toolbar",
        )
        toolbar.grid(row=0, column=0, sticky="ew")

        brand = self._themed(tk.Frame(toolbar), background="toolbar")
        brand.pack(side="left", padx=(0, 14))
        self.paw_canvas = self._themed(
            tk.Canvas(
                brand,
                width=22,
                height=18,
                highlightthickness=0,
                bd=0,
            ),
            background="toolbar",
        )
        self.paw_canvas.pack(side="left", padx=(0, 7))
        self._themed(
            tk.Label(
                brand,
                text="MEOWTORRENT",
                font=("Segoe UI", 11, "bold"),
            ),
            background="toolbar",
            foreground="accent",
        ).pack(side="left")

        actions = self._themed(tk.Frame(toolbar), background="toolbar")
        actions.pack(side="left")

        self.torrent_button = ttk.Button(
            actions,
            text="Add torrent",
            style="Tool.TButton",
            command=self._choose_torrent,
            cursor="hand2",
        )
        self.torrent_button.pack(side="left", padx=(0, 6))
        self.output_button = ttk.Button(
            actions,
            text="Save location",
            style="Tool.TButton",
            command=self._choose_output,
            cursor="hand2",
        )
        self.output_button.pack(side="left", padx=(0, 6))
        self.start_button = ttk.Button(
            actions,
            text="Start download",
            style="Meow.TButton",
            state="disabled",
            command=self._start_download,
        )
        self.start_button.pack(side="left")

        self.theme_button = ttk.Button(
            toolbar,
            text="Switch to light",
            style="Toggle.TButton",
            command=self._switch_theme,
            cursor="hand2",
        )
        self.theme_button.pack(side="right")

    def _build_main_area(self) -> None:
        main = self._themed(tk.Frame(self.root, padx=14, pady=12), background="bg")
        main.grid(row=2, column=0, sticky="nsew")
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, minsize=212)
        main.grid_columnconfigure(1, weight=1)

        self._build_sidebar(main)
        self._build_content(main)

    def _build_sidebar(self, parent: tk.Widget) -> None:
        sidebar = self._themed(
            tk.Frame(
                parent,
                padx=12,
                pady=14,
                highlightthickness=1,
            ),
            background="sidebar",
            highlightbackground="border",
            highlightcolor="border",
        )
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(7, weight=1)

        self._themed(
            tk.Label(
                sidebar,
                text="FILTERS",
                font=("Segoe UI", 8, "bold"),
            ),
            background="sidebar",
            foreground="muted",
        ).grid(row=0, column=0, sticky="w", padx=4, pady=(0, 6))

        self.filter_buttons: dict[str, tk.Button] = {}
        filter_specs = (
            ("all", "All"),
            ("active", "Active"),
        )
        for row, (key, label) in enumerate(filter_specs, start=1):
            button = tk.Button(
                sidebar,
                text=label,
                anchor="w",
                relief="flat",
                bd=0,
                highlightthickness=0,
                padx=12,
                pady=7,
                font=("Segoe UI", 9, "bold"),
                command=lambda k=key: self._select_filter(k),
                cursor="hand2",
            )
            self._themed(
                button,
                background="sidebar",
                foreground="text",
                activebackground="accent_soft",
                activeforeground="on_accent_soft",
            )
            button.grid(row=row, column=0, sticky="ew", pady=1)
            self.filter_buttons[key] = button

        divider = self._themed(
            tk.Frame(sidebar, height=1, bd=0, highlightthickness=0),
            background="border",
        )
        divider.grid(row=3, column=0, sticky="ew", padx=4, pady=9)

        for row, label in enumerate(
            ("Completed (soon)", "Paused (soon)", "Errored (soon)"), start=4
        ):
            disabled = tk.Button(
                sidebar,
                text=label,
                state="disabled",
                anchor="w",
                relief="flat",
                bd=0,
                highlightthickness=0,
                padx=12,
                pady=6,
                font=("Segoe UI", 9),
            )
            self._themed(
                disabled,
                background="sidebar",
                foreground="disabled_text",
                disabledforeground="disabled_text",
                activebackground="sidebar",
                activeforeground="disabled_text",
            )
            disabled.grid(row=row, column=0, sticky="ew", pady=1)

        mascot_wrap = self._themed(tk.Frame(sidebar), background="sidebar")
        mascot_wrap.grid(row=7, column=0, sticky="sew", pady=(12, 0))
        self._themed(
            tk.Label(
                mascot_wrap,
                text="One cozy download\nat a time.",
                font=("Segoe UI", 9),
                justify="left",
            ),
            background="sidebar",
            foreground="muted",
        ).pack(anchor="w", padx=4, pady=(0, 4))
        self.mascot_canvas = self._themed(
            tk.Canvas(
                mascot_wrap,
                width=194,
                height=150,
                highlightthickness=0,
                bd=0,
            ),
            background="sidebar",
        )
        self.mascot_canvas.pack(anchor="w", padx=2)
        self._themed(
            tk.Label(
                mascot_wrap,
                textvariable=self.mascot_caption,
                font=("Segoe UI", 8, "bold"),
                anchor="w",
            ),
            background="sidebar",
            foreground="accent",
        ).pack(anchor="w", padx=4, pady=(3, 0))

    def _build_content(self, parent: tk.Widget) -> None:
        content = self._themed(tk.Frame(parent), background="bg")
        content.grid(row=0, column=1, sticky="nsew")
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self._build_transfer_list(content)
        self._build_details(content)

    def _build_transfer_list(self, parent: tk.Widget) -> None:
        card = self._themed(
            tk.Frame(parent, highlightthickness=1),
            background="card",
            highlightbackground="border",
            highlightcolor="border",
        )
        card.grid(row=0, column=0, sticky="nsew")

        header = self._themed(
            tk.Frame(card, padx=14, pady=8),
            background="card_alt",
        )
        header.pack(fill="x")
        self._configure_transfer_columns(header)
        for column, label in enumerate(("Name", "Status", "Progress")):
            self._themed(
                tk.Label(
                    header,
                    text=label,
                    font=("Segoe UI", 8, "bold"),
                    anchor="w",
                ),
                background="card_alt",
                foreground="muted",
            ).grid(
                row=0,
                column=column,
                sticky="ew",
                padx=(0 if column == 0 else 10, 0),
            )

        self.list_body = self._themed(tk.Frame(card), background="card")
        self.list_body.pack(fill="both", expand=True)

        self.row_frame = self._themed(
            tk.Frame(self.list_body, padx=14, pady=13),
            background="selected",
        )
        self._configure_transfer_columns(self.row_frame)
        self.row_name = self._themed(
            tk.Label(
                self.row_frame,
                text="No torrent selected",
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            ),
            background="selected",
            foreground="text",
        )
        self.row_name.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.row_status = self._themed(
            tk.Label(
                self.row_frame,
                text="Idle",
                font=("Segoe UI", 9),
                anchor="w",
            ),
            background="selected",
            foreground="muted",
        )
        self.row_status.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        progress_cell = self._themed(tk.Frame(self.row_frame), background="selected")
        progress_cell.grid(row=0, column=2, sticky="ew")
        self.progress = ttk.Progressbar(
            progress_cell,
            mode="determinate",
            maximum=100,
            value=0,
            style="Meow.Horizontal.TProgressbar",
        )
        self.progress.pack(side="left", fill="x", expand=True, pady=4)
        self.percent_label = self._themed(
            tk.Label(
                progress_cell,
                textvariable=self.percent,
                font=("Segoe UI", 9, "bold"),
                width=4,
                anchor="e",
            ),
            background="selected",
            foreground="accent",
        )
        self.percent_label.pack(side="right", padx=(8, 0))

        self.empty_frame = self._themed(tk.Frame(self.list_body), background="card")
        self.empty_title = self._themed(
            tk.Label(
                self.empty_frame,
                text="No active downloads yet",
                font=("Segoe UI", 11, "bold"),
            ),
            background="card",
            foreground="text",
        )
        self.empty_title.pack(pady=(48, 6))
        self._themed(
            tk.Label(
                self.empty_frame,
                text=(
                    "Choose a torrent and save location, then start a download."
                ),
                font=("Segoe UI", 9),
            ),
            background="card",
            foreground="muted",
        ).pack()

    def _configure_transfer_columns(self, frame: tk.Frame) -> None:
        frame.grid_columnconfigure(0, weight=4, uniform="transfer")
        frame.grid_columnconfigure(1, weight=3, uniform="transfer")
        frame.grid_columnconfigure(2, weight=2, uniform="transfer")

    def _build_details(self, parent: tk.Widget) -> None:
        self.details_card = self._themed(
            tk.Frame(parent, highlightthickness=1),
            background="card",
            highlightbackground="border",
            highlightcolor="border",
        )
        self.details_card.grid(row=1, column=0, sticky="ew", pady=(12, 0))

        tab_bar = self._themed(
            tk.Frame(self.details_card, padx=10, pady=8),
            background="card",
        )
        tab_bar.pack(fill="x")

        self.tab_buttons: dict[str, tk.Button] = {}
        for key, label in (("general", "General"), ("peers", "Peers")):
            button = tk.Button(
                tab_bar,
                text=label,
                relief="flat",
                bd=0,
                highlightthickness=0,
                padx=14,
                pady=7,
                font=("Segoe UI", 9, "bold"),
                command=lambda k=key: self._select_tab(k),
                cursor="hand2",
            )
            self._themed(
                button,
                background="card",
                foreground="muted",
                activebackground="accent_soft",
                activeforeground="on_accent_soft",
            )
            button.pack(side="left", padx=(0, 3))
            self.tab_buttons[key] = button

        tab_line = self._themed(
            tk.Frame(self.details_card, height=1, bd=0, highlightthickness=0),
            background="border",
        )
        tab_line.pack(fill="x")

        self.tab_container = self._themed(
            tk.Frame(self.details_card, padx=14, pady=12),
            background="card",
        )
        self.tab_container.pack(fill="both", expand=True)
        self.tab_container.grid_rowconfigure(0, weight=1)
        self.tab_container.grid_columnconfigure(0, weight=1)
        self.tab_container.bind("<Configure>", self._resize_detail_text)

        self.detail_value_labels: list[tk.Label] = []

        self.general_panel = self._themed(
            tk.Frame(self.tab_container), background="card"
        )
        self.general_panel.grid(row=0, column=0, sticky="nsew")
        self.general_panel.grid_columnconfigure(1, weight=1)

        rows = (
            ("Torrent file", self.detail_torrent, "text"),
            ("Save location", self.detail_output, "text"),
            ("Status", self.status, "text"),
            ("Download action", self.detail_action, "muted"),
        )
        for row, (label_text, variable, value_color) in enumerate(rows):
            self._themed(
                tk.Label(
                    self.general_panel,
                    text=label_text,
                    font=("Segoe UI", 9, "bold"),
                    anchor="nw",
                ),
                background="card",
                foreground="muted",
            ).grid(row=row, column=0, sticky="nw", padx=(0, 16), pady=3)
            value = self._themed(
                tk.Label(
                    self.general_panel,
                    textvariable=variable,
                    font=("Segoe UI", 9),
                    anchor="w",
                    justify="left",
                ),
                background="card",
                foreground=value_color,
            )
            value.grid(row=row, column=1, sticky="ew", pady=3)
            self.detail_value_labels.append(value)

        self.peers_panel = self._themed(
            tk.Frame(self.tab_container), background="card"
        )
        self.peers_panel.grid(row=0, column=0, sticky="nsew")
        self.peers_panel.grid_remove()
        self._themed(
            tk.Label(
                self.peers_panel,
                text="No peer details yet",
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            ),
            background="card",
            foreground="text",
        ).pack(anchor="w", pady=(2, 4))
        self.peers_note = self._themed(
            tk.Label(
                self.peers_panel,
                textvariable=self.peer_count,
                font=("Segoe UI", 9),
                anchor="w",
                justify="left",
            ),
            background="card",
            foreground="muted",
        )
        self.peers_note.pack(anchor="w", fill="x")

        self._select_tab("general")

    def _build_status_bar(self) -> None:
        self._build_separator(row=3)
        statusbar = self._themed(
            tk.Frame(self.root, padx=14, pady=6),
            background="toolbar",
        )
        statusbar.grid(row=4, column=0, sticky="ew")
        self._themed(
            tk.Label(
                statusbar,
                textvariable=self.status,
                font=("Segoe UI", 9),
                anchor="w",
            ),
            background="toolbar",
            foreground="muted",
        ).pack(side="left", fill="x", expand=True)
        self._themed(
            tk.Label(
                statusbar,
                text="Single-file downloads",
                font=("Segoe UI", 9, "bold"),
            ),
            background="toolbar",
            foreground="accent",
        ).pack(side="right")

    def _resize_detail_text(self, event) -> None:
        wrap = max(200, event.width - 170)
        for label in self.detail_value_labels:
            label.configure(wraplength=wrap)
        self.peers_note.configure(wraplength=max(200, event.width - 20))

    def _refresh_filter_buttons(self) -> None:
        palette = self.palette
        for name, button in self.filter_buttons.items():
            selected = name == self.active_filter
            button.configure(
                background=palette["accent_soft"] if selected else palette["sidebar"],
                foreground=palette["on_accent_soft"] if selected else palette["text"],
                activebackground=(
                    palette["accent_soft_hover"]
                    if selected
                    else palette["accent_soft"]
                ),
                activeforeground=palette["on_accent_soft"],
            )

    def _refresh_tab_buttons(self) -> None:
        palette = self.palette
        for name, button in self.tab_buttons.items():
            selected = name == self.active_tab
            button.configure(
                background=palette["accent_soft"] if selected else palette["card"],
                foreground=(
                    palette["on_accent_soft"] if selected else palette["muted"]
                ),
                activebackground=(
                    palette["accent_soft_hover"]
                    if selected
                    else palette["accent_soft"]
                ),
                activeforeground=palette["on_accent_soft"],
            )

    def _refresh_transfer_row(self) -> None:
        palette = self.palette
        torrent = self.torrent_path.get().strip()
        output = self.output_path.get().strip()

        if self.active_filter == "active" and not self.download_running:
            self.row_frame.pack_forget()
            self.empty_frame.pack(fill="both", expand=True)
            return

        self.empty_frame.pack_forget()
        self.row_frame.pack(fill="x")

        if self.download_started:
            name = Path(torrent).name if torrent else "Selected torrent"
            row_status = self._phase_label(self.download_phase)
            name_color = palette["text"]
            progress = (
                min(100, (self.completed_pieces / self.total_pieces) * 100)
                if self.total_pieces > 0
                else 0
            )
            percent = f"{progress:.0f}%"
            percent_color = palette["accent"]
        elif not torrent:
            name = "No torrent selected"
            row_status = "Idle"
            percent = "—"
            progress = 0
            name_color = palette["muted"]
            percent_color = palette["muted"]
        elif not output:
            name = Path(torrent).name
            row_status = "Choose a save location"
            percent = "0%"
            progress = 0
            name_color = palette["text"]
            percent_color = palette["accent"]
        else:
            name = Path(torrent).name
            row_status = "Ready"
            percent = "0%"
            progress = 0
            name_color = palette["text"]
            percent_color = palette["accent"]

        self.row_name.configure(text=name, foreground=name_color)
        self.row_status.configure(text=row_status, foreground=palette["muted"])
        self.percent.set(percent)
        self.percent_label.configure(foreground=percent_color)
        self.progress.configure(value=progress)

    def _refresh_details(self) -> None:
        torrent = self.torrent_path.get().strip()
        output = self.output_path.get().strip()
        self.detail_torrent.set(torrent if torrent else "Not selected")
        self.detail_output.set(output if output else "Not selected")

    def _select_filter(self, name: str) -> None:
        if name not in ("all", "active"):
            return
        self.active_filter = name
        self._refresh_filter_buttons()
        self._refresh_transfer_row()

    def _select_tab(self, name: str) -> None:
        if name == "peers":
            self.general_panel.grid_remove()
            self.peers_panel.grid()
        else:
            name = "general"
            self.peers_panel.grid_remove()
            self.general_panel.grid()
        self.active_tab = name
        self._refresh_tab_buttons()

    def _draw_paw(self) -> None:
        palette = self.palette
        canvas = self.paw_canvas
        canvas.delete("all")
        canvas.create_oval(5, 8, 17, 16, fill=palette["accent"], outline="")
        canvas.create_oval(1, 5, 5, 9, fill=palette["accent"], outline="")
        canvas.create_oval(6, 1, 10, 5, fill=palette["accent"], outline="")
        canvas.create_oval(12, 1, 16, 5, fill=palette["accent"], outline="")
        canvas.create_oval(17, 5, 21, 9, fill=palette["accent"], outline="")

    def _load_mascot_sprites(self) -> None:
        """Load every frame from the source GIFs and keep Tk image refs alive."""
        root_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        sprite_dir = root_dir / "assets" / "mascot" / "tmpydlakwwy"
        files = {
            "idle": "0_0_idle.gif",
            "idle_to_sleep": "1_3_idle_to_sleep.gif",
            "sleeping": "2_4_sleeping.gif",
            "sleep_to_idle": "3_5_sleep_to_idle.gif",
            "walking_left": "4_6_walking_left.gif",
            "walking_right": "5_7_walking_right.gif",
            "falling": "6_1_falling.gif",
            "dragging": "7_2_draging.gif",
        }
        for action, filename in files.items():
            path = sprite_dir / filename
            frames: list[tk.PhotoImage] = []
            for index in range(120):
                try:
                    frames.append(
                        tk.PhotoImage(
                            master=self.root,
                            file=str(path),
                            format=f"gif -index {index}",
                        )
                    )
                except tk.TclError:
                    break
            if not frames:
                raise RuntimeError(f"Could not load mascot GIF: {path}")
            self._mascot_sprites[action] = frames

    def _draw_mascot(self) -> None:
        palette = self.palette
        canvas = self.mascot_canvas
        canvas.delete("all")

        captions = {
            "idle": "Curled up and dreaming.",
            "downloading": "Chasing down pieces.",
            "saving": "Carrying pieces to disk.",
            "paused": "Taking a cat nap.",
            "seeding": "Keeping the swarm cozy.",
            "complete": "Purrfect. All done!",
            "error": "The cat took a tumble!",
        }
        state = self.mascot_state if self.mascot_state in captions else "idle"

        # A crisp, pixel-art night window replaces the old oval illustration.
        canvas.create_rectangle(
            8, 6, 186, 144,
            fill=palette["illustration_bg"],
            outline=palette["illustration_border"],
            width=2,
        )
        canvas.create_rectangle(14, 12, 180, 138, outline=palette["illustration_border"])

        # Small pixel stars twinkle around the imported sprite.
        star_positions = (
            (30, 30), (48, 16), (132, 20), (166, 56), (33, 93), (156, 105)
        )
        for index, (x, y) in enumerate(star_positions):
            if (self.mascot_frame + index) % 4 == 0:
                canvas.create_rectangle(
                    x - 2, y, x + 2, y + 1, fill=palette["star"], outline=""
                )
                canvas.create_rectangle(
                    x, y - 2, x + 1, y + 3, fill=palette["star"], outline=""
                )
            else:
                canvas.create_rectangle(x, y, x + 2, y + 2, fill=palette["star"], outline="")

        # A compact moon and a little perch make the cat sit in the scene.
        canvas.create_oval(153, 18, 173, 38, fill=palette["moon"], outline="")
        canvas.create_oval(160, 14, 178, 32, fill=palette["illustration_bg"], outline="")
        canvas.create_rectangle(28, 128, 166, 136, fill=palette["shelf"], outline="")
        canvas.create_rectangle(34, 128, 160, 130, fill=palette["shelf_highlight"], outline="")

        sequence = self._mascot_playlist[self._mascot_sequence_index]
        frames = self._mascot_sprites.get(sequence) or self._mascot_sprites["idle"]
        frame = frames[self.mascot_frame % len(frames)]
        canvas.create_image(97, 77, image=frame, anchor="center")
        self.mascot_caption.set(captions[state])

    def _animate_mascot(self) -> None:
        sequence = self._mascot_playlist[self._mascot_sequence_index]
        frame_count = len(self._mascot_sprites.get(sequence, ()))
        self.mascot_frame += 1
        if self.mascot_frame >= frame_count:
            if self._mascot_sequence_index + 1 < len(self._mascot_playlist):
                self._mascot_sequence_index += 1
            else:
                self._mascot_sequence_index = self._mascot_repeat_from
            self.mascot_frame = 0
        self._draw_mascot()
        self.root.after(140, self._animate_mascot)

    def _set_mascot_state(self, state: str) -> None:
        previous_state = self.mascot_state
        if state == previous_state:
            return
        self.mascot_state = state
        if state == "paused":
            if previous_state in {"downloading", "saving"}:
                self._mascot_playlist = ["idle_to_sleep", "sleeping"]
                self._mascot_repeat_from = 1
            else:
                self._mascot_playlist = ["sleeping"]
                self._mascot_repeat_from = 0
        elif previous_state in {"paused", "idle"} and state in {
            "downloading", "saving"
        }:
            action = {
                "downloading": "walking_left",
                "saving": "dragging",
            }.get(state, "idle")
            self._mascot_playlist = ["sleep_to_idle", action]
            if state == "downloading":
                self._mascot_playlist.append("walking_right")
            self._mascot_repeat_from = 1
        elif state == "downloading":
            self._mascot_playlist = ["walking_left", "walking_right"]
            self._mascot_repeat_from = 0
        elif state == "saving":
            self._mascot_playlist = ["dragging"]
            self._mascot_repeat_from = 0
        elif state == "error":
            self._mascot_playlist = ["falling"]
            self._mascot_repeat_from = 0
        elif state in {"idle", "paused"}:
            self._mascot_playlist = ["sleeping"]
            self._mascot_repeat_from = 0
        else:
            self._mascot_playlist = ["idle"]
            self._mascot_repeat_from = 0
        self._mascot_sequence_index = 0
        self.mascot_frame = 0
        self._draw_mascot()

    def _choose_torrent(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Choose a torrent file",
            filetypes=[("Torrent files", "*.torrent"), ("All files", "*.*")],
        )
        if selected:
            self.download_started = False
            self.download_phase = "idle"
            self._set_mascot_state("idle")
            self.torrent_path.set(selected)
            self.status.set("Torrent selected. Choose the output file location.")

    def _choose_output(self) -> None:
        torrent = self.torrent_path.get().strip()
        if torrent:
            source = Path(torrent)
            initial_dir = str(source.parent)
            initial_file = f"{source.stem}.bin"
        else:
            initial_dir = str(Path.home())
            initial_file = "download.bin"

        selected = filedialog.asksaveasfilename(
            parent=self.root,
            title="Choose where to save the download",
            initialdir=initial_dir,
            initialfile=initial_file,
            defaultextension=".bin",
            filetypes=[("All files", "*.*")],
        )
        if selected:
            self.download_started = False
            self.download_phase = "idle"
            self._set_mascot_state("idle")
            self.output_path.set(selected)
            self.status.set("Save location selected. Ready to start.")

    def _refresh_ready_state(self, *_args) -> None:
        ready = bool(
            self.torrent_path.get().strip() and self.output_path.get().strip()
        )
        state = "normal" if ready and not self.download_running else "disabled"
        self.start_button.configure(state=state)
        self.torrent_button.configure(state="disabled" if self.download_running else "normal")
        self.output_button.configure(state="disabled" if self.download_running else "normal")
        if not self.download_running and not self.download_started:
            self.status.set(
                "Ready to download."
                if ready
                else "Choose both paths to get your download ready."
            )
            self.detail_action.set(
                "Ready to start when both paths are selected."
                if ready
                else "Choose the torrent file and save location to begin."
            )
        self._refresh_details()
        self._refresh_transfer_row()

    @staticmethod
    def _phase_label(phase: str) -> str:
        return {
            "contacting_tracker": "Contacting tracker",
            "downloading": "Downloading",
            "saving": "Saving file",
            "complete": "Complete",
            "error": "Download failed",
        }.get(phase, "Ready")

    def _start_download(self) -> None:
        if self.download_running:
            return

        torrent_path = self.torrent_path.get().strip()
        output_path = self.output_path.get().strip()
        if not torrent_path or not output_path:
            messagebox.showwarning(
                "MeowTorrent",
                "Choose both a torrent file and save location first.",
                parent=self.root,
            )
            return

        if Path(output_path).exists() and not messagebox.askyesno(
            "Replace existing file?",
            f"The file already exists:\n{output_path}\n\nReplace it if the download succeeds?",
            parent=self.root,
        ):
            return

        self.download_running = True
        self.download_started = True
        self.download_phase = "contacting_tracker"
        self._set_mascot_state("downloading")
        self.completed_pieces = 0
        self.total_pieces = 0
        self.connected_peers = 0
        self.percent.set("0%")
        self.progress.configure(value=0)
        self.status.set("Contacting tracker...")
        self.detail_action.set("Contacting tracker and looking for peers.")
        self.peer_count.set("Connected peers: 0")
        self._refresh_ready_state()

        self.download_thread = threading.Thread(
            target=self._download_worker,
            args=(torrent_path, output_path),
            name="meowtorrent-download",
            daemon=True,
        )
        self.download_thread.start()
        self.root.after(100, self._drain_download_events)

    def _download_worker(self, torrent_path: str, output_path: str) -> None:
        try:
            result = download_torrent(
                torrent_path,
                output_path,
                on_progress=lambda event: self.download_events.put(("progress", event)),
            )
        except Exception as exc:
            result = {"success": False, "output_path": None, "error": str(exc)}
        self.download_events.put(("finished", result))

    def _drain_download_events(self) -> None:
        finished = False
        while True:
            try:
                event_type, event = self.download_events.get_nowait()
            except queue.Empty:
                break

            if event_type == "progress":
                self._apply_progress(event)
            elif event_type == "finished":
                self._finish_download(event)
                finished = True

        if self.download_running and not finished:
            self.root.after(100, self._drain_download_events)

    def _apply_progress(self, event: dict) -> None:
        self.download_phase = event.get("phase", "downloading")
        for key, attribute in (
            ("completed_pieces", "completed_pieces"),
            ("total_pieces", "total_pieces"),
            ("connected_peers", "connected_peers"),
        ):
            value = event.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                setattr(self, attribute, value)

        phase = self.download_phase
        if phase == "error":
            self._set_mascot_state("error")
            self.status.set(event.get("message", "Download failed."))
            self.detail_action.set("Download failed.")
        elif phase == "contacting_tracker":
            self._set_mascot_state("downloading")
            self.status.set("Contacting tracker and looking for peers...")
            self.detail_action.set("Contacting tracker and looking for peers.")
        elif phase == "downloading":
            self._set_mascot_state("downloading")
            self.status.set(
                f"Downloading pieces: {self.completed_pieces}/{self.total_pieces} | "
                f"{self.connected_peers} peers connected"
            )
            self.detail_action.set("Downloading and verifying pieces.")
        elif phase == "saving":
            self._set_mascot_state("saving")
            self.status.set("All pieces received. Saving the file...")
            self.detail_action.set("Writing the completed download to disk.")
        elif phase == "complete":
            self._set_mascot_state("complete")
            self.status.set("Download complete.")
            self.detail_action.set("Download completed successfully.")

        self.peer_count.set(f"Connected peers: {self.connected_peers}")
        self._refresh_details()
        self._refresh_transfer_row()

    def _finish_download(self, result: dict) -> None:
        self.download_running = False
        if result.get("success"):
            self.download_phase = "complete"
            self._set_mascot_state("complete")
            self.completed_pieces = self.total_pieces or self.completed_pieces
            self.status.set(f"Download complete. Saved to {result.get('output_path')}")
            self.detail_action.set("Download completed successfully.")
            self.percent.set("100%")
            self.progress.configure(value=100)
        else:
            self.download_phase = "error"
            self._set_mascot_state("error")
            error = result.get("error") or "Download failed."
            self.status.set(error)
            self.detail_action.set(error)
            messagebox.showerror("Download failed", error, parent=self.root)

        self._refresh_ready_state()
        self._refresh_transfer_row()


def main() -> None:
    root = tk.Tk()
    MeowTorrentApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
