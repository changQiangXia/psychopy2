from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd
from openpyxl import load_workbook

from cpt_project.constants import APP_EXPERIMENT, CITIES, MOUNTAINS
from cpt_project.models import Participant, SessionContext
from cpt_project.storage import export_five_metric_workbooks, save_session


def make_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    trial_index = 0
    for segment in (1, 2, 3):
        for local_index in range(1, 101):
            trial_index += 1
            if local_index <= 90:
                kind = CITIES
                responded = 1
                rt_ms = 500 + local_index
            elif local_index <= 95:
                kind = MOUNTAINS
                responded = 1 if local_index == 91 else 0
                rt_ms = "" if not responded else 400
            else:
                kind = APP_EXPERIMENT
                responded = 1 if local_index == 96 else 0
                rt_ms = "" if not responded else 350
            rows.append(
                {
                    "trial_index": trial_index,
                    "segment": segment,
                    "segment_trial_index": local_index,
                    "stimulus_kind": kind,
                    "responded": responded,
                    "rt_ms": rt_ms,
                    "event_stage": "baseline" if kind == CITIES else "",
                    "trial_start_time": "2026-12-02 10:00:00.000",
                    "trial_end_time": "2026-12-02 10:00:01.200",
                }
            )
    return rows


class StorageTests(unittest.TestCase):
    def test_formal_session_and_five_excel_exports(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = SessionContext(
                participant=Participant("001", "demo"),
                group=APP_EXPERIMENT,
                session_id="001_formal_experiment_20261202_100000_000",
                phase="formal",
                random_seed=42,
            )
            paths = save_session(
                data_dir=root,
                context=context,
                rows=make_rows(),
                configured_trials=300,
                started_at="2026-12-02 10:00:00.000",
                completed=True,
            )
            self.assertTrue(paths["raw"].exists())
            self.assertTrue(paths["overall"].exists())
            self.assertTrue(paths["windows"].exists())
            self.assertTrue(paths["event_locked"].exists())
            windows = pd.read_csv(
                paths["windows"],
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
            )
            self.assertEqual(len(windows), 201)
            self.assertEqual(windows.iloc[0]["窗口"], "1-100")
            self.assertEqual(windows.iloc[-1]["窗口"], "201-300")
            overall = pd.read_csv(
                paths["overall"],
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
            )
            self.assertEqual(overall.loc[0, "随机种子"], "42")
            event_rows = pd.read_csv(
                paths["event_locked"],
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
            )
            self.assertEqual(len(event_rows), 4)

            outputs = export_five_metric_workbooks(root)
            self.assertEqual(len(outputs), 5)
            self.assertEqual(len({path.name for path in outputs}), 5)
            for path in outputs:
                self.assertTrue(path.suffix == ".xlsx")
                self.assertTrue(path.exists())

            cer_workbook = next(path for path in outputs if "CER" in path.name)
            workbook = load_workbook(cer_workbook, read_only=True)
            self.assertEqual(
                workbook.sheetnames,
                ["滑动窗口", "App干扰", "综合NoGo"],
            )
            self.assertEqual(workbook["滑动窗口"].max_column, 206)
            workbook.close()

    def test_practice_session_does_not_pollute_formal_exports(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = SessionContext(
                participant=Participant("P1", "practice"),
                group=APP_EXPERIMENT,
                session_id="P1_practice_experiment_20261202_100000_000",
                phase="practice",
            )
            paths = save_session(
                data_dir=root,
                context=context,
                rows=make_rows()[:20],
                configured_trials=20,
                started_at="2026-12-02 10:00:00.000",
                completed=True,
            )
            self.assertIn("practice", paths)
            self.assertFalse((root / "results" / "滑动窗口结果.csv").exists())
            with self.assertRaises(FileNotFoundError):
                export_five_metric_workbooks(root)

    def test_interrupted_before_first_trial_is_persisted_safely(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = SessionContext(
                participant=Participant("002", "aborted"),
                group=APP_EXPERIMENT,
                session_id="002_formal_experiment_20261202_110000_000",
                phase="formal",
            )
            paths = save_session(
                data_dir=root,
                context=context,
                rows=[],
                configured_trials=300,
                started_at="2026-12-02 11:00:00.000",
                completed=False,
            )
            self.assertTrue(paths["raw"].exists())
            self.assertTrue(paths["overall"].exists())
            self.assertFalse(paths["windows"].exists())
            raw = pd.read_csv(
                paths["raw"],
                encoding="utf-8-sig",
                keep_default_na=False,
            )
            self.assertEqual(len(raw), 0)
            self.assertIn("trial_index", raw.columns)
            self.assertIn("trial_start_time", raw.columns)

    def test_late_interruption_still_writes_overall_result(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = SessionContext(
                participant=Participant("003", "late-abort"),
                group=APP_EXPERIMENT,
                session_id="003_formal_experiment_20261202_120000_000",
                phase="formal",
                random_seed=99,
            )
            rows = make_rows()[:299]
            paths = save_session(
                data_dir=root,
                context=context,
                rows=rows,
                configured_trials=300,
                started_at="2026-12-02 12:00:00.000",
                completed=False,
            )
            overall = pd.read_csv(
                paths["overall"],
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
            )
            raw = pd.read_csv(
                paths["raw"],
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
            )
            self.assertEqual(len(raw), 299)
            self.assertEqual(overall.loc[0, "完成状态"], "中断")
            self.assertEqual(overall.loc[0, "试次数"], "299")
            self.assertEqual(overall.loc[0, "随机种子"], "99")


if __name__ == "__main__":
    unittest.main()
