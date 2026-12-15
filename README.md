# PXRD Plotter

A Python desktop GUI for plotting and exporting powder X-ray diffraction patterns as TIF, JPG, PDF, SVG... 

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

## Contact

Laura Libório / laura.liborio@usp.br
