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

## Contact

Laura Libório / laura.liborio@usp.br
