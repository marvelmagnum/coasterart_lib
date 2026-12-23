"""Desktop artwork library browser and batch exporter."""

import math
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from artwork_processing import export_artwork, import_artwork, pixels_for_size


def image_details(image):
    width, height = image.size
    rotated = image.getexif().get(274) in (5, 6, 7, 8)
    if rotated:
        width, height = height, width
    dpi = image.info.get("dpi")
    if (
        not isinstance(dpi, (tuple, list))
        or len(dpi) != 2
        or not all(isinstance(value, (int, float)) and math.isfinite(value) and value > 0
                   for value in dpi)
    ):
        return f"Size: {width} x {height} px\nDPI: unavailable\nPhysical size: unavailable"
    x_dpi, y_dpi = dpi
    if rotated:
        x_dpi, y_dpi = y_dpi, x_dpi
    return (
        f"Size: {width} x {height} px\n"
        f"DPI: {x_dpi:.2f} x {y_dpi:.2f}\n"
        f"Physical size: {width / x_dpi * 2.54:.2f} x {height / y_dpi * 2.54:.2f} cm"
    )


class ArtworkApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Coaster Artwork Library")
        self.geometry("950x650")
        self.minsize(720, 480)
        self.library = None
        self.files = []
        self.selected = set()
        self.preview_image = None
        self.events = queue.Queue()
        self.exporting = False

        self.library_text = tk.StringVar(value="No library selected")
        self.output_text = tk.StringVar()
        self.search_text = tk.StringVar()
        self.size_text = tk.StringVar()
        self.status_text = tk.StringVar(value="Choose a library folder to get started.")

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        self.library_button = ttk.Button(top, text="Choose library...", command=self.choose_library)
        self.library_button.pack(side="left")
        self.rescan_button = ttk.Button(top, text="Rescan", command=self.rescan_library)
        self.rescan_button.pack(side="left", padx=(6, 0))
        self.import_button = ttk.Button(top, text="Add to library...", command=self.start_import)
        self.import_button.pack(side="left", padx=(6, 0))
        ttk.Label(top, textvariable=self.library_text).pack(side="left", padx=8, fill="x", expand=True)

        controls = ttk.Frame(self, padding=(10, 0, 10, 8))
        controls.pack(fill="x")
        ttk.Label(controls, text="Search:").pack(side="left")
        ttk.Entry(controls, textvariable=self.search_text).pack(side="left", padx=6, fill="x", expand=True)
        ttk.Button(controls, text="Select visible", command=self.select_visible).pack(side="left", padx=3)
        ttk.Button(controls, text="Clear selection", command=self.clear_selection).pack(side="left", padx=3)

        content = ttk.Frame(self, padding=(10, 0))
        content.pack(fill="both", expand=True)
        list_frame = ttk.Frame(content)
        list_frame.pack(side="left", fill="both", expand=True)
        self.tree = ttk.Treeview(
            list_frame, columns=("selected", "name"), show="headings", selectmode="browse"
        )
        self.tree.heading("selected", text="Export")
        self.tree.heading("name", text="Artwork (click Export to select)")
        self.tree.column("selected", width=65, minwidth=65, stretch=False, anchor="center")
        self.tree.column("name", width=300)
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.bind("<space>", self.on_space)
        self.tree.bind("<<TreeviewSelect>>", self.show_preview)

        preview = ttk.LabelFrame(content, text="Preview", padding=8)
        preview.pack(side="left", fill="both", padx=(10, 0))
        self.preview_label = ttk.Label(preview, text="Select an artwork to preview.", anchor="center")
        self.preview_label.pack(fill="both", expand=True)
        self.preview_details = ttk.Label(preview, text="", justify="center", anchor="center")
        self.preview_details.pack(fill="x", pady=(8, 0))

        options = ttk.Frame(self, padding=10)
        options.pack(fill="x")
        ttk.Label(options, text="Output folder:").grid(row=0, column=0, sticky="w")
        ttk.Entry(options, textvariable=self.output_text).grid(
            row=0, column=1, columnspan=2, sticky="ew", padx=6
        )
        ttk.Button(options, text="Browse...", command=self.choose_output).grid(row=0, column=3)
        ttk.Label(options, text="Export size (cm):").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(options, textvariable=self.size_text, width=12).grid(
            row=1, column=1, sticky="w", padx=6, pady=(8, 0)
        )
        ttk.Label(options, text="Less than 20 cm; 300 DPI").grid(row=1, column=2, sticky="w", pady=(8, 0))
        self.export_button = ttk.Button(options, text="Export selected", command=self.start_export)
        self.export_button.grid(row=1, column=3, sticky="e", pady=(8, 0))
        options.columnconfigure(2, weight=1)
        status = ttk.Frame(self, padding=(10, 0, 10, 10))
        status.pack(fill="x")
        status.columnconfigure(0, weight=3, uniform="status")
        status.columnconfigure(1, weight=2, uniform="status")
        ttk.Label(status, textvariable=self.status_text).grid(row=0, column=0, sticky="ew")
        self.progress_bar = ttk.Progressbar(status, mode="determinate", maximum=100)
        self.progress_bar.grid(row=0, column=1, sticky="ew", padx=(10, 0))

        self.search_text.trace_add("write", self.refresh_list)
        self.protocol("WM_DELETE_WINDOW", self.close_window)

    def choose_library(self):
        folder = filedialog.askdirectory(title="Choose a PNG artwork library")
        if not folder:
            return
        path = Path(folder)
        files = self.read_library(path)
        if files is None:
            return
        self.library = path
        self.files = files
        self.selected.clear()
        self.library_text.set(str(path))
        self.refresh_list()
        self.clear_preview()

    def read_library(self, path):
        try:
            return sorted(
                (item for item in path.iterdir() if item.is_file() and item.suffix.lower() == ".png"),
                key=lambda item: item.name.casefold(),
            )
        except OSError as error:
            messagebox.showerror("Library error", str(error), parent=self)

    def rescan_library(self):
        if self.library is None:
            messagebox.showerror("No library", "Choose a library first.", parent=self)
            return
        files = self.read_library(self.library)
        if files is None:
            return
        self.files = files
        self.selected.intersection_update(files)
        self.refresh_list()
        self.clear_preview()

    def start_import(self):
        if self.exporting:
            return
        if self.library is None:
            messagebox.showerror("No library", "Choose a library first.", parent=self)
            return
        folder = filedialog.askdirectory(title="Choose a folder of PNG images")
        if not folder:
            return
        try:
            sources = sorted(
                (path for path in Path(folder).iterdir()
                 if path.is_file() and path.suffix.lower() == ".png"),
                key=lambda path: path.name.casefold(),
            )
        except OSError as error:
            messagebox.showerror("Source folder error", str(error), parent=self)
            return
        if not sources:
            messagebox.showinfo("No images", "No PNG files found in that folder.", parent=self)
            return
        self.begin_batch("Importing", self.import_batch, (sources, self.library), len(sources))

    def import_batch(self, sources, library):
        failures = []
        imported = 0
        names = set()
        for index, source in enumerate(sources, 1):
            try:
                destination = library / (source.stem + ".png")
                name = destination.name.casefold()
                if name in names:
                    raise ValueError("Another source image has the same output name.")
                names.add(name)
                import_artwork(source, destination)
                imported += 1
            except Exception as error:
                failures.append(f"{source.name}: {error}")
            self.events.put(("progress", index, len(sources)))
        self.events.put(("done", imported, failures))

    def choose_output(self):
        folder = filedialog.askdirectory(title="Choose an output folder")
        if folder:
            self.output_text.set(folder)

    def refresh_list(self, *_args):
        self.tree.delete(*self.tree.get_children())
        self.clear_preview()
        query = self.search_text.get().strip().casefold()
        for index, path in enumerate(self.files):
            if query in path.name.casefold():
                self.tree.insert("", "end", iid=str(index), values=("Yes" if path in self.selected else "", path.name))
        self.update_status()

    def update_status(self):
        if self.exporting:
            return
        self.status_text.set(
            f"{len(self.files)} PNG files in library; {len(self.selected)} selected. "
            "Selections are retained when searching."
        )

    def select_visible(self):
        self.selected.update(self.files[int(item)] for item in self.tree.get_children())
        self.refresh_list()

    def clear_selection(self):
        self.selected.clear()
        self.refresh_list()

    def toggle(self, item):
        path = self.files[int(item)]
        if path in self.selected:
            self.selected.remove(path)
        else:
            self.selected.add(path)
        self.tree.set(item, "selected", "Yes" if path in self.selected else "")
        self.update_status()

    def on_tree_click(self, event):
        item = self.tree.identify_row(event.y)
        if item and self.tree.identify_column(event.x) == "#1":
            self.toggle(item)

    def on_space(self, _event):
        selection = self.tree.selection()
        if selection:
            self.toggle(selection[0])
        return "break"

    def clear_preview(self):
        self.preview_image = None
        self.preview_label.configure(image="", text="Select an artwork to preview.")
        self.preview_details.configure(text="")

    def show_preview(self, _event):
        selection = self.tree.selection()
        if not selection:
            self.clear_preview()
            return
        path = self.files[int(selection[0])]
        try:
            with Image.open(path) as image:
                details = image_details(image)
                image = ImageOps.exif_transpose(image)
                image.thumbnail((300, 300), Image.Resampling.LANCZOS)
                self.preview_image = ImageTk.PhotoImage(image)
            self.preview_label.configure(image=self.preview_image, text="")
            self.preview_details.configure(text=details)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            self.preview_image = None
            self.preview_label.configure(image="", text=f"Cannot preview:\n{error}")
            self.preview_details.configure(text="")

    def start_export(self):
        if self.exporting:
            return
        if not self.selected:
            messagebox.showerror("Nothing selected", "Select at least one artwork.", parent=self)
            return
        try:
            size = float(self.size_text.get().strip())
        except ValueError:
            messagebox.showerror(
                "Invalid export size",
                "Enter an export size in centimeters, greater than 0 and less than 20.",
                parent=self,
            )
            return
        try:
            pixels = pixels_for_size(size)
        except ValueError as error:
            messagebox.showerror("Invalid export size", str(error), parent=self)
            return
        output = Path(self.output_text.get().strip()) if self.output_text.get().strip() else None
        if output is None or not output.is_dir():
            messagebox.showerror("Invalid output", "Choose an existing output folder.", parent=self)
            return
        sources = sorted(self.selected, key=lambda path: path.name.casefold())
        self.begin_batch("Exporting", self.export_batch, (sources, output, pixels), len(sources))

    def begin_batch(self, operation, worker, args, count):
        self.exporting = True
        self.operation = operation
        self.progress_bar.configure(maximum=count, value=0)
        for button in (self.export_button, self.import_button, self.library_button, self.rescan_button):
            button.configure(state="disabled")
        self.status_text.set(f"{operation} 0 of {count}...")
        threading.Thread(target=worker, args=args, daemon=True).start()
        self.after(100, self.poll_events)

    def export_batch(self, sources, output, pixels):
        failures = []
        exported = 0
        names = set()
        for index, source in enumerate(sources, 1):
            try:
                name = source.name.casefold()
                if name in names:
                    raise ValueError("Another selected file has the same output name.")
                names.add(name)
                export_artwork(source, output / source.name, pixels)
                exported += 1
            except Exception as error:
                failures.append(f"{source.name}: {error}")
            self.events.put(("progress", index, len(sources)))
        self.events.put(("done", exported, failures))

    def poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "progress":
                    self.progress_bar.configure(value=event[1])
                    self.status_text.set(f"{self.operation} {event[1]} of {event[2]}...")
                else:
                    self.exporting = False
                    for button in (self.export_button, self.import_button, self.library_button, self.rescan_button):
                        button.configure(state="normal")
                    count, failures = event[1], event[2]
                    if self.operation == "Importing":
                        self.rescan_library()
                    action = "imported" if self.operation == "Importing" else "exported"
                    self.status_text.set(f"Finished: {count} {action}, {len(failures)} skipped.")
                    self.show_results(count, failures, action)
                    return
        except queue.Empty:
            self.after(100, self.poll_events)

    def show_results(self, count, failures, action):
        if not failures:
            messagebox.showinfo("Complete", f"{count} artwork file(s) {action}.", parent=self)
            return
        window = tk.Toplevel(self)
        window.title("Import results" if action == "imported" else "Export results")
        window.geometry("700x400")
        ttk.Label(window, text=f"{count} {action}; skipped {len(failures)}:", padding=10).pack(anchor="w")
        frame = ttk.Frame(window, padding=(10, 0, 10, 10))
        frame.pack(fill="both", expand=True)
        text = tk.Text(frame, wrap="word")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        text.insert("1.0", "\n".join(failures))
        text.configure(state="disabled")
        ttk.Button(window, text="Close", command=window.destroy).pack(pady=(0, 10))

    def close_window(self):
        if self.exporting:
            messagebox.showwarning("Operation in progress", "Please wait for the operation to finish.", parent=self)
            return
        self.destroy()


if __name__ == "__main__":
    ArtworkApp().mainloop()
