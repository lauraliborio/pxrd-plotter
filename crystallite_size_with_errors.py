"""Crystallite-size families with supplied vertical error bars.

INPUT: five columns, in this order:
    Time_min  H_size_nm  T_size_nm  H_error_nm  T_error_nm
Lines beginning with # are comments. nan/NA means unavailable (not zero).
H uses squares; T uses circles. Both phases and their error bars use the
family's colour. Sizes and errors are plotted as supplied, with no fitting,
normalization, interpolation, or recalculation of uncertainties.

VS CODE:
1. Put the four XY files beside this script, or edit DATA_DIRECTORY.
2. Edit file/label/color in INPUT_GROUPS below to use your own palette.
3. Run the Python file. Close the Matplotlib window to save PNG/SVG/PDF.

Dependencies: python -m pip install numpy matplotlib
Optional headless export: python crystallite_size_with_errors.py --no-show
The output folder defaults to the first dataset's folder. Toolbar, figure-size
locking, axis settings and legend options follow your original program.
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MultipleLocator, NullLocator

# ============================================================================
# EDIT HERE: folder, file names, legend names, and ONE colour for each family.
# Keep the four XY files beside this script, or replace DATA_DIRECTORY below.
# Example: DATA_DIRECTORY = Path(r"C:/Users/User/Desktop/codes/crystallite size")
# ============================================================================
DATA_DIRECTORY = Path(__file__).resolve().parent

INPUT_GROUPS = [
    {"file": "H_400rpm_BPR43p2_sizes_errors.xy", "label": "400 rpm BPR 43.2", "color": "#C5DD59"},
    {"file": "H_750rpm_BPR21p6_sizes_errors.xy", "label": "750 rpm BPR 21.6", "color": "#8C9424"},
    {"file": "H_400rpm_BPR21p6_sizes_errors.xy", "label": "400 rpm BPR 21.6", "color": "#169120"},
    {"file": "H_MM400_SS_sizes_errors.xy", "label": "MM400 + SS jar", "color": "#23579B"},
]

# H: square; T: circle. Shared by all families.
SHOW_ERROR_BARS = True
ERROR_CAPSIZE = 4.0           # cap half-width, in points
ERROR_LINE_WIDTH = 1.2
ERROR_CAP_THICKNESS = 1.2

# Defaults for the two phases. Column indices start at ZERO.
# Rename labels here for other phases, e.g. label="T" and label="TT".
PHASES = [
    {"key": "H", "column": 1, "error_column": 3, "label": "H", "marker": "s", "linestyle": "--"},
    {"key": "T", "column": 2, "error_column": 4, "label": "T", "marker": "o", "linestyle": "--"},
]
TIME_COLUMN = 0
DATA_KIND = "size"            # selects size or percentage validation
VALUE_MULTIPLIER = 1.0        # size: 1 for nm, 1000 for micrometres -> nm
INPUT_IS_FRACTION = False     # percentage only: True converts 0--1 to 0--100
# Optional per-family input settings: time_column, columns={"H":1,"T":2},
# error_columns={"H":3,"T":4}, value_multiplier, input_is_fraction. A family "style" dictionary sets a
# shared style for its phases; phase_styles takes priority over all defaults.
# As in the earlier size-family version, common line options (color, marker,
# markersize, linestyle, linewidth, etc.) can also be put directly in a group.
# Optional family phase_styles entries override shared group options.
DEFAULT_STYLE = {"markersize": 4, "linewidth": 2,
                 "markerfacecolor": None, "markeredgecolor": None,
                 "markeredgewidth": 0.8, "alpha": 1.0,
                 "clip_on": True, "zorder": 3}
FAMILY_COLORS = ["#169120", "#BDC732", "#8054A1", "#23579B"]
DELIMITER = "auto"            # "auto", ",", ";", "\t", or "whitespace"
DECIMAL_SEPARATOR = "."       # use "," for decimal commas with ;/tab input
HAS_HEADER = "auto"           # "auto", True, False; one optional header row
ENCODING = "utf-8-sig"
SORT_BY_TIME = True
CONNECT_ACROSS_MISSING = True # False leaves gaps at NA/blank cells

X_LABEL = "Milling time (min)"
Y_LABEL = "Crystallite size (nm)"
GRAPH_TITLE = ""
X_MIN, X_MAX = 0, None      # None = automatic; e.g. 0, 60
Y_MIN, Y_MAX = 0, None          # start at zero; automatic upper limit in nm
X_MAJOR_TICK_SPACING = None    # None = automatic; e.g. 10
Y_MAJOR_TICK_SPACING = None      # e.g. 10 or 20
X_MINOR_TICK_SPACING = None    # None = no minor ticks; e.g. 5
Y_MINOR_TICK_SPACING = None
X_TICK_ROTATION = 0
TICK_DIRECTION = "out"        # "in", "out", "inout"
MAJOR_TICK_LENGTH = 4
MINOR_TICK_LENGTH = 2
TICK_WIDTH = 0.8
TICK_TOP = False
TICK_RIGHT = False

FONT_FAMILY = "Arial"    # "Arial", "Times New Roman", etc. if installed
FONT_WEIGHT = "bold"        # "normal" or "bold"
AXIS_TITLE_FONT_SIZE = 18
AXIS_TITLE_FONT_WEIGHT = "bold"
TICK_LABEL_FONT_SIZE = 18
LEGEND_FONT_SIZE = 12
GRAPH_TITLE_FONT_SIZE = 18
AXIS_LABEL_PADDING = 8
TITLE_PADDING = 18
GRAPH_TITLE_Y = 1.36           # room above a four-entry stacked legend
TEXT_COLOR = "#000000"

SHOW_LEGEND = True
LEGEND_LOCATION = "lower center"
LEGEND_ANCHOR = (0.5, 1.02)     # axes coordinates; None uses LOCATION only
LEGEND_COLUMNS = 2            # two phases for each family
AUTO_FIT_TOP_TEXT = True      # reserve room for external legend/title
LEGEND_FRAME = False
LEGEND_DRAGGABLE = True
LEGEND_HANDLE_LENGTH = 1.6
LEGEND_COLUMN_SPACING = 1.2

SHOW_GRID = False
GRID_AXIS = "y"                # "x", "y", or "both"
GRID_COLOR = "#D5D9DD"
GRID_LINESTYLE = "-"
GRID_LINE_WIDTH = 2
GRID_ALPHA = 1.0
VISIBLE_SPINES = ("left", "bottom", "top", "right")  # add "top", "right" for a full box
SPINE_COLOR = "#000000"
SPINE_LINE_WIDTH = 2
FIGURE_FACE_COLOR = "white"
AXES_FACE_COLOR = "white"

FIGURE_WIDTH_IN = 8
FIGURE_HEIGHT_IN = 6
SCREEN_DPI = 100
# Fraction of canvas. Increase top margin for a long title or external legend.
FIGURE_MARGINS = {"left": 0.13, "right": 0.97, "bottom": 0.17, "top": 0.73}
SHOW_GRAPH = True
LOCK_SAVED_FIGURE_SIZE = True
SAVE_TIGHT_BBOX = False         # True crops margins and CHANGES output dimensions
OUTPUT_DIRECTORY = ""          # empty = FIRST input file's folder
OUTPUT_BASENAME = "crystallite_sizes_with_errors"           # empty = FIRST input filename + OUTPUT_SUFFIX
OUTPUT_SUFFIX = "_crystallite_size_families"
OUTPUT_FORMATS = ("png", "svg", "pdf")
OUTPUT_DPI = 1200
TRANSPARENT_BACKGROUND = False
# "path" locks the SVG lettering appearance on other computers.
# "none" keeps text editable, but the receiving computer needs the same font.
SVG_FONT_TYPE = "path"

# ============================================================================
# IMPLEMENTATION
# ============================================================================

MISSING = {"", "na", "n/a", "nan", "none", "null", "-", "—"}


def read_data(path: Path, family=None):
    """Read time, H size, T size, H error, T error; retain missing values.

    Errors are symmetric +/- distances in the same units as sizes, not percent.
    This script does not infer whether supplied errors are SD, SE, or refinement
    uncertainties; it plots exactly the error magnitudes supplied in the file.
    """
    family = family or {}
    if DECIMAL_SEPARATOR not in (".", ","):
        raise ValueError("DECIMAL_SEPARATOR must be '.' or ','.")
    if HAS_HEADER not in ("auto", True, False):
        raise ValueError("HAS_HEADER must be 'auto', True, or False.")
    time_column = family.get("time_column", TIME_COLUMN)
    phase_columns = family.get("columns", {})
    error_columns = family.get("error_columns", {})
    columns = ([time_column]
               + [phase_columns.get(p["key"], p["column"]) for p in PHASES]
               + [error_columns.get(p["key"], p["error_column"]) for p in PHASES])
    if any(not isinstance(c, int) or c < 0 for c in columns):
        raise ValueError("Column numbers must be nonnegative integers.")
    multiplier = family.get("value_multiplier", VALUE_MULTIPLIER)
    if not np.isfinite(multiplier) or multiplier <= 0:
        raise ValueError("value_multiplier must be positive and finite.")
    if DATA_KIND == "percentage" and family.get("input_is_fraction", INPUT_IS_FRACTION):
        multiplier *= 100
    lines = [(n, line) for n, line in enumerate(path.read_text(encoding=ENCODING).splitlines(), 1)
             if line.strip() and not line.lstrip().startswith(("#", "//"))]
    if not lines:
        raise ValueError("The input file is empty.")
    delimiter = DELIMITER
    if delimiter == "auto":
        delimiter = next((d for d in (";", "\t", ",")
                          if any(d in line for _, line in lines[:10])), "whitespace")
    if delimiter != "whitespace" and len(delimiter) != 1:
        raise ValueError("Invalid DELIMITER setting.")
    if delimiter == "," and DECIMAL_SEPARATOR == ",":
        raise ValueError("Comma decimals need semicolon/tab/whitespace columns.")

    def number(token):
        token = token.strip()
        if token.lower() in MISSING:
            return np.nan
        value = float(token.replace(",", ".") if DECIMAL_SEPARATOR == "," else token)
        if not np.isfinite(value):
            raise ValueError("Infinite values are not supported.")
        return value

    rows = []
    for index, (line_number, line) in enumerate(lines):
        if index == 0 and HAS_HEADER is True:
            continue
        tokens = (line.split() if delimiter == "whitespace"
                  else next(csv.reader(io.StringIO(line), delimiter=delimiter)))
        if index == 0 and HAS_HEADER == "auto":
            try:
                number(tokens[time_column])
            except (ValueError, IndexError):
                print(f"Header detected: {line}")
                continue
        if len(tokens) <= max(columns):
            raise ValueError(f"Line {line_number}: expected time, H size, T size, H error, T error "
                             f"(at least {max(columns)+1} columns). Use NA or nan for unavailable values/errors.")
        try:
            row = [number(tokens[c]) for c in columns]
        except ValueError as error:
            raise ValueError(f"Line {line_number}: invalid numeric value ({error}).") from error
        if not np.isfinite(row[0]):
            raise ValueError(f"Line {line_number}: time is missing.")
        for i, phase in enumerate(PHASES, 1):
            row[i] *= multiplier
            if np.isnan(row[i]):
                continue
            if not np.isfinite(row[i]):
                raise ValueError(f"Line {line_number}: invalid {phase['label']} value.")
            if DATA_KIND == "size" and row[i] <= 0:
                raise ValueError(f"Line {line_number}: {phase['label']} size must be positive; "
                                 "use NA/blank for an unavailable phase.")
            if DATA_KIND == "percentage" and not 0 <= row[i] <= 100:
                raise ValueError(f"Line {line_number}: {phase['label']} must be within 0--100%.")
        for i, phase in enumerate(PHASES, 1):
            ei = i + len(PHASES)
            row[ei] *= multiplier
            if np.isinf(row[ei]) or (np.isfinite(row[ei]) and row[ei] < 0):
                raise ValueError(f"Line {line_number}: {phase['label']} error must be nonnegative; "
                                 "use nan for an unavailable error.")
        rows.append(row)
    if not rows:
        raise ValueError("No numeric data found.")
    values = np.asarray(rows, dtype=float)
    if SORT_BY_TIME:
        values = values[np.argsort(values[:, 0], kind="stable")]
    if not np.any(np.isfinite(values[:, 1:1+len(PHASES)])):
        raise ValueError("All phase values are missing.")
    if DATA_KIND == "percentage":
        phase_values = values[:, 1:1+len(PHASES)]
        complete = np.all(np.isfinite(phase_values), axis=1)
        if np.any(phase_values[complete].sum(axis=1) > 100.5):
            print(f"Warning: phase totals exceed 100.5% in {path.name}; check the data. "
                  "No renormalization was performed.")
    return values


def make_plot(groups):
    plt.rcParams.update({
        "font.family": FONT_FAMILY, "font.weight": FONT_WEIGHT,
        "text.color": TEXT_COLOR, "axes.labelcolor": TEXT_COLOR,
        "xtick.color": TEXT_COLOR, "ytick.color": TEXT_COLOR,
        "font.size": TICK_LABEL_FONT_SIZE, "svg.fonttype": SVG_FONT_TYPE,
        "pdf.fonttype": 42, "axes.formatter.useoffset": False,
        "savefig.bbox": None,
    })
    fig, ax = plt.subplots(figsize=(FIGURE_WIDTH_IN, FIGURE_HEIGHT_IN), dpi=SCREEN_DPI)
    fig.set_facecolor(FIGURE_FACE_COLOR)
    ax.set_facecolor(AXES_FACE_COLOR)
    for group in groups:
        values = group["values"]
        y = values[:, 1]
        valid = np.isfinite(y)
        if not np.any(valid):
            print(f"No results for {group['label']}; this group is omitted.")
            continue
        x_plot, y_plot = ((values[valid, 0], y[valid]) if CONNECT_ACROSS_MISSING
                          else (values[:, 0], y))
        # One plot call per group: points from separate groups never connect.
        ax.plot(x_plot, y_plot, label=group["label"], **group["style"])
        # Draw errors separately so a missing error never removes a valid marker.
        # ecolor is always taken from the plotted dataset's colour.
        errors = group["errors"]
        with_error = valid & np.isfinite(errors)
        if SHOW_ERROR_BARS and np.any(with_error):
            ax.errorbar(values[with_error, 0], y[with_error], yerr=errors[with_error],
                        fmt="none", color=group["style"]["color"],
                        ecolor=group["style"]["color"],
                        elinewidth=ERROR_LINE_WIDTH, capsize=ERROR_CAPSIZE,
                        capthick=ERROR_CAP_THICKNESS,
                        alpha=group["style"].get("alpha", 1.0),
                        clip_on=group["style"].get("clip_on", True),
                        zorder=group["style"].get("zorder", 3)-0.1,
                        label="_nolegend_")
        if SHOW_ERROR_BARS and np.any(valid & ~np.isfinite(errors)):
            print(f"{group['label']}: {np.count_nonzero(valid & ~np.isfinite(errors))} "
                  "points have no supplied uncertainty; markers retained without bars.")
        print(f"{group['label']}: {np.count_nonzero(valid)} plotted points")
    ax.set_xlabel(X_LABEL, fontsize=AXIS_TITLE_FONT_SIZE,
                  fontweight=AXIS_TITLE_FONT_WEIGHT, labelpad=AXIS_LABEL_PADDING)
    ax.set_ylabel(Y_LABEL, fontsize=AXIS_TITLE_FONT_SIZE,
                  fontweight=AXIS_TITLE_FONT_WEIGHT, labelpad=AXIS_LABEL_PADDING)
    ax.set_title(GRAPH_TITLE, fontsize=GRAPH_TITLE_FONT_SIZE,
                 fontweight=FONT_WEIGHT, pad=TITLE_PADDING, y=GRAPH_TITLE_Y)
    ax.set_xlim(left=X_MIN, right=X_MAX)
    ax.set_ylim(bottom=Y_MIN, top=Y_MAX)
    for axis, major, minor in ((ax.xaxis, X_MAJOR_TICK_SPACING, X_MINOR_TICK_SPACING),
                               (ax.yaxis, Y_MAJOR_TICK_SPACING, Y_MINOR_TICK_SPACING)):
        if major is not None:
            if major <= 0:
                raise ValueError("Major tick spacing must be positive or None.")
            axis.set_major_locator(MultipleLocator(major))
        if minor is not None and minor <= 0:
            raise ValueError("Minor tick spacing must be positive or None.")
        axis.set_minor_locator(NullLocator() if minor is None else MultipleLocator(minor))
    ax.tick_params(which="both", direction=TICK_DIRECTION, width=TICK_WIDTH,
                   top=TICK_TOP, right=TICK_RIGHT, labelsize=TICK_LABEL_FONT_SIZE)
    ax.tick_params(which="major", length=MAJOR_TICK_LENGTH)
    ax.tick_params(which="minor", length=MINOR_TICK_LENGTH)
    ax.tick_params(axis="x", labelrotation=X_TICK_ROTATION)
    for tick in ax.get_xticklabels() + ax.get_yticklabels():
        tick.set_fontweight(FONT_WEIGHT)
    ax.set_axisbelow(True)
    if SHOW_GRID:
        ax.grid(True, axis=GRID_AXIS, which="major", color=GRID_COLOR,
                linestyle=GRID_LINESTYLE, linewidth=GRID_LINE_WIDTH, alpha=GRID_ALPHA)
    for name, spine in ax.spines.items():
        spine.set_visible(name in VISIBLE_SPINES)
        spine.set_color(SPINE_COLOR)
        spine.set_linewidth(SPINE_LINE_WIDTH)
    if SHOW_LEGEND:
        legend = ax.legend(loc=LEGEND_LOCATION, bbox_to_anchor=LEGEND_ANCHOR,
                           ncol=LEGEND_COLUMNS, frameon=LEGEND_FRAME,
                           prop={"size": LEGEND_FONT_SIZE, "weight": FONT_WEIGHT},
                           handlelength=LEGEND_HANDLE_LENGTH,
                           columnspacing=LEGEND_COLUMN_SPACING)
        legend.set_draggable(LEGEND_DRAGGABLE)
    fig.subplots_adjust(**FIGURE_MARGINS)
    fit_top_text(fig, ax)
    return fig, ax


def load_groups(cli_files=None):
    """Read each family once; generate one separate curve for each phase."""
    if len({p["key"] for p in PHASES}) != len(PHASES):
        raise ValueError("PHASES keys must be unique.")
    configured = [dict(f) for f in INPUT_GROUPS if str(f.get("file", "")).strip()]
    if cli_files:
        by_name = {Path(str(f["file"])).name: f for f in configured}
        specs = [{**by_name.get(Path(p).name, {}), "file": p} for p in cli_files]
    else:
        specs = configured
    if not specs:
        raise SystemExit("Add file names to INPUT_GROUPS, or pass data files on the command line.")
    if not FAMILY_COLORS:
        raise ValueError("FAMILY_COLORS must contain at least one colour.")
    curves = []
    for family_index, family in enumerate(specs):
        path = Path(str(family["file"]).strip().strip('"').strip("'")).expanduser()
        if not path.is_absolute():
            path = Path(DATA_DIRECTORY).expanduser() / path
        path = path.resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Data file not found: {path}")
        family_label = family.get("label") or path.stem
        try:
            values = read_data(path, family)
        except (ValueError, OSError, csv.Error) as error:
            raise ValueError(f"{path.name}: {error}") from error
        unknown = set(family.get("phase_styles", {})) - {p["key"] for p in PHASES}
        if unknown:
            raise ValueError(f"{family_label}: unknown phase_styles keys: {sorted(unknown)}")
        for phase_index, phase in enumerate(PHASES, 1):
            style = dict(DEFAULT_STYLE)
            style["color"] = FAMILY_COLORS[family_index % len(FAMILY_COLORS)]
            style.update({k: v for k, v in phase.items() if k not in ("key", "column", "error_column", "label")})
            style.update(family.get("style", {}))
            style.update({k: v for k, v in family.items() if k not in (
                "file", "label", "style", "phase_styles", "columns", "error_columns", "time_column",
                "value_multiplier", "input_is_fraction")})
            style.update(family.get("phase_styles", {}).get(phase["key"], {}))
            if not style.pop("enabled", True):
                continue
            legend_label = style.pop("label", f"{family_label} - {phase['label']}")
            if not np.any(np.isfinite(values[:, phase_index])):
                print(f"No results for {legend_label}; omitted from the graph.")
                continue
            for key in ("markerfacecolor", "markeredgecolor"):
                if style.get(key) is None:
                    style[key] = style["color"]
            curves.append({"path": path, "label": legend_label, "style": style,
                           "values": values[:, [0, phase_index]],
                           "errors": values[:, phase_index+len(PHASES)]})
        print(f"Loaded family {family_label}: {path}")
    if not curves:
        raise ValueError("No enabled phase has valid points to plot.")
    return curves


def fit_top_text(fig, ax):
    """Fit an external top legend/title without changing the physical canvas."""
    if not AUTO_FIT_TOP_TEXT:
        return
    legend = ax.get_legend()
    external_top = (legend is not None and LEGEND_ANCHOR is not None
                    and LEGEND_ANCHOR[1] >= 1 and LEGEND_LOCATION == "lower center")
    if not external_top:
        return
    # Compute space in points at the current DPI. Keep horizontal margins fixed.
    for _ in range(3):
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        legend_box = legend.get_window_extent(renderer)
        top = fig.subplotpars.top
        gap = 6 * fig.dpi / 72
        if GRAPH_TITLE:
            title_box = ax.title.get_window_extent(renderer)
            shift = legend_box.y1 + gap - title_box.y0
            if abs(shift) > 1:
                ax.title.set_position((ax.title.get_position()[0],
                                       ax.title.get_position()[1] + shift / ax.bbox.height))
                fig.canvas.draw()
                title_box = ax.title.get_window_extent(fig.canvas.get_renderer())
            highest = title_box.y1
        else:
            highest = legend_box.y1
        overflow = highest + gap - fig.bbox.y1
        if overflow <= 1:
            break
        new_top = top - overflow / fig.bbox.height - 0.005
        if new_top <= fig.subplotpars.bottom + 0.20:
            raise ValueError("Legend is too large: increase LEGEND_COLUMNS/figure height "
                             "or reduce LEGEND_FONT_SIZE.")
        fig.subplots_adjust(top=new_top)


def save_plot(fig, source_path, output_directory=None):
    folder = Path(output_directory or OUTPUT_DIRECTORY or source_path.parent).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    basename = OUTPUT_BASENAME or source_path.stem + OUTPUT_SUFFIX
    if Path(basename).name != basename or basename in (".", ".."):
        raise ValueError("OUTPUT_BASENAME must be a filename without folders.")
    if LOCK_SAVED_FIGURE_SIZE:
        # forward=False avoids resizing a GUI window that has already closed.
        fig.set_size_inches(FIGURE_WIDTH_IN, FIGURE_HEIGHT_IN, forward=False)
        fig.subplots_adjust(**FIGURE_MARGINS)
        fit_top_text(fig, fig.axes[0])
    outputs = []
    for extension in OUTPUT_FORMATS:
        extension = extension.lower().lstrip(".")
        if extension not in fig.canvas.get_supported_filetypes():
            raise ValueError(f"Unsupported output format: {extension}")
        output = folder / f"{basename}.{extension}"
        if output.resolve() == source_path.resolve():
            raise ValueError("Output would overwrite the input data file.")
        fig.savefig(output, dpi=OUTPUT_DPI, transparent=TRANSPARENT_BACKGROUND,
                    bbox_inches="tight" if SAVE_TIGHT_BBOX else None)
        outputs.append(output.resolve())
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", help="One or more five-column CSV/XY/TXT/TSV/DAT files")
    parser.add_argument("--no-show", action="store_true", help="Export without opening a window")
    parser.add_argument("--output-dir", help="Override the output folder")
    args = parser.parse_args()
    groups = load_groups(args.files)
    fig, _ = make_plot(groups)
    if SHOW_GRAPH and not args.no_show:
        print("Zoom/pan with the usual toolbar; close the graph window to export this view.")
        plt.show(block=True)
    outputs = save_plot(fig, groups[0]["path"], args.output_dir)
    plt.close(fig)
    print("Saved graphs (existing graphs with these names are replaced):")
    for output in outputs:
        print(f"  {output}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, csv.Error) as error:
        raise SystemExit(f"Could not plot: {error}") from error
