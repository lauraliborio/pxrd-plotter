"""
make_pxrd_graph.py   (easy version: it asks you what it needs)
==============================================================
HOW TO USE
  1. Copy this file into the folder that contains your PXRD data files.
  2. Run it (double-click it, or right-click > Open with > Python).
  3. Answer the two questions:
        - which color gradient you want
        - what name to save the graph under
  4. A graph window opens. Close it and the graph is saved (PNG and SVG)
     in the same folder.

The program finds all data files in its folder, reads the milling time from
each file name (30min, 2h, 1.5 h ...), sorts them by time (shortest at the
bottom) and labels each curve with its time.

Requires Python with matplotlib and numpy:   pip install matplotlib numpy
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# ============================================================================
# SETUP  (done once by whoever installs the program; users do not need this)
# ============================================================================

DATA_EXTENSIONS = {".xy", ".xye", ".txt", ".dat", ".csv"}

# Reference patterns (standards) that are always added to the graph.
# (file path, label). Use FULL paths. Order = top to bottom. Use [] for none.
STANDARDS = [
    (r"C:\Users\User\Desktop\codes\PXRD\stds\ICSD_CollCode29 H-Nb2O5.xy",  r"H-Nb$_2$O$_5$"),
    (r"C:\Users\User\Desktop\codes\PXRD\stds\NbO_Pbam_1840.xy", r"T-Nb$_2$O$_5$"),
    (r"C:\Users\User\Desktop\codes\PXRD\stds\2082726 TT-nb2O5.xy",  r"TT-Nb$_2$O$_5$"),
]


X_MIN, X_MAX = 10.0, 70.0

GENERATED_SCRIPT_NAME = "plot_pxrd.py"

# Files with no time in the name are placed at the bottom and labelled with
# their file name. Set to True to skip them instead.
SKIP_FILES_WITHOUT_TIME = False

# Color gradients offered to the user:  key -> (name shown, matplotlib colormap)
COLORS = {
    "blue":   ("Blue",   "Blues"),
    "red":    ("Red",    "Reds"),
    "green":  ("Green",  "Greens"),
    "purple": ("Purple", "Purples"),
    "orange": ("Orange", "Oranges"),
    "pink":   ("Pink",   "RdPu"),
    "teal":   ("Teal",   "GnBu"),
}

# ============================================================================
# TIME DETECTION
# ============================================================================

# number + unit: "30min", "30 min", "2h", "1.5 h", "240 minutes", "2hrs"
TIME_RE = re.compile(
    r"(?<![A-Za-z0-9.,])(\d+(?:[.,]\d+)?)\s*(hours?|hrs?|h|minutes?|mins?)(?![A-Za-z])",
    re.IGNORECASE,
)


def parse_time(stem: str):
    """Return (minutes, label) from a file name, or (None, None)."""
    match = TIME_RE.search(stem)
    if not match:
        return None, None
    value = float(match.group(1).replace(",", "."))
    is_hours = match.group(2).lower().startswith("h")
    minutes = value * 60 if is_hours else value
    label = f"{value:g} h" if is_hours else f"{value:g} min"
    return minutes, label


def natural_sort_key(name: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


# ============================================================================
# TEMPLATE OF THE GRAPH SCRIPT
# ============================================================================

TEMPLATE = r'''from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MultipleLocator

# Generated automatically by make_pxrd_graph.py. Edit freely.

# ============================================================================
# USER SETTINGS
# ============================================================================

# (filename, Y multiplier, label shown on the graph)
# Order = bottom to top (unless FIRST_FILE_AT_TOP is True).
FILES_TO_PLOT = [
__FILES__
]

# Standards: (file path, label). Order = top to bottom in the standards band.
STANDARDS_TO_PLOT = [
__STANDARDS__
]

STD_FRACTION = 0.25          # fraction of the total graph height used by standards
STD_PEAK_FILL = 0.85         # tallest peak of each standard, as a fraction of its slot
STD_COLOR = "black"
STD_LINE_WIDTH = 1.5
STD_LABEL_FONT_SIZE = 16

X_COLUMN = 0
Y_COLUMN = 1
X_SCALE = 1.0

X_MIN = __XMIN__
X_MAX = __XMAX__

COLOR_SESSION = "__COLOR__"

FIRST_FILE_AT_TOP = False
OFFSET_FACTOR = 1
SHOW_SEPARATOR_LINES = False

SHOW_OUTER_BOX = True
OUTER_BOX_LINE_WIDTH = 2

LINE_WIDTH = 1.5
FONT_FAMILY = "Arial"
FONT_WEIGHT = "bold"

LABEL_FONT_SIZE = 16
AXIS_TITLE_FONT_SIZE = 16
TICK_LABEL_FONT_SIZE = 16
GRAPH_TITLE_FONT_SIZE = 14

LABEL_RIGHT_MARGIN = 1.5
LABEL_COLOR = "black"
LABEL_VERTICAL_GAP = 0.08
FIGURE_WIDTH_IN = 6.0
FIGURE_HEIGHT_IN = 8.0
OUTPUT_DPI = 900
GRAPH_TITLE = ""

X_MAJOR_TICK_SPACING = 10
X_MINOR_TICK_SPACING = 5

OUTPUT_BASENAME = __BASENAME__
OUTPUT_FORMATS = ("png", "svg")
SHOW_GRAPH = True

# True = labels can be dragged with the mouse in the graph window.
# (Turn off the zoom/pan buttons in the toolbar first, or dragging will not work.)
DRAGGABLE_LABELS = True

LOCK_SAVED_FIGURE_SIZE = True
SAVE_TIGHT_BBOX = False


# ============================================================================
# DATA READING AND PROCESSING
# ============================================================================

def parse_numeric_line(line: str):
    line = line.strip()
    if not line or line.startswith(("#", "//", ";")):
        return []
    values = []
    for piece in re.split(r"[\s,;]+", line):
        if not piece:
            continue
        try:
            values.append(float(piece))
        except ValueError:
            return []
    return values


def read_pattern(file_path: Path):
    x_values, y_values = [], []
    required_columns = max(X_COLUMN, Y_COLUMN) + 1

    with file_path.open("r", encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            values = parse_numeric_line(line)
            if len(values) < required_columns:
                continue
            x_values.append(values[X_COLUMN] / X_SCALE)
            y_values.append(values[Y_COLUMN])

    if len(x_values) < 2:
        raise ValueError("fewer than two valid numeric rows")

    x = np.asarray(x_values, dtype=float)
    y = np.asarray(y_values, dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    if x.size < 2:
        raise ValueError("fewer than two finite X/Y points")

    order = np.argsort(x)
    return x[order], y[order]


def normalize_pattern(x: np.ndarray, y: np.ndarray):
    """Minimum-baseline correction and area normalization in X_MIN--X_MAX."""
    mask = (x >= X_MIN) & (x <= X_MAX)
    if np.count_nonzero(mask) < 2:
        raise ValueError(f"not enough points between {X_MIN:g} and {X_MAX:g} degrees")

    x_selected = x[mask]
    y_selected = y[mask]
    baseline = float(np.min(y_selected))
    y_corrected = y_selected - baseline

    if hasattr(np, "trapezoid"):
        area = float(np.trapezoid(y_corrected, x_selected))
    else:
        area = float(np.trapz(y_corrected, x_selected))

    if not np.isfinite(area) or area <= 0:
        raise ValueError("baseline-corrected integrated area is zero or invalid")

    return x_selected, y_corrected / area, baseline, area


def select_folder() -> Path:
    """Folder given on the command line, otherwise the folder of this script."""
    if len(sys.argv) > 1:
        folder = Path(sys.argv[1].strip().strip('"').strip("'")).expanduser()
    else:
        folder = Path(__file__).resolve().parent
    if not folder.is_dir():
        raise NotADirectoryError(f"Folder not found: {folder}")
    return folder.resolve()


def choose_colors(number_of_curves: int):
    color_maps = __COLORMAPS__
    session = COLOR_SESSION.strip().lower()
    if session not in color_maps:
        raise ValueError(f"COLOR_SESSION must be one of: {', '.join(color_maps)}")
    cmap = plt.get_cmap(color_maps[session])
    positions = np.linspace(0.48, 0.92, max(number_of_curves, 2))
    return [cmap(position) for position in positions[:number_of_curves]]


def choose_files(folder: Path):
    """Return ordered (file path, Y multiplier, label) triples."""
    selected = []
    for entry in FILES_TO_PLOT:
        if len(entry) not in (2, 3):
            raise ValueError("Each entry must be (filename, multiplier[, label]).")
        filename, multiplier = entry[0], float(entry[1])
        label = entry[2] if len(entry) == 3 and entry[2] else Path(filename).stem
        file_path = folder / str(filename)
        if not file_path.is_file():
            raise FileNotFoundError(f"Selected file not found: {file_path}")
        if not np.isfinite(multiplier) or multiplier <= 0:
            raise ValueError(f"Y multiplier for {filename} must be positive.")
        selected.append((file_path, multiplier, label))
    return selected


def load_standards(folder: Path):
    """Read each standard, crop to X range, remove baseline, scale max to 1."""
    standards = []
    for filename, label in STANDARDS_TO_PLOT:
        file_path = folder / str(filename)
        if not file_path.is_file():
            raise FileNotFoundError(f"Standard file not found: {file_path}")

        x, y = read_pattern(file_path)
        mask = (x >= X_MIN) & (x <= X_MAX)
        if np.count_nonzero(mask) < 2:
            raise ValueError(f"Standard {file_path.name}: not enough points in X range")

        x = x[mask]
        y = y[mask] - np.min(y[mask])
        peak = float(np.max(y))
        if peak <= 0:
            raise ValueError(f"Standard {file_path.name}: no signal in X range")

        standards.append({"label": label, "x": x, "y": y / peak})
        print(f"Standard loaded: {file_path.name}")
    return standards


def add_label(ax, x, y, text, fontsize):
    """Curve label; can be dragged with the mouse when DRAGGABLE_LABELS is True."""
    label = ax.annotate(
        text,
        xy=(x, y),
        xytext=(x, y),
        xycoords="data",
        textcoords="data",
        color=LABEL_COLOR,
        fontsize=fontsize,
        fontweight=FONT_WEIGHT,
        va="bottom",
        ha="right",
        annotation_clip=False,
    )
    label.set_clip_on(False)
    if DRAGGABLE_LABELS:
        label.draggable(True)
    return label


def set_window_to_selected_size(fig):
    manager = getattr(fig.canvas, "manager", None)
    window = getattr(manager, "window", None) if manager is not None else None
    if window is None:
        return
    try:
        if hasattr(window, "showNormal"):
            window.showNormal()
        elif hasattr(window, "state"):
            window.state("normal")
        width_px = int(round(FIGURE_WIDTH_IN * fig.dpi))
        height_px = int(round(FIGURE_HEIGHT_IN * fig.dpi))
        if hasattr(window, "resize"):
            window.resize(width_px, height_px)
        elif hasattr(window, "geometry"):
            window.geometry(f"{width_px}x{height_px}")
    except Exception:
        pass


# ============================================================================
# GRAPH
# ============================================================================

def main():
    folder = select_folder()
    file_specs = choose_files(folder)

    if not file_specs:
        raise FileNotFoundError(f"No data files listed in FILES_TO_PLOT ({folder})")

    plt.rcParams.update({
        "font.family": FONT_FAMILY,
        "font.weight": FONT_WEIGHT,
        "axes.labelweight": FONT_WEIGHT,
        "axes.titleweight": FONT_WEIGHT,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
    })

    processed = []
    skipped = []

    for file_path, y_multiplier, label in file_specs:
        try:
            x, y = read_pattern(file_path)
            x_norm, y_norm, baseline, area = normalize_pattern(x, y)
            y_norm = y_norm * y_multiplier
            processed.append({
                "name": label,
                "x": x_norm,
                "y": y_norm,
                "baseline": baseline,
                "area": area,
                "multiplier": y_multiplier,
            })
            print(
                f"Processed: {file_path.name} -> '{label}' | "
                f"baseline = {baseline:.6g} | area = {area:.6g} | "
                f"Y multiplier = {y_multiplier:g}"
            )
        except Exception as error:
            skipped.append((file_path.name, str(error)))
            print(f"Skipped: {file_path.name} | {error}")

    if not processed:
        raise RuntimeError("None of the files contained valid PXRD data.")

    if FIRST_FILE_AT_TOP:
        processed.reverse()

    colors = choose_colors(len(processed))
    standards = load_standards(folder)

    largest_peak = max(float(np.max(item["y"])) for item in processed)
    if not np.isfinite(largest_peak) or largest_peak <= 0:
        largest_peak = 1.0
    offset_step = largest_peak * OFFSET_FACTOR

    fig, ax = plt.subplots(
        figsize=(FIGURE_WIDTH_IN, FIGURE_HEIGHT_IN),
        constrained_layout=False,
    )

    for index, (item, color) in enumerate(zip(processed, colors)):
        offset = index * offset_step
        ax.plot(
            item["x"],
            item["y"] + offset,
            color=color,
            linewidth=LINE_WIDTH,
            label=item["name"],
            solid_joinstyle="round",
            solid_capstyle="round",
        )

        label_y = (
            float(np.interp(X_MAX, item["x"], item["y"]))
            + offset
            + LABEL_VERTICAL_GAP * offset_step
        )
        add_label(ax, X_MAX - LABEL_RIGHT_MARGIN, label_y, item["name"], LABEL_FONT_SIZE)

        if SHOW_SEPARATOR_LINES and index > 0:
            ax.axhline(
                offset - 0.5 * offset_step,
                color="0.80",
                linewidth=0.65,
                linestyle=(0, (2, 3)),
                zorder=0,
            )

    # ---- Standards band: fixed fraction of the total graph height ----------
    sample_top = (len(processed) - 1) * offset_step + largest_peak
    y_bottom = 0.0

    if standards:
        n_std = len(standards)
        band_height = sample_top * STD_FRACTION / (1.0 - STD_FRACTION)
        slot = band_height / n_std

        for i, std in enumerate(standards):
            base = -(i + 1) * slot + 0.05 * slot
            ax.plot(
                std["x"],
                base + std["y"] * STD_PEAK_FILL * slot,
                color=STD_COLOR,
                linewidth=STD_LINE_WIDTH,
                solid_joinstyle="round",
                solid_capstyle="round",
            )
            add_label(ax, X_MAX - LABEL_RIGHT_MARGIN, base + 0.12 * slot, std["label"], STD_LABEL_FONT_SIZE)

        y_bottom = -band_height - 0.01 * (sample_top + band_height)

    ax.set_ylim(y_bottom, sample_top * 1.03)
    ax.set_xlim(X_MIN, X_MAX)
    ax.xaxis.set_major_locator(MultipleLocator(X_MAJOR_TICK_SPACING))
    ax.xaxis.set_minor_locator(MultipleLocator(X_MINOR_TICK_SPACING))
    ax.set_xlabel(
        r"$2\theta$ / degrees",
        fontsize=AXIS_TITLE_FONT_SIZE,
        fontweight=FONT_WEIGHT,
    )
    ax.set_ylabel(
        "Intensity / a.u.",
        fontsize=AXIS_TITLE_FONT_SIZE,
        fontweight=FONT_WEIGHT,
    )
    ax.tick_params(axis="both", which="both", labelsize=TICK_LABEL_FONT_SIZE)
    for tick_label in ax.get_xticklabels() + ax.get_yticklabels():
        tick_label.set_fontweight(FONT_WEIGHT)
    ax.set_yticks([])

    for spine in ax.spines.values():
        spine.set_visible(SHOW_OUTER_BOX)
        spine.set_linewidth(OUTER_BOX_LINE_WIDTH)

    if GRAPH_TITLE:
        ax.set_title(
            GRAPH_TITLE,
            fontsize=GRAPH_TITLE_FONT_SIZE,
            fontweight=FONT_WEIGHT,
            pad=10,
        )

    figure_margins = {"left": 0.13, "right": 0.97, "bottom": 0.12, "top": 0.96}
    fig.subplots_adjust(**figure_margins)

    manager = getattr(fig.canvas, "manager", None)
    if manager is not None and hasattr(manager, "set_window_title"):
        manager.set_window_title("Normalized PXRD patterns")

    if SHOW_GRAPH:
        set_window_to_selected_size(fig)
        print("The graph window is open. Drag the labels where you want them,")
        print("(zoom/pan buttons must be OFF), then close the window to save.")
        plt.show(block=True)

    if LOCK_SAVED_FIGURE_SIZE:
        fig.set_size_inches(FIGURE_WIDTH_IN, FIGURE_HEIGHT_IN, forward=False)
        fig.subplots_adjust(**figure_margins)
        fig.canvas.draw()

    output_paths = []
    bbox_option = "tight" if SAVE_TIGHT_BBOX else None

    for extension in OUTPUT_FORMATS:
        extension = extension.lower().lstrip(".")
        output_path = folder / f"{OUTPUT_BASENAME}.{extension}"
        save_options = {"bbox_inches": bbox_option}
        if extension == "png":
            save_options["dpi"] = OUTPUT_DPI
        fig.savefig(output_path, **save_options)
        output_paths.append(output_path)

    plt.close(fig)

    print("\nFinished.")
    print(f"Processed files: {len(processed)}")
    print(f"Skipped files: {len(skipped)}")
    print("Saved graphs:")
    for output_path in output_paths:
        print(f"  {output_path}")

    if skipped:
        print("\nSkipped-file details:")
        for filename, reason in skipped:
            print(f"  {filename}: {reason}")


if __name__ == "__main__":
    main()
'''


# ============================================================================
# QUESTIONS FOR THE USER
# ============================================================================

INVALID_FILENAME_CHARS = '<>:"/\\|?*'
OUTPUT_EXTENSIONS = ("png", "svg")     # must match OUTPUT_FORMATS in the template


def pause():
    try:
        input("\nPress Enter to close this window...")
    except EOFError:
        pass


def ask_yes_no(question: str) -> bool:
    while True:
        answer = input(f"{question} (y/n): ").strip().lower()
        if answer in ("y", "yes", "s", "sim"):
            return True
        if answer in ("n", "no", "nao", "não"):
            return False
        print("  Please type y or n.")


def ask_color() -> str:
    keys = list(COLORS)
    print("Available color gradients:")
    for number, key in enumerate(keys, start=1):
        print(f"   {number}. {COLORS[key][0]}")
    print("(The shortest milling time gets the lightest tone, the longest the darkest.)")

    while True:
        raw = input("\nType the NUMBER (or the name) of the color you want: ").strip().lower()
        if raw.isdigit() and 1 <= int(raw) <= len(keys):
            return keys[int(raw) - 1]
        if raw in COLORS:
            return raw
        print(f"  '{raw}' is not on the list. Type a number from 1 to {len(keys)}.")


def clean_name(name: str) -> str:
    """Remove characters Windows does not allow, and any .png/.svg ending."""
    name = name.strip().strip('"').strip("'")
    name = re.sub(r"\.(png|svg|jpg|jpeg|pdf)$", "", name, flags=re.IGNORECASE)
    name = "".join(ch for ch in name if ch not in INVALID_FILENAME_CHARS)
    return name.strip().rstrip(".")


def ask_output_name(folder: Path) -> str:
    default = clean_name(folder.name) or "pxrd_graph"
    while True:
        raw = input(f'\nName to save the graph under [press Enter for "{default}"]: ')
        name = clean_name(raw) if raw.strip() else default
        if not name:
            print("  That name is empty or invalid. Try again.")
            continue
        if raw.strip() and name != raw.strip():
            print(f"  Name adjusted to: {name}")

        existing = [f"{name}.{ext}" for ext in OUTPUT_EXTENSIONS
                    if (folder / f"{name}.{ext}").exists()]
        if existing:
            print(f"  These files already exist: {', '.join(existing)}")
            if not ask_yes_no("  Replace them?"):
                continue
        return name


# ============================================================================
# GENERATOR
# ============================================================================

def get_folder() -> Path:
    if len(sys.argv) > 1:
        folder = Path(sys.argv[1].strip().strip('"').strip("'")).expanduser()
    else:
        try:
            folder = Path(__file__).resolve().parent
        except NameError:          # interactive consoles
            folder = Path.cwd()
    if not folder.is_dir():
        raise NotADirectoryError(f"Folder not found: {folder}")
    return folder.resolve()


def check_packages():
    missing = []
    for module in ("numpy", "matplotlib"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        print("The following Python packages are missing: " + ", ".join(missing))
        print("Install them by typing this in a terminal, then run this program again:")
        print("    pip install " + " ".join(missing))
        return False
    return True


def main():
    print("=" * 60)
    print("  PXRD graph maker")
    print("=" * 60)

    if not check_packages():
        return

    folder = get_folder()
    print(f"\nFolder: {folder}\n")

    # ---- standards check ----------------------------------------------------
    standards = [(p, l) for p, l in STANDARDS if Path(p).is_file()]
    missing = [p for p, _ in STANDARDS if not Path(p).is_file()]
    if missing:
        print("WARNING: these standard files were not found:")
        for p in missing:
            print(f"   {p}")
        if not ask_yes_no("Continue without them?"):
            return
        print()

    standard_names = {Path(p).name.lower() for p, _ in STANDARDS}

    # ---- find data files ----------------------------------------------------
    candidates = [
        p for p in folder.iterdir()
        if p.is_file()
        and p.suffix.lower() in DATA_EXTENSIONS
        and not p.name.startswith(("~", "."))
        and p.name.lower() not in standard_names
    ]

    timed, untimed = [], []
    for path in candidates:
        minutes, label = parse_time(path.stem)
        if minutes is None:
            untimed.append(path)
        else:
            timed.append((minutes, natural_sort_key(path.name), path, label))

    timed.sort(key=lambda t: (t[0], t[1]))
    untimed.sort(key=lambda p: natural_sort_key(p.name))

    if not timed and not untimed:
        print("No data files were found in this folder.")
        print(f"Supported file types: {', '.join(sorted(DATA_EXTENSIONS))}")
        print("Copy this program into the folder with your PXRD files and run it again.")
        return

    entries = []   # (filename, label)
    untimed_names = {p.name for p in untimed}
    if not SKIP_FILES_WITHOUT_TIME:
        for path in untimed:
            entries.append((path.name, path.stem))
    for _, _, path, label in timed:
        entries.append((path.name, label))

    print("Files found (bottom -> top of the graph):")
    for i, (name, label) in enumerate(entries, start=1):
        flag = "   <-- no time found in the name" if name in untimed_names else ""
        print(f"  {i:2d}. {name:45s} -> '{label}'{flag}")

    times = [t[0] for t in timed]
    duplicates = sorted({t for t in times if times.count(t) > 1})
    if duplicates:
        print("\nWARNING: more than one file has the same time "
              f"({', '.join(f'{d:g} min' for d in duplicates)}). Check the list above.")
    if untimed:
        action = "skipped" if SKIP_FILES_WITHOUT_TIME else "placed at the bottom with their file names"
        print(f"NOTE: {len(untimed)} file(s) without a time in the name were {action}.")

    # ---- ask the user -------------------------------------------------------
    print()
    color = ask_color()
    output_name = ask_output_name(folder)

    # ---- write script -------------------------------------------------------
    files_text = "\n".join(f"    ({n!r}, 1, {l!r})," for n, l in entries)
    standards_text = "\n".join(f"    ({p!r}, {l!r})," for p, l in standards)
    colormaps = {key: cmap for key, (_, cmap) in COLORS.items()}

    script = (
        TEMPLATE
        .replace("__FILES__", files_text)
        .replace("__STANDARDS__", standards_text)
        .replace("__XMIN__", repr(float(X_MIN)))
        .replace("__XMAX__", repr(float(X_MAX)))
        .replace("__COLORMAPS__", repr(colormaps))
        .replace("__COLOR__", color)
        .replace("__BASENAME__", repr(output_name))
    )

    script_path = folder / GENERATED_SCRIPT_NAME
    script_path.write_text(script, encoding="utf-8")

    print(f"\nCreating the graph in {COLORS[color][0].lower()}...")
    print("A window will open. Drag the labels to where you want them,")
    print("then close the window when you are happy; the graph is saved when it closes.\n")
    print("(Do not use the zoom/pan toolbar buttons while dragging labels.)")
    subprocess.run([sys.executable, str(script_path), str(folder)], check=False)


def run():
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled.")
    except Exception as error:
        print(f"\nSomething went wrong: {error}")
    pause()


if __name__ == "__main__":
    run()
