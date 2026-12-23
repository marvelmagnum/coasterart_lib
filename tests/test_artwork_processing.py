import tempfile
import unittest
from pathlib import Path

from PIL import Image

from artwork_processing import LIBRARY_PIXELS, export_artwork, import_artwork, pixels_for_size


class ArtworkProcessingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)
        self.source = self.folder / "source.png"
        self.output = self.folder / "output.png"

    def make_source(self, size=(100, 100), dpi=(300, 300), mode="RGBA"):
        image = Image.new(mode, size)
        options = {} if dpi is None else {"dpi": dpi}
        image.save(self.source, **options)

    def test_cm_conversion_and_bounds(self):
        self.assertEqual(pixels_for_size(10), 1181)
        for size in (0, -1, 20, float("nan"), float("inf"), 0.00001):
            with self.subTest(size=size), self.assertRaises(ValueError):
                pixels_for_size(size)

    def test_export_preserves_original_transparency_and_dpi(self):
        self.make_source()
        original = self.source.read_bytes()
        export_artwork(self.source, self.output, 50)
        self.assertEqual(self.source.read_bytes(), original)
        with Image.open(self.output) as result:
            self.assertEqual(result.size, (50, 50))
            self.assertEqual(result.mode, "RGBA")
            self.assertEqual(result.getpixel((0, 0))[3], 0)
            self.assertAlmostEqual(result.info["dpi"][0], 300, delta=0.1)
            self.assertAlmostEqual(result.info["dpi"][1], 300, delta=0.1)

    def test_invalid_images_are_skipped_without_output(self):
        for size, dpi, pixels in [
            ((100, 80), (300, 300), 50),
            ((100, 100), None, 50),
            ((100, 100), (72, 72), 50),
            ((100, 100), (300, 300), 101),
        ]:
            with self.subTest(size=size, dpi=dpi, pixels=pixels):
                self.make_source(size, dpi)
                with self.assertRaises(ValueError):
                    export_artwork(self.source, self.output, pixels)
                self.assertFalse(self.output.exists())

    def test_existing_destination_and_source_are_never_overwritten(self):
        self.make_source()
        self.output.write_bytes(b"existing")
        original = self.source.read_bytes()
        for destination in (self.output, self.source):
            with self.subTest(destination=destination), self.assertRaises(FileExistsError):
                export_artwork(self.source, destination, 50)
        self.assertEqual(self.output.read_bytes(), b"existing")
        self.assertEqual(self.source.read_bytes(), original)

    def test_palette_transparency_is_preserved(self):
        image = Image.new("P", (100, 100), color=0)
        image.info["transparency"] = 0
        image.save(self.source, dpi=(300, 300))
        export_artwork(self.source, self.output, 50)
        with Image.open(self.output) as result:
            self.assertEqual(result.mode, "RGBA")
            self.assertEqual(result.getpixel((0, 0))[3], 0)

    def test_import_resamples_and_sets_dpi_without_modifying_source(self):
        self.make_source(dpi=None)
        original = self.source.read_bytes()
        import_artwork(self.source, self.output)
        self.assertEqual(self.source.read_bytes(), original)
        with Image.open(self.output) as result:
            self.assertEqual(result.size, (2362, 2362))
            self.assertEqual(LIBRARY_PIXELS, 2362)
            self.assertAlmostEqual(result.info["dpi"][0], 300, delta=0.1)
            self.assertAlmostEqual(result.info["dpi"][1], 300, delta=0.1)
            self.assertEqual(result.getpixel((0, 0))[3], 0)

    def test_import_rejects_non_square_and_non_png(self):
        self.make_source(size=(20, 10))
        with self.assertRaisesRegex(ValueError, "not square"):
            import_artwork(self.source, self.output)
        Image.new("RGB", (20, 20)).save(self.source, format="JPEG")
        with self.assertRaisesRegex(ValueError, "not a PNG"):
            import_artwork(self.source, self.output)
        self.assertFalse(self.output.exists())

    def test_import_does_not_overwrite_existing_files_or_source(self):
        self.make_source()
        original = self.source.read_bytes()
        self.output.write_bytes(b"existing")
        for destination in (self.output, self.source):
            with self.subTest(destination=destination), self.assertRaises(FileExistsError):
                import_artwork(self.source, destination)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.output.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
