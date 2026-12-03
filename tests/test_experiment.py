from __future__ import annotations

import unittest
import warnings
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

with warnings.catch_warnings():
    warnings.simplefilter("ignore", ResourceWarning)
    from cpt_project import experiment


class ExperimentGeometryTests(unittest.TestCase):
    def test_windowed_size_never_exceeds_small_screen(self) -> None:
        with patch.object(experiment, "get_screen_size", return_value=(640, 480)):
            self.assertEqual(experiment.get_windowed_size(0), [560, 380])

    def test_windowed_size_is_capped_on_large_screen(self) -> None:
        with patch.object(
            experiment,
            "get_screen_size",
            return_value=(3840, 2160),
        ):
            self.assertEqual(experiment.get_windowed_size(0), [1280, 720])

    def test_text_wrap_width_adapts_to_window_aspect(self) -> None:
        landscape = SimpleNamespace(size=(1280, 720))
        portrait = SimpleNamespace(size=(720, 1280))
        self.assertEqual(experiment.get_text_wrap_width(landscape), 1.2)
        self.assertAlmostEqual(
            experiment.get_text_wrap_width(portrait),
            0.50625,
        )

    def test_stimulus_diameter_is_relative_to_window(self) -> None:
        landscape = SimpleNamespace(size=(1280, 720))
        small = SimpleNamespace(size=(800, 600))
        self.assertEqual(experiment.image_size(landscape, Path("x.png")), (259, 259))
        self.assertEqual(experiment.image_size(small, Path("x.png")), (216, 216))


if __name__ == "__main__":
    unittest.main()
