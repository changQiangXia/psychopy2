from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from PIL import Image

from cpt_project.constants import APP_EXPERIMENT
from cpt_project.materials import extract_zip_safe, load_stimulus_pools


class MaterialTests(unittest.TestCase):
    def test_zip_path_traversal_is_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive_path = root / "unsafe.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("../outside.txt", "unsafe")
            with self.assertRaises(ValueError):
                extract_zip_safe(archive_path, root / "materials")
            self.assertFalse((root / "outside.txt").exists())

    def test_missing_app_directory_is_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("city", "mountain"):
                directory = root / folder
                directory.mkdir()
                Image.new("L", (8, 8), 128).save(directory / "valid.png")
            with self.assertRaises(FileNotFoundError):
                load_stimulus_pools(root, APP_EXPERIMENT)

    def test_invalid_image_is_rejected(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("city", "mountain", "Short-Video"):
                directory = root / folder
                directory.mkdir()
                (directory / "broken.png").write_bytes(b"not an image")
            with self.assertRaises(ValueError):
                load_stimulus_pools(root, APP_EXPERIMENT)


if __name__ == "__main__":
    unittest.main()
