import queue
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from app import ArtworkApp, image_details


class ImageDetailsTests(unittest.TestCase):
    def test_details_show_pixel_dimensions_and_physical_size(self):
        image = Image.new("RGB", (600, 300))
        image.info["dpi"] = (300, 150)
        self.assertEqual(
            image_details(image),
            "Size: 600 x 300 px\nDPI: 300.00 x 150.00\nPhysical size: 5.08 x 5.08 cm",
        )

    def test_missing_and_invalid_dpi_are_unavailable(self):
        image = Image.new("RGB", (40, 20))
        for dpi in (None, (0, 300), (float("nan"), 300)):
            image.info["dpi"] = dpi
            with self.subTest(dpi=dpi):
                self.assertEqual(
                    image_details(image),
                    "Size: 40 x 20 px\nDPI: unavailable\nPhysical size: unavailable",
                )

    def test_orientation_swaps_dimensions_and_dpi(self):
        image = Image.new("RGB", (600, 300))
        image.info["dpi"] = (300, 150)
        image.getexif()[274] = 6
        self.assertEqual(
            image_details(image),
            "Size: 300 x 600 px\nDPI: 150.00 x 300.00\nPhysical size: 5.08 x 5.08 cm",
        )


class ExportValidationTests(unittest.TestCase):
    def test_blank_or_non_numeric_export_size_has_clear_message(self):
        app = Mock()
        app.exporting = False
        app.selected = {"art.png"}
        for value in ("", "abc"):
            app.size_text.get.return_value = value
            with self.subTest(value=value), patch("app.messagebox.showerror") as showerror:
                ArtworkApp.start_export(app)
                self.assertEqual(showerror.call_args.args[0], "Invalid export size")
                self.assertIn("Enter an export size in centimeters", showerror.call_args.args[1])
                app.begin_batch.assert_not_called()


class BatchProgressTests(unittest.TestCase):
    def test_batch_resets_progress_for_each_operation(self):
        for operation in ("Importing", "Exporting"):
            app = Mock()
            with self.subTest(operation=operation), patch("app.threading.Thread") as thread:
                ArtworkApp.begin_batch(app, operation, Mock(), (), 4)
                app.progress_bar.configure.assert_called_once_with(maximum=4, value=0)
                app.status_text.set.assert_called_once_with(f"{operation} 0 of 4...")
                thread.return_value.start.assert_called_once()

    def test_progress_updates_and_includes_skipped_files(self):
        for operation, action in (("Importing", "imported"), ("Exporting", "exported")):
            app = Mock()
            app.operation = operation
            app.events = queue.Queue()
            app.events.put(("progress", 1, 2))
            with self.subTest(operation=operation):
                ArtworkApp.poll_events(app)
                app.progress_bar.configure.assert_called_with(value=1)
                app.status_text.set.assert_called_with(f"{operation} 1 of 2...")
                app.events.put(("progress", 2, 2))
                app.events.put(("done", 1, ["skipped.png: error"]))
                ArtworkApp.poll_events(app)
                app.progress_bar.configure.assert_called_with(value=2)
                app.status_text.set.assert_called_with(f"Finished: 1 {action}, 1 skipped.")
                app.show_results.assert_called_once_with(1, ["skipped.png: error"], action)

    def test_selection_status_does_not_replace_active_progress(self):
        app = Mock()
        app.exporting = True
        ArtworkApp.update_status(app)
        app.status_text.set.assert_not_called()


if __name__ == "__main__":
    unittest.main()
