"""Integrate observed PXRD intensity minus exported background, without normalization.

Run: python pxrd_integrated_areas.py
For drag-and-drop support install: python -m pip install tkinterdnd2
Without that optional package, the original file-selection buttons still work.
Drop folders to add one family per folder (CSV files directly inside it only).
Drop individual CSV files together to add one family with a name you choose.
Add one family at a time, selecting all its CSV files. Results are saved together
as CSV, one row per file. Blank angular limits use each file's full range.
No smoothing, background fitting, clipping, absolute values or normalization.
The existing CSV background is used. Areas have intensity x degrees units.

Optional command line:
python pxrd_integrated_areas.py --files a.csv b.csv --family H --output areas.csv
Add --xmin 15 --xmax 60 to integrate a common interval.
"""

import argparse
import bisect
import csv
import math
from pathlib import Path


def load_pattern(path):
    """Read named GSAS-II CSV columns, including the extra 'used' header variant."""
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(8192)
        stream.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(stream, dialect)
        header = next(reader, None)
        if not header:
            raise ValueError("Empty file")
        header = [h.strip().lower() for h in header]
        rows = [(line, row) for line, row in enumerate(reader, 2)
                if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError("No data rows")
    lengths = {len(row) for _, row in rows}
    if header[0] == "used" and lengths == {len(header) - 1}:
        header = header[1:]
    elif lengths != {len(header)}:
        raise ValueError("CSV header and data column counts do not match")

    def column(aliases):
        for alias in aliases:
            if alias in header:
                return header.index(alias)
        raise ValueError("Missing column: " + " / ".join(aliases))

    ix = column(("x, 2theta (deg)", "2theta", "2theta (deg)", "2theta (degrees)", "2theta_deg"))
    iy = column(("obs", "yobs", "observed"))
    ib = column(("bkg", "background", "ybkg"))
    points = []
    for line, row in rows:
        try:
            point = tuple(float(row[index]) for index in (ix, iy, ib))
        except ValueError as error:
            raise ValueError(f"Invalid numeric data at line {line}") from error
        if not all(math.isfinite(value) for value in point):
            raise ValueError(f"Non-finite data at line {line}")
        points.append(point)
    if len(points) < 2:
        raise ValueError("At least two points are required")
    if all(points[i][0] > points[i+1][0] for i in range(len(points)-1)):
        points.reverse()
    if any(points[i][0] >= points[i+1][0] for i in range(len(points)-1)):
        raise ValueError("2theta must be strictly monotonic, without duplicate angles")
    return points


def integrate(points, xmin=None, xmax=None):
    """Signed trapezoidal areas; interpolate only explicitly requested endpoints."""
    lo = points[0][0] if xmin is None else xmin
    hi = points[-1][0] if xmax is None else xmax
    if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
        raise ValueError("Angular minimum must be smaller than maximum; both must be finite")
    if lo < points[0][0] or hi > points[-1][0]:
        raise ValueError(f"Requested range is outside data coverage ({points[0][0]:g} to {points[-1][0]:g})")
    x = [p[0] for p in points]

    def at(value):
        index = bisect.bisect_left(x, value)
        if x[index] == value:
            return points[index]
        a, b = points[index-1], points[index]
        fraction = (value-a[0])/(b[0]-a[0])
        return (value, a[1]+fraction*(b[1]-a[1]), a[2]+fraction*(b[2]-a[2]))

    selected = [at(lo)] + [p for p in points if lo < p[0] < hi] + [at(hi)]
    area_obs = math.fsum((b[0]-a[0])*(a[1]+b[1])/2 for a, b in zip(selected, selected[1:]))
    area_bkg = math.fsum((b[0]-a[0])*(a[2]+b[2])/2 for a, b in zip(selected, selected[1:]))
    return {"2theta_min_deg": lo, "2theta_max_deg": hi,
            "integration_points": len(selected), "area_observed": area_obs,
            "area_background": area_bkg, "area_observed_minus_background": area_obs-area_bkg}


def process(families, output, xmin=None, xmax=None):
    """Calculate all rows before writing; never overwrite an input file."""
    output = Path(output).expanduser().resolve()
    if output in {Path(p).expanduser().resolve() for _, paths in families for p in paths}:
        raise ValueError("The output must not be an input file")
    results = []
    for family, paths in families:
        for path in paths:
            path = Path(path).expanduser().resolve()
            try:
                values = integrate(load_pattern(path), xmin, xmax)
            except (ValueError, OSError, csv.Error) as error:
                raise ValueError(f"{family} / {path.name}: {error}") from error
            results.append({"family": family, "file": path.name, "source_path": str(path), **values})
    if not results:
        raise ValueError("Select at least one file")
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    return results


def dropped_families(paths):
    """Collect folder families and loose CSVs, preserving spaced paths and deduplicating."""
    groups, loose, ignored, seen = [], [], [], set()
    for value in paths:
        path = Path(value).expanduser().resolve()
        if path in seen:
            continue
        seen.add(path)
        if path.is_dir():
            files = sorted((p for p in path.iterdir() if p.is_file() and p.suffix.lower() == '.csv'),
                           key=lambda p: p.name.lower())
            if files:
                groups.append((path.name, [str(p) for p in files]))
            else:
                ignored.append(str(path) + ' (no CSV files directly inside)')
        elif path.is_file() and path.suffix.lower() == '.csv':
            loose.append(str(path))
        else:
            ignored.append(str(path))
    grouped = {p for _, files in groups for p in files}
    return groups, [p for p in loose if p not in grouped], ignored


def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    dnd_error = None
    try:
        from tkinterdnd2 import COPY, DND_FILES, TkinterDnD
        root = TkinterDnD.Tk()
    except (ImportError, RuntimeError, tk.TclError) as error:
        dnd_error = str(error)
        root = tk.Tk()
    root.title("PXRD integrated areas — observed minus background")
    root.geometry("880x670")
    root.minsize(680, 430)
    families = []
    body = ttk.Frame(root, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Area = integral(observed intensity) − integral(background)",
              font=("Segoe UI", 12, "bold")).pack(anchor="w")
    ttk.Label(body, text="No normalization or smoothing. Negative contributions are retained.").pack(anchor="w", pady=(5, 12))
    drop_area = tk.Label(body, text="DROP CSV FILES OR FOLDERS HERE\n"
                        "Folder = one family · CSV files together = one family\n"
                        "Folders include only their directly contained CSV files.",
                        bg="#e7f2fb", fg="#17456b", relief="groove", bd=2,
                        padx=12, pady=16)
    drop_area.pack(fill="x", pady=(0, 10))
    if dnd_error is not None:
        drop_area.configure(text="Drag-and-drop is unavailable. Install it, then restart this program:\n"
                            "python -m pip install tkinterdnd2\n"
                            "You can still use Add family / select files below.", bg="#fff1d6", fg="#684800")
    tree = ttk.Treeview(body, columns=("count",), selectmode="extended")
    tree.heading("#0", text="Family / file")
    tree.heading("count", text="Files")
    tree.column("count", width=70, stretch=False)
    tree.pack(fill="both", expand=True)

    def refresh():
        tree.delete(*tree.get_children())
        for index, (name, paths) in enumerate(families):
            parent = tree.insert("", "end", iid=str(index), text=name, values=(len(paths),), open=True)
            for path in paths:
                tree.insert(parent, "end", text=Path(path).name)

    def add():
        name = simpledialog.askstring("Family name", "Name of this family (e.g. H, 400 rpm, BPR 43.2):", parent=root)
        if not name or not name.strip():
            return
        paths = filedialog.askopenfilenames(parent=root, title="Select all CSV files for " + name,
                                          filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if paths:
            families.append((name.strip(), list(paths)))
            refresh()

    def on_drop(event):
        try:
            groups, loose, ignored = dropped_families(root.tk.splitlist(event.data))
            if loose:
                name = simpledialog.askstring("Family name", "Family name for the dropped CSV files:",
                         initialvalue=Path(loose[0]).parent.name, parent=root)
                if name and name.strip():
                    groups.append((name.strip(), loose))
            families.extend(groups)
            refresh()
            status.set(f"Added {len(groups)} families, {sum(len(p) for _, p in groups)} CSV files.")
            if ignored:
                messagebox.showwarning("Items not added", "Only CSV files and folders containing CSV files are accepted.\n\n"
                                       + "\n".join(ignored[:10]), parent=root)
        except (OSError, ValueError, tk.TclError) as error:
            messagebox.showerror("Could not add dropped files", str(error), parent=root)
        return COPY

    if dnd_error is None:
        for target in (drop_area, tree):
            target.drop_target_register(DND_FILES)
            target.dnd_bind("<<Drop>>", on_drop)

    def remove():
        indices = {int(tree.parent(item) or item) for item in tree.selection()}
        for index in sorted(indices, reverse=True):
            del families[index]
        refresh()

    buttons = ttk.Frame(body)
    buttons.pack(fill="x", pady=10)
    ttk.Button(buttons, text="Add family / select files", command=add).pack(side="left")
    ttk.Button(buttons, text="Remove selected families", command=remove).pack(side="left", padx=8)
    limits = ttk.Frame(body)
    limits.pack(fill="x")
    xmin, xmax = tk.StringVar(), tk.StringVar()
    ttk.Label(limits, text="2θ min (°):").pack(side="left")
    ttk.Entry(limits, textvariable=xmin, width=12).pack(side="left", padx=6)
    ttk.Label(limits, text="2θ max (°):").pack(side="left")
    ttk.Entry(limits, textvariable=xmax, width=12).pack(side="left", padx=6)
    ttk.Label(body, text="Blank limits: full range of each file. Set both limits to compare the same interval.\n"
              "Bounds between measured points use linear interpolation; no extrapolation.",
              wraplength=800).pack(anchor="w", pady=8)
    status = tk.StringVar(value="Add families, then calculate and save the results.")

    def run():
        if not families:
            messagebox.showerror("No files", "Add at least one family first.", parent=root)
            return
        try:
            lo = float(xmin.get()) if xmin.get().strip() else None
            hi = float(xmax.get()) if xmax.get().strip() else None
        except ValueError:
            messagebox.showerror("Invalid range", "Enter angular limits as numbers using a decimal point.", parent=root)
            return
        output = filedialog.asksaveasfilename(parent=root, title="Save integrated areas",
                    initialdir=str(Path(families[0][1][0]).parent), initialfile="integrated_areas.csv",
                    defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not output:
            return
        try:
            results = process(families, output, lo, hi)
        except (ValueError, OSError) as error:
            messagebox.showerror("Calculation failed", str(error), parent=root)
            return
        status.set(f"Saved {len(results)} areas to {output}")
        preview = "\n".join(f"{r['family']} | {r['file']}: {r['area_observed_minus_background']:.8g}" for r in results[:12])
        if len(results) > 12:
            preview += f"\n… and {len(results)-12} more rows in the saved CSV."
        messagebox.showinfo("Integrated areas (intensity × degrees)", preview + "\n\nSaved to:\n" + output, parent=root)

    ttk.Button(body, text="Calculate areas and save CSV", command=run).pack(anchor="w", pady=8)
    ttk.Label(body, textvariable=status, wraplength=800).pack(anchor="w")
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--files", nargs="+")
    parser.add_argument("--family", default="Family 1")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--xmin", type=float)
    parser.add_argument("--xmax", type=float)
    args = parser.parse_args()
    if args.files:
        if args.output is None:
            parser.error("--output is required with --files")
        try:
            results = process([(args.family, args.files)], args.output, args.xmin, args.xmax)
        except (ValueError, OSError) as error:
            parser.exit(1, str(error) + "\n")
        for result in results:
            print(f"{result['file']}: {result['area_observed_minus_background']:.12g}")
        print(f"Saved: {args.output.resolve()}")
    else:
        gui()


if __name__ == "__main__":
    main()
