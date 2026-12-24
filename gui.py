"""Cat-themed desktop interface shell for MeowTorrent.

Stage 2 provides the interface and file selection. The download button is
intentionally inactive until the background worker is connected in Stage 3.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk


THEMES = {
    "dark": {
        "bg": "#151125",
        "card": "#211a37",
        "card_border": "#382d57",
        "field": "#181329",
        "field_border": "#40345e",
        "text": "#f7efe5",
        "muted": "#b8a7d2",
        "accent": "#ff8f7e",
        "accent_hover": "#ffa89a",
        "on_accent": "#23172c",
        "accent_soft": "#342743",
        "accent_soft_hover": "#403154",
        "on_accent_soft": "#f7efe5",
        "trough": "#181329",
        "disabled_bg": "#393049",
        "disabled_text": "#9b8fae",
        "illustration_bg": "#2a2144",
        "moon": "#f6d8a0",
        "star": "#e8dcff",
        "cat_body": "#eadcff",
        "cat_detail": "#34284d",
        "cat_accent": "#ff9c8d",
    },
    "light": {
        "bg": "#fff7ed",
        "card": "#ffffff",
        "card_border": "#ecdfd4",
        "field": "#fffdfa",
        "field_border": "#e6d8cd",
        "text": "#35273c",
        "muted": "#6f5f78",
        "accent": "#b74b3f",
        "accent_hover": "#a13f34",
        "on_accent": "#ffffff",
        "accent_soft": "#fae3da",
        "accent_soft_hover": "#f4d0c4",
        "on_accent_soft": "#4a2c30",
        "trough": "#f1e4dc",
        "disabled_bg": "#e4d9d3",
        "disabled_text": "#968891",
        "illustration_bg": "#fbe8df",
        "moon": "#e7b563",
        "star": "#d7b6d9",
        "cat_body": "#6e5878",
        "cat_detail": "#fff7ed",
        "cat_accent": "#d86d5f",
    },
}


class MeowTorrentApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("MeowTorrent")
        self.root.geometry("860x700")
        self.root.minsize(720, 680)

        self.theme_name = "dark"
        self.palette = THEMES[self.theme_name]
        self._themed_widgets: list[tuple[tk.Widget, dict[str, str]]] = []

        self.torrent_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.percent = tk.StringVar(value="0%")
        self.status = tk.StringVar(
            value="Choose both paths to get your download ready."
        )

        self.style = ttk.Style(self.root)
        if "clam" in self.style.theme_names():
            self.style.theme_use("clam")

        self._build_layout()
        self._apply_theme()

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
            padding=(16, 10),
            font=("Segoe UI", 10, "bold"),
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
            "Browse.TButton",
            background=palette["accent_soft"],
            foreground=palette["on_accent_soft"],
            borderwidth=0,
            padding=(12, 8),
            font=("Segoe UI", 9, "bold"),
            focuscolor=palette["accent_soft"],
        )
        self.style.map(
            "Browse.TButton",
            background=[("active", palette["accent_soft_hover"])],
            foreground=[("active", palette["on_accent_soft"])],
        )
        self.style.configure(
            "Toggle.TButton",
            background=palette["card"],
            foreground=palette["text"],
            borderwidth=1,
            bordercolor=palette["card_border"],
            lightcolor=palette["card"],
            darkcolor=palette["card"],
            padding=(12, 6),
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
        page = self._themed(
            tk.Frame(self.root, padx=32, pady=18), background="bg"
        )
        page.pack(fill="both", expand=True)

        header = self._themed(tk.Frame(page), background="bg")
        header.pack(fill="x", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)

        brand = self._themed(tk.Frame(header), background="bg")
        brand.grid(row=0, column=0, sticky="nw")

        eyebrow = self._themed(tk.Frame(brand), background="bg")
        eyebrow.pack(anchor="w")
        self.paw_canvas = self._themed(
            tk.Canvas(
                eyebrow,
                width=22,
                height=18,
                highlightthickness=0,
                bd=0,
            ),
            background="bg",
        )
        self.paw_canvas.pack(side="left", padx=(0, 7))
        self._themed(
            tk.Label(
                eyebrow,
                text="MEOWTORRENT",
                font=("Segoe UI", 10, "bold"),
            ),
            background="bg",
            foreground="accent",
        ).pack(side="left")

        self._themed(
            tk.Label(
                brand,
                text="Downloads, with a little purr.",
                font=("Segoe UI", 22, "bold"),
            ),
            background="bg",
            foreground="text",
        ).pack(anchor="w", pady=(5, 2))
        self._themed(
            tk.Label(
                brand,
                text="Pick a torrent and a cozy place to save it.",
                font=("Segoe UI", 11),
            ),
            background="bg",
            foreground="muted",
        ).pack(anchor="w")

        art_column = self._themed(tk.Frame(header), background="bg")
        art_column.grid(row=0, column=1, sticky="ne", padx=(18, 0))

        self.theme_button = ttk.Button(
            art_column,
            text="Switch to light",
            style="Toggle.TButton",
            command=self._switch_theme,
            cursor="hand2",
        )
        self.theme_button.pack(anchor="e", pady=(0, 4))

        self.mascot_canvas = self._themed(
            tk.Canvas(
                art_column,
                width=220,
                height=132,
                highlightthickness=0,
                bd=0,
            ),
            background="bg",
        )
        self.mascot_canvas.pack(anchor="e")

        self._build_file_card(
            page,
            title="01  Fetch a torrent",
            hint="Choose a .torrent file so MeowTorrent knows what to fetch.",
            variable=self.torrent_path,
            button_text="Browse files",
            command=self._choose_torrent,
        )
        self._build_file_card(
            page,
            title="02  Pick a cozy spot",
            hint="Pick the output file name and destination folder.",
            variable=self.output_path,
            button_text="Choose location",
            command=self._choose_output,
        )

        progress_card = self._themed(
            tk.Frame(
                page,
                highlightthickness=1,
                padx=20,
                pady=14,
            ),
            background="card",
            highlightbackground="card_border",
            highlightcolor="card_border",
        )
        progress_card.pack(fill="x", pady=(12, 0))

        progress_header = self._themed(tk.Frame(progress_card), background="card")
        progress_header.pack(fill="x")
        self._themed(
            tk.Label(
                progress_header,
                text="Download progress",
                font=("Segoe UI", 12, "bold"),
            ),
            background="card",
            foreground="text",
        ).pack(side="left")
        self._themed(
            tk.Label(
                progress_header,
                textvariable=self.percent,
                font=("Segoe UI", 11, "bold"),
            ),
            background="card",
            foreground="accent",
        ).pack(side="right")

        self.progress = ttk.Progressbar(
            progress_card,
            mode="determinate",
            maximum=100,
            value=0,
            style="Meow.Horizontal.TProgressbar",
        )
        self.progress.pack(fill="x", pady=(12, 11))

        self._themed(
            tk.Label(
                progress_card,
                textvariable=self.status,
                font=("Segoe UI", 10),
                anchor="w",
                justify="left",
            ),
            background="card",
            foreground="muted",
        ).pack(fill="x")

        footer = self._themed(tk.Frame(page), background="bg")
        footer.pack(fill="x", pady=(12, 0))
        footer.grid_columnconfigure(0, weight=1)
        self._themed(
            tk.Label(
                footer,
                text="Single-file torrents for now  |  More pawsibilities coming soon",
                font=("Segoe UI", 9),
            ),
            background="bg",
            foreground="muted",
        ).grid(row=0, column=0, sticky="w")
        self.start_button = ttk.Button(
            footer,
            text="Start download",
            style="Meow.TButton",
            state="disabled",
        )
        self.start_button.grid(row=0, column=1, sticky="e")

        self.torrent_path.trace_add("write", self._refresh_ready_state)
        self.output_path.trace_add("write", self._refresh_ready_state)

    def _build_file_card(
        self,
        parent: tk.Widget,
        title: str,
        hint: str,
        variable: tk.StringVar,
        button_text: str,
        command,
    ) -> None:
        card = self._themed(
            tk.Frame(
                parent,
                highlightthickness=1,
                padx=20,
                pady=12,
            ),
            background="card",
            highlightbackground="card_border",
            highlightcolor="card_border",
        )
        card.pack(fill="x", pady=(0, 10))

        self._themed(
            tk.Label(
                card,
                text=title,
                font=("Segoe UI", 12, "bold"),
            ),
            background="card",
            foreground="text",
        ).pack(anchor="w")
        self._themed(
            tk.Label(
                card,
                text=hint,
                font=("Segoe UI", 9),
            ),
            background="card",
            foreground="muted",
        ).pack(anchor="w", pady=(3, 10))

        row = self._themed(tk.Frame(card), background="card")
        row.pack(fill="x")
        entry = self._themed(
            tk.Entry(
                row,
                textvariable=variable,
                relief="flat",
                bd=0,
                highlightthickness=1,
                font=("Segoe UI", 10),
            ),
            background="field",
            foreground="text",
            insertbackground="text",
            highlightbackground="field_border",
            highlightcolor="accent",
            selectbackground="accent_soft",
            selectforeground="on_accent_soft",
        )
        entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 10))
        ttk.Button(
            row,
            text=button_text,
            style="Browse.TButton",
            command=command,
            cursor="hand2",
        ).pack(side="right")

    def _draw_paw(self) -> None:
        palette = self.palette
        canvas = self.paw_canvas
        canvas.delete("all")
        canvas.create_oval(5, 8, 17, 16, fill=palette["accent"], outline="")
        canvas.create_oval(1, 5, 5, 9, fill=palette["accent"], outline="")
        canvas.create_oval(6, 1, 10, 5, fill=palette["accent"], outline="")
        canvas.create_oval(12, 1, 16, 5, fill=palette["accent"], outline="")
        canvas.create_oval(17, 5, 21, 9, fill=palette["accent"], outline="")

    def _draw_mascot(self) -> None:
        palette = self.palette
        canvas = self.mascot_canvas
        canvas.delete("all")

        # Soft backdrop, stars, and a crescent moon.
        canvas.create_oval(48, 6, 188, 126, fill=palette["illustration_bg"], outline="")
        for x, y in ((68, 28), (84, 16), (58, 50), (174, 86), (154, 106)):
            canvas.create_oval(
                x - 2, y - 2, x + 2, y + 2,
                fill=palette["star"], outline=""
            )
        canvas.create_oval(146, 22, 178, 54, fill=palette["moon"], outline="")
        canvas.create_oval(136, 16, 168, 48, fill=palette["illustration_bg"], outline="")

        # Cozy seated cat drawn from simple shapes.
        canvas.create_line(
            138, 108, 158, 114, 174, 103, 168, 88,
            fill=palette["cat_body"], width=8, smooth=True, capstyle=tk.ROUND
        )
        canvas.create_polygon(
            88, 58, 84, 30, 105, 47,
            fill=palette["cat_body"], outline=""
        )
        canvas.create_polygon(
            140, 58, 144, 30, 123, 47,
            fill=palette["cat_body"], outline=""
        )
        canvas.create_oval(86, 76, 142, 122, fill=palette["cat_body"], outline="")
        canvas.create_oval(85, 43, 143, 97, fill=palette["cat_body"], outline="")

        # Closed happy eyes, nose, mouth, and whiskers.
        canvas.create_arc(
            97, 62, 109, 74, start=0, extent=180,
            style=tk.ARC, outline=palette["cat_detail"], width=2
        )
        canvas.create_arc(
            119, 62, 131, 74, start=0, extent=180,
            style=tk.ARC, outline=palette["cat_detail"], width=2
        )
        canvas.create_polygon(
            110, 78, 118, 78, 114, 83,
            fill=palette["cat_accent"], outline=""
        )
        canvas.create_line(
            114, 83, 114, 86,
            fill=palette["cat_detail"], width=1
        )
        canvas.create_line(
            114, 86, 110, 89, 106, 87,
            fill=palette["cat_detail"], width=1, smooth=True
        )
        canvas.create_line(
            114, 86, 118, 89, 122, 87,
            fill=palette["cat_detail"], width=1, smooth=True
        )
        for coords in (
            (98, 80, 86, 77),
            (98, 85, 85, 86),
            (130, 80, 142, 77),
            (130, 85, 143, 86),
        ):
            canvas.create_line(
                *coords, fill=palette["cat_detail"], width=1
            )

    def _choose_torrent(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Choose a torrent file",
            filetypes=[("Torrent files", "*.torrent"), ("All files", "*.*")],
        )
        if selected:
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
            self.output_path.set(selected)
            self.status.set("Save location selected. Download controls come next.")

    def _refresh_ready_state(self, *_args) -> None:
        # Stage 3 will enable and connect this action to a background worker.
        ready = bool(
            self.torrent_path.get().strip() and self.output_path.get().strip()
        )
        self.start_button.configure(state="disabled")
        if ready:
            self.status.set("Both paths are ready. Download integration is next.")
        else:
            self.status.set("Choose both paths to get your download ready.")


def main() -> None:
    root = tk.Tk()
    MeowTorrentApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
