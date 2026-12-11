from __future__ import annotations

import random
import unittest
from pathlib import Path

from cpt_project.constants import APP_CONTROL, APP_EXPERIMENT, CITIES, MOUNTAINS
from cpt_project.models import StimulusPools
from cpt_project.sequence import (
    build_practice_sequence,
    build_trial_sequence,
    distributable_count,
    segment_counts,
)


def make_pools(group: str) -> StimulusPools:
    return StimulusPools(
        city=tuple(Path(f"city_{index}.jpg") for index in range(10)),
        mountain=tuple(Path(f"mountain_{index}.jpg") for index in range(10)),
        app=tuple(Path(f"app_{index}.png") for index in range(5)),
        app_group=group,
    )


class SequenceTests(unittest.TestCase):
    def test_distribution_preserves_total(self) -> None:
        self.assertEqual(sum(distributable_count(20, (0.9, 0.05, 0.05))), 20)
        self.assertEqual(segment_counts(100), (90, 5, 5))
        with self.assertRaises(ValueError):
            segment_counts(19)

    def test_formal_sequence_has_three_exact_segments(self) -> None:
        for group in (APP_EXPERIMENT, APP_CONTROL):
            trials = build_trial_sequence(
                make_pools(group),
                random.Random(42),
                total_trials=300,
                segment_size=100,
            )
            self.assertEqual(len(trials), 300)
            self.assertEqual([trial.segment for trial in trials[::100]], [1, 2, 3])
            for segment in (1, 2, 3):
                segment_trials = [
                    trial for trial in trials if trial.segment == segment
                ]
                self.assertEqual(
                    sum(trial.stimulus_kind == CITIES for trial in segment_trials),
                    90,
                )
                self.assertEqual(
                    sum(
                        trial.stimulus_kind == MOUNTAINS
                        for trial in segment_trials
                    ),
                    5,
                )
                self.assertEqual(
                    sum(
                        trial.stimulus_kind == group
                        for trial in segment_trials
                    ),
                    5,
                )

    def test_same_image_never_repeats_immediately(self) -> None:
        trials = build_trial_sequence(
            make_pools(APP_EXPERIMENT),
            random.Random(7),
            total_trials=300,
            segment_size=100,
        )
        self.assertTrue(
            all(
                trials[index].stimulus_path
                != trials[index - 1].stimulus_path
                for index in range(1, len(trials))
            )
        )

    def test_app_events_and_window_constraints(self) -> None:
        trials = build_trial_sequence(
            make_pools(APP_EXPERIMENT),
            random.Random(8),
            total_trials=300,
            segment_size=100,
        )
        for segment in (1, 2, 3):
            block = [trial for trial in trials if trial.segment == segment]
            app_trials = [
                trial for trial in block if trial.stimulus_type == "App"
            ]
            positions = [trial.segment_trial_index for trial in app_trials]
            self.assertEqual(len(positions), 5)
            self.assertGreaterEqual(positions[0], 6)
            self.assertLessEqual(positions[-1], 90)
            self.assertTrue(
                all(
                    right - left >= 16
                    for left, right in zip(positions, positions[1:])
                )
            )
            self.assertEqual(
                len({trial.stimulus_path for trial in app_trials}),
                5,
            )
            for position in positions:
                self.assertTrue(
                    all(
                        trial.stimulus_kind == CITIES
                        for trial in block[position - 6 : position - 1]
                    )
                )
                self.assertTrue(
                    all(
                        trial.stimulus_kind == CITIES
                        for trial in block[position : position + 10]
                    )
                )
            free_trials = [trial for trial in block if not trial.event_stage]
            self.assertEqual(len(free_trials), 20)
            self.assertEqual(
                sum(trial.stimulus_kind == CITIES for trial in free_trials),
                15,
            )
            self.assertEqual(
                sum(trial.stimulus_kind == MOUNTAINS for trial in free_trials),
                5,
            )

    def test_practice_sequence_uses_all_three_stimulus_classes(self) -> None:
        trials = build_practice_sequence(
            make_pools(APP_CONTROL),
            random.Random(3),
            total_trials=20,
        )
        self.assertEqual(
            {trial.stimulus_kind for trial in trials},
            {CITIES, MOUNTAINS, APP_CONTROL},
        )

    def test_ten_practice_trials_form_one_valid_block(self) -> None:
        trials = build_practice_sequence(
            make_pools(APP_EXPERIMENT),
            random.Random(4),
            total_trials=10,
        )
        self.assertEqual(len(trials), 10)
        self.assertEqual(
            sum(trial.stimulus_kind != CITIES for trial in trials),
            1,
        )

    def test_invalid_partial_segment_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_trial_sequence(
                make_pools(APP_EXPERIMENT),
                random.Random(1),
                total_trials=299,
                segment_size=100,
            )


if __name__ == "__main__":
    unittest.main()
