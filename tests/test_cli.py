from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import warnings
import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from PIL import Image

from cpt_project import cli
from cpt_project.constants import APP_CONTROL, APP_EXPERIMENT
from cpt_project.models import Participant


def create_test_materials(root: Path) -> None:
    folders = {
        "city": 10,
        "mountain": 10,
        "Short-Video": 5,
        "Neutral": 5,
    }
    for folder, count in folders.items():
        directory = root / folder
        directory.mkdir(parents=True)
        for index in range(count):
            Image.new("RGB", (32, 32), "gray").save(
                directory / f"stimulus_{index}.png"
            )


class CliTests(unittest.TestCase):
    def test_interactive_menu_manager_and_exit(self) -> None:
        class FakeDialog:
            responses = [["管理者中心"], ["退出"]]

            def __init__(self, *args, **kwargs):
                pass

            def addField(self, *args, **kwargs):
                pass

            def show(self):
                return self.responses.pop(0)

        args = cli.build_parser().parse_args(
            ["--mode", "menu", "--data-dir", "unused"]
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)
            from psychopy import gui

        with (
            patch.object(gui, "Dlg", FakeDialog),
            patch.object(cli, "manager_center") as manager_center,
        ):
            cli._interactive_menu(args, Path("."))
        manager_center.assert_called_once()

    def test_all_dry_run_groups_and_modes(self) -> None:
        with TemporaryDirectory() as tmp:
            materials = Path(tmp) / "materials"
            create_test_materials(materials)
            for group in (APP_EXPERIMENT, APP_CONTROL, "both"):
                output = StringIO()
                with redirect_stdout(output):
                    code = cli.main(
                        [
                            "--mode",
                            "formal",
                            "--group",
                            group,
                            "--materials-root",
                            str(materials),
                            "--dry-run",
                            "--seed",
                            "42",
                        ]
                    )
                self.assertEqual(code, 0)
                self.assertIn("[dry-run] 正式", output.getvalue())

            output = StringIO()
            with redirect_stdout(output):
                code = cli.main(
                    [
                        "--mode",
                        "practice",
                        "--group",
                        "both",
                        "--materials-root",
                        str(materials),
                        "--practice-trials",
                        "20",
                        "--dry-run",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertEqual(output.getvalue().count("[dry-run] 练习"), 2)

    def test_prepare_and_manager_without_results(self) -> None:
        with TemporaryDirectory() as tmp:
            materials = Path(tmp) / "materials"
            create_test_materials(materials)
            output = StringIO()
            with redirect_stdout(output):
                code = cli.main(
                    [
                        "--mode",
                        "prepare",
                        "--materials-root",
                        str(materials),
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn(str(materials.resolve()), output.getvalue())

            for mode in ("manager", "export"):
                output = StringIO()
                with redirect_stdout(output):
                    code = cli.main(
                        [
                            "--mode",
                            mode,
                            "--data-dir",
                            str(Path(tmp) / "data"),
                        ]
                    )
                self.assertEqual(code, 0)
                self.assertIn("尚无正式结果", output.getvalue())

    def test_missing_explicit_material_directory_returns_error(self) -> None:
        output = StringIO()
        errors = StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = cli.main(
                [
                    "--mode",
                    "prepare",
                    "--materials-root",
                    "/path/that/does/not/exist",
                ]
            )
        self.assertEqual(code, 1)
        self.assertIn("指定素材路径不存在", errors.getvalue())

    def test_validation_boundaries(self) -> None:
        parser = cli.build_parser()
        invalid_cases = (
            ["--trial-duration", "0"],
            ["--trial-duration", "nan"],
            ["--fade-duration", "1.3"],
            ["--segment-size", "19"],
            ["--formal-trials", "101"],
            ["--practice-trials", "2"],
            ["--practice-trials", "15"],
            ["--screen", "-1"],
            ["--response-key", ""],
        )
        for case in invalid_cases:
            with self.subTest(case=case):
                args = parser.parse_args(["--mode", "formal", *case])
                with self.assertRaises(ValueError):
                    cli._validate_args(args)

    def test_participant_values_are_stripped(self) -> None:
        args = cli.build_parser().parse_args(
            [
                "--name",
                "  demo ",
                "--participant-id",
                " 001 ",
            ]
        )
        participant = cli._participant_from_args(args)
        self.assertEqual(participant.name, "demo")
        self.assertEqual(participant.participant_id, "001")

    def test_group_seeds_are_independent_and_reproducible(self) -> None:
        first = cli._derive_group_seed(123, "formal", APP_EXPERIMENT)
        second = cli._derive_group_seed(123, "formal", APP_CONTROL)
        self.assertNotEqual(first, second)
        self.assertEqual(
            first,
            cli._derive_group_seed(123, "formal", APP_EXPERIMENT),
        )

    def test_both_mode_stops_after_interrupted_group(
        self,
    ) -> None:
        args = cli.build_parser().parse_args(
            [
                "--mode",
                "formal",
                "--group",
                "both",
                "--name",
                "demo",
                "--participant-id",
                "001",
            ]
        )
        with patch.object(
            cli.subprocess,
            "run",
            return_value=CompletedProcess(
                args=[],
                returncode=cli.SESSION_ABORTED_EXIT_CODE,
            ),
        ) as run:
            completed = cli._run_with_gui(
                args,
                Path("."),
                Participant("001", "demo"),
                [APP_EXPERIMENT, APP_CONTROL],
                "formal",
            )
        self.assertFalse(completed)
        self.assertEqual(run.call_count, 1)

    def test_both_mode_uses_two_fresh_processes(self) -> None:
        args = cli.build_parser().parse_args(
            [
                "--mode",
                "formal",
                "--group",
                "both",
                "--name",
                "demo",
                "--participant-id",
                "001",
                "--seed",
                "17",
            ]
        )
        with patch.object(
            cli.subprocess,
            "run",
            side_effect=[
                CompletedProcess(args=[], returncode=0),
                CompletedProcess(args=[], returncode=0),
            ],
        ) as run:
            completed = cli._run_with_gui(
                args,
                Path("."),
                Participant("001", "demo"),
                [APP_EXPERIMENT, APP_CONTROL],
                "formal",
            )
        self.assertTrue(completed)
        self.assertEqual(run.call_count, 2)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(APP_EXPERIMENT, commands[0])
        self.assertIn(APP_CONTROL, commands[1])
        self.assertNotEqual(commands[0], commands[1])


if __name__ == "__main__":
    unittest.main()
