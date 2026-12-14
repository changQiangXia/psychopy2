from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile
from unittest.mock import patch

from PIL import Image

from cpt_project.constants import APP_EXPERIMENT
from cpt_project.materials import (
    extract_zip_safe,
    load_stimulus_pools,
    prepare_materials,
)


class MaterialTests(unittest.TestCase):
    def test_material_extraction_uses_ascii_runtime_root(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            stale_root = root / "materials" / "程序材料"
            for folder in ("city", "mountain"):
                directory = stale_root / folder
                directory.mkdir(parents=True)
                Image.new("RGB", (8, 8), "gray").save(directory / "stale.png")
            archive_path = root / "materials.zip"
            image_path = root / "image.png"
            Image.new("RGB", (8, 8), "red").save(image_path)
            with zipfile.ZipFile(archive_path, "w") as archive:
                for folder in ("city", "mountain", "Short-Video", "Neutral"):
                    archive.write(
                        image_path,
                        f"程序材料/{folder}/image.png",
                    )
            with patch("pathlib.Path.cwd", return_value=root):
                extracted = prepare_materials(
                    root,
                    material_zip=archive_path,
                )
            self.assertEqual(extracted.name, "program_materials")
            self.assertTrue((extracted / "city").is_dir())
            self.assertTrue((extracted / "Neutral").is_dir())
            self.assertTrue((root / "materials" / "程序材料").exists())
            with Image.open(extracted / "city" / "image.png") as image:
                self.assertEqual(image.getpixel((0, 0)), (255, 0, 0))
            self.assertFalse(
                (root / "materials" / "_program_materials_source").exists()
            )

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
