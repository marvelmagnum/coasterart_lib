# Coaster Artwork Library

A Windows desktop tool for browsing and searching one PNG artwork library at a time,
selecting multiple images, and exporting smaller square artwork without modifying
the originals. Switch libraries with **Choose library**; folders are not searched
recursively. Search filters filenames without clearing selections. Click the
**Export** column (or press Space on the highlighted row) to select images.
Click a filename to preview it and see its pixel dimensions, DPI, and calculated
physical size. DPI and physical size are shown as unavailable when the image
does not contain valid DPI metadata.

Choose **Add to library** to import the PNG files in a folder into the current
library. Each square image is resampled to 20 x 20 cm at 300 DPI (2362 x 2362
pixels), including upscaling if needed. Source DPI metadata is not required.
Originals are not changed. Non-square, unreadable, and conflicting filenames
are skipped and reported; existing library files are never overwritten.
Only PNG files in the chosen folder are considered; subfolders are not scanned.
The library refreshes after import. Use **Rescan** to refresh it after external
changes; selections for files still in the library are retained.

For export, enter the desired side length in centimeters, greater than zero and less than
20, choose an existing output folder, and select **Export selected**. The app
resamples to the nearest whole pixel at 300 DPI using Lanczos. It retains
transparency and embedded ICC color profiles where present. Output is PNG with
300 DPI metadata.
The export size is not required when using **Add to library**.
The progress bar at the bottom tracks processed files during import and export;
skipped files count toward completion and are listed in the results.

Files are skipped and reported if they are not square PNGs, lack valid 300 DPI
metadata, would require enlargement, cannot be read, or have a conflicting
output name. Existing files are never overwritten, including if the output
folder is the library itself. PNG stores resolution in pixels per meter, so
300 DPI may appear as approximately 299.999 DPI in image software.

## Run from source

Install Python 3.10 or later with Tkinter, then in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## Build a standalone Windows executable

Build on Windows with Python and Tkinter installed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name CoasterArtworkLibrary app.py
```

The executable is `dist\CoasterArtworkLibrary.exe`. It does not require Python
or Photoshop on the target Windows computer.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Copyright (c) 2027 Ventura Softwares.
