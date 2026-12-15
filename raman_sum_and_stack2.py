from collections import Counter
from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np

#"H 50 min milled": ["H 50_0001.csv", "H 50_0002.csv", "H 50_0003.csv"],"H": ["H_0001.csv", "H_0002.csv", "H_0003.csv"],
# ===================== EDIT THIS SECTION =====================
DATA_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = DATA_DIR / "raman_results"

# The order here is the order in the stacked plot (bottom to top).
SAMPLES = {
    "A 1min milled": ["1_0001.csv", "1_0002.csv", "1_0003.csv"],
    "A 2 min milled": ["2_0001.csv", "2_0002.csv", "2_0003.csv"],
    "A 3 min milled": ["3_0001.csv", "3_0002.csv", "3_0003.csv"],
    "Am": ["A_0001.csv", "A_0002.csv", "A_0003.csv"],
    "T": ["T_0001.csv", "T_0002.csv", "T_0003.csv", "T_0010.csv"],
    "TT": ["TT_0001.csv", "TT_0002.csv", "TT_0003.csv", "TT_0004.csv"],
    "A 50 min milled": ["A 50_0001.csv", "A 50_0002.csv", "A 50_0003.csv"],
}

X_COLUMN = 0                 # 0 = first numeric column
Y_COLUMN = 1                 # 1 = second numeric column; do not change unless it is inverted
X_RANGE = None               # e.g. (100, 1200), or None for the full range
UNSTACK = True               # True = overlay all curves on the same baseline; False = stacked
NORMALIZE_TRACES = True      # True = scale each trace [0, 1] for plotting; False = raw summed scale
STACK_GAP = 0.25             # gap as a fraction of trace height (only used when UNSTACK = False)
PLOT_TITLE = "Raman spectra milled samples"
SHOW_PLOT = True             # False to save without opening a window
# =============================================================


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Read two numeric columns in whitespace, tab, comma or semicolon files."""
    if not path.is_file():
        raise FileNotFoundError(f"Cannot find Raman file: {path}")

    rows = []
    with path.open("r", encoding="utf-8-sig", errors="replace") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith(("#", ";")):
                continue
            if ";" in line:
                cells = [part.strip() for part in line.split(";")]
            elif "\t" in line:
                cells = [part.strip() for part in line.split("\t")]
            elif "," in line and (line.count(",") == 1 or not re.search(r"\s", line)):
                cells = [part.strip() for part in line.split(",")]
            elif re.search(r"\s", line):
                cells = line.split()
            else:
                cells = [part.strip() for part in line.split(",")]
            if len(cells) <= max(X_COLUMN, Y_COLUMN):
                continue
            try:
                x = float(cells[X_COLUMN].replace(",", "."))
                y = float(cells[Y_COLUMN].replace(",", "."))
            except ValueError:
                continue  # column headers or instrument metadata
            if np.isfinite(x) and np.isfinite(y):
                rows.append((x, y))

    if len(rows) < 2:
        raise ValueError(f"Fewer than two numeric x/y rows in {path}")
    data = np.asarray(rows, dtype=float)
    order = np.argsort(data[:, 0])
    x, y = data[order, 0], data[order, 1]
    if np.any(np.diff(x) <= 0):
        raise ValueError(f"Repeated Raman-shift values in {path}; fix the input file")
    return x, y


def sum_group(files: list[str]) -> tuple[np.ndarray, np.ndarray]:
    if not files:
        raise ValueError("Each sample needs at least one input file")
    duplicate = [name for name, count in Counter(files).items() if count > 1]
    if duplicate:
        raise ValueError(f"File repeated within the same sample: {duplicate}")

    x_ref, total = read_spectrum(DATA_DIR / files[0])
    total = total.copy()
    for filename in files[1:]:
        x, y = read_spectrum(DATA_DIR / filename)
        tolerance = 1e-8 * max(1.0, np.max(np.abs(x_ref)))
        if x[0] > x_ref[0] + tolerance or x[-1] < x_ref[-1] - tolerance:
            raise ValueError(
                f"{filename} does not cover the full Raman-shift range of "
                f"{files[0]} ({x_ref[0]:g}–{x_ref[-1]:g} cm^-1). "
                "Crop the files to a common range before summing."
            )
        if len(x) == len(x_ref) and np.allclose(x, x_ref, rtol=0, atol=tolerance):
            total += y
        else:
            total += np.interp(x_ref, x, y)
    return x_ref, total


def main() -> None:
    if not SAMPLES:
        raise ValueError("Add sample names and file lists to SAMPLES")
    if STACK_GAP < 0:
        raise ValueError("STACK_GAP cannot be negative")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    summed = []
    for name, files in SAMPLES.items():
        if not name or Path(name).name != name or any(c in name for c in "/\\"):
            raise ValueError(f"Use a simple sample name without slashes: {name!r}")
        x, total = sum_group(files)
        np.savetxt(
            OUTPUT_DIR / f"{name}_summed.xy",
            np.column_stack((x, total)),
            fmt="%.8g",
            header="Raman_shift_cm-1 summed_intensity",
        )
        print(f"{name}: summed {len(files)} file(s) -> {name}_summed.xy")
        if X_RANGE is not None:
            if len(X_RANGE) != 2 or X_RANGE[0] >= X_RANGE[1]:
                raise ValueError("X_RANGE must be (minimum, maximum)")
            keep = (x >= X_RANGE[0]) & (x <= X_RANGE[1])
            x, total = x[keep], total[keep]
            if len(x) < 2:
                raise ValueError(f"X_RANGE leaves fewer than two points for {name}")
        summed.append((name, x, total))

    # ===================== GRAPH DETAILS =====================
    heights = [float(np.ptp(y)) for _, _, y in summed]
    tallest = max(heights)

    if NORMALIZE_TRACES:
        trace_height = 1.0
        y_label = "Normalized intensity (a.u.)" if UNSTACK else "Normalized intensity + vertical offset (a.u.)"
    else:
        trace_height = tallest if tallest > 0 else 1.0
        y_label = "Summed intensity (counts)" if UNSTACK else "Summed intensity + vertical offset (a.u.)"

    step = 0.0 if UNSTACK else trace_height * (1 + STACK_GAP)
    fig, ax = plt.subplots(figsize=(10, 6 if UNSTACK else 8))
    colors = plt.cm.viridis(np.linspace(0.12, 0.82, len(summed)))
    left = min(x[0] for _, x, _ in summed)
    right = max(x[-1] for _, x, _ in summed)

    for index, ((name, x, y), color) in enumerate(zip(summed, colors)):
        baseline = index * step
        if NORMALIZE_TRACES and np.ptp(y) > 0:
            plotted_y = (y - np.min(y)) / np.ptp(y) + baseline
        elif UNSTACK:
            plotted_y = y  # keep true raw counts on the y-axis
        else:
            plotted_y = y - np.min(y) + baseline

        ax.plot(x, plotted_y, color=color, lw=1.3, label=name)

        if not UNSTACK:
            label_x = left + 0.97 * (right - left)
            label_y = float(np.interp(np.clip(label_x, x[0], x[-1]), x, plotted_y))
            ax.text(
                label_x,
                label_y + 0.06 * step,
                name,
                ha="right",
                va="bottom",
                fontsize=10,
                fontweight="bold",
                color=color,
                bbox={"facecolor": "white", "alpha": 1, "edgecolor": "none", "pad": 1.5},
            )

    ax.set_xlim(left, right)
    ax.set_xlabel(r"Raman shift (cm$^{-1}$)")
    ax.set_ylabel(y_label)
    ax.set_title(PLOT_TITLE)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_visible(True)
    ax.spines["bottom"].set_linewidth(2)
    ax.spines["bottom"].set_color("black")

    if UNSTACK:
        ax.spines["left"].set_visible(True)
        ax.spines["left"].set_linewidth(1.5)
        ax.spines["left"].set_color("black")
        ax.tick_params(axis="y", left=True, labelleft=True)
        ax.legend(frameon=False, loc="upper right", ncol=2, fontsize=9)
        out_stem = "raman_overlaid"
    else:
        ax.set_ylim(-0.08 * step, (len(summed) - 1) * step + trace_height + 0.22 * step)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", left=False, labelleft=False)
        out_stem = "raman_stacked"

    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / f"{out_stem}.png", dpi=300)
    fig.savefig(OUTPUT_DIR / f"{out_stem}.pdf")
    print(f"Saved plot and summed data in: {OUTPUT_DIR}")
    if SHOW_PLOT:
        plt.show()
    plt.close(fig)


if __name__ == "__main__":
    main()