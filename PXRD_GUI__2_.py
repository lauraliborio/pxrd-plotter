"""Desktop PXRD plot editor.

Install once: python -m pip install numpy matplotlib
Run: python PXRD_GUI.py

Add files or folders (optionally including subfolders), select standards, edit
the settings and click Update preview. Double-click a file to include/exclude
it. Select a row to edit its label and individual style. Drag curve labels in
the preview with toolbar pan/zoom switched off. Export uses the selected inch
dimensions independently of the preview window. Save project stores your
inputs, standards, settings and dragged label positions in a JSON file.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
from matplotlib import colormaps, colors as mpl_colors, font_manager
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MultipleLocator, NullLocator


EXTENSIONS = {".xy", ".xye", ".txt", ".dat", ".csv", ".tsv"}
TIME_RE = re.compile(
    r"(?<![A-Za-z0-9.,])(\d+(?:[.,]\d+)?)\s*(hours?|hrs?|h|minutes?|mins?)(?![A-Za-z])",
    re.IGNORECASE,
)
PALETTES = {"Blue": "Blues", "Red": "Reds", "Green": "Greens",
            "Purple": "Purples", "Orange": "Oranges", "Pink": "RdPu",
            "Teal": "GnBu", "Viridis": "viridis", "Plasma": "plasma",
            "Grey": "Greys", "Custom two colours": "custom"}
DEFAULTS = {
    "x_min": 10.0, "x_max": 70.0, "x_column": 0, "y_column": 1, "x_scale": 1.0,
    "palette": "Blue", "gradient_low": 0.48, "gradient_high": 0.92,
    "custom_start": "#8dd3df", "custom_end": "#075466", "reverse_gradient": False,
    "line_width": 1.5, "offset": 1.0, "first_at_top": False, "separators": False,
    "font": "Arial", "bold": True, "label_size": 16.0, "axis_size": 16.0,
    "tick_size": 14.0, "title_size": 16.0, "label_color": "black",
    "label_margin": 1.5, "label_gap": 0.08, "show_labels": True, "drag_labels": True,
    "std_fraction": 0.25, "std_peak_fill": 0.85, "std_color": "black",
    "std_line_width": 1.5, "std_label_size": 16.0,
    "width": 6.0, "height": 8.0, "dpi": 900,
    "title": "", "x_label": r"$2\theta$ / degrees", "y_label": "Intensity / a.u.",
    "major_tick": 10.0, "minor_tick": 5.0, "box": True, "box_width": 2.0,
    "png": True, "svg": True, "pdf": False, "svg_text": False, "transparent": False,
    "output_dir": "", "output_name": "PXRD_graph", "family": "All included files",
}


def parse_time(name):
    match = TIME_RE.search(name)
    if not match:
        return None, None
    value = float(match.group(1).replace(",", "."))
    hours = match.group(2).lower().startswith("h")
    return (value * 60 if hours else value), f"{value:g} {'h' if hours else 'min'}"


def make_entry(path, standard=False):
    path = Path(path).expanduser().resolve()
    minutes, label = parse_time(path.stem)
    return {"path": str(path), "label": path.stem if standard else label or path.stem,
            "minutes": minutes, "multiplier": 1.0, "line_width": None,
            "color": "", "included": True, "label_offset": None}


def discover_files(folder, recursive=True):
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError(f"Folder does not exist: {folder}")
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    return sorted((p for p in iterator if p.is_file() and p.suffix.lower() in EXTENSIONS
                   and not p.name.startswith(("~", "."))), key=lambda p: str(p).lower())


def read_pattern(path, settings):
    """Read selected numeric columns, preserving CSV/tab field positions."""
    columns = [int(settings["x_column"]), int(settings["y_column"])]
    rows = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text or text.startswith(("#", "//", ";")):
            continue
        delimiter = next((d for d in (";", "\t", ",") if d in text), None)
        tokens = next(csv.reader(io.StringIO(text), delimiter=delimiter)) if delimiter else text.split()
        if len(tokens) <= max(columns):
            continue
        try:
            values = [float(tokens[c].strip().replace(",", ".") if delimiter != ","
                            else tokens[c].strip()) for c in columns]
        except ValueError:
            # File headers and textual metadata are ignored as in the original.
            continue
        if all(np.isfinite(values)):
            rows.append(values)
    if len(rows) < 2:
        raise ValueError("Fewer than two finite numeric X/Y points")
    data = np.asarray(rows, dtype=float)
    data[:, 0] /= settings["x_scale"]
    data = data[np.argsort(data[:, 0], kind="stable")]
    return data[:, 0], data[:, 1]


def validate_settings(settings):
    if any(isinstance(v, (int, float)) and not math.isfinite(v) for v in settings.values()):
        raise ValueError("Numeric settings must be finite.")
    if settings["x_max"] <= settings["x_min"]:
        raise ValueError("X maximum must be greater than X minimum.")
    for key in ("x_scale", "line_width", "offset", "label_size", "axis_size", "tick_size",
                "title_size", "std_line_width", "std_label_size", "width", "height", "dpi",
                "major_tick", "box_width"):
        if settings[key] <= 0:
            raise ValueError(f"{key.replace('_', ' ')} must be greater than zero.")
    if settings["x_column"] < 0 or settings["y_column"] < 0:
        raise ValueError("Column numbers start at zero and cannot be negative.")
    if not 0 <= settings["gradient_low"] <= 1 or not 0 <= settings["gradient_high"] <= 1:
        raise ValueError("Gradient endpoints must be between 0 and 1.")
    if not 0 < settings["std_fraction"] < 1 or not 0 < settings["std_peak_fill"] <= 1:
        raise ValueError("Standards band must be between 0 and 1; peak fill must be in (0, 1].")
    if settings["minor_tick"] < 0:
        raise ValueError("Minor tick spacing must be zero or positive.")
    for key in ("label_color", "std_color", "custom_start", "custom_end"):
        mpl_colors.to_rgba(settings[key])
    if settings["palette"] not in PALETTES and settings["palette"] not in colormaps:
        raise ValueError("Choose a listed gradient or a valid Matplotlib colormap name.")


def gradient_colors(count, settings):
    palette = PALETTES.get(settings["palette"], settings["palette"])
    if palette == "custom":
        cmap = LinearSegmentedColormap.from_list("user_gradient", [settings["custom_start"], settings["custom_end"]])
    else:
        cmap = colormaps[palette]
    positions = np.linspace(settings["gradient_low"], settings["gradient_high"], max(count, 2))[:count]
    if settings["reverse_gradient"]:
        positions = positions[::-1]
    return [cmap(float(position)) for position in positions]


def cropped_pattern(entry, settings, area_normalize):
    x, y = read_pattern(entry["path"], settings)
    mask = (x >= settings["x_min"]) & (x <= settings["x_max"])
    x, y = x[mask], y[mask]
    if x.size < 2:
        raise ValueError("Fewer than two points in the chosen X range")
    y = y - np.min(y)
    if area_normalize:
        area = float(np.trapezoid(y, x) if hasattr(np, "trapezoid") else np.trapz(y, x))
        if not np.isfinite(area) or area <= 0:
            raise ValueError("Baseline-corrected integrated area is zero or invalid")
        return x, y / area * entry["multiplier"]
    peak = float(np.max(y))
    if peak <= 0:
        raise ValueError("Standard has no signal in the chosen X range")
    return x, y / peak


def build_figure(samples, standards, settings):
    """Original minimum-baseline/area normalization and separate standards band."""
    validate_settings(settings)
    processed, skipped = [], []
    for entry in samples:
        if not entry["included"]:
            continue
        try:
            x, y = cropped_pattern(entry, settings, True)
            processed.append((entry, x, y))
        except (ValueError, OSError, UnicodeError) as error:
            skipped.append(f"{Path(entry['path']).name}: {error}")
    if not processed:
        raise ValueError("No usable sample patterns.\n" + "\n".join(skipped[:8]))
    if settings["first_at_top"]:
        processed.reverse()
    refs = []
    for entry in standards:
        if entry["included"]:
            try:
                refs.append((entry, *cropped_pattern(entry, settings, False)))
            except (ValueError, OSError, UnicodeError) as error:
                raise ValueError(f"Standard {Path(entry['path']).name}: {error}") from error
    fig = Figure(figsize=(settings["width"], settings["height"]), dpi=90)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    weight = "bold" if settings["bold"] else "normal"
    font = {"fontfamily": settings["font"], "fontweight": weight}
    annotations = []

    def label(entry, x, y, fontsize):
        if not settings["show_labels"]:
            return
        # Dragged labels are stored relative to their curve, so they follow it.
        dx, dy = entry.get("label_offset") or (0.0, 0.0)
        position = (x + dx, y + dy)
        annotation = ax.annotate(entry["label"], xy=(x, y), xytext=position,
                                 xycoords="data", textcoords="data", ha="right", va="bottom",
                                 fontsize=fontsize, color=settings["label_color"],
                                 annotation_clip=False, **font)
        annotation.set_clip_on(False)
        if settings["drag_labels"]:
            annotation.draggable(True)
        annotations.append((entry, annotation))

    largest_peak = max(float(np.max(y)) for _, _, y in processed)
    offset_step = largest_peak * settings["offset"]
    label_x = settings["x_max"] - settings["label_margin"]
    for index, ((entry, x, y), color) in enumerate(zip(processed, gradient_colors(len(processed), settings))):
        offset = index * offset_step
        ax.plot(x, y + offset, color=entry["color"] or color,
                linewidth=entry["line_width"] or settings["line_width"], clip_on=True)
        label(entry, label_x, float(np.interp(settings["x_max"], x, y)) + offset
              + settings["label_gap"] * offset_step, settings["label_size"])
        if settings["separators"] and index:
            ax.axhline(offset - offset_step / 2, color="0.8", linewidth=0.65, linestyle=":")
    sample_top = (len(processed) - 1) * offset_step + largest_peak
    bottom = 0
    if refs:
        band = sample_top * settings["std_fraction"] / (1 - settings["std_fraction"])
        slot = band / len(refs)
        for index, (entry, x, y) in enumerate(refs):
            base = -(index + 1) * slot + 0.05 * slot
            ax.plot(x, base + y * settings["std_peak_fill"] * slot,
                    color=entry["color"] or settings["std_color"],
                    linewidth=entry["line_width"] or settings["std_line_width"], clip_on=True)
            label(entry, label_x, base + 0.12 * slot, settings["std_label_size"])
        bottom = -band - 0.01 * (sample_top + band)
    ax.set_xlim(settings["x_min"], settings["x_max"])
    ax.set_ylim(bottom, sample_top * 1.03)
    ax.xaxis.set_major_locator(MultipleLocator(settings["major_tick"]))
    ax.xaxis.set_minor_locator(MultipleLocator(settings["minor_tick"]) if settings["minor_tick"] else NullLocator())
    ax.set_xlabel(settings["x_label"], fontsize=settings["axis_size"], **font)
    ax.set_ylabel(settings["y_label"], fontsize=settings["axis_size"], **font)
    ax.set_title(settings["title"], fontsize=settings["title_size"], pad=10, **font)
    ax.set_yticks([])
    ax.tick_params(labelsize=settings["tick_size"])
    for tick in ax.get_xticklabels():
        tick.set_fontfamily(settings["font"])
        tick.set_fontweight(weight)
    for spine in ax.spines.values():
        spine.set_visible(settings["box"])
        spine.set_linewidth(settings["box_width"])
    fig.subplots_adjust(left=0.13, right=0.97, bottom=0.12, top=0.94 if settings["title"] else 0.97)
    return fig, annotations, skipped


def clean_name(name):
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip().rstrip(".")


def export_figure(fig, settings, folder, name):
    """Save at the configured physical size, including dragged labels and axis zoom."""
    name = clean_name(name)
    formats = [ext for ext in ("png", "svg", "pdf") if settings[ext]]
    if not name or not formats:
        raise ValueError("Enter an output name and select at least one output format.")
    folder = Path(folder).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    original_size = fig.get_size_inches().copy()
    import matplotlib as mpl
    try:
        fig.set_size_inches(settings["width"], settings["height"], forward=False)
        with mpl.rc_context({"svg.fonttype": "none" if settings["svg_text"] else "path", "pdf.fonttype": 42}):
            paths = []
            for ext in formats:
                path = folder / f"{name}.{ext}"
                fig.savefig(path, dpi=settings["dpi"], bbox_inches=None,
                            transparent=settings["transparent"])
                paths.append(path)
        return paths
    finally:
        fig.set_size_inches(*original_size, forward=False)


# Tk is imported only when starting the GUI, allowing the processing functions
# above to be used from another Python program or verified without a desktop.
def launch():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, colorchooser
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

    class App:
        def __init__(self, root):
            self.root = root
            root.title("PXRD Plot Editor")
            root.geometry(f"{min(1450, root.winfo_screenwidth()-60)}x{min(920, root.winfo_screenheight()-80)}")
            root.minsize(850, 580)
            self.samples, self.standards, self.annotations = [], [], []
            self.figure = self.canvas = self.toolbar = None
            self.preview_signature = None
            self.selected_entry = None
            self.folders = {}
            self.vars = {}
            for key, value in DEFAULTS.items():
                cls = tk.BooleanVar if isinstance(value, bool) else tk.StringVar
                self.vars[key] = cls(value=value)
            self.recursive = tk.BooleanVar(value=True)
            outer = ttk.Panedwindow(root, orient="horizontal")
            outer.pack(fill="both", expand=True)
            left, right = ttk.Frame(outer), ttk.Frame(outer)
            outer.add(left, weight=0)
            outer.add(right, weight=1)
            notebook = ttk.Notebook(left)
            notebook.pack(fill="both", expand=True, padx=6, pady=6)
            tabs = {}
            for name in ("Data & standards", "Appearance", "Axes & export"):
                frame = ttk.Frame(notebook)
                notebook.add(frame, text=name)
                canvas = tk.Canvas(frame, width=460, highlightthickness=0)
                scroll = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
                canvas.configure(yscrollcommand=scroll.set)
                scroll.pack(side="right", fill="y")
                canvas.pack(side="left", fill="both", expand=True)
                inner = ttk.Frame(canvas, padding=8)
                window = canvas.create_window((0, 0), window=inner, anchor="nw")
                inner.bind("<Configure>", lambda e, c=canvas: c.configure(scrollregion=c.bbox("all")))
                canvas.bind("<Configure>", lambda e, c=canvas, w=window: c.itemconfigure(w, width=e.width))
                tabs[name] = inner
            self.data_tab(tabs["Data & standards"])
            self.appearance_tab(tabs["Appearance"])
            self.export_tab(tabs["Axes & export"])
            bar = ttk.Frame(left)
            bar.pack(fill="x", padx=8, pady=8)
            ttk.Button(bar, text="Update preview", command=self.preview).pack(side="left", padx=3)
            ttk.Button(bar, text="Save project…", command=self.save_project).pack(side="left", padx=3)
            ttk.Button(bar, text="Load project…", command=self.load_project).pack(side="left", padx=3)
            self.plot_host = ttk.Frame(right)
            self.plot_host.pack(fill="both", expand=True)
            self.status = tk.StringVar(value="Add a folder or data files, then choose your standards.")
            ttk.Label(right, textvariable=self.status, wraplength=650, padding=8).pack(fill="x")
            self.log = tk.Text(right, height=5, wrap="word", state="disabled")
            self.log.pack(fill="x", padx=8, pady=(0, 8))
            ttk.Label(self.plot_host, text="Your graph will appear here.", padding=40).pack()

        def report(self, text):
            self.status.set(text)
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
            self.root.update_idletasks()

        def field(self, parent, title, key, choices=None, color=False):
            row = ttk.Frame(parent)
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=title, width=23).pack(side="left")
            if choices:
                widget = ttk.Combobox(row, textvariable=self.vars[key], values=choices, width=22)
            else:
                widget = ttk.Entry(row, textvariable=self.vars[key], width=24)
            widget.pack(side="left", fill="x", expand=True)
            if color:
                ttk.Button(row, text="…", width=3, command=lambda: self.pick_color(self.vars[key])).pack(side="left")
            return widget

        def check(self, parent, title, key):
            ttk.Checkbutton(parent, text=title, variable=self.vars[key]).pack(anchor="w", pady=2)

        def section(self, parent, title):
            frame = ttk.LabelFrame(parent, text=title, padding=7)
            frame.pack(fill="x", pady=6)
            return frame

        def pick_color(self, variable):
            initial = variable.get() or "#000000"
            try:
                chosen = colorchooser.askcolor(initialcolor=initial, parent=self.root)[1]
                if chosen:
                    variable.set(chosen)
            except tk.TclError:
                messagebox.showerror("Colour", "Enter a valid colour name or hex code.")

        def data_tab(self, parent):
            actions = ttk.Frame(parent)
            actions.pack(fill="x")
            ttk.Button(actions, text="Add folder…", command=self.add_folder).pack(side="left", padx=2)
            ttk.Button(actions, text="Add data files…", command=lambda: self.add_files(False)).pack(side="left", padx=2)
            ttk.Button(actions, text="Choose standards…", command=lambda: self.add_files(True)).pack(side="left", padx=2)
            ttk.Checkbutton(parent, text="Include all subfolders when adding a folder", variable=self.recursive).pack(anchor="w", pady=5)
            ttk.Label(parent, text="Double-click a file to include/exclude. Select a file to edit it.", wraplength=430).pack(anchor="w")
            self.tree = ttk.Treeview(parent, columns=("use", "label"), height=14, selectmode="extended")
            self.tree.heading("#0", text="Folder / file")
            self.tree.heading("use", text="Use")
            self.tree.heading("label", text="Curve label")
            self.tree.column("#0", width=205)
            self.tree.column("use", width=40, stretch=False)
            self.tree.column("label", width=170)
            self.tree.pack(fill="both", expand=True, pady=4)
            self.tree.bind("<<TreeviewSelect>>", self.select_entry)
            self.tree.bind("<Double-1>", self.toggle_selected)
            buttons = ttk.Frame(parent)
            buttons.pack(fill="x")
            for title, callback in [("Remove", self.remove_selected), ("↑", lambda: self.move(-1)),
                                    ("↓", lambda: self.move(1)), ("Sort by time", self.sort_time),
                                    ("Clear all", self.clear_all)]:
                ttk.Button(buttons, text=title, command=callback).pack(side="left", padx=2)
            self.row_vars = {k: tk.StringVar() for k in ("label", "minutes", "multiplier", "line_width", "color")}
            editor = self.section(parent, "Selected file")
            self.path_label = ttk.Label(editor, text="Select a file", wraplength=405)
            self.path_label.pack(anchor="w", pady=3)
            for key, title in [("label", "Label"), ("minutes", "Time in min (sorting)"),
                               ("multiplier", "Intensity multiplier"), ("line_width", "Line width (blank = default)"),
                               ("color", "Colour (blank = default)")]:
                row = ttk.Frame(editor)
                row.pack(fill="x", pady=2)
                ttk.Label(row, text=title, width=28).pack(side="left")
                ttk.Entry(row, textvariable=self.row_vars[key], width=16).pack(side="left", fill="x", expand=True)
                if key == "color":
                    ttk.Button(row, text="…", width=3, command=lambda: self.pick_color(self.row_vars["color"])).pack(side="left")
            ttk.Button(editor, text="Apply to selected file", command=self.apply_entry).pack(anchor="e", pady=4)
            ttk.Button(parent, text="Reset dragged label positions", command=self.reset_positions).pack(anchor="w", pady=5)

        def appearance_tab(self, parent):
            gradient = self.section(parent, "Colour gradient")
            self.field(gradient, "Palette", "palette", list(PALETTES))
            self.field(gradient, "Start position (0–1)", "gradient_low")
            self.field(gradient, "End position (0–1)", "gradient_high")
            self.check(gradient, "Reverse gradient", "reverse_gradient")
            self.field(gradient, "Custom start colour", "custom_start", color=True)
            self.field(gradient, "Custom end colour", "custom_end", color=True)
            ttk.Label(gradient, text="Select ‘Custom two colours’ to use these endpoints. File colours override the gradient.", wraplength=420).pack(anchor="w")
            self.swatch = tk.Canvas(gradient, width=390, height=22, highlightthickness=0)
            self.swatch.pack(fill="x", pady=5)
            ttk.Button(gradient, text="Preview gradient", command=self.preview_gradient).pack(anchor="e")
            curves = self.section(parent, "Curves & labels")
            for title, key in [("Sample line width", "line_width"), ("Vertical separation", "offset"),
                               ("Curve label size (pt)", "label_size"), ("Right label margin (°)", "label_margin"),
                               ("Vertical label gap", "label_gap")]:
                self.field(curves, title, key)
            ttk.Button(curves, text="Apply line width to ALL curves",
                       command=self.apply_all_line_widths).pack(fill="x", pady=5)
            self.field(curves, "Label colour", "label_color", color=True)
            for title, key in [("Show labels", "show_labels"), ("Drag labels in preview", "drag_labels"),
                               ("First file at the top", "first_at_top"), ("Horizontal separators", "separators")]:
                self.check(curves, title, key)
            fonts = self.section(parent, "Text")
            families = sorted({f.name for f in font_manager.fontManager.ttflist} | {"Arial", "DejaVu Sans"})
            self.field(fonts, "Font family", "font", families)
            self.check(fonts, "Bold text", "bold")
            for title, key in [("Axis label size (pt)", "axis_size"), ("Tick label size (pt)", "tick_size"),
                               ("Title size (pt)", "title_size"), ("Graph title", "title"),
                               ("X-axis label", "x_label"), ("Y-axis label", "y_label")]:
                self.field(fonts, title, key)
            refs = self.section(parent, "Standards band")
            for title, key in [("Height fraction (0–1)", "std_fraction"), ("Peak fill (0–1)", "std_peak_fill"),
                               ("Default line width", "std_line_width"), ("Label size (pt)", "std_label_size")]:
                self.field(refs, title, key)
            self.field(refs, "Default colour", "std_color", color=True)
            self.preview_gradient()

        def export_tab(self, parent):
            axes = self.section(parent, "Data & axes")
            for title, key in [("X minimum (°)", "x_min"), ("X maximum (°)", "x_max"),
                               ("X column (from 0)", "x_column"), ("Y column (from 0)", "y_column"),
                               ("Divide X by", "x_scale"), ("Major tick spacing", "major_tick"),
                               ("Minor ticks (0 = off)", "minor_tick"), ("Box line width", "box_width")]:
                self.field(axes, title, key)
            ttk.Button(axes, text="Apply width to all four spines",
                       command=self.apply_spine_width).pack(fill="x", pady=5)
            self.check(axes, "Closed graph box", "box")
            output = self.section(parent, "Figure & export")
            for title, key in [("Width (inches)", "width"), ("Height (inches)", "height"), ("PNG resolution (dpi)", "dpi")]:
                self.field(output, title, key)
            self.family_combo = self.field(output, "Preview family / folder", "family", ["All included files"])
            self.family_combo.configure(state="readonly")
            self.field(output, "Output filename", "output_name")
            self.field(output, "Output folder", "output_dir")
            ttk.Button(output, text="Choose output folder…", command=self.output_folder).pack(anchor="e", pady=3)
            ttk.Label(output, text="Blank output folder saves beside the first sample. Each subfolder is a family.", wraplength=420).pack(anchor="w", pady=3)
            for title, key in [("PNG", "png"), ("SVG", "svg"), ("PDF", "pdf"),
                               ("Editable SVG text (font must be installed)", "svg_text"),
                               ("Transparent background", "transparent")]:
                self.check(output, title, key)
            ttk.Button(output, text="Export current graph…", command=self.export_current).pack(fill="x", pady=5)
            ttk.Button(output, text="Export one graph per folder…", command=self.export_folders).pack(fill="x", pady=3)

        def apply_all_line_widths(self):
            try:
                width = float(self.vars["line_width"].get())
                if not math.isfinite(width) or width <= 0:
                    raise ValueError("Line width must be positive and finite.")
                self.vars["std_line_width"].set(width)
                for entry in self.samples + self.standards:
                    entry["line_width"] = None
                self.refresh_tree()
                if self.samples:
                    self.preview()
                self.report(f"Applied line width {width:g} to all sample and standard curves.")
            except ValueError as error:
                messagebox.showerror("Line width", str(error))

        def apply_spine_width(self):
            try:
                width = float(self.vars["box_width"].get())
                if not math.isfinite(width) or width <= 0:
                    raise ValueError("Spine width must be positive and finite.")
                if self.figure is not None:
                    for ax in self.figure.axes:
                        for spine in ax.spines.values():
                            spine.set_linewidth(width)
                    self.canvas.draw_idle()
                    self.preview_signature = None
                self.report(f"Applied spine width {width:g} to all four sides.")
            except ValueError as error:
                messagebox.showerror("Spine width", str(error))

        def settings(self):
            result = {}
            for key, default in DEFAULTS.items():
                raw = self.vars[key].get()
                try:
                    result[key] = bool(raw) if isinstance(default, bool) else type(default)(raw)
                except ValueError as error:
                    raise ValueError(f"Invalid {key.replace('_', ' ')}: {raw}") from error
            validate_settings(result)
            return result

        def preview_gradient(self):
            try:
                settings = self.settings()
                self.swatch.delete("all")
                for i, color in enumerate(gradient_colors(100, settings)):
                    self.swatch.create_rectangle(i * 4, 0, (i + 1) * 4, 22, fill=mpl_colors.to_hex(color), outline="")
            except ValueError as error:
                messagebox.showerror("Gradient", str(error))

        def add_folder(self):
            folder = filedialog.askdirectory(parent=self.root, title="Choose a folder or the root of a data tree")
            if not folder:
                return
            try:
                self.report("Scanning folders…")
                paths = discover_files(folder, self.recursive.get())
                self.add_paths(paths, False)
                self.report(f"Found {len(paths)} supported files in {folder}")
            except (OSError, ValueError) as error:
                messagebox.showerror("Folder", str(error))

        def add_files(self, standard):
            paths = filedialog.askopenfilenames(parent=self.root,
                title="Choose standards" if standard else "Choose sample patterns",
                filetypes=[("PXRD data", "*.xy *.xye *.txt *.dat *.csv *.tsv"), ("All files", "*.*")])
            self.add_paths(paths, standard)

        def add_paths(self, paths, standard):
            entries = self.standards if standard else self.samples
            existing = {e["path"] for e in entries}
            for path in paths:
                entry = make_entry(path, standard)
                if entry["path"] not in existing:
                    entries.append(entry)
                    existing.add(entry["path"])
            # A selected standard is displayed exclusively in the standards band.
            standard_paths = {e["path"] for e in self.standards}
            self.samples = [e for e in self.samples if e["path"] not in standard_paths]
            self.samples.sort(key=lambda e: (str(Path(e["path"]).parent).lower(),
                              e["minutes"] if e["minutes"] is not None else -1, e["path"].lower()))
            self.refresh_tree()

        def refresh_tree(self):
            self.selected_entry = None
            self.tree.delete(*self.tree.get_children())
            self.row_entries = {}
            parents = {}
            for entry in self.samples:
                folder = Path(entry["path"]).parent
                # Mirror all parent directories, so nested data are visible as a tree.
                parent_id = ""
                for part in reversed([folder, *folder.parents][:-1]):
                    key = str(part)
                    if key not in parents:
                        parents[key] = self.tree.insert(parent_id, "end", text=part.name or str(part), open=True)
                    parent_id = parents[key]
                iid = self.tree.insert(parent_id, "end", text=Path(entry["path"]).name,
                                       values=("Yes" if entry["included"] else "No", entry["label"]))
                self.row_entries[iid] = (entry, self.samples)
            refs = self.tree.insert("", "end", text="Standards (top → bottom)", open=True)
            for entry in self.standards:
                iid = self.tree.insert(refs, "end", text=Path(entry["path"]).name,
                                       values=("Yes" if entry["included"] else "No", entry["label"]))
                self.row_entries[iid] = (entry, self.standards)
            self.folders = {str(Path(e["path"]).parent) for e in self.samples}
            choices = ["All included files", *sorted(self.folders)]
            self.family_combo.configure(values=choices)
            if self.vars["family"].get() not in choices:
                self.vars["family"].set(choices[0])
            for key in self.row_vars:
                self.row_vars[key].set("")

        def select_entry(self, _event=None):
            selection = self.tree.selection()
            if len(selection) != 1 or selection[0] not in self.row_entries:
                self.selected_entry = None
                return
            entry, _ = self.row_entries[selection[0]]
            self.selected_entry = entry
            self.path_label.configure(text=entry["path"])
            for key, variable in self.row_vars.items():
                variable.set("" if entry[key] is None else entry[key])

        def apply_entry(self):
            if self.selected_entry is None:
                return
            try:
                changes = {key: variable.get().strip() for key, variable in self.row_vars.items()}
                for key in ("minutes", "line_width"):
                    changes[key] = float(changes[key]) if changes[key] else None
                changes["multiplier"] = float(changes["multiplier"])
                if not math.isfinite(changes["multiplier"]) or changes["multiplier"] <= 0:
                    raise ValueError("Multiplier must be positive and finite.")
                if changes["line_width"] is not None and (not math.isfinite(changes["line_width"]) or changes["line_width"] <= 0):
                    raise ValueError("Line width must be positive and finite.")
                if changes["minutes"] is not None and not math.isfinite(changes["minutes"]):
                    raise ValueError("Time must be finite.")
                if changes["color"]:
                    mpl_colors.to_rgba(changes["color"])
                self.selected_entry.update(changes)
                self.refresh_tree()
                self.report("File settings applied. Click Update preview to redraw.")
            except ValueError as error:
                messagebox.showerror("File settings", str(error))

        def toggle_selected(self, _event=None):
            for iid in self.tree.selection():
                if iid in self.row_entries:
                    entry, _ = self.row_entries[iid]
                    entry["included"] = not entry["included"]
            self.refresh_tree()

        def remove_selected(self):
            for iid in self.tree.selection():
                if iid in self.row_entries:
                    entry, entries = self.row_entries[iid]
                    entries.remove(entry)
            self.refresh_tree()

        def move(self, direction):
            selected = self.tree.selection()
            if len(selected) != 1 or selected[0] not in self.row_entries:
                return
            entry, entries = self.row_entries[selected[0]]
            index = entries.index(entry)
            target = index + direction
            if 0 <= target < len(entries):
                entries[index], entries[target] = entries[target], entries[index]
                self.refresh_tree()
                for iid, (candidate, _) in self.row_entries.items():
                    if candidate is entry:
                        self.tree.selection_set(iid)
                        self.tree.see(iid)

        def sort_time(self):
            self.samples.sort(key=lambda e: (e["minutes"] if e["minutes"] is not None else -1, e["path"].lower()))
            self.refresh_tree()

        def clear_all(self):
            if messagebox.askyesno("Clear input list", "Remove all samples and standards from this project?"):
                self.samples, self.standards = [], []
                self.refresh_tree()

        def capture_positions(self):
            for entry, annotation in self.annotations:
                position, anchor = annotation.get_position(), annotation.xy
                entry["label_offset"] = [float(position[0] - anchor[0]), float(position[1] - anchor[1])]

        def reset_positions(self):
            for entry in self.samples + self.standards:
                entry["label_offset"] = None
            self.annotations = []
            self.preview()

        def current_samples(self, settings):
            family = settings["family"]
            return [entry for entry in self.samples if entry["included"] and
                    (family == "All included files" or str(Path(entry["path"]).parent) == family)]

        def signature(self, settings):
            # Dragging annotations changes their positions on the existing plot.
            # It must not force a redraw that would reset the user's zoom.
            samples = [{k: v for k, v in entry.items() if k != "label_offset"} for entry in self.samples]
            standards = [{k: v for k, v in entry.items() if k != "label_offset"} for entry in self.standards]
            return json.dumps([settings, samples, standards], sort_keys=True)

        def preview(self):
            try:
                self.capture_positions()
                settings = self.settings()
                self.report("Reading data and drawing preview…")
                fig, annotations, skipped = build_figure(self.current_samples(settings), self.standards, settings)
                self.show_figure(fig, annotations)
                self.preview_signature = self.signature(settings)
                self.report(f"Preview ready. {len(skipped)} skipped sample(s). Drag labels with toolbar pan/zoom off.")
                for item in skipped:
                    self.report("Skipped " + item)
                return True
            except (ValueError, OSError) as error:
                messagebox.showerror("Preview", str(error))
                self.report(str(error))
                return False

        def show_figure(self, fig, annotations):
            if self.toolbar:
                self.toolbar.destroy()
            for child in self.plot_host.winfo_children():
                child.destroy()
            self.figure, self.annotations = fig, annotations
            self.canvas = FigureCanvasTkAgg(fig, master=self.plot_host)
            self.toolbar = NavigationToolbar2Tk(self.canvas, self.plot_host, pack_toolbar=False)
            self.toolbar.pack(side="bottom", fill="x")
            self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
            self.canvas.draw()

        def output_folder(self):
            folder = filedialog.askdirectory(parent=self.root, title="Choose export folder")
            if folder:
                self.vars["output_dir"].set(folder)

        def export_current(self):
            try:
                self.capture_positions()
                settings = self.settings()
                if self.figure is None or self.preview_signature != self.signature(settings):
                    if not self.preview():
                        return
                    settings = self.settings()
                samples = self.current_samples(settings)
                folder = settings["output_dir"] or str(Path(samples[0]["path"]).parent)
                formats = [ext for ext in ("png", "svg", "pdf") if settings[ext]]
                if not clean_name(settings["output_name"]) or not formats:
                    raise ValueError("Enter an output name and choose an output format.")
                existing = [str(Path(folder) / f"{clean_name(settings['output_name'])}.{ext}") for ext in formats
                            if (Path(folder) / f"{clean_name(settings['output_name'])}.{ext}").exists()]
                if existing and not messagebox.askyesno("Replace graphs", "Replace existing files?\n" + "\n".join(existing)):
                    return
                self.report("Exporting graph…")
                paths = export_figure(self.figure, settings, folder, settings["output_name"])
                self.canvas.draw_idle()
                self.capture_positions()
                self.preview_signature = self.signature(settings)
                self.report("Saved " + ", ".join(str(path) for path in paths))
            except (ValueError, OSError, IndexError) as error:
                messagebox.showerror("Export", str(error))

        def export_folders(self):
            try:
                self.capture_positions()
                settings = self.settings()
                families = defaultdict(list)
                for entry in self.samples:
                    if entry["included"]:
                        families[str(Path(entry["path"]).parent)].append(entry)
                if not families:
                    raise ValueError("Add and include sample files first.")
                if not any(settings[ext] for ext in ("png", "svg", "pdf")):
                    raise ValueError("Choose an output format.")
                if not messagebox.askyesno("Export folders", f"Export {len(families)} graphs using the current standards and settings? Existing matching filenames will be replaced."):
                    return
                saved, failed = 0, []
                for index, (folder, samples) in enumerate(families.items(), 1):
                    self.report(f"Exporting folder {index}/{len(families)} — {folder}")
                    try:
                        fig, _, skipped = build_figure(samples, self.standards, settings)
                        if settings["output_dir"]:
                            # Subdirectories with numeric prefixes prevent same-name collisions.
                            destination = Path(settings["output_dir"]) / f"{index:03d}_{clean_name(Path(folder).name)}"
                        else:
                            destination = Path(folder)
                        export_figure(fig, settings, destination, settings["output_name"])
                        fig.clear()
                        saved += 1
                        for item in skipped:
                            self.report("Skipped " + item)
                    except (ValueError, OSError) as error:
                        failed.append(f"{folder}: {error}")
                self.report(f"Exported {saved} folder(s). Failed {len(failed)}.")
                for failure in failed:
                    self.report(failure)
                if failed:
                    messagebox.showwarning("Some folders failed", "\n".join(failed[:12]))
            except (ValueError, OSError) as error:
                messagebox.showerror("Export folders", str(error))

        def save_project(self):
            try:
                self.capture_positions()
                settings = self.settings()
                path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                    filetypes=[("PXRD project", "*.json")], title="Save project")
                if path:
                    payload = {"version": 1, "samples": self.samples, "standards": self.standards, "settings": settings}
                    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
                    self.report(f"Project saved: {path}")
            except (ValueError, OSError) as error:
                messagebox.showerror("Project", str(error))

        def load_project(self):
            path = filedialog.askopenfilename(parent=self.root, filetypes=[("PXRD project", "*.json")])
            if not path:
                return
            try:
                payload = json.loads(Path(path).read_text(encoding="utf-8"))
                if payload.get("version") != 1:
                    raise ValueError("Unsupported project format.")
                settings = {**DEFAULTS, **{k: v for k, v in payload["settings"].items() if k in DEFAULTS}}
                validate_settings(settings)
                lists = []
                for key in ("samples", "standards"):
                    entries = []
                    for item in payload[key]:
                        entry = make_entry(item["path"], key == "standards")
                        entry.update({k: item[k] for k in entry if k in item})
                        if not isinstance(entry["label"], str) or not isinstance(entry["path"], str):
                            raise ValueError("Invalid project file entry.")
                        entries.append(entry)
                    lists.append(entries)
                self.samples, self.standards = lists
                self.annotations = []
                for key, value in settings.items():
                    self.vars[key].set(value)
                self.refresh_tree()
                self.preview_signature = None
                self.report("Project loaded. Click Update preview.")
            except (ValueError, OSError, KeyError, TypeError) as error:
                messagebox.showerror("Project", str(error))

    root = tk.Tk()
    ttk.Style(root).theme_use("clam")
    App(root)
    root.mainloop()


if __name__ == "__main__":
    launch()
