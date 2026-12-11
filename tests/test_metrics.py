from __future__ import annotations

import unittest
from pathlib import Path
import random

from cpt_project.constants import APP_EXPERIMENT, CITIES, MOUNTAINS
from cpt_project.models import StimulusPools
from cpt_project.metrics import (
    classify_response,
    compute_event_stage_metrics,
    compute_metrics,
    compute_segment_metrics,
    compute_sliding_window_metrics,
)
from cpt_project.sequence import build_trial_sequence


def make_segment_rows(segment: int = 1) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index in range(90):
        rows.append(
            {
                "segment": segment,
                "stimulus_kind": CITIES,
                "responded": 1,
                "rt_ms": 500 + index * 10,
                "trial_start_time": f"2026-12-02 10:00:{index % 60:02d}.000",
                "trial_end_time": f"2026-12-02 10:00:{index % 60:02d}.900",
            }
        )
    for index in range(5):
        rows.append(
            {
                "segment": segment,
                "stimulus_kind": MOUNTAINS,
                "responded": 1 if index == 0 else 0,
                "rt_ms": 400 if index == 0 else "",
                "trial_start_time": "2026-12-02 10:01:00.000",
                "trial_end_time": "2026-12-02 10:01:00.900",
            }
        )
    for index in range(5):
        rows.append(
            {
                "segment": segment,
                "stimulus_kind": APP_EXPERIMENT,
                "responded": 1 if index == 0 else 0,
                "rt_ms": 300 if index == 0 else "",
                "trial_start_time": "2026-12-02 10:02:00.000",
                "trial_end_time": "2026-12-02 10:02:00.900",
            }
        )
    for trial_index, row in enumerate(rows, start=1):
        row["trial_index"] = trial_index
    return rows


class MetricTests(unittest.TestCase):
    def test_response_classification(self) -> None:
        self.assertEqual(classify_response(CITIES, True)[0], "Hit")
        self.assertEqual(classify_response(CITIES, False)[0], "Miss")
        self.assertEqual(classify_response(MOUNTAINS, True)[0], "FA")
        self.assertEqual(classify_response(MOUNTAINS, False)[0], "CR")
        self.assertEqual(classify_response(APP_EXPERIMENT, False)[0], "CR")

    def test_primary_and_app_metrics(self) -> None:
        metrics = compute_metrics(make_segment_rows())
        self.assertEqual(metrics["total_trials"], 100)
        self.assertEqual(metrics["hit"], 90)
        self.assertEqual(metrics["mountain_fa"], 1)
        self.assertEqual(metrics["app_fa"], 1)
        self.assertEqual(metrics["cer"], 0.2)
        self.assertEqual(metrics["oer"], 0.0)
        self.assertEqual(metrics["app_false_alarm_rate"], 0.2)
        self.assertEqual(metrics["combined_cer"], 0.2)
        self.assertEqual(metrics["accuracy"], 0.98)
        self.assertEqual(metrics["primary_accuracy"], 0.989474)
        self.assertAlmostEqual(float(metrics["mean_rt_ms"]), 945.0)
        self.assertAlmostEqual(float(metrics["rtsd_ms"]), 259.792)
        self.assertEqual(metrics["rtcv"], 0.274912)

    def test_segment_metrics_are_split(self) -> None:
        rows = make_segment_rows(1) + make_segment_rows(2)
        segments = compute_segment_metrics(rows)
        self.assertEqual([row["segment"] for row in segments], [1, 2])
        self.assertTrue(all(row["total_trials"] == 100 for row in segments))

    def test_city_only_session_handles_missing_no_go(self) -> None:
        rows = make_segment_rows()[:90]
        metrics = compute_metrics(rows)
        self.assertEqual(metrics["oer"], 0.0)
        self.assertEqual(metrics["cer"], "")
        self.assertEqual(metrics["d_prime"], "")
        self.assertNotEqual(metrics["mean_rt_ms"], "")

    def test_no_go_only_session_handles_missing_go(self) -> None:
        rows = make_segment_rows()[90:]
        metrics = compute_metrics(rows)
        self.assertEqual(metrics["oer"], "")
        self.assertEqual(metrics["cer"], 0.2)
        self.assertEqual(metrics["mean_rt_ms"], "")
        self.assertEqual(metrics["d_prime"], "")

    def test_single_hit_has_zero_rtsd_without_division_error(self) -> None:
        metrics = compute_metrics(make_segment_rows()[:1])
        self.assertEqual(metrics["mean_rt_ms"], 500.0)
        self.assertEqual(metrics["rtsd_ms"], 0.0)
        self.assertEqual(metrics["rtcv"], 0.0)

    def test_sliding_windows_have_201_positions_for_300_trials(self) -> None:
        rows = []
        for segment in (1, 2, 3):
            block = make_segment_rows(segment)
            for row in block:
                row["trial_index"] += (segment - 1) * 100
            rows.extend(block)

        windows = compute_sliding_window_metrics(rows, 100, 1)
        self.assertEqual(len(windows), 201)
        self.assertEqual(windows[0]["window"], "1-100")
        self.assertEqual(windows[1]["window"], "2-101")
        self.assertEqual(windows[-1]["window"], "201-300")

    def test_event_stages_have_expected_go_counts_and_deltas(self) -> None:
        pools = StimulusPools(
            city=tuple(Path(f"city_{index}.png") for index in range(10)),
            mountain=tuple(Path(f"mountain_{index}.png") for index in range(10)),
            app=tuple(Path(f"app_{index}.png") for index in range(5)),
            app_group=APP_EXPERIMENT,
        )
        trials = build_trial_sequence(
            pools,
            random.Random(11),
            total_trials=300,
            segment_size=100,
        )
        rows = [
            {
                "trial_index": trial.trial_index,
                "stimulus_kind": trial.stimulus_kind,
                "event_stage": trial.event_stage,
                "app_event_id": trial.app_event_id,
                "responded": 1,
                "rt_ms": 500 + trial.trial_index % 20,
                "trial_start_time": "2026-12-04 10:00:00.000",
                "trial_end_time": "2026-12-04 10:00:01.200",
            }
            for trial in trials
        ]
        stages = compute_event_stage_metrics(rows)
        self.assertEqual(
            [stage["阶段"] for stage in stages],
            ["baseline", "early", "middle", "late"],
        )
        self.assertEqual(
            [stage["Go数"] for stage in stages],
            [75, 45, 45, 60],
        )
        self.assertEqual(
            [stage["漏报数"] for stage in stages],
            [0, 0, 0, 0],
        )
        self.assertEqual(stages[0]["ΔMean RT"], 0.0)
        self.assertEqual(stages[0]["ΔCV"], 0.0)
        self.assertEqual(stages[0]["ΔOER"], 0.0)


if __name__ == "__main__":
    unittest.main()
