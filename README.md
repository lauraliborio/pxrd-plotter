# PXRD Plotter

Python tools for plotting and exporting powder X-ray diffraction patterns, integrating observed and background areas, plotting crystallite sizes and phase percentages, and summing and plotting Raman spectra. 

## Install and run

Use Python 3.9 or newer with Tkinter installed. On Windows, Tkinter is normally included with Python.

```sh
python -m pip install -r requirements.txt
python PXRD_GUI.py
```

## Workflow

1. Add sample files or folders, optionally including subfolders.
2. Add your reference standards separately.
3. Choose colours or gradients, edit labels, and adjust axes and figure dimensions.
4. Click **Update preview**. Drag labels with toolbar pan and zoom switched off.
5. Export PNG, SVG or PDF, or export plots for each folder.

Supported inputs: `.xy`, `.xye`, `.txt`, `.dat`, `.csv` and `.tsv`.

Use **Apply line width to ALL curves** to set a common width and clear individual width overrides. Use **Apply width to all four spines** to change the graph border.

## Normalization

Sample patterns are cropped to the selected X range, corrected by subtracting their minimum intensity, and divided by their integrated area. A per-file multiplier can then be applied. Standards are scaled by their maximum after minimum subtraction and displayed in a separate band. This is a plotting normalization, not a crystallinity calculation.

## Saved projects

**Save project** writes settings, input paths and label positions to JSON. Use **Load project** to reopen it. Data files are not embedded: keep them at their saved paths.

## Export quality

Set figure width and height for the final output. PNG uses the selected DPI; SVG and PDF preserve vector curves. SVG text can be exported as paths or editable text.

## Related automation scripts

These scripts belong to the same PXRD plotting workflow as the GUI. The uploaded scripts are preserved with their original filenames and settings.

| Script | Role |
| --- | --- |
| `full automation T and TT.py` | Finds sample patterns, sorts them by milling time, asks for a colour gradient and output name, and generates/runs `plot_pxrd.py` with T- and TT-Nb₂O₅ reference patterns. |
| `full automation T TT and H.py` | The same workflow with H-, T- and TT-Nb₂O₅ reference patterns. |
| `plot_pxrd.py` | A configured plotting script for an H-Nb₂O₅ P23 stainless-steel series. Edit its sample list, standards and plotting settings to reuse it. |

### Run an automation script

1. Install the dependencies using the command above.
2. Edit `STANDARDS` near the top of the chosen automation script to point to your reference-pattern files. The supplied paths are specific to the original Windows computer. Use an empty list, `[]`, to omit standards.
3. Run **one** automation script with your data folder:

   ```sh
   python "full automation T and TT.py" "C:/path/to/data"
   # Or, to include the H reference:
   python "full automation T TT and H.py" "C:/path/to/data"
   ```

4. Choose a colour and output name. In the graph window, drag labels as needed with pan/zoom switched off, then close the window to save PNG and SVG files.

The automation scripts read `.xy`, `.xye`, `.txt`, `.dat` and `.csv` files directly inside the selected folder. Names such as `30min`, `2h` and `1.5 h` determine the plotting order; files without a recognised time are placed at the bottom by default. Without a folder argument, they use the folder containing the automation script.

Both automation scripts write `plot_pxrd.py` into the data folder, replacing any file with that name. Keep a separate copy of a manually customised plotting script before running an automation in the same folder. The sample data and reference-pattern files are not included in this repository.

To run the supplied configured plotting script directly, first update `FILES_TO_PLOT` and `STANDARDS_TO_PLOT`, then use:

```sh
python plot_pxrd.py "C:/path/to/data"
```

These scripts apply minimum-baseline subtraction and integrated-area normalization to sample patterns, and peak normalization to reference standards.

## Analysis scripts

The analysis tools are listed in workflow order below. They can also be used independently; the integration CSV is not an automatic input to the size or phase-percentage plots.

| Order | Tool | Script |
| --- | --- | --- |
| 1 | PXRD crystallinity: integrated areas | [pxrd_integrated_areas.py](pxrd_integrated_areas.py) |
| 2 | Crystallite size with supplied uncertainties | [crystallite_size_with_errors.py](crystallite_size_with_errors.py) |
| 3 | Phase percentage | [phase_percentage_plot.py](phase_percentage_plot.py) |
| 4 | Raman spectrum summing and plotting | [raman_sum_and_stack2.py](raman_sum_and_stack2.py) |

### 1. PXRD crystallinity: integrated areas

Run the file-selection GUI:

```sh
python pxrd_integrated_areas.py
```

Add families of GSAS-II CSV exports containing named 2θ, observed-intensity and background columns, choose angular limits, and save one combined results CSV. Blank limits use each file's full angular range. For optional drag-and-drop support, install `tkinterdnd2`:

```sh
python -m pip install tkinterdnd2
```

A command-line batch is also supported:

```sh
python pxrd_integrated_areas.py --files sample1.csv sample2.csv --family H --xmin 15 --xmax 60 --output areas.csv
```

The script exports the observed area, background area and their difference, in intensity × degrees. It uses the supplied background, retains negative contributions, and applies no smoothing or normalization. This version exports integrated areas; it does not calculate crystallinity percentages.

### 2. Crystallite size

Use one five-column file per milling family:

```text
Time_min  H_size_nm  T_size_nm  H_error_nm  T_error_nm
```

Edit `DATA_DIRECTORY` and `INPUT_GROUPS` to set the files, labels and family colours, or pass input files directly:

```sh
python crystallite_size_with_errors.py family1.xy family2.xy
```

H is shown with squares and T with circles. Error bars use the supplied uncertainties; no sizes or uncertainties are fitted or recalculated. Use `NA` or `nan` for missing values. Close the plot window to export PNG, SVG and PDF. Add `--no-show` for export without a window, or `--output-dir results` to choose the destination.

### 3. Phase percentage

Use one three-column file per milling family:

```text
Time_min  H_percent  T_percent
```

Update the Windows paths and labels in `INPUT_FAMILIES`, or pass files directly:

```sh
python phase_percentage_plot.py family1.xy family2.xy
```

The supplied configuration plots **T only**, using the third input column. Edit `PHASES` to include H or change the displayed phases. Values are expected as percentages; set `INPUT_IS_FRACTION = True` for fractions between 0 and 1. Missing values can be `NA` or blank. The script plots supplied phase fractions without renormalizing them.

Close the window to export PNG, SVG and PDF. The same `--no-show` and `--output-dir` options are available. If `INPUT_FAMILIES` is empty and no files are passed, a multiple-file picker opens.

The three PXRD analysis scripts retain the uploaded code and settings. Their repository filenames omit the attachment copy suffixes. Experimental input data are not included. The plotting tools use the existing NumPy/Matplotlib requirements; the integration tool uses Python's standard library, plus Tkinter for its GUI and optional `tkinterdnd2` for drag-and-drop.

### 4. Raman plotter

[raman_sum_and_stack2.py](raman_sum_and_stack2.py) sums repeated spectra for each sample and produces an overlaid or stacked comparison plot.

1. Put your Raman files beside the script, or edit `DATA_DIR`.
2. Edit `SAMPLES` to list each sample's input files and display label. Dictionary order sets the bottom-to-top order in stacked mode.
3. Run:

   ```sh
   python raman_sum_and_stack2.py
   ```

The reader accepts numeric Raman-shift and intensity columns separated by whitespace, tabs, commas or semicolons, skipping nonnumeric headers. `X_COLUMN` and `Y_COLUMN` select the columns. Files within a sample are **summed**, rather than averaged. When their grids differ, subsequent spectra are interpolated onto the first file's grid; they must cover its full Raman-shift range.

| Setting | Effect |
| --- | --- |
| `UNSTACK = True` | Overlay curves on the same baseline; this is the supplied default. |
| `UNSTACK = False` | Stack curves vertically, using `STACK_GAP` to set the spacing. |
| `NORMALIZE_TRACES = True` | Scale nonconstant traces to 0–1 for plotting; enabled by default. |
| `X_RANGE = (100, 1200)` | Limit the plotted Raman-shift range; `None` uses the full range. |
| `SHOW_PLOT = False` | Save without opening the plot window. |
| `OUTPUT_DIR` | Output folder; defaults to `raman_results` inside `DATA_DIR`. |

Outputs are one raw `<sample>_summed.xy` file per sample plus `raman_overlaid.png` and `raman_overlaid.pdf`, or the corresponding `raman_stacked` files. The summed XY exports retain the full range and are written before plotting normalization or cropping. PNG export uses 300 DPI. Existing output files with the same names are replaced.

The script uses the existing NumPy/Matplotlib dependencies. Its uploaded code and settings are preserved; only the attachment's ` copy` filename suffix was removed.

## Contact

Laura Libório / laura.liborio@usp.br
