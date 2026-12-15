from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MultipleLocator

# Generated automatically by make_pxrd_script.py. Edit freely.

# ============================================================================
# USER SETTINGS
# ============================================================================

# (filename, Y multiplier, label shown on the graph)
# Order = bottom to top (unless FIRST_FILE_AT_TOP is True).
FILES_TO_PLOT = [
    ('H P23 SS 1h.xy', 1, '1 h'),
    ('H P23 SS 2h.xy', 1, '2 h'),
    ('H P23 SS 3h.xy', 1, '3 h'),
    ('H P23 SS 4h.xy', 1, '4 h'),
    ('H P23 SS 5h.xy', 1, '5 h'),
    ('H P23 SS 6h.xy', 1, '6 h'),
    ('PSS 7h.xy', 1, '7 h'),
    ('PSS 8h.xy', 1, '8 h'),
]

# Standards: (file path, label). Order = top to bottom in the standards band.
STANDARDS_TO_PLOT = [
    ('C:/PXRD/Standards/T-Nb2O5.xy', 'T-Nb$_2$O$_5$'),
    ('C:/PXRD/Standards/TT-Nb2O5.xy', 'TT-Nb$_2$O$_5$'),
    ('C:/PXRD/Standards/H-Nb2O5.xy', 'H-Nb$_2$O$_5$'),
]

STD_FRACTION = 0.25          # fraction of the total graph height used by standards
STD_PEAK_FILL = 0.85         # tallest peak of each standard, as a fraction of its slot
STD_COLOR = "black"
STD_LINE_WIDTH = 1.5
STD_LABEL_FONT_SIZE = 12

X_COLUMN = 0
Y_COLUMN = 1
X_SCALE = 1.0

X_MIN = 10.0
X_MAX = 80.0

COLOR_SESSION = "green"

FIRST_FILE_AT_TOP = False
OFFSET_FACTOR = 1
SHOW_SEPARATOR_LINES = False

SHOW_OUTER_BOX = True
OUTER_BOX_LINE_WIDTH = 1.2

LINE_WIDTH = 1.5
FONT_FAMILY = "Arial"
FONT_WEIGHT = "bold"

LABEL_FONT_SIZE = 12
AXIS_TITLE_FONT_SIZE = 13
TICK_LABEL_FONT_SIZE = 11
GRAPH_TITLE_FONT_SIZE = 14

LABEL_RIGHT_MARGIN = 1.5
LABEL_COLOR = "black"
LABEL_VERTICAL_GAP = 0.025
FIGURE_WIDTH_IN = 6.0
FIGURE_HEIGHT_IN = 8.0
OUTPUT_DPI = 600
GRAPH_TITLE = ""

X_MAJOR_TICK_SPACING = 10
X_MINOR_TICK_SPACING = 5

OUTPUT_BASENAME = 'automation test'
OUTPUT_FORMATS = ("png", "svg")
SHOW_GRAPH = True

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
    color_maps = {"blue": "Blues", "red": "Reds", "green": "Greens"}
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
        ax.text(
            X_MAX - LABEL_RIGHT_MARGIN,
            label_y,
            item["name"],
            color=LABEL_COLOR,
            fontsize=LABEL_FONT_SIZE,
            fontweight=FONT_WEIGHT,
            va="bottom",
            ha="right",
            clip_on=True,
        )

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
            ax.text(
                X_MAX - LABEL_RIGHT_MARGIN,
                base + 0.12 * slot,
                std["label"],
                color=LABEL_COLOR,
                fontsize=STD_LABEL_FONT_SIZE,
                fontweight=FONT_WEIGHT,
                va="bottom",
                ha="right",
                clip_on=True,
            )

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
        print("The graph window is open. Zoom or pan if desired, then close it to save.")
        plt.show(block=True)

    if LOCK_SAVED_FIGURE_SIZE:
        fig.set_size_inches(FIGURE_WIDTH_IN, FIGURE_HEIGHT_IN, forward=False)
        fig.subplots_adjust(**figure_margins)
        fig.canvas.draw()

    output_paths = []
    palette_name = COLOR_SESSION.strip().lower()
    bbox_option = "tight" if SAVE_TIGHT_BBOX else None

    for extension in OUTPUT_FORMATS:
        extension = extension.lower().lstrip(".")
        output_path = folder / f"{OUTPUT_BASENAME}_{palette_name}.{extension}"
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
